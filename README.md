# WakeelGarh

> Find verified lawyers, book consultations and manage legal cases — in one place.

**WakeelGarh** is a legal services, lawyer hiring and case management platform
for Pakistan, built with Django as a university semester project. Clients
register, describe their legal matter, find **verified** lawyers and book
consultations without double-booking; lawyers manage availability, requests and
cases; the Super Admin verifies lawyers and oversees the platform.

It helps chamber staff manage clients, advocates, legal cases, Pakistani legal
Acts and Sections, the sections linked to each case, and court hearing
schedules. WakeelGarh provides legal *reference information* only — it does not
give legal advice or decide which section applies to a case.

More detail: [docs/project-overview.md](docs/project-overview.md) ·
[docs/architecture.md](docs/architecture.md) ·
[docs/integration-contract.md](docs/integration-contract.md)

---

## Features

| Module         | Status       | Member   |
|----------------|--------------|----------|
| Staff login / logout | ✅ Done | Member 1 |
| Dashboard (summary cards + upcoming hearings) | ✅ Done | Member 1 |
| Clients and Advocates | ✅ Done | Member 2 |
| Case Management (with OOP case types) | ✅ Done | Member 3 |
| Legal Acts and Sections (verified reference data, case linking) | ✅ Done | Member 4 |
| Hearings (scheduling, conflict detection, case history) | ✅ Done | Member 5 |
| Premium UI redesign (sidebar, breadcrumbs, toasts, legal-themed login) | ✅ Done | Upgrade |
| Dashboard KPIs, charts, recent activity; global search; printable reports | ✅ Done | Upgrade |
| Court Diary calendar, hearing outcome, case priority, case timeline | ✅ Done | Upgrade |
| Case documents, internal notes, tasks/reminders, court directory, activity log | ✅ Done | Upgrade |
| Multi-role login: Admin, Advocate portal, Client portal | ✅ Done | Upgrade |
| Client & lawyer self-registration, lawyer verification | ✅ Done | WakeelGarh |
| Legal requirements with reference numbers and documents | ✅ Done | WakeelGarh |
| Lawyer directory, availability, booking with conflict prevention | ✅ Done | WakeelGarh |
| Stored notifications (polling bell), client ↔ lawyer messages | ✅ Done | WakeelGarh |
| Landing page, light/dark theme switch | ✅ Done | WakeelGarh |

Details: [docs/ui-redesign.md](docs/ui-redesign.md),
[docs/new-features.md](docs/new-features.md),
[docs/database-updates.md](docs/database-updates.md),
[docs/testing.md](docs/testing.md),
[docs/user-roles.md](docs/user-roles.md).
Platform: [docs/wakeelgarh-architecture.md](docs/wakeelgarh-architecture.md),
[docs/setup-guide.md](docs/setup-guide.md),
[docs/booking-workflow.md](docs/booking-workflow.md),
[docs/notification-system.md](docs/notification-system.md),
[docs/database-relationships.md](docs/database-relationships.md),
[docs/user-guide.md](docs/user-guide.md),
[docs/testing-report.md](docs/testing-report.md).

## Technology Stack

- Python 3.12, Django 5.2 LTS, SQLite
- HTML5, CSS3, Bootstrap 5 (CDN), vanilla JavaScript
- uv (environment and packages), Ruff (lint and format), Git + GitHub

---

## Setup (first time)

### 1. Install the tools

- **Git**: https://git-scm.com/downloads
- **uv**: on Windows, open PowerShell and run

  ```powershell
  powershell -ExecutionPolicy ByPass -c "irm https://astral.sh/uv/install.ps1 | iex"
  ```

  On macOS/Linux: `curl -LsSf https://astral.sh/uv/install.sh | sh`.
  Close and reopen your terminal afterwards.

You do **not** need to install Python yourself — uv downloads Python 3.12 automatically.

### 2. Get the code

```bash
git clone https://github.com/udanmuhammed32-afk/WakeelGarh.git
cd WakeelGarh
```

### 3. Install dependencies

```bash
uv sync
```

This creates a `.venv` folder with Python 3.12, Django 5.2, python-dotenv and
Ruff, exactly as pinned in `uv.lock`. Always run project commands with
`uv run ...` — no manual "activate" step is needed.

### 4. Create your `.env` file

