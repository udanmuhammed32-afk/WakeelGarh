# LexChamber — Running and Testing the Upgraded Project

## 1. Run the project

```bash
uv sync                                   # install dependencies (django, python-dotenv)
cp .env.example .env                      # first time only; never commit .env
uv run python manage.py migrate           # applies the 7 new migrations
uv run python manage.py createsuperuser   # first time only; choose your own password
uv run python manage.py runserver         # open http://127.0.0.1:8000/
```

On this Windows machine, add uv to PATH in Git Bash first:
`export PATH="$HOME/.local/bin:$PATH"`.

Uploaded documents are saved in `media/` (created automatically, ignored by Git).

## 2. Automated checks

```bash
uv run python manage.py check
uv run python manage.py makemigrations --check --dry-run
uv run python manage.py test
uv run ruff check .
uv run ruff format --check .
```

### Results of the run on 9 December 2026

| Check | Actual result |
|---|---|
| `manage.py check` | System check identified no issues (0 silenced). |
| `makemigrations --check --dry-run` | No changes detected |
| `manage.py test` | **Ran 274 tests — OK** |
| `ruff check .` | All checks passed! |
| `ruff format --check .` | 135 files already formatted |

| App | Test file | Tests | Covers |
|---|---|---|---|
| accounts | `tests.py` | 14 | login/logout, staff-only, CSRF (unchanged) |
| dashboard | `tests.py` | 11 | original dashboard contract (unchanged) |
| dashboard | `test_upgrade.py` | 13 | KPI cards, charts, today's hearings, activity, breadcrumbs, sidebar, toasts, global search, reports |
| clients | `tests.py` | 29 | unchanged |
| advocates | `tests.py` | 21 | unchanged |
| cases | `tests.py` | 42 | unchanged |
| cases | `test_upgrade.py` | 7 | priority, filters, badges, case page sections, client/advocate profiles |
| legal_sections | `tests.py` | 43 | unchanged |
| hearings | `tests.py` | 38 | unchanged (incl. ConflictDetector) |
| hearings | `test_upgrade.py` | 14 | hearing detail, outcome status, Court Diary month/week/day, `?date=` prefill, conflict still blocked |
| activity | `tests.py` | 11 | activity log, no invented history, case timeline, logging from views |
| courts | `tests.py` | 6 | uniqueness, related cases, search/filter, CRUD, case-form suggestions |
| tasks | `tests.py` | 11 | open/overdue/completed, complete (POST + log), safe `next`, delete confirm, dashboard counts |
| documents | `tests.py` | 8 | upload, extension/size validation, staff-only download, missing file 404, delete removes file |
| notes | `tests.py` | 6 | add/read, author-only edit/delete, POST-only, login required |
| **Total** | | **274** | 198 original + 76 new, all passing |

All 198 tests that existed before the upgrade still pass **without changes**.

## 3. Live checks against the running server

Two scripted runs drove the real pages with `curl` (login, CSRF tokens,
redirects, HTML content), using a temporary staff account and fictional
records that were deleted afterwards. The database was confirmed back to its
original counts (5 clients, 4 advocates, 4 cases, 4 acts, 18 sections,
0 hearings, empty activity log, only the existing staff account).

**Member 1–5 regression (38 checks): 38 Pass, 0 Fail.** These are the same
checks recorded in `docs/testing/test-cases.md`: login/logout, dashboard
counts, clients, advocates, cases, legal sections and case linking, hearing
scheduling and conflict detection.

**New UI and features (20 checks): 20 Pass, 0 Fail.**

| ID | Check | Result |
|---|---|---|
| UI-01 | Legal-themed login page renders | Pass |
| UI-02 | Login redirects to dashboard | Pass |
| UI-03 | Dashboard shows 8 KPI cards | Pass |
| UI-04 | Sidebar, global search, 4 charts, quick actions, recent activities present | Pass |
| UI-05 | 28 pages (every list, form, detail, calendar view, search, reports) return HTTP 200 | Pass |
| F-01 | Add court | Pass |
| F-02 | Court suggested in the case form | Pass |
| F-03 | Add an overdue task | Pass |
| F-04 | Overdue filter lists it | Pass |
| F-05 | Mark task complete (POST) | Pass |
| F-06 | Upload a PDF to a case | Pass |
| F-07 | Download is an attachment for staff | Pass |
| F-08 | Download blocked when logged out (redirect to login) | Pass |
| F-09 | `/media/...` path is not publicly served (404) | Pass |
| F-10 | Internal note appears on the case with "Internal · Staff only" | Pass |
| F-11 | Case timeline shows "Document uploaded" | Pass |
| F-12 | Dashboard recent activity lists the upload | Pass |
| F-13 | Global search shows grouped results | Pass |
| F-14 | Delete document (POST) removes the record | Pass |
| UI-06 | Logout, then dashboard is blocked | Pass |

No HTTP 5xx errors appeared in the server log during either run.

## 4. Not executed (need a person and a browser)

| Check | Status |
|---|---|
| Visual review of colours/spacing on desktop and phone widths | Not Run |
| Mobile sidebar drawer open/close | Not Run |
| Toast animation and confirmation modal appearance | Not Run |
| Browser print preview of Reports | Not Run |
| Advocate auto-select when choosing a case (JavaScript) | Not Run |

## 5. Multi-role upgrade (Admin / Advocate / Client)

Full suite after the upgrade: **Ran 321 tests — OK** (274 previous + 47 new).
`check`, `makemigrations --check`, `ruff check` and `ruff format --check` all clean.

| Test file | Tests | Covers |
|---|---|---|
| `accounts/test_roles.py` | 23 | role redirects after login, users without a role refused, deactivated and orphaned logins refused, `/` redirect for portal users, logout, password change, Admin creates advocate/client logins (hashed password, one login per record, weak/mismatched/duplicate rejected), activate/deactivate (POST only), Admin password reset, staff accounts not manageable, portal users blocked from account management |
| `portal/tests.py` | 24 | unauthenticated users redirected from every portal and management page; Admin can open all management pages and is refused the portals; Advocate sees only assigned cases/tasks/documents/clients, other case or document IDs return 404, every admin page and action returns 403, Django admin site unavailable; Client sees only own cases/hearings/updates/shared documents, never internal notes, hearing remarks, case description or unshared documents, other IDs return 404, admin and advocate pages return 403; deactivated client loses access immediately |

**Live check (21 checks): 21 Pass, 0 Fail.** Temporary `smoke_*` accounts
(random password, deleted afterwards) against the running server with the
real demo data: role redirects, advocate and client data scoping, 403 on
11 admin URLs for the advocate and 7 for the client, 404 on other people's
case IDs, Admin creates a client login → it works → deactivate → login
refused → reactivate → password reset → user changes own password, logout,
anonymous access blocked. No HTTP 5xx in the server log.
