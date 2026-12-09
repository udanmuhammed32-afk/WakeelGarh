# WakeelGarh — Demo Checklist

Use this list before and during the semester project demonstration. Use only
fictional sample data.

## Before the demo (the day before)

- [ ] `git pull` the branch being demonstrated; `uv sync`
- [ ] `.env` exists and contains `DJANGO_SECRET_KEY` (never show it on screen)
- [ ] `uv run python manage.py migrate`
- [ ] `uv run python manage.py check` reports no issues
- [ ] `uv run python manage.py test` reports OK (198 tests at the last run)
- [ ] `uv run ruff check .` and `uv run ruff format --check .` pass
- [ ] A staff login works (the presenter knows their own password; do not write it down here)
- [ ] Sample data present: a few clients, advocates, open cases, legal Acts/sections
- [ ] At least one hearing scheduled for a **future** date, so the dashboard table is not empty
- [ ] Screenshots captured for `docs/user-guide.md` (optional backup if the live demo fails)

## Live demo script (about 10 minutes)

| # | Show | Presenter | Done |
|---|---|---|---|
| 1 | Logged-out visit to `/` redirects to login; wrong password is rejected | Member 1 | [ ] |
| 2 | Login → dashboard cards and upcoming hearings | Member 1 | [ ] |
| 3 | Add a client; search by phone; a client with cases cannot be deleted | Member 2 | [ ] |
| 4 | Add an advocate; duplicate bar number is rejected | Member 2 | [ ] |
| 5 | Add a case; type-specific checklist (OOP case types); close-case confirmation | Member 3 | [ ] |
| 6 | Search sections ("bail"), filter by Act, show verified source | Member 4 | [ ] |
| 7 | Link a section to a case manually; remove the link | Member 4 | [ ] |
| 8 | Schedule a hearing from the case page (prefilled case/advocate) | Member 5 | [ ] |
| 9 | Try an overlapping time → conflict warning; then a back-to-back time → saved | Member 5 | [ ] |
| 10 | Hearing appears on the dashboard and in the case's Hearing History | Member 5 | [ ] |
| 11 | Logout (POST) → protected pages blocked again | Member 1 | [ ] |

## Points to mention

- Stack: Django 5.2, SQLite, Bootstrap 5, vanilla JS, uv, Ruff, Django TestCase.
- Security: staff-only access on every page, CSRF on every form, logout and
  deletes use POST, secrets only in `.env`, DEBUG off by default.
- Data safety: `PROTECT` foreign keys stop accidental deletion of clients,
  advocates and cases that are still in use.
- Legal data is reference information verified against official Pakistan Code
  sources. The app never recommends or auto-selects sections, and gives no
  legal advice.
- Testing: 198 automated tests plus 38 live end-to-end checks, all passing
  (see `docs/testing/test-cases.md`).

## If something goes wrong

- **Port in use:** `uv run python manage.py runserver 8001`
- **"no such table":** run `uv run python manage.py migrate`
- **Empty dashboard hearings:** schedule one with a future date
- **Forgot password:** `uv run python manage.py changepassword <username>`
