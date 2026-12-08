# LexChamber — Architecture

## Overview

LexChamber is a single Django project (`config`) made of seven small apps.
Each app owns one area of the system and is built by one team member.

```
Browser ──► config/urls.py ──► app urls.py ──► view ──► template (extends base.html)
                                                  │
                                                  └──► Django ORM ──► SQLite (db.sqlite3)
```

## Apps

| App              | Owner    | Responsibility                                      | Models |
|------------------|----------|-----------------------------------------------------|--------|
| `accounts`       | Member 1 | Login/logout, shared access-control helpers         | none (Django `User`) |
| `dashboard`      | Member 1 | Overview page; reads other apps via `services.py`   | none |
| `clients`        | Member 2 | Client records                                      | `Client` |
| `advocates`      | Member 2 | Advocate records                                    | `Advocate` |
| `cases`          | Member 3 | Case files                                          | `CaseFile` |
| `legal_sections` | Member 4 | Acts and sections reference                         | `LegalAct`, `LegalSection` |
| `hearings`       | Member 5 | Hearing schedule                                    | `Hearing` |

## Key design decisions

1. **Django's built-in `User` model** — no custom user model. Access is
   controlled with `is_staff`; non-staff users cannot log in or open pages.
2. **Shared access helpers** — `accounts/permissions.py` provides
   `StaffRequiredMixin` and `staff_required` so every module enforces the same rule.
3. **Loose coupling** — apps refer to each other's models with strings
   (`"clients.Client"`), and the dashboard looks models up through Django's
   app registry (`apps.get_model`). No app imports another app's code at
   import time, so there are no circular imports and each app can be developed
   on its own branch.
4. **Graceful integration** — `dashboard/services.py` shows `0` and a
   "Pending integration" badge for any module whose model is missing or not yet
   migrated, and switches to real data automatically once it exists.
5. **Self-enabling navigation** — `base.html` uses `{% url 'x:list' as v %}`,
   which never raises an error. Links stay disabled until the module's URLs exist.
6. **One shared layout** — `templates/base.html`, `static/css/style.css` and
   `static/js/main.js` are the only global UI files.
7. **Configuration from environment** — secrets and debug settings come from
   `.env` (via python-dotenv). DEBUG defaults to off, and a real secret key is
   required whenever DEBUG is off.

## Request flow: dashboard

1. User opens `/` → `dashboard.views.DashboardView`.
2. `StaffRequiredMixin` → anonymous users are redirected to `/accounts/login/`;
   logged-in non-staff users get *403 Forbidden*.
3. The view calls `services.get_dashboard_context()`, which counts records and
   loads hearings dated today or later (sorted by date and time, max 10).
4. `dashboard/index.html` renders the cards and the hearings table.
5. The response is marked `never_cache`, so the browser's Back button cannot
   show the dashboard after logout.

## Folder layout

```
config/            project settings and root URLs
accounts/          login/logout + permissions.py
dashboard/         dashboard view + services.py
clients/ advocates/ cases/ legal_sections/ hearings/   team modules
templates/         base.html and partials/ (shared)
static/            css/style.css, js/main.js, images/ (shared)
docs/              project documentation
```
