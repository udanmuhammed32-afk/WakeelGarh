# WakeelGarh — Testing Report (9 December 2026)

## Automated checks

| Check | Result |
|---|---|
| `manage.py check` | No issues |
| `makemigrations --check --dry-run` | No changes detected |
| `ruff check .` / `ruff format --check .` | All checks passed / all files formatted |
| `manage.py test` | **392 tests, all passed** (223 s): 321 existing + 71 new |

## New tests

| Area | File | Tests | Covers |
|---|---|---|---|
| Authentication | `accounts/test_registration.py` | 13 | client & lawyer registration, weak/mismatched passwords, duplicate email / bar number, no public admin sign-up, login redirects by role, suspended login, logout is POST-only, role-based 403s, public pages |
| Lawyers | `lawyers/tests.py` | 11 | verify / reject (note required) / resubmit, self-verification blocked, suspended lawyer hidden, directory filters, public profile shows no phone, favourites, weekly availability, invalid hours, blocked days |
| Requirements | `requirements/tests.py` | 7 | submission with document, `WG-YYYY-NNNNN` references unique, bad file type, past date, visibility (owner / lawyer only after booking / admin), cancel blocked while booked, private downloads |
| Booking | `appointments/tests.py` | 28 | exact duplicate, partial overlaps, adjacent slots allowed, other lawyer/date allowed, past time, hours & break, blocked time & leave day, hearing ↔ consultation both directions, unverified/paused lawyer, reject/cancel/expiry release time, admin cancel needs reason, reschedule keeps original time, declined proposal, reschedule conflict, lawyer actions, open case without duplicates, cross-user 404s, POST-only actions |
| Concurrency | `appointments/test_concurrency.py` | 1 | two threads book overlapping times at the same moment → exactly one succeeds (ran 12 times in a row, all passed) |
| Notifications | `notifications/tests.py` | 8 | recipients only, feed count, open marks read, mark all, persistence after logout, admin-only events, unsafe redirect ignored, login required |
| Messaging | `messaging/tests.py` | 3 | locked until confirmed, full conversation with unread + notification, outsiders and Super Admin cannot read |

Three existing tests were updated because `/` is now a public landing page instead
of a redirect to login (they now check that visitors get the landing page and no
dashboard data).

## Live smoke test

Run against the development server with temporary accounts, which were deleted
afterwards: 46 checks covering public pages, lawyer and client registration,
admin verification, availability, requirement, booking, overlap refusal,
acceptance, notifications, messaging, opening a case and role-based blocking.
45 passed; the one failure was a wrong check in the smoke script (it looked for the
booking-page slot marker on the profile page). Slots on the profile were then
confirmed by hand, including that no slot is offered during the lawyer's break.

## Known limits

* SQLite has one writer at a time and no exclusion constraint; see
  `docs/booking-workflow.md`.
* Notifications refresh by polling every 15 seconds, not instantly.
* No email is sent (no email verification or password reset by email).
