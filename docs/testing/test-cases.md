# WakeelGarh — Test Cases and Results

Every result below was recorded by actually running the test. Nothing is marked
**Pass** unless it was executed and passed. Items that were not executed are
marked **Not Run**.

- **Date of run:** 9 December 2026
- **Environment:** Windows 11, Python 3.12.16, Django 5.2.20, SQLite, Ruff 0.17.6
- **Branch:** `feature/member-5-hearings` (contains Members 1–5)

## 1. Automated test suite (Django `TestCase`)

Command: `uv run python manage.py test -v 2`

| App | Owner | Tests | Result |
|---|---|---|---|
| `accounts` | Member 1 | 14 | Pass |
| `dashboard` | Member 1 | 11 | Pass |
| `clients` | Member 2 | 29 | Pass |
| `advocates` | Member 2 | 21 | Pass |
| `cases` | Member 3 | 42 | Pass |
| `legal_sections` | Member 4 | 43 | Pass |
| `hearings` | Member 5 | 38 | Pass |
| **Total** | | **198** | **OK (0 failures, 0 errors)** |

Other automated checks run on the same date:

| Check | Command | Actual result | Status |
|---|---|---|---|
| Django system check | `uv run python manage.py check` | "System check identified no issues (0 silenced)." | Pass |
| No missing migrations | `uv run python manage.py makemigrations --check --dry-run` | "No changes detected" | Pass |
| Lint | `uv run ruff check .` | "All checks passed!" | Pass |
| Formatting | `uv run ruff format --check .` | "84 files already formatted" | Pass |

### What the Member 5 (`hearings`) tests cover

- **Model validation:** end time must be after start time (form and database
  constraint); the advocate must be the case's assigned advocate; a new hearing
  cannot be scheduled on a closed case.
- **ConflictDetector:** overlapping hearings for the same advocate are detected;
  hearings that only touch (10:00–11:00 and 11:00–12:00) are allowed; other
  advocates and other dates do not conflict; the hearing being edited is
  excluded from its own check; results are ordered by start time.
- **Views:** login and staff required on every page; list filters
  (upcoming, past, all) and search; create (including `?case=` prefill), edit,
  delete (GET shows a confirmation, only POST deletes); the conflict warning
  names the clashing case and time.
- **Integration:** upcoming hearings appear on the dashboard; the "Hearing
  History" card appears on the case detail page; admin pages load.

## 2. Live end-to-end tests (running server)

Method: the development server was started on `127.0.0.1:8765`, and a script
used `curl` to drive the real pages like a browser: log in, submit forms with
CSRF tokens, follow redirects, and read the HTML. A temporary staff account
(`e2e_staff`) and fictional records whose names start with "E2E" were used.
Afterwards these were deleted, and the database was confirmed back to its
original counts (5 clients, 4 advocates, 4 cases, 4 acts, 18 sections,
0 hearings). The existing staff account was not changed.

"Hearing date" below means a date 3 days after the test date.

