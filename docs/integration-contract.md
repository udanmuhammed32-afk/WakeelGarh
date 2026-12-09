# WakeelGarh — Integration Contract

This document is the agreement between all five team members. Five people build
modules independently, and they will only fit together if everyone uses the
**same app names, model names, field names and URL names** listed here.

> **Rule:** Do not silently change anything in this document. If a name, field
> or relationship must change, open a GitHub issue or message the team lead
> (Member 1) first, explain the reason, update this file in the same pull
> request, and tell the affected members.

---

## 1. Apps and models

| Member   | Django app       | Model(s)                   | Status          |
|----------|------------------|----------------------------|-----------------|
| Member 1 | `accounts`       | — (uses Django's `User`)   | Done            |
| Member 1 | `dashboard`      | — (no models)              | Done            |
| Member 2 | `clients`        | `Client`                   | Done            |
| Member 2 | `advocates`      | `Advocate`                 | Done            |
| Member 3 | `cases`          | `CaseFile`                 | Done            |
| Member 4 | `legal_sections` | `LegalAct`, `LegalSection`, `CaseLegalSection` | Done |
| Member 5 | `hearings`       | `Hearing`                  | Done            |
| Upgrade  | `activity`       | `ActivityLog`              | Done            |
| Upgrade  | `courts`         | `Court`                    | Done            |
| Upgrade  | `tasks`          | `Task`                     | Done            |
| Upgrade  | `documents`      | `Document`                 | Done            |
| Upgrade  | `notes`          | `CaseNote`                 | Done            |
| Upgrade  | `accounts`       | `UserProfile` (Advocate/Client login link) | Done |
| Upgrade  | `portal`         | `ClientUpdate`             | Done            |

The "Upgrade" apps were added by the UI redesign and feature enhancement; see
docs/new-features.md and docs/database-updates.md.

All apps are already created and listed in `INSTALLED_APPS`. You do **not**
need to run `startapp` or edit `config/settings.py`.

## 2. Required fields

Only the fields below are **required by other modules** (the dashboard and
other members read them). You may add any extra fields you need.

### `clients.Client` (Member 2) — implemented
| Field  | Type        | Notes                                  |
|--------|-------------|----------------------------------------|
| `name` | `CharField` | Full name. `__str__` returns it.       |

Also has `phone`, `email`, `address`, `created_at`, `updated_at`
(see docs/member-2-database-design.md).

### `advocates.Advocate` (Member 2) — implemented
| Field  | Type        | Notes                                                      |
|--------|-------------|------------------------------------------------------------|
| `name` | `CharField` | Full name. **Shown on the dashboard.** `__str__` returns it. |

Also has `phone`, `email`, `bar_registration_number` (unique when set),
`specialization`, `address`, `created_at`, `updated_at`.

### `cases.CaseFile` (Member 3) — implemented
| Field         | Type                                     | Notes                                |
|---------------|------------------------------------------|--------------------------------------|
| `case_number` | `CharField` (`unique=True`)              | **Shown on the dashboard.**          |
| `title`       | `CharField`                              | **Shown on the dashboard.**          |
| `client`      | `ForeignKey("clients.Client")`           | One client → many cases.             |
| `advocate`    | `ForeignKey("advocates.Advocate")`       | One advocate → many cases.           |

Also has `case_type` (Criminal/Civil/Family), `court_name`, `filing_date`,
`status` (Drafting/Filed/Hearing/Adjourned/Decided/Closed, default Filed),
`description`, `created_at`, `updated_at`. Reverse names: `client.cases`,
`advocate.cases`. See docs/member-3-case-management.md.

> **Addition (upgrade):** `priority` (Normal/Important/Urgent, default Normal).
> Optional in `CaseForm` (missing → Normal). New reverse names: `case.documents`,
> `case.notes`, `case.tasks`, `case.activities`.

> **Contract change (Member 3, agreed safest option):** the case ↔ section
> many-to-many is defined on **`LegalSection`** (Member 4), not on `CaseFile`,
> because `LegalSection` did not exist when `CaseFile` was built:
> `cases = models.ManyToManyField("cases.CaseFile", related_name="legal_sections", blank=True)`.
> `case.legal_sections.all()` still works.

### `legal_sections.LegalAct` (Member 4) — implemented
| Field        | Type        | Notes                                  |
|--------------|-------------|----------------------------------------|
| `name`       | `CharField` | e.g. "Pakistan Penal Code, 1860" (contract originally said `title`). |
| `short_name` | `CharField` | e.g. PPC, CrPC — unique.               |
| `year`       | `PositiveSmallIntegerField` |                        |

### `legal_sections.LegalSection` (Member 4) — implemented
| Field            | Type                                  | Notes                      |
|------------------|---------------------------------------|----------------------------|
| `act`            | `ForeignKey(LegalAct, PROTECT)`       | One act → many sections (`act.sections`). |
| `cases`          | `ManyToManyField("cases.CaseFile", through="CaseLegalSection", related_name="legal_sections", blank=True)` | Case ↔ sections. |
| `section_number` | `CharField`                           | e.g. "302", "489-F"; unique per act. |
| `heading`        | `CharField`                           | Short heading (contract originally said `title`). |

Also: `summary`, `keywords`, `is_active`, `source_url`, `is_verified`,
`verified_on`. The through model `CaseLegalSection` (`case`, `legal_section`,
`notes`, `created_at`; unique per case+section) is reachable as
`case.section_links`. See docs/member-4-legal-sections.md.

### `hearings.Hearing` (Member 5)
| Field          | Type                                | Notes                                     |
|----------------|-------------------------------------|-------------------------------------------|
| `case`         | `ForeignKey("cases.CaseFile")`      | One case → many hearings (PROTECT, `related_name="hearings"`). |
| `advocate`     | `ForeignKey("advocates.Advocate")`  | Must be the case's assigned advocate (PROTECT, `related_name="hearings"`). |
| `hearing_date` | `DateField`                         | **Used by the dashboard** (today/future). |
| `start_time`   | `TimeField`                         | **Used by the dashboard** (sorting). Replaces the earlier `hearing_time`. |
| `end_time`     | `TimeField`                         | Must be after `start_time` (DB check constraint). |
| `courtroom`    | `CharField(150)`, optional          | **Shown on the dashboard.** Replaces the earlier `court`. |
| `remarks`      | `CharField(255)`, optional          | Short note. |
| `status`       | `CharField(20)` Scheduled/Completed/Adjourned | **Added by the upgrade**, default Scheduled. Set only via `hearings:status` (POST), not the form. |

> **Change (Member 5):** `hearing_time` → `start_time` + `end_time` and `court` →
> `courtroom`, as required by the Member 5 specification. `dashboard/services.py`,
> the dashboard template and the dashboard tests were updated to match.
> `hearings.services.ConflictDetector` blocks overlapping hearings for the same
> advocate (back-to-back hearings, e.g. 10:00–11:00 then 11:00–12:00, are allowed).
> URLs: `hearings:list`, `hearings:create` (`?case=<id>` prefills), `hearings:update`,
> `hearings:delete` (POST). A hearing's `get_absolute_url` is still its case's
> detail page ("Hearing History" card). **Upgrade:** `hearings:detail`
> (`/hearings/<pk>/`, via `get_detail_url()`), `hearings:status` (POST) and
> `hearings:calendar` (`/hearings/calendar/`, Court Diary) were added.

## 3. Relationships

```
Client 1 ──── * CaseFile * ──── 1 Advocate
                  │  *
                  │  └──── * LegalSection * ──── 1 LegalAct
                  │ 1
                  └──── * Hearing * ──── 1 Advocate
```

- One `Client` → many `CaseFile` (`ForeignKey` on `CaseFile.client`).
- One `Advocate` → many `CaseFile` (`ForeignKey` on `CaseFile.advocate`).
- One `CaseFile` → many `Hearing` (`ForeignKey` on `Hearing.case`).
- One `Hearing` belongs to one `CaseFile` and one `Advocate`.
- `CaseFile` ↔ `LegalSection` is many-to-many (`ManyToManyField` on `LegalSection.cases`, reverse name `case.legal_sections`).

**Always refer to another member's model with a string**, e.g.
`models.ForeignKey("clients.Client", on_delete=models.PROTECT)`. Never write
`from clients.models import Client` inside another app's `models.py` — string
references avoid circular imports and let each app be built independently.

Recommended `on_delete`: `PROTECT` for `Client`/`Advocate`/`LegalAct` (do not
lose case history by accident). `Hearing.case` also uses `PROTECT`, so a case
with hearings cannot be deleted by accident.

## 4. URL naming convention

Every app has its own `urls.py` with `app_name = "<app label>"`.

| Purpose        | URL name pattern        | Example                  |
|----------------|-------------------------|--------------------------|
| List page      | `<app>:list`            | `clients:list`           |
| Detail page    | `<app>:detail` (pk)     | `cases:detail`           |
| Create page    | `<app>:create`          | `hearings:create`        |
| Edit page      | `<app>:update` (pk)     | `advocates:update`       |
| Delete page    | `<app>:delete` (pk)     | `legal_sections:delete`  |

Already defined by Member 1:

| Name               | Path               |
|--------------------|--------------------|
| `accounts:login`   | `/accounts/login/` |
| `accounts:logout`  | `/accounts/logout/` (POST only) |
| `dashboard:home`   | `/`                |

Added by Members 2 and 3: `clients:list/create/detail/update/delete`,
`advocates:list/create/detail`, `cases:list/create/detail/update/close`.
Added by Member 4: `legal_sections:list` (acts), `act_detail`, `section_detail`,
`search`, `manage_case_sections` (`/legal-sections/cases/<case_id>/`),
`remove_case_section` (POST).
Added by the upgrade: `dashboard:search` (`/search/`), `dashboard:reports`
(`/reports/`), `hearings:detail/status/calendar`, `courts:list/create/detail/update`,
`tasks:list/create/update/complete/delete`,
`documents:list/create/detail/download/delete`, `notes:create/update/delete`,
`activity:list`. Full table in docs/new-features.md.

URL prefixes (already written, commented out, in `config/urls.py`):

| App              | Prefix             |
|------------------|--------------------|
| `clients`        | `/clients/`        |
| `advocates`      | `/advocates/`      |
| `cases`          | `/cases/`          |
| `legal_sections` | `/legal-sections/` |
| `hearings`       | `/hearings/`       |

**The navbar enables your link automatically** as soon as `<app>:list`
exists. Until then it shows a disabled "Pending" item — no broken links.

## 5. Access control

Every page must require a logged-in **staff** user. Use the shared helpers:

```python
# Class-based views
from accounts.permissions import StaffRequiredMixin

class ClientListView(StaffRequiredMixin, ListView):
    model = Client
```

```python
# Function-based views
from accounts.permissions import staff_required

@staff_required
def client_list(request): ...
```

## 6. Templates and static files

- Every page template must start with `{% extends "base.html" %}` and put its
  content in `{% block content %}`. Set the tab title with `{% block title %}`.
- Put templates in `<app>/templates/<app>/...` (e.g. `clients/templates/clients/client_list.html`).
- Reuse the shared CSS classes: `lex-card`, `lex-card-header`, `lex-table`,
  `lex-btn-primary`, `lex-btn-outline`, `lex-heading`, `lex-empty-state`.
- Delete forms can use `<form method="post" data-confirm="Delete this record?">`
  — `static/js/main.js` shows a confirmation dialog.
- Reusable partials (added with Member 2):
  `{% include "partials/form_field.html" %}` inside `{% for field in form %}`,
  `{% include "partials/search_form.html" with placeholder="..." %}` and
  `{% include "partials/pagination.html" %}` (keeps `?q=` when paging; the
  view must put `query` in the context).
- `clients.forms.BootstrapFormMixin` adds Bootstrap classes and red error
  borders to any ModelForm.
- Use Django messages (`messages.success(request, "...")`); `base.html`
  displays them.

## 7. Which files each member may modify

| Member   | May modify freely                                | May add ONE line to |
|----------|--------------------------------------------------|---------------------|
| Member 2 | everything inside `clients/` and `advocates/`    | `config/urls.py` (2 lines) |
| Member 3 | everything inside `cases/`                       | `config/urls.py`    |
| Member 4 | everything inside `legal_sections/`              | `config/urls.py`    |
| Member 5 | everything inside `hearings/`                    | `config/urls.py`    |

"May add one line" = uncomment your own `path(...)` line in `config/urls.py`.

**Ask Member 1 before changing** (shared files): `config/settings.py`,
`templates/base.html`, `templates/partials/`, `static/css/style.css`,
`static/js/main.js`, `accounts/`, `dashboard/`, `pyproject.toml`, `uv.lock`,
this document.

Need a new package? Ask first — the project deliberately uses only Django and
python-dotenv.

## 8. How the dashboard finds your model

`dashboard/services.py` looks your model up by name:

```python
MODULE_MODELS = {
    "clients":   ("clients", "Client", ...),
    "advocates": ("advocates", "Advocate", ...),
    "cases":     ("cases", "CaseFile", ...),
    "hearings":  ("hearings", "Hearing", ...),
}
```

As soon as your model exists **and its migration has been applied**, the
dashboard card shows real counts and the "Pending integration" badge
disappears. Nothing in `dashboard/` needs to change — as long as the app
label, model name and fields in this document are used exactly.

## 9. Integration checklist (each member, before opening a PR)

1. Model and field names match this document exactly.
2. `uv run python manage.py makemigrations <your_app>` — commit the migration file.
3. `uv run python manage.py migrate`
4. Your `urls.py` has `app_name` and a `list` URL; your line in `config/urls.py` is uncommented.
5. Views use `StaffRequiredMixin` / `staff_required`.
6. Templates extend `base.html`.
7. Register models in your app's `admin.py`.
8. Write tests in your app's `tests.py`.
9. `uv run python manage.py test` — **all** tests (including Member 1's) pass.
10. `uv run ruff check .` and `uv run ruff format --check .` pass.
11. Open a pull request from your feature branch into `main`.

## 10. Roles (added by the multi-role upgrade)

Admin = staff (`is_staff`), unchanged. Advocate and Client logins are normal
Django users that are **not** staff and have an `accounts.UserProfile` linking
them to one `advocates.Advocate` or `clients.Client` (reverse name
`user_profile`). Management views must keep `StaffRequiredMixin`; portal
views use `AdvocateRequiredMixin` / `ClientRequiredMixin` and must filter every
query by the user's own record. `Document.shared_with_client` (default False)
controls what clients may download. Full details: docs/user-roles.md.

## 11. WakeelGarh platform additions

Added fields only — no existing contract name or field was renamed or removed.

* `Advocate`: `city`, `experience_years`, `bio`, `photo`, `verification_document`,
  `verification_status` (`Pending`/`Verified`/`Rejected`), `verification_note`,
  `verified_at`, `accepting_appointments`, `appointment_minutes`; helpers
  `is_bookable`, `public_queryset()`. New specializations `Contract Law`, `Employment Law`.
* `Client`: `city`.
* `Document`: `case` is now **optional**; new optional `requirement` FK
  (`related_name="documents"`). Every document has a case or a requirement.
* `Hearing.clean()` also blocks hearings that overlap the lawyer's active consultation.
* New apps and namespaces: `lawyers`, `requirements`, `appointments`,
  `notifications`, `messaging` (see `docs/wakeelgarh-architecture.md`).
* `/` shows a public landing page to visitors instead of redirecting to login.
