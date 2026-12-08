# Member 4 — Pakistani Legal Acts and Sections

## 1. Responsibilities

Member 4 built the `legal_sections` app:

- `LegalAct`, `LegalSection` and `CaseLegalSection` models.
- Pages to browse acts, browse/search sections and view a section.
- A page to link chosen sections to an existing case, and to remove links.
- A "Linked Legal Sections" card on Member 3's existing case detail page.
- Admin pages, a verified reference-data command, documentation and tests.

LexChamber stores legal **reference information**. Sections are linked to a
case **manually** by chamber staff; the system never decides or recommends
which section applies, and nothing here is legal advice.

## 2. Models (`legal_sections/models.py`)

### LegalAct

| Field         | Type                         | Notes |
|---------------|------------------------------|-------|
| `id`          | `BigAutoField`               | Primary key |
| `name`        | `CharField(200)`             | e.g. "Pakistan Penal Code, 1860" — unique (case-insensitive) |
| `short_name`  | `CharField(30)`              | e.g. PPC, CrPC — unique (case-insensitive) |
| `year`        | `PositiveSmallIntegerField`  | 1800–2100 |
| `description` | `TextField`                  | optional |
| `source_url`  | `URLField`                   | optional, official Pakistan Code page |
| `created_at` / `updated_at` | `DateTimeField` | automatic |

### LegalSection

| Field            | Type                         | Notes |
|------------------|------------------------------|-------|
| `id`             | `BigAutoField`               | Primary key |
| `act`            | `ForeignKey(LegalAct, PROTECT)` | `related_name="sections"` |
| `section_number` | `CharField(20)`              | Text, so "489-F" or "12(2)" work; stored upper-case without spaces |
| `heading`        | `CharField(255)`             | Copied from the official text |
| `summary`        | `TextField`                  | Simplified explanation |
| `keywords`       | `CharField(255)`             | optional, comma-separated |
| `is_active`      | `BooleanField`               | inactive sections are hidden from browsing/linking |
| `source_url`     | `URLField`                   | optional, official text |
| `is_verified`    | `BooleanField`               | true only if checked against the official text |
| `verified_on`    | `DateField`                  | required (with `source_url`) when verified |
| `sort_order`     | `PositiveIntegerField`       | automatic numeric part, so 34 sorts before 302 |
| `cases`          | `ManyToManyField("cases.CaseFile", through=CaseLegalSection, related_name="legal_sections")` | |
| `created_at` / `updated_at` | `DateTimeField`   | automatic |

Constraint: `UniqueConstraint(act, section_number)` — no duplicate section
numbers within one act; the same number is allowed in different acts.

### CaseLegalSection (the link)

| Field           | Type                                   | Notes |
|-----------------|----------------------------------------|-------|
| `case`          | `ForeignKey("cases.CaseFile", CASCADE)`| `related_name="section_links"` |
| `legal_section` | `ForeignKey(LegalSection, PROTECT)`    | `related_name="case_links"` — a section in use cannot be deleted |
| `notes`         | `CharField(255)`                       | optional reason for linking |
| `created_at`    | `DateTimeField`                        | automatic ("Linked On") |

Constraint: `UniqueConstraint(case, legal_section)` — a section can be linked
to a case only once.

### ER diagram

```mermaid
erDiagram
    LEGALACT ||--o{ LEGALSECTION : "contains"
    LEGALSECTION ||--o{ CASELEGALSECTION : "is linked through"
    CASEFILE ||--o{ CASELEGALSECTION : "has"

    LEGALACT {
        bigint id PK
        varchar name "unique"
        varchar short_name "unique"
        smallint year
        text description
        varchar source_url
    }
    LEGALSECTION {
        bigint id PK
        bigint act_id FK
        varchar section_number "unique per act"
        varchar heading
        text summary
        varchar keywords
        bool is_active
        bool is_verified
        date verified_on
        varchar source_url
    }
    CASELEGALSECTION {
        bigint id PK
        bigint case_id FK
        bigint legal_section_id FK
        varchar notes
        datetime created_at
    }
    CASEFILE {
        bigint id PK "Member 3"
        varchar case_number
        varchar title
    }
```

