# WakeelGarh — Database Relationships

```mermaid
erDiagram
    User ||--o| UserProfile : "profile"
    UserProfile |o--o| Client : "client"
    UserProfile |o--o| Advocate : "advocate"
    User ||--o{ Notification : "receives"

    Client ||--o{ LegalRequirement : "submits"
    Advocate |o--o{ LegalRequirement : "selected_advocate"
    CaseFile |o--o{ LegalRequirement : "case"
    LegalRequirement ||--o{ Document : "documents"

    Client ||--o{ Appointment : "books"
    Advocate ||--o{ Appointment : "consults"
    LegalRequirement |o--o{ Appointment : "for"
    CaseFile |o--o{ Appointment : "linked case"

    Advocate ||--o{ WeeklySchedule : "working hours"
    Advocate ||--o{ TimeOff : "blocked times"
    Client ||--o{ FavouriteLawyer : "saves"
    Advocate ||--o{ FavouriteLawyer : "saved"

    Client ||--o{ Conversation : ""
    Advocate ||--o{ Conversation : ""
    Conversation ||--o{ Message : "messages"

    Client ||--o{ CaseFile : "cases"
    Advocate ||--o{ CaseFile : "cases"
    CaseFile ||--o{ Hearing : "hearings"
    Advocate ||--o{ Hearing : "hearings"
    CaseFile ||--o{ Document : "documents"
    CaseFile ||--o{ CaseNote : "internal notes"
    CaseFile ||--o{ ClientUpdate : "client updates"
    LegalSection }o--o{ CaseFile : "CaseLegalSection"
```

## New models

| Model | Key fields | Rules |
|---|---|---|
| `lawyers.WeeklySchedule` | advocate, weekday (Mon=0), start/end, optional break | one row per lawyer per weekday; end > start |
| `lawyers.TimeOff` | advocate, date, optional start/end, reason | no times = whole day unavailable |
| `lawyers.FavouriteLawyer` | client, advocate | unique pair |
| `requirements.LegalRequirement` | reference `WG-YYYY-NNNNN`, client, title, category, description, city, meeting type, preferred date/time, budget, status, selected_advocate, case | reference set on first save; statuses Submitted → Lawyer Selected → Appointment Pending → In Progress → Resolved / Cancelled |
| `appointments.Appointment` | client, advocate, requirement, case, date, start/end, meeting mode, venue, status, expires_at, proposed date/start/end, reasons | end > start; **partial unique constraint** on (advocate, date, start_time) for active statuses |
| `notifications.Notification` | recipient, event, title, message, url, generic link to the object, is_read, read_at | index on (recipient, is_read) |
| `messaging.Conversation` / `Message` | client + advocate (unique pair) / sender, body, read_at | messages only while an engagement exists |

## Changed models

* `advocates.Advocate`: city, experience_years, bio, photo, verification_document,
  verification_status (Pending / Verified / Rejected), verification_note,
  verified_at, accepting_appointments, appointment_minutes. New specializations:
  Contract Law, Employment Law.
* `clients.Client`: city.
* `documents.Document`: `case` is now optional; new optional `requirement`.
  A check constraint requires a case **or** a requirement.
* `activity.ActivityLog`: new actions for registrations, verification,
  requirements and appointments.
* `hearings.Hearing.clean()`: also refuses a hearing that overlaps an active
  consultation of the same lawyer.

All foreign keys to people and cases use `PROTECT`, so history is never lost by
accident. Optional links (requirement → case, appointment → case) use `SET_NULL`.
