# WakeelGarh — User Guide

This guide walks chamber staff through the full daily workflow, from logging in
to scheduling a hearing. All names and numbers in the examples are fictional.

> WakeelGarh stores legal **reference information** only. It does not give legal
> advice and never chooses legal sections for a case. Staff link sections
> manually.

**Screenshots:** each step has a placeholder. Take the screenshot from the
running app, save it in `docs/screenshots/` with the file name shown, and
replace the placeholder line with the image link. No screenshots are included
yet.

---

## Step 1 — Log in

1. Open the app, for example `http://127.0.0.1:8000/`.
2. Enter your staff username and password, then click **Login**.
3. Only staff accounts can log in. Ask the chamber administrator for an account.
   Accounts are created with `uv run python manage.py createsuperuser`; there is
   no default password.

`[Screenshot placeholder: 01-login.png — login page]`

## Step 2 — Read the dashboard

After logging in you see **Welcome to WakeelGarh** and four summary cards
(Clients, Advocates, Cases, Hearings), followed by a table of upcoming hearings
with Case Number, Case Title, Advocate, Hearing Date, Start Time, End Time and
Courtroom. Click a case
number to open that case.

`[Screenshot placeholder: 02-dashboard.png — summary cards and upcoming hearings]`

## Step 3 — Add a client

1. Click **Clients** in the top menu.
2. Click **+ Add New Client**.
3. Fill in name, phone (e.g. `0300-1234567` or `(042) 3576-1234`), email and
   address, then save.
4. Use the search box to find a client by name, phone or email.

`[Screenshot placeholder: 03-client-form.png — Add New Client form]`

## Step 4 — Add an advocate

1. Click **Advocates**, then **+ Add New Advocate**.
2. Enter name, phone, email, bar registration number (must be unique) and
   specialization, then click **Save Advocate**.

`[Screenshot placeholder: 04-advocate-form.png — Add New Advocate form]`

## Step 5 — Open a case file

1. Click **Cases**, then **+ Add New Case**.
2. Enter a unique case number (e.g. `CV-101/2026`), title, client, advocate,
   case type (Civil, Criminal, Family, …), court name, filing date and status.
3. Click **Save Case**. The case detail page opens. It shows a checklist of
   documents for that case type.

`[Screenshot placeholder: 05-case-detail.png — case detail with document checklist]`

## Step 6 — Browse legal Acts and sections

1. Click **Legal Sections**.
2. Search by keyword (e.g. `bail`) or section number, or filter by Act.
3. Open a section to read its heading, simplified summary, official source link
   and verification status.

`[Screenshot placeholder: 06-section-search.png — Search Legal Sections]`

## Step 7 — Link legal sections to a case

1. Open the case, then click **Find Sections to Link** in the
   **Linked Legal Sections** card.
2. Tick the sections that **you** have decided are relevant, add an optional
   note, then click **Link Selected Sections**.
3. To undo a link, click **Remove Link**. The section itself is not deleted.

`[Screenshot placeholder: 07-link-sections.png — linking sections to a case]`

## Step 8 — Schedule a hearing

1. Open the case, then click **Schedule Hearing** in the **Hearing History**
   card. You can also go to **Hearings → + Schedule Hearing**.
2. The case, its advocate and its court are filled in for you. Choose the
   hearing date, start time and end time. Courtroom and remarks are optional.
3. Click **Schedule Hearing**.

Rules the system enforces:

- The end time must be after the start time.
- The advocate must be the advocate assigned to the case.
- Hearings cannot be scheduled for a closed case.

`[Screenshot placeholder: 08-hearing-form.png — Schedule Hearing form]`

## Step 9 — Handle a schedule conflict

If the advocate already has a hearing that overlaps the chosen time on the same
date, the hearing is **not saved**. A yellow warning lists the clashing
hearing(s), e.g. "case CV-101/2026 on 12 Dec 2026, 10:00-11:00". Choose another
time and save again. Back-to-back hearings, such as 10:00–11:00 followed by
11:00–12:00, are allowed.

`[Screenshot placeholder: 09-hearing-conflict.png — conflict warning]`

## Step 10 — Manage hearings and close out

1. **Hearings** lists upcoming hearings by default. Use **Past** or **All** to
   change the view, and search by case number or title.
2. Use **Edit** to reschedule a hearing, or **Delete** (then **Yes, Delete**)
   to remove one. Deleting a hearing never deletes its case.
3. The case's **Hearing History** card shows all of its hearings.
4. When a matter ends, open the case and click **Close Case**, then
   **Yes, Close Case**.