`CaseFile` ↔ `LegalSection` is many-to-many: one case can have many sections
and one section can be linked to many cases. `CaseLegalSection` is the
explicit "through" table that also stores the note. There is still only one
`CaseFile` table (Member 3's).

## 3. Integration decisions

| Topic | Decision | Why |
|---|---|---|
| Field names | `LegalAct.name`, `LegalSection.heading` instead of the contract's `title` | Matches the Member 4 specification; no existing code used these fields. Contract updated. |
| Many-to-many | Defined on `LegalSection.cases` with `related_name="legal_sections"` and an explicit `through` model | Exactly as Member 3 documented, so `case.legal_sections.all()` works and the `cases` app needed no model change. |
| Manage URL | `/legal-sections/cases/<case_id>/` instead of `/cases/<case_id>/legal-sections/` | Keeps all Member 4 URLs inside the `legal_sections` app; using `/cases/...` would require editing Member 3's `cases/urls.py`. |
| Act list URL name | `legal_sections:list` (not `act_list`) | The shared navbar enables each module through `<app>:list`. |
| Case detail page | Two-line change in `cases/templates/cases/case_detail.html`: `{% load legal_sections_tags %}` and `{% case_legal_sections case %}` in the spot Member 3 reserved | Member 3's view and existing content are unchanged; the card's data comes from a template tag in `legal_sections/templatetags/`. |
| Navbar label | Kept the existing "Legal Sections" link | It is Member 1's shared `base.html`; the link enabled itself automatically. |

## 4. Pages and URLs

| URL name | Path | Page |
|---|---|---|
| `legal_sections:list` | `/legal-sections/` | All acts: name, short name, year, number of sections, View Sections |
| `legal_sections:act_detail` | `/legal-sections/act/<id>/` | Sections of one act (Section Number, Heading, Summary, Act Name, View Details) |
| `legal_sections:section_detail` | `/legal-sections/section/<id>/` | Section reference page, source link and verification status |
| `legal_sections:search` | `/legal-sections/search/?q=…&act=…` | Search + act filter, 20 per page |
| `legal_sections:manage_case_sections` | `/legal-sections/cases/<case_id>/` | Linked sections + search + checkboxes + optional note (POST links) |
| `legal_sections:remove_case_section` | `/legal-sections/cases/<case_id>/links/<link_id>/remove/` | POST only — removes a link, never the section |

All pages require a logged-in staff user (`StaffRequiredMixin`, same as the
rest of LexChamber).

## 5. Search

`legal_sections/services.py → search_sections(query, act_id)` uses the Django
ORM with case-insensitive lookups across: act name, act abbreviation, section
number (prefix match, so "489-f" or "48" work), heading, summary and keywords.
An empty query lists all active sections; the act filter can be used alone
or with a query. Pagination uses Django 5.2's `{% querystring %}` tag, so the
search text **and** the act filter are kept on every page. An invalid filter
value simply shows all sections.

## 6. Linking sections to a case

1. Open a case → **Manage Legal Sections** (on the "Linked Legal Sections" card).
2. Search or filter; sections already linked are not offered again.
3. Tick one or more sections, optionally type a note, click **Link Selected Sections**.
4. You return to the case detail page, which lists the linked sections.
5. **Remove Link** (with a confirmation dialog) deletes only the link.

Rules: only existing, active sections and existing cases can be used
(invalid IDs are rejected by the form; a missing case gives 404); duplicates
are prevented both in code (`get_or_create`) and by the database constraint;
all changes use POST with CSRF protection and show a success/info/error message.
A note entered once is saved with every section linked in that submission.

## 7. Reference data and official sources

```bash
uv run python manage.py load_legal_sections
```

Loads 4 acts and 18 sections. Running it again creates nothing new and never
overwrites records (including any edits made by staff). It never links
sections to cases.

| Act | Official page (Pakistan Code, Ministry of Law and Justice) | Sections loaded |
|---|---|---|
| Pakistan Penal Code, 1860 (Act XLV of 1860) — PPC | https://pakistancode.gov.pk/english/UY2FqaJw1-apaUY2Fqa-apaUY2Npa5lo-sg-jjjjjjjjjjjjj | 34, 302, 379, 420, 489-F |
| Code of Criminal Procedure, 1898 (Act V of 1898) — CrPC | https://pakistancode.gov.pk/english/UY2FqaJw1-apaUY2Fqa-apaUY2Npa5lp-sg-jjjjjjjjjjjjj | 154, 173, 497, 498 |
| Code of Civil Procedure, 1908 (Act V of 1908) — CPC | https://pakistancode.gov.pk/english/UY2FqaJw1-apaUY2Fqa-apeb-sg-jjjjjjjjjjjjj | 9, 10, 11, 151 |
| Contract Act, 1872 (Act IX of 1872) | https://pakistancode.gov.pk/english/UY2FqaJw1-apaUY2Fqa-a50=-sg-jjjjjjjjjjjjj | 2, 10, 25, 73, 74 |

Each section's `source_url` is the official consolidated PDF linked from
that page:

- PPC: https://pakistancode.gov.pk/pdffiles/administratoracbdabf2b79c8956d6ea4804fcceb92d.pdf
- CrPC: https://pakistancode.gov.pk/pdffiles/administrator7db1e56f0f1d39a6e67573ec6b0944e2.pdf
- CPC: https://pakistancode.gov.pk/pdffiles/administrator6598dabbad120033d4d42d717dcf9755.pdf
- Contract Act: https://pakistancode.gov.pk/pdffiles/administrator8332a6df32386960ac7d81a5cf7aade2.pdf

**How verification was done (9 Dec 2026):** the four PDFs were downloaded
from pakistancode.gov.pk over a certificate-verified HTTPS connection, their
text was extracted, and for every section both the table-of-contents entry
and the section text were located. Headings were copied from the official
text; summaries were written as paraphrases of that text only. All 18
records are therefore marked `is_verified=True` with `verified_on=2026-12-09`.

## 8. Data limitations

- Pakistan Code labels all four acts **"Under Review"**, and the PPC PDF states
  "Last Amended on 2017-02-16". Later amendments may not be reflected.
- Headings are reproduced from the official text, but **summaries are
  simplified** and leave out provisos, explanations and exceptions (for
  example, CrPC s.497 lists the serious offences for which bail is
  restricted; the summary only mentions them generally).
- The PPC PDF spells s.302's heading "qatl-i-amd" in its contents and
  "qatl-e-amd" in the section itself; the section-text spelling is used and
  both are keywords.
- Section 489-F is printed as "489F" in the official text; LexChamber stores
  the common citation form "489-F" ("489F" is a keyword).
- Only federal acts in English are included; provincial amendments and Urdu
  text are not.
- Section-level links point to the whole-act PDF; Pakistan Code has no
  stable per-section URLs.
- Records added later through the admin are **unverified** unless staff set a
  source URL and verification date.

## 9. Commands

```bash
uv run python manage.py migrate                 # creates the 3 legal_sections tables
uv run python manage.py load_legal_sections     # verified reference data (safe to repeat)
uv run python manage.py test legal_sections     # Member 4 tests
uv run python manage.py test                    # all tests
uv run ruff check .
```

Migration created: `legal_sections/migrations/0001_initial.py` (depends on
`cases.0001_initial`; creates only LegalAct, LegalSection and CaseLegalSection).

## 10. Screenshots for the report

1. Legal Acts list with section counts.
2. Sections of the PPC (act detail page).
3. Search results for a keyword (e.g. "bail") and for a section number (e.g. "489-F").
4. Search filtered by act (e.g. CrPC only).
5. Section detail page showing the "Legal Reference" label, official source link and "Verified" status.
6. Case detail page with the "Linked Legal Sections" card (empty state).
7. Manage Legal Sections page: search, checkboxes and note field.
8. Case detail page after linking sections, with the success message.
9. Remove Link confirmation and the success message.
10. Django admin: Legal sections list with filters.
11. Terminal: `load_legal_sections` run twice (second run creates nothing).
12. Terminal: `uv run python manage.py test` passing.
