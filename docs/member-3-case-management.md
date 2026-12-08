# Member 3 — Case Management and OOP

## 1. What Member 3 implemented

- The `CaseFile` model in the `cases` app, linked to the existing
  `clients.Client` and `advocates.Advocate` models.
- Pages to add, list/search, view, edit and close cases.
- An object-oriented case-type hierarchy (`BaseCase`, `CriminalCase`,
  `CivilCase`) that works on real `CaseFile` records.
- Django admin for cases, a sample-data command, an OOP demo command and tests.
- The dashboard's **Total Cases** card now shows real data (no dashboard code changed).

## 2. CaseFile model (`cases/models.py`)

| Field         | Type                                   | Required | Notes |
|---------------|----------------------------------------|----------|-------|
| `id`          | `BigAutoField`                         | auto     | Primary key |
| `case_number` | `CharField(50, unique=True)`           | yes      | Stored in upper case; duplicates rejected even if typed in different case |
| `title`       | `CharField(200)`                       | yes      | |
| `client`      | `ForeignKey("clients.Client", PROTECT)` | yes     | `related_name="cases"` |
| `advocate`    | `ForeignKey("advocates.Advocate", PROTECT)` | yes | `related_name="cases"` |
| `case_type`   | `CharField` with choices               | yes      | Criminal, Civil, Family |
| `court_name`  | `CharField(150)`                       | yes      | |
| `filing_date` | `DateField`                            | yes      | Cannot be in the future |
| `status`      | `CharField` with choices               | yes      | Drafting, Filed, Hearing, Adjourned, Decided, Closed — **default: Filed** |
| `description` | `TextField`                            | no       | |
| `created_at`  | `DateTimeField(auto_now_add)`          | auto     | |
| `updated_at`  | `DateTimeField(auto_now)`              | auto     | |

Default status is **Filed** because every case must have a filing date; a case
still being drafted can be set to *Drafting* manually.

Database constraints: unique `case_number`, plus two `CheckConstraint`s that
only allow the listed case types and statuses.

## 3. Relationships

```
Client   (1) ──── (many) CaseFile      CaseFile.client   → PROTECT
Advocate (1) ──── (many) CaseFile      CaseFile.advocate → PROTECT
```

- `client.cases.all()` / `advocate.cases.all()` list the cases of one client or advocate.
- **PROTECT** means a client or advocate that still has cases cannot be
  deleted. Member 2's Delete Client page already catches this and shows
  *"…cannot be deleted because case files are linked to this client."*

**Note for Member 4 (contract change):** the contract originally placed
`legal_sections = ManyToManyField(...)` on `CaseFile`. Because `LegalSection`
does not exist yet, adding that field now would break migrations. Member 4
should instead add to **their own** `LegalSection` model:

```python
cases = models.ManyToManyField("cases.CaseFile", related_name="legal_sections", blank=True)
```

`case.legal_sections.all()` then works exactly as the contract intended, and
Member 4 never has to edit the `cases` app.

## 4. URLs and pages

| URL name        | Path                    | Page |
|-----------------|-------------------------|------|
| `cases:list`    | `/cases/`               | Case Management table + search (case number, title, client name), 10 per page |
| `cases:create`  | `/cases/add/`           | Add New Case → redirects to the new case's detail page |
| `cases:detail`  | `/cases/<id>/`          | Full details, client & advocate cards, type-specific summary and document checklist |
| `cases:update`  | `/cases/<id>/edit/`     | Edit Case (same form and rules as Add) |
| `cases:close`   | `/cases/<id>/close/`    | GET = confirmation page, POST = set status to Closed (record kept) |

URL names follow the project convention (`create`/`update`) from
`docs/integration-contract.md`; paths use `add/` and `edit/`.
The navbar's **Cases** link enabled itself once `cases:list` existed.
All pages require a logged-in **staff** user (`StaffRequiredMixin`), as
everywhere else in LexChamber. There are no finer roles: any staff user can
add, edit and close any case.

The detail page has marked places for Member 4 (linked legal sections) and
Member 5 (hearing history).

## 5. OOP concepts

