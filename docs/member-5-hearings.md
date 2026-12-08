# Member 5 — Hearings, Conflict Detection and Testing

## 1. Responsibilities

Member 5 built the `hearings` app and the project's final testing documents:

- The `Hearing` model with validation rules.
- `ConflictDetector`, which stops an advocate being double-booked.
- Pages to list, schedule, edit and delete hearings.
- A "Hearing History" card on Member 3's case detail page.
- Upcoming hearings on Member 1's dashboard (field names updated, see §5).
- Admin pages, 38 tests, `docs/testing/test-cases.md`, `docs/user-guide.md`,
  `docs/demo-checklist.md`.

## 2. Model (`hearings/models.py`)

| Field          | Type | Notes |
|----------------|------|-------|
| `case`         | `ForeignKey("cases.CaseFile", PROTECT)` | `related_name="hearings"` |
| `advocate`     | `ForeignKey("advocates.Advocate", PROTECT)` | Must equal `case.advocate` |
| `hearing_date` | `DateField` | |
| `start_time`   | `TimeField` | |
| `end_time`     | `TimeField` | Must be after `start_time` (also a database `CheckConstraint`) |
| `courtroom`    | `CharField(150)` | optional |
| `remarks`      | `CharField(255)` | optional |
| `created_at` / `updated_at` | `DateTimeField` | automatic |

Ordered by date, then start time. `clean()` checks, in order:

1. The end time is after the start time.
2. The advocate is the case's assigned advocate.
3. A new hearing is not added to a closed case.
4. There is no overlap with another hearing (ConflictDetector).

## 3. ConflictDetector (`hearings/services.py`)

Two hearings overlap when `existing.start < new.end` **and**
`existing.end > new.start`, for the same advocate on the same date. Touching
hearings (10:00–11:00 and 11:00–12:00) do **not** overlap. When a hearing is
edited, it is excluded from its own check. A conflict is a non-field
`ValidationError` with code `hearing_conflict`. The form page then shows a
warning box listing each clashing hearing (case, date, time).

## 4. Pages (`hearings/urls.py`, namespace `hearings`)

| URL | Name | View |
|-----|------|------|
| `/hearings/` | `hearings:list` | Upcoming (default), Past, All; search by case number or title; 15 per page |
| `/hearings/add/` | `hearings:create` | `?case=<id>` prefills case, advocate and courtroom |
| `/hearings/<pk>/edit/` | `hearings:update` | |
| `/hearings/<pk>/delete/` | `hearings:delete` | GET shows a confirmation; only POST deletes |

All views use `StaffRequiredMixin`. Only open cases can be chosen on the form;
when a case is chosen, a small script selects that case's advocate.

## 5. Changes to other members' files (minimal, agreed by the spec)

| File | Change |
|------|--------|
| `config/urls.py` | Uncommented the `hearings` line |
| `cases/templates/cases/case_detail.html` | Loads `hearings_tags`; Member 5 placeholder replaced with `{% case_hearing_history case %}` |
| `dashboard/services.py` | Upcoming hearings ordered by `start_time` (was `hearing_time`) |
| `dashboard/templates/dashboard/index.html` | Columns Start Time / End Time / Courtroom; case number links to the case |
| `dashboard/tests.py` | Stand-in Hearing models use the new field names (assertions unchanged) |
| `docs/integration-contract.md`, `README.md` | Hearing fields updated, status Done |

The contract originally named `hearing_time` and `court`. The Member 5
specification required `start_time`, `end_time` and `courtroom`, so the contract
was updated and the dashboard was adjusted to match.

## 6. Tests

`uv run python manage.py test hearings` runs 38 tests: model validation,
ConflictDetector edge cases, views, permissions, dashboard and case-detail
integration, and admin. Full results: `docs/testing/test-cases.md`.
