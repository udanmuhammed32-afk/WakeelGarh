# WakeelGarh — Database Updates

All changes are **additive**. No existing table, column, record or migration
was removed or renamed, and the existing data (clients, advocates, cases,
legal Acts and sections) was kept. A copy of the database taken before the
upgrade is in `backups/` (ignored by Git).

## 1. New migrations

| App | Migration | Change |
|---|---|---|
| cases | `0002_casefile_priority` | Adds `CaseFile.priority` (default "Normal"; existing cases become Normal) |
| hearings | `0002_hearing_status` | Adds `Hearing.status` (default "Scheduled") |
| activity | `0001_initial` | Creates `ActivityLog` |
| courts | `0001_initial` | Creates `Court` |
| tasks | `0001_initial` | Creates `Task` |
| documents | `0001_initial` | Creates `Document` |
| notes | `0001_initial` | Creates `CaseNote` |

Apply with `uv run python manage.py migrate`.

## 2. Changed models

### `cases.CaseFile` (+1 field)
| Field | Type | Notes |
|---|---|---|
| `priority` | `CharField(20)` choices Normal / Important / Urgent | default Normal. Optional in the form (missing → Normal). |

### `hearings.Hearing` (+1 field)
| Field | Type | Notes |
|---|---|---|
| `status` | `CharField(20)` choices Scheduled / Completed / Adjourned | default Scheduled. Changed only with the POST outcome buttons, not the hearing form. `ConflictDetector` is unchanged. |

## 3. New models

### `activity.ActivityLog`
| Field | Type | Notes |
|---|---|---|
| `user` | FK → User, `SET_NULL` | who did it |
| `action` | `CharField(40)` choices | client_added, advocate_added, case_registered, case_updated, case_status_changed, case_closed, hearing_scheduled, hearing_completed, hearing_adjourned, document_uploaded, task_completed |
| `description` | `CharField(255)` | readable text |
| `content_type`, `object_id`, `related_object` | generic relation | the related object |
| `object_repr` | `CharField(200)` | name kept even if the object is deleted |
| `case` | FK → `cases.CaseFile`, `SET_NULL` | for the case timeline |
| `created_at` | `DateTimeField` (indexed) | |

### `courts.Court`
| Field | Type | Notes |
|---|---|---|
| `name` | `CharField(150)`, unique | also checked case-insensitively |
| `court_type` | `CharField(40)` choices | Supreme Court, Federal Shariat Court, High Court, District & Sessions Court, Civil Court, Family Court, Banking Court, Anti-Terrorism Court, Special Court / Tribunal, Other |
| `city` | `CharField(80)` | |
| `address`, `description` | `TextField`, optional | |
| `created_at`, `updated_at` | auto | |

### `tasks.Task`
| Field | Type | Notes |
|---|---|---|
| `title` | `CharField(200)` | |
| `description` | `TextField`, optional | |
| `case` | FK → `cases.CaseFile`, `SET_NULL`, optional | `related_name="tasks"` |
| `advocate` | FK → `advocates.Advocate`, `SET_NULL`, optional | `related_name="tasks"` |
| `due_date` | `DateField` | |
| `priority` | Low / Medium / High | default Medium |
| `status` | Pending / In Progress / Completed | default Pending |
| `completed_at` | `DateTimeField`, optional | kept in sync by `save()` |
| `created_by` | FK → User, `SET_NULL` | |
| `created_at`, `updated_at` | auto | |

Queryset helpers: `Task.objects.open()`, `.overdue()`, `.completed()`.

### `documents.Document`
| Field | Type | Notes |
|---|---|---|
| `case` | FK → `cases.CaseFile`, **`PROTECT`** | `related_name="documents"`; a case with documents cannot be deleted by accident |
| `title` | `CharField(200)` | |
| `category` | Petition / Court Order / Notice / Evidence / Agreement / Other | |
| `file` | `FileField` → `media/case_documents/case_<id>/` | extension and size validators |
| `remarks` | `CharField(255)`, optional | |
| `uploaded_by` | FK → User, `SET_NULL` | |
| `uploaded_at` | auto | |

### `notes.CaseNote`
| Field | Type | Notes |
|---|---|---|
| `case` | FK → `cases.CaseFile`, `CASCADE` | `related_name="notes"` |
| `author` | FK → User, `SET_NULL` | only the author (or a superuser) may edit/delete |
| `body` | `TextField` (max 2000) | |
| `created_at`, `updated_at` | auto | |

## 4. Relationships (new parts)

```
CaseFile 1 ── * Document        (PROTECT)
CaseFile 1 ── * CaseNote        (CASCADE)
CaseFile 1 ── * Task            (SET_NULL, optional)
CaseFile 1 ── * ActivityLog     (SET_NULL, optional)
Advocate 1 ── * Task            (SET_NULL, optional)
User     1 ── * ActivityLog / Task / Document / CaseNote (SET_NULL)
Court  ··· CaseFile.court_name  (matched by name, no foreign key)
```

## 5. Settings added (`config/settings.py`)

- New apps in `INSTALLED_APPS`: `activity`, `courts`, `tasks`, `documents`, `notes`.
- Context processor `dashboard.context_processors.navigation` (sidebar + breadcrumbs).
- `MEDIA_ROOT = BASE_DIR / "media"`. There is deliberately **no** `MEDIA_URL` route.
- `DOCUMENT_MAX_UPLOAD_MB = 10`.

No new Python packages were added (still only `django` and `python-dotenv`).