```bash
# Windows PowerShell
Copy-Item .env.example .env
# macOS / Linux / Git Bash
cp .env.example .env
```

The default values are fine for local development. Never commit `.env`.

### 5. Create the database

```bash
uv run python manage.py migrate
```

This creates `db.sqlite3` (a local file, not committed to Git).

### 6. Create the admin / staff account

```bash
uv run python manage.py createsuperuser
```

Enter a username, an optional email and a strong password. A superuser is
automatically a **staff** user, so it can log in to WakeelGarh.
No default username or password exists — each person creates their own.

To create additional staff accounts later: log in at
http://127.0.0.1:8000/admin/ → **Users** → **Add user**, then tick
**Staff status** and save. Users without *Staff status* cannot log in.

### 7. Load the legal reference library (recommended)

```bash
uv run python manage.py load_legal_sections
```

This adds a small set of **verified** Pakistani Acts and sections taken from
the official Pakistan Code. No fictional clients, lawyers, cases or bookings
are created — WakeelGarh starts empty and every record comes from real
registrations.

### 8. Start the server

```bash
uv run python manage.py runserver
```

Open http://127.0.0.1:8000/ — you will be taken to the login page. After
logging in you will see the dashboard. Press `Ctrl + C` to stop the server.

---

## Everyday commands

| Task                        | Command |
|-----------------------------|---------|
| Run the server              | `uv run python manage.py runserver` |
| Apply migrations            | `uv run python manage.py migrate` |
| Create migrations (your app)| `uv run python manage.py makemigrations <app>` |
| Run all tests               | `uv run python manage.py test` |
| Run one app's tests         | `uv run python manage.py test accounts` |
| System check                | `uv run python manage.py check` |
| Lint                        | `uv run ruff check .` |
| Format                      | `uv run ruff format .` |

## Testing clients and advocates manually

1. Log in and click **Clients** in the navbar → **+ Add New Client**.
2. Submit the empty form → red "This field is required." messages appear.
3. Enter a bad email such as `abc` → "Enter a valid email address."
4. Fill in valid data → you return to the list with a green success message.
5. Use the search box to find the client by name, phone or email.
6. Click **View**, then **Edit Client**, change the phone and save.
7. Click **Delete** → a confirmation page appears; confirm to delete.
8. Do the same with **Advocates** (add, list, search, view). Try adding two
   advocates with the same bar registration number → an error is shown.
9. Open the dashboard → *Total Clients* and *Total Advocates* show the real counts.

## Testing authentication manually

1. Open http://127.0.0.1:8000/ while logged out → you are sent to the login page.
2. Enter a wrong password → "Invalid username or password" is shown.
3. Log in with your staff account → you land on the dashboard.
4. Visit http://127.0.0.1:8000/accounts/login/ while logged in → you are sent back to the dashboard.
5. Click **Logout** → you return to the login page; the dashboard is no longer accessible.

---

## Git branches

| Branch | Owner |
|--------|-------|
| `main` | Integrated, working code only (changes arrive by pull request) |
| `feature/member-1-auth-dashboard` | Member 1 — Team lead, authentication, dashboard, shared UI |
| `feature/member-2-clients-advocates` | Member 2 — Clients and Advocates |
| `feature/member-3-case-management` | Member 3 — Case Management |
| `feature/member-4-legal-sections` | Member 4 — Legal Acts and Sections |
| `feature/member-5-hearings` | Member 5 — Hearings |

Workflow:

```bash
git checkout main
git pull
git checkout -b feature/member-2-clients-advocates   # first time only
# ... work, then:
git add <files>
git commit -m "Add Client model and list page"
git push -u origin feature/member-2-clients-advocates
```

Then open a pull request into `main` on GitHub. Never commit directly to `main`
and never force-push.

## Team responsibilities

| Member   | Responsibility |
|----------|----------------|
| Member 1 | Team lead, authentication, dashboard, shared layout/UI, integration, project documentation |
| Member 2 | `clients.Client`, `advocates.Advocate` |
| Member 3 | `cases.CaseFile` |
| Member 4 | `legal_sections.LegalAct`, `legal_sections.LegalSection` |
| Member 5 | `hearings.Hearing` |

Before starting, every member must read
[docs/integration-contract.md](docs/integration-contract.md).
