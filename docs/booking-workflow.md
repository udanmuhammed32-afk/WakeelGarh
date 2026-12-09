# WakeelGarh — Booking Workflow

## Statuses

| Status | Meaning | Reserves time? |
|---|---|---|
| Pending Lawyer Response | Client asked; lawyer has not answered | yes, until it expires |
| Confirmed | Lawyer accepted | yes |
| Reschedule Requested | One side proposed a new time | yes — the **original and** the proposed time |
| Rejected | Lawyer declined (reason required) | no |
| Cancelled | Client, lawyer or Super Admin cancelled (admin must give a reason) | no |
| Completed | Lawyer marked the consultation done | no |
| Expired | Lawyer did not answer within 48 hours (or before the start time) | no |

## Flow

1. The client opens a verified lawyer's profile and picks a free slot (or types a
   time). Free slots come from `appointments.services.available_slots()`.
2. `request_appointment()` runs in one database transaction:
   * locks the lawyer row (`select_for_update`; on SQLite the transaction starts
     with `BEGIN IMMEDIATE`, so writers queue one at a time);
   * expires stale pending requests;
   * checks the lawyer is verified, active and accepting bookings;
   * refuses a duplicate request by the same client;
   * `check_time()` — not in the past, inside working hours, not in the break,
     and not overlapping any busy interval;
   * saves the appointment as Pending, updates the linked requirement, writes the
     activity log and the notifications (lawyer + Super Admins).
3. The lawyer accepts (optional note), rejects (reason required) or proposes a
   new time. The client is notified each time.
4. Either side can request a reschedule. The original time stays booked until the
   other side accepts the new time. Declining keeps the original time.
5. After a confirmed consultation the lawyer can **open a case file** (or link an
   existing case for the same client). The requirement then links to the case and
   moves to In Progress. No duplicate case is created.

## Overlap rule

Two intervals clash when `existing_start < requested_end AND existing_end > requested_start`.
Back-to-back appointments (10:00–11:00 and 11:00–12:00) are allowed.

Busy intervals for a lawyer on a day are:

* active appointments (pending not yet expired, confirmed, reschedule requested) —
  including proposed reschedule times;
* the lawyer's court **hearings** (consultations and hearings never overlap);
* blocked times and whole unavailable days (`TimeOff`);
* the daily break from the weekly schedule.

All times are Pakistan Standard Time (`Asia/Karachi`).

## Concurrency and SQLite limits

* SQLite allows only one writer at a time. `DATABASES["default"]["OPTIONS"]`
  sets `transaction_mode="IMMEDIATE"` and a 20-second `timeout`, so two
  simultaneous bookings are processed one after another and the second sees the
  first.
* A partial `UniqueConstraint` stops two *active* appointments with the same
  lawyer, date and start time at the database level.
* SQLite has **no exclusion constraint**, so partial overlaps (10:00–11:00 vs
  10:30–11:30) are prevented by the locked server-side check, not by the
  database itself. On PostgreSQL, `select_for_update` would lock the lawyer row;
  an exclusion constraint could be added there later.
* If the database stays locked too long, the user sees "The system is busy.
  Please try again in a moment." and nothing is saved.

`appointments/test_concurrency.py` starts two threads that book overlapping times
at the same moment and checks that exactly one succeeds.

## Expiry

Pending requests expire 48 hours after they were made, or at the appointment
start if that is sooner. Expiry runs whenever bookings, lists, dashboards or
details are loaded (`expire_stale()`), so no background worker is needed.