5. Click your name at the top right, then **Logout**, when you finish.

`[Screenshot placeholder: 10-hearing-list.png — hearing list with filters]`

## Step 11 — Use the new chamber tools

| Where | What you can do |
|---|---|
| Top bar search box | Search clients, advocates, cases, Acts, sections and hearings at once. |
| **Quick Add** (top bar) | Jump straight to any "add" form. |
| **Court Diary** (sidebar) | See hearings by month, week or day; click a day's ⊕ to schedule on that date. |
| Hearing page | After the hearing date, click **Mark Completed** or **Mark Adjourned**. |
| Case page → **Documents** | **Upload** a petition, order, notice etc. (PDF/Word/image, max 10 MB); download or delete it later. |
| Case page → **Internal Notes** | Add staff-only notes. Only the author can edit or delete a note. |
| Case page → **Case Timeline** | See the case's recorded history (created, filed, hearings, uploads, status changes). |
| **Tasks** (sidebar) | Add reminders with due date and priority; filter Overdue; click **Complete** when done. |
| **Court Directory** (sidebar) | Keep a list of courts; the case form suggests these names. |
| **Reports** (sidebar) | Case/client/advocate/hearing summaries; **Print Reports** prints them. |
| **Activity Log** (sidebar) | See who added or changed what, and when. |
| Case form → **Priority** | Mark a case Normal, Important or Urgent; filter the case list by it. |

Full details: docs/new-features.md.

---

# Part 2 — WakeelGarh platform (clients, lawyers and the Super Admin)

## Theme (light / dark)

Click the sun/moon icon in the top bar (or the floating button on the login and
public pages) and choose **Light**, **Dark** or **System**. Your browser
remembers the choice.

## For clients

1. **Register:** *Register → Register as Client*. Fill in your full name,
   username, email, phone, city and a strong password. You are logged in
   straight away.
2. **Dashboard:** shows profile completion, your requirements, cases,
   appointments and the latest notifications, plus quick actions.
3. **Submit a requirement:** *Submit Requirement*. Describe the matter, choose
   a category, city and meeting type, and attach up to 5 documents (PDF, Word or
   images). You get a reference number like `WG-2026-00012`.
4. **Find a lawyer:** search by name, specialization, city, experience or
   "available this week". Only verified lawyers are listed. Save lawyers with
   the bookmark button.
5. **Book:** on a lawyer's profile click a free time (or *Book*), pick the
   requirement, meeting type and venue, and send. The time is held for you while
   the lawyer responds (up to 48 hours).
6. **Track:** *My Appointments* shows each request's status. You can cancel or
   request another time. Once confirmed you can **Contact My Lawyer** under
   *Messages*.
7. **Cases:** when the lawyer opens a case file, it appears under *My Cases*
   with hearings, shared documents and updates. Internal lawyer notes are never
   shown to you.

## For lawyers

1. **Register:** *Register → Join as a Lawyer* with your bar registration number,
   experience, specialization, city, office address and introduction. A photo and
   a verification document (e.g. bar licence) are optional but speed up review.
2. **Wait for verification:** your dashboard shows *Pending verification*. You are
   not listed and cannot be booked until the Super Admin verifies you. If
   rejected, read the note, update your profile and it is sent for review again.
3. **Availability:** set working days and hours, an optional daily break and the
   appointment length (30/45/60/90 min). Block single times or whole days off.
   You can pause new bookings at any time.
4. **Requests:** *Appointments → Requests*. Open a request to see the client and
   their requirement, then **Accept** (optional note), **Reject** (reason
   required) or **Propose Another Time**.
5. **Schedule:** *My Schedule* lists consultations and court hearings for the next
   three weeks, clearly labelled. The system never lets them overlap.
6. **Cases:** after a confirmed consultation click **Open / Link Case File**. In
   the case page you can update the status (the client is notified), upload
   documents (internal or shared with the client) and add internal notes.

## For the Super Admin

* Create the account with `python manage.py createsuperuser` (no public sign-up).
* The dashboard's **Legal Services Platform** section shows clients, lawyers,
  pending verifications, open requirements, bookings, conflict alerts, recent
  registrations and the latest bookings.
* **Lawyer Verification:** review each pending lawyer and click *Verify* or
  *Reject* (a note is required).
* **User Accounts:** suspend or re-activate any client or lawyer login. A
  suspended lawyer disappears from the directory.
* **Appointments:** see every booking; cancel one with a reason when needed.
* **Legal Requirements:** read every submitted requirement and its documents.
* The original chamber modules (cases, hearings, legal library, documents,
  tasks, reports, activity log) work as before.