| Test ID | Module | Scenario | Input | Expected | Actual | Status |
|---|---|---|---|---|---|---|
| M1-01 | Auth | Dashboard blocked when logged out | GET `/` without logging in | Redirect to login | HTTP 302 → login page | Pass |
| M1-02 | Auth | Invalid password rejected | Correct username, wrong password | Error message, not logged in | Error message shown | Pass |
| M1-03 | Auth | Valid staff login | Staff username and password | Redirect to dashboard | 302 → `/` | Pass |
| M1-04 | Dashboard | Dashboard content | GET `/` after login | Welcome heading and 4 summary cards | 4 cards, heading present | Pass |
| M1-05 | Dashboard | Client count follows database | Add one client, reload dashboard | Count increases by 1 | 5 → 6 | Pass |
| M1-06 | Auth | Logout | POST `/accounts/logout/`, then GET `/hearings/` | Logged out, page blocked | Logout 302 → login; `/hearings/` → 302 | Pass |
| M2-01 | Clients | Add client | Name "E2E Test Client", phone 0300-9876543, email, address | Saved, redirect to list | 302 → `/clients/` | Pass |
| M2-02 | Clients | Client list | GET `/clients/` | New client listed | Listed | Pass |
| M2-03 | Clients | Search by phone | `?q=9876543` | Client found | Found | Pass |
| M2-04 | Clients | Edit client | Phone changed to 0300-1112223 | Saved | 302 → client detail; phone updated | Pass |
| M2-05 | Clients | Delete client without cases | POST delete on "E2E Temp Client" | Deleted | 302 → list; detail now 404 | Pass |
| M2-06 | Advocates | Add advocate | "Adv. E2E Tester", bar no. E2E-BAR-1, Civil Law | Saved | 302 → `/advocates/` | Pass |
| M2-07 | Advocates | Search by specialization | `?q=civil` | Advocate found | Found | Pass |
| M2-08 | Advocates | Duplicate bar number | Bar no. "e2e-bar-1" (lower case) | Rejected with error | Error shown | Pass |
| M2-09 | Clients | Client with cases cannot be deleted | POST delete on client that owns cases | Client kept, message shown | 302 → client detail; client kept | Pass |
| M3-01 | Cases | Add case | E2E-CV-1/2026, Civil, Civil Court Lahore, filed 2026-06-01 | Saved, redirect to detail | 302 → `/cases/6/` | Pass |
| M3-02 | Cases | Case list | GET `/cases/` | Case listed | Listed | Pass |
| M3-03 | Cases | Search by client name | `?q=E2E Test Client` | Case found | Found | Pass |
| M3-04 | Cases | Edit case | Title amended, status Hearing | Saved | 302 → case detail | Pass |
| M3-05 | Cases (OOP) | Civil case checklist | Open civil case detail | Civil document checklist shown | "Plaint or written statement" shown | Pass |
| M3-06 | Cases | Duplicate case number | "e2e-cv-1/2026" (lower case) | Rejected with error | Error shown | Pass |
| M3-07 | Cases | Close case | GET then POST on close page | GET only confirms; POST closes | GET: still Filed; POST: Closed | Pass |
| M4-01 | Legal sections | Acts list | GET acts page | All acts listed | 4 acts listed | Pass |
| M4-02 | Legal sections | Keyword search | `?q=bail` | CrPC s.497 found | CrPC s.497 found | Pass |
| M4-03 | Legal sections | Filter by act | Act = CPC | Only CPC sections | Only CPC sections | Pass |
| M4-04 | Legal sections | Section detail | Open CPC s.11 | Verified status shown | "Verified against official source" shown | Pass |
| M4-05 | Legal sections | Link section to case | Select CPC s.11, note "E2E link" | Link saved, shown on case | 302 → case; shown on case | Pass |
| M4-06 | Legal sections | Remove link | POST remove link | Link removed, section kept | Link gone, section kept | Pass |
| M5-01 | Hearings | Schedule hearing | E2E case, its advocate, hearing date, 10:00–11:00, "E2E Court Room 7" | Saved, redirect to list | 302 → `/hearings/`; 1 hearing | Pass |
| M5-02 | Hearings | Upcoming list | GET `/hearings/` | Hearing listed | Listed | Pass |
| M5-03 | Hearings | Overlap blocked | Same advocate and date, 10:30–11:30 | Not saved, warning shown | Warning shown; still 1 hearing | Pass |
| M5-04 | Hearings | Conflict details | Same as M5-03 | Warning names case and time | Case number and "10:00 AM" shown | Pass |
| M5-05 | Hearings | Back-to-back allowed | Same advocate and date, 11:00–12:00 | Saved | 302 → list; 2 hearings | Pass |
| M5-06 | Hearings | Wrong advocate | A different advocate from the case's | Rejected with error | Error shown | Pass |
| M5-07 | Hearings | Edit without self-conflict | Change first hearing to 09:30–11:00, add remarks | Saved (no clash with itself) | 302 → list; remarks shown | Pass |
| M5-08 | Dashboard | Upcoming hearing on dashboard | GET `/` | Case and time shown | Case number and "09:30 AM" shown | Pass |
| M5-09 | Cases | Hearing history on case | GET case detail | "Hearing History" and "Linked Legal Sections" cards | Both cards present | Pass |
| M5-10 | Hearings | Delete hearing | GET then POST delete | GET confirms; POST deletes; case kept | GET 200; POST 302; hearing gone, case kept | Pass |

**Summary:** 38 of 38 executed, 38 Pass, 0 Fail. No server errors (HTTP 5xx)
appeared in the server log during the run.

## 3. Manual browser checks

These need a person using a real browser and were **not executed** as part of
this run. Fill in the Actual and Status columns when they are done.

| Test ID | Module | Scenario | Input | Expected | Actual | Status |
|---|---|---|---|---|---|---|
| MAN-01 | Hearings | Advocate auto-selected | Choose a case on the Schedule Hearing form | Advocate drop-down switches to the case's advocate (JavaScript) | — | Not Run |
| MAN-02 | Shared UI | Mobile layout | Open pages at phone width | Navbar collapses; tables scroll | — | Not Run |
| MAN-03 | Shared UI | Date and time pickers | Click the date and time fields | Browser pickers appear | — | Not Run |
| MAN-04 | Admin | Admin site | Log in at `/admin/` as a superuser | Hearings appear under "Hearing Management" | — | Not Run |
