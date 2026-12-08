# LexChamber — User Roles (Admin, Advocate, Client)

LexChamber uses Django's built-in authentication. There is **one login page**
(`/accounts/login/`) for everybody, and no second user system: every login is a
normal Django `User`.

## 1. The three roles

| Role | Who | How the role is decided | Lands on |
|---|---|---|---|
| **Admin** | Chamber staff | `User.is_staff = True` (unchanged from before) | `/` Admin dashboard |
| **Advocate** | An advocate of the chamber | `accounts.UserProfile` with role *advocate*, linked to an existing `Advocate` record | `/portal/advocate/` |
| **Client** | A client of the chamber | `accounts.UserProfile` with role *client*, linked to an existing `Client` record | `/portal/client/` |

A user who is not staff and has no linked profile cannot log in (same
message as before: "This account does not have staff access to LexChamber").
If a linked Advocate/Client record is deleted, the link becomes empty and
that login stops working.

`accounts.permissions.get_user_role(user)` returns `"admin"`, `"advocate"`,
`"client"` or `None`.

## 2. What each role can do

**Admin** — everything that existed before (clients, advocates, cases, legal
Acts/sections, hearings, documents, tasks, courts, reports, activity log) plus
**User Accounts** (`/accounts/users/`):

- Create an advocate login or a client login for an existing record
  (each record can have at most one login).
- Activate / deactivate a login (POST, with confirmation).
- Reset a login's password: the Admin types a new password, which is validated
  by Django's password rules and stored only as a hash. Old passwords can never
  be viewed. Resetting signs the user out of their other sessions.
- Share **updates** with a case's client (case page → *Updates for Client*).
- Mark a document **Share with client** (upload form checkbox, or the
  *Share with client / Stop sharing* button on the document page). New
  documents are internal by default.

Staff (Admin) accounts themselves are still created in the Django admin site
or with `createsuperuser`; they cannot be edited from User Accounts.

**Advocate** (only cases where `CaseFile.advocate` is their record):

- Dashboard: active cases, upcoming hearings, pending/overdue tasks, recent
  case updates (activity log), closed-case history, related documents, and the
  clients of their cases.
- *My Cases* list and a read-only case page (information, hearings, documents
  with download, timeline, open tasks, linked legal sections, client contact).

**Client** (only cases where `CaseFile.client` is their record):

- Dashboard: own profile, own cases (number, title, court, advocate, status),
  upcoming hearings, past hearing history, updates shared by the chamber, and
  documents marked *Share with client*.
- Read-only case page with the same limited information.
- Never shown: internal notes, case description, hearing remarks, tasks,
  activity log, unshared documents, other clients' data.

Every role can **change their own password** (`/accounts/password/`) and log
out (POST).

## 3. How access is enforced (server-side)

- All existing management views keep `StaffRequiredMixin`, so advocates and
  clients get **403** on them even if they type the URL.
- Portal views use `AdvocateRequiredMixin` / `ClientRequiredMixin` (wrong role → 403,
  not logged in → login page).
- Every portal query is filtered by the logged-in user's own record, e.g.
  `get_object_or_404(CaseFile, pk=pk, advocate=<my advocate>)`. Changing an ID in
  the URL to someone else's case or document returns **404**.
- Portal document downloads are separate views that apply the same filters
  (clients additionally require `shared_with_client=True`). There is still no
  public media URL.
- Deactivated users are logged out on their next request.
- The sidebar changes per role, but hiding links is **not** the protection —
  the checks above are.

## 4. Database changes (additive)

| App | Migration | Change |
|---|---|---|
| accounts | `0001_initial` | New `UserProfile` (user 1–1, role, advocate 1–1 *SET_NULL*, client 1–1 *SET_NULL*, created_by, created_at; a check constraint stops one profile linking both) |
| documents | `0002_document_shared_with_client` | `Document.shared_with_client` (default False — existing documents stay internal) |
| portal | `0001_initial` | New `ClientUpdate` (case, title, message, created_by, created_at) |

No existing table, field or record was changed or removed.

## 5. URLs

| URL | Name | Who |
|---|---|---|
| `/accounts/home/` | `accounts:home` | any role → own dashboard |
| `/accounts/password/`, `/accounts/password/done/` | `accounts:password_change(_done)` | any role |
| `/accounts/users/` | `accounts:users` | Admin |
| `/accounts/users/add/<advocate\|client>/` | `accounts:user_create` | Admin |
| `/accounts/users/<pk>/toggle/` (POST) | `accounts:user_toggle` | Admin |
| `/accounts/users/<pk>/password/` | `accounts:user_password` | Admin |
| `/documents/<pk>/share/` (POST) | `documents:share` | Admin |
| `/portal/updates/case/<case_id>/add/` (POST) | `portal:update_create` | Admin |
| `/portal/updates/<pk>/delete/` (POST) | `portal:update_delete` | Admin |
| `/portal/advocate/` | `portal:advocate_dashboard` | Advocate |
| `/portal/advocate/cases/`, `/portal/advocate/cases/<pk>/` | `portal:advocate_cases`, `portal:advocate_case` | Advocate |
| `/portal/advocate/documents/<pk>/download/` | `portal:advocate_document` | Advocate |
| `/portal/client/` | `portal:client_dashboard` | Client |
| `/portal/client/cases/<pk>/` | `portal:client_case` | Client |
| `/portal/client/documents/<pk>/download/` | `portal:client_document` | Client |

## 6. Giving someone a login (step by step)

1. Log in as Admin → sidebar **User Accounts**.
2. Click **Create Advocate Login** or **Create Client Login**.
3. Choose the existing record, a username and an initial password.
4. Give the username and password to the person privately; ask them to use
   **Change password** (user menu, top right) after their first login.
