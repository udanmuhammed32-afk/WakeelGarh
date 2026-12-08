# LexChamber — New Features

All new pages are staff-only (`StaffRequiredMixin`), every state change uses
POST with CSRF, and every new list is paginated. No feature gives legal
advice, recommends sections, scrapes court websites or sends SMS/email.

## 1. Dashboard

| Item | Source (all real database counts) |
|---|---|
| Total Clients / Advocates / Cases / Upcoming Hearings | Unchanged Member 1 cards |
| Active Cases / Closed Cases | `CaseFile` status ≠ / = Closed |
| Pending Tasks / Overdue Tasks | `Task.objects.open()` / `.overdue()` |
| Cases by Status, Cases by Type | Counts per choice value |
| Monthly Case Activity | Cases **filed** per month (by `filing_date`), last 6 months |
| Advocate Workload | Active cases per advocate (top 6) |
| Today's Hearings, Upcoming Hearings | `Hearing` by date |
| Recent Cases, Recently Added Clients | Newest 5 by `created_at` |
| Pending Tasks | Next 5 open tasks by due date |
| Recent Activities | Last 8 `ActivityLog` entries |

Quick actions: Add Client, Add Advocate, Register Case, Schedule Hearing,
Add Legal Section (shown only to users with the admin permission, because
sections must be verified against official sources; others see *Legal
Library*), Upload Document.

The data comes from `dashboard/services.py`, which still looks models up with
`apps.get_model` and returns empty results instead of failing if a module is
unavailable.

## 2. Court Diary (calendar) — `/hearings/calendar/`

- Month view (Monday-first grid), Week view and Day view; previous / today / next.
- Hearings appear on their dates. Colours: **gold** today, **navy** upcoming,
  **grey** past; completed/adjourned hearings get a green/amber edge.
- Clicking a hearing opens the new **hearing detail** page (`/hearings/<id>/`).
- The ⊕ on a day (and "Schedule Hearing") opens the normal hearing form with
  the date prefilled (`?date=YYYY-MM-DD`). The form still runs
  `ConflictDetector`, so advocate double-booking is still blocked.

**Hearing outcome:** the detail page has *Mark Completed* / *Mark Adjourned*
(and *Reset to Scheduled*). An outcome can only be recorded on or after the
hearing date. The outcome is not part of the hearing form, so scheduling works
exactly as before.

## 3. Case Timeline (case detail page)

Built by `activity.services.build_case_timeline(case)` from:

1. **Case created**: `case.created_at`
2. **Case filed**: `case.filing_date`
3. **Hearing scheduled**: each hearing's `created_at`
4. Logged events from now on: case updated, status changed, case closed,
   hearing completed/adjourned, document uploaded, task completed.

Older cases only show what is actually recorded (1–3). No history is invented.

## 4. Internal Case Notes (case detail page)

- Any staff member can add and read notes; each shows author and time.
- Only the **author** (or a superuser) can edit or delete a note.
- Delete is POST with a confirmation dialog.
- Clearly labelled **"Internal · Staff only"**.

## 5. Document Management — `/documents/`

- Upload with case, title, category (Petition, Court Order, Notice, Evidence,
  Agreement, Other) and optional remarks.
- Allowed: PDF, DOC, DOCX, ODT, RTF, TXT, JPG, JPEG, PNG, XLS, XLSX. Max
  **10 MB** (`DOCUMENT_MAX_UPLOAD_MB` in settings).
- Files are stored in `media/case_documents/case_<id>/` (ignored by Git).
  There is **no public media URL**; files are only served by
  `documents:download`, which requires a staff login and sends the file as an
  attachment.
- Delete asks for confirmation and removes the file from disk.
- The case page lists its documents with download links.

## 6. Tasks and Reminders — `/tasks/`

Fields: title, description, related case (optional), assigned advocate
(optional), due date, priority (Low/Medium/High), status
(Pending/In Progress/Completed).

- Filters: Pending (open), Overdue, Completed, All; priority; text search.
- **Complete** button (POST) on the list and on the case page.
- Overdue = not completed and due date before today.
- Pending and overdue counts are on the dashboard.
- "Add Task" from a case pre-selects the case and its advocate.

## 7. Court Directory — `/courts/`

Fields: court name (unique), court type, city, address, description. Add,
view, edit, search and filter by type.

**Link with cases:** `CaseFile.court_name` (Member 3) is still free text, so no
existing case changes. The case form now **suggests** directory names as you
type (HTML `<datalist>`), and a court's page lists cases whose court name
matches it.

## 8. Global Search — `/search/?q=…`

One search box (top bar) searches clients, advocates, cases, legal Acts, legal
sections (reusing Member 4's `search_sections`) and hearings. Results are
grouped by category with counts (first 10 per group) and link to detail pages.

## 9. Reports — `/reports/`

Cases by status, cases by type (with percentages), clients list (with case
counts), advocates with active/total cases, upcoming hearing schedule, decided
and closed cases. **Print Reports** uses the browser's print dialog with print
CSS; no PDF library is used.

## 10. Case Priority

`CaseFile.priority`: Normal (default), Important, Urgent. Shown as badges on
the case list, case page, client/advocate profiles; filterable on the case
list. Existing cases were set to Normal by the migration.

## 11. Activity Log — `/activity/`

Records user, action, related object and time for: client added, advocate
added, case registered, case updated, case status changed, case closed,
hearing scheduled, hearing completed, hearing adjourned, document uploaded,
task completed. Filter by action. Read-only in the admin.

## 12. Improved existing pages

- **Client profile:** contact card, case counts, associated cases, hearing history.
- **Advocate profile:** active/closed cases, upcoming hearings (and next 7 days),
  open tasks, assigned cases.
- **Lists:** case count (clients) and active case count (advocates).
- **Hearing list:** status column, link to hearing detail, Court Diary button.

## URL summary

| URL | Name |
|---|---|
| `/search/` | `dashboard:search` |
| `/reports/` | `dashboard:reports` |
| `/hearings/calendar/` | `hearings:calendar` |
| `/hearings/<pk>/` | `hearings:detail` |
| `/hearings/<pk>/status/` (POST) | `hearings:status` |
| `/tasks/`, `add/`, `<pk>/edit/`, `<pk>/complete/` (POST), `<pk>/delete/` | `tasks:list/create/update/complete/delete` |
| `/documents/`, `upload/`, `<pk>/`, `<pk>/download/`, `<pk>/delete/` | `documents:list/create/detail/download/delete` |
| `/courts/`, `add/`, `<pk>/`, `<pk>/edit/` | `courts:list/create/detail/update` |
| `/notes/case/<case_id>/add/` (POST), `<pk>/edit/`, `<pk>/delete/` (POST) | `notes:create/update/delete` |
| `/activity/` | `activity:list` |