| Concept        | Where | How |
|----------------|-------|-----|
| **Inheritance**   | `cases/domain.py` | `CriminalCase(BaseCase)` and `CivilCase(BaseCase)` reuse `BaseCase`'s `__init__`, `case_file`, `get_case_requirements()` and `get_case_summary()`. Family cases use `BaseCase` directly. |
| **Polymorphism**  | `cases/domain.py`, used in `cases/views.py` (`CaseDetailView`) and `show_case_summaries` | The view calls `case_object.get_case_requirements()` and `get_case_summary()` without knowing the type. A criminal case lists the FIR and challan; a civil case lists the plaint and evidence; a family case lists only the common documents. Subclasses override `get_specific_requirements()` and `get_nature_description()`. |
| **Encapsulation** | `cases/models.py`, `cases/domain.py` | Business rules live inside `CaseFile`: `clean()` (case-number format/uniqueness, no future filing date), `close()`, `is_closed`, `can_be_closed`, `status_badge_class`. Views just call `case.close()`. In the domain classes the record is kept in `self._case_file` and exposed via a read-only `case_file` property. |
| **Factory**       | `cases/domain.py` → `build_case()`; `CaseFile.as_case_object()` | Chooses the right subclass by matching `case_type`, so adding a new type only needs a new subclass. |

There is still only **one** `cases_casefile` table: the OOP classes wrap
real records rather than creating separate tables (no multi-table inheritance).

### Class diagram

```mermaid
classDiagram
    class Client {
        +id
        +name
        +phone
        +email
        +address
    }
    class Advocate {
        +id
        +name
        +phone
        +specialization
        +bar_registration_number
    }
    class CaseFile {
        +case_number
        +title
        +case_type
        +court_name
        +filing_date
        +status
        +description
        +clean()
        +close() bool
        +is_closed bool
        +can_be_closed bool
        +as_case_object() BaseCase
    }
    class BaseCase {
        -_case_file : CaseFile
        +case_type
        +case_file CaseFile
        +get_case_requirements() list
        +get_case_summary() str
        +get_specific_requirements() list
        +get_nature_description() str
    }
    class CriminalCase {
        +case_type = "Criminal"
        +get_specific_requirements() list
        +get_nature_description() str
    }
    class CivilCase {
        +case_type = "Civil"
        +get_specific_requirements() list
        +get_nature_description() str
    }

    Client "1" --> "many" CaseFile : client (PROTECT)
    Advocate "1" --> "many" CaseFile : advocate (PROTECT)
    BaseCase <|-- CriminalCase
    BaseCase <|-- CivilCase
    BaseCase o-- CaseFile : wraps
    CaseFile ..> BaseCase : as_case_object()
```

### Try polymorphism yourself

```bash
uv run python manage.py show_case_summaries
```

prints each case with its class name (`CriminalCase`, `CivilCase`,
`BaseCase`) and the result of the *same* two method calls.

## 6. Commands

```bash
uv run python manage.py migrate                 # creates the cases table
uv run python manage.py seed_clients            # (once) sample clients
uv run python manage.py seed_advocates          # (once) sample advocates
uv run python manage.py seed_cases              # fictional sample cases (safe to repeat)
uv run python manage.py show_case_summaries     # OOP demo
uv run python manage.py test cases              # Member 3 tests
uv run python manage.py test                    # all tests
uv run ruff check .
```

`seed_cases` uses the existing sample clients/advocates (falling back to any
existing record), creates cases numbered `DEMO-…`, and never changes cases
that already exist.

Migration created: `cases/migrations/0001_initial.py` (creates `CaseFile` only).

## 7. Screenshots for the project report

1. Case list with several cases and coloured status badges.
2. Search results (e.g. searching a client name).
3. Add New Case form showing client/advocate dropdowns.
4. Validation errors (duplicate case number, future filing date).
5. Case detail page of a **criminal** case (summary + FIR checklist).
6. Case detail page of a **civil** case (different checklist — polymorphism).
7. Close Case confirmation page, then the success message and "Closed" badge.
8. Dashboard showing the real *Total Cases* count.
9. Django admin case list with filters.
10. Terminal output of `show_case_summaries`.
11. Terminal output of `uv run python manage.py test` (all passing).
