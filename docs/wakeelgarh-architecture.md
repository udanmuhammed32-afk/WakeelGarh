# WakeelGarh — Platform Architecture

WakeelGarh grew from a staff-only law chamber system into a legal services
platform. Clients and lawyers register themselves, clients find **verified**
lawyers and book consultations, and both sides track the work in one place.
The original chamber modules (cases, hearings, legal library, documents, tasks)
still work unchanged for the Super Admin.

WakeelGarh gives legal reference information and connects people with lawyers.
It does **not** give legal advice and never picks legal sections for a case.

## Stack

Python 3.12 · Django 5.2 · SQLite · Bootstrap 5 (CDN) · vanilla JavaScript ·
uv · Ruff. No new runtime packages were added (still `django` and
`python-dotenv` only). "Real-time" notifications use **polling** (a JSON feed
every 15 seconds), not WebSockets.

## Roles

| Role | How the account is created | Home page |
|---|---|---|
| Super Admin | `python manage.py createsuperuser` only (Django staff user). No public sign-up. | `/` (admin dashboard) |
| Lawyer | Self-registration at `/accounts/register/lawyer/`. Starts as **Pending Verification**. | `/portal/advocate/` |
| Client | Self-registration at `/accounts/register/client/`. | `/portal/client/` |

The role is worked out by `accounts.permissions.get_user_role(user)`:
staff → admin; otherwise the `UserProfile` linked to an `Advocate` or `Client`.
Views use `StaffRequiredMixin`, `AdvocateRequiredMixin`, `ClientRequiredMixin`,
`RoleRequiredMixin` or `AnyRoleRequiredMixin`. Every query is also filtered by
the user's own record, so changing an ID in the URL gives a 404, never another
person's data.

## Apps

| App | Purpose |
|---|---|
| `accounts` | Login/logout, client & lawyer registration, staff-managed logins, role helpers |
| `dashboard` | Public landing page (visitors), Super Admin dashboard, search, reports |
| `portal` | Client and lawyer dashboards, case pages, client profile, lawyer case actions |
| `lawyers` | Public directory & profiles, verification, weekly availability, time off, saved lawyers |
| `requirements` | Client legal requirements with reference numbers and documents |
| `appointments` | Consultation booking, conflict prevention, reschedule, open case from appointment |
| `notifications` | Stored notifications, bell feed (polling), mark read |
| `messaging` | Private client ↔ lawyer conversations after an engagement |
| `clients`, `advocates`, `cases`, `legal_sections`, `hearings` | Original team modules |
| `documents`, `notes`, `tasks`, `courts`, `activity` | Chamber features (documents now also attach to requirements) |

## Main URLs

| URL | Who | What |
|---|---|---|
| `/` | everyone | Landing page (visitors) / admin dashboard (staff) / redirect (others) |
| `/accounts/register/` | visitors | Choose client or lawyer registration |
| `/lawyers/` · `/lawyers/<id>/` | everyone | Directory and profile (verified, active lawyers only) |
| `/lawyers/me/availability/` | lawyer | Working hours, breaks, appointment length, blocked times |
| `/lawyers/verification/` | admin | Verify / reject lawyers |
| `/requirements/` · `/requirements/new/` | client, lawyer, admin | Legal requirements |
| `/appointments/` · `/appointments/book/<lawyer>/` | all roles | Appointments and booking |
| `/appointments/schedule/` | lawyer | 21-day agenda: consultations + court hearings |
| `/notifications/` · `/notifications/feed/` | all roles | Notification list and JSON feed |
| `/messages/` | client, lawyer | Conversations |

See `docs/booking-workflow.md`, `docs/notification-system.md` and
`docs/database-relationships.md` for details.

## Theme

The top bar (and login/public pages) has a theme menu: **Light**, **Dark** or
**System**. The choice is saved in the browser (`localStorage` key `wg-theme`)
and applied before the page paints, so there is no flash. Dark mode uses
Bootstrap's `data-bs-theme="dark"` plus WakeelGarh colour overrides in
`static/css/style.css`. Internal CSS class names still start with `lex-` so
existing templates keep working.
