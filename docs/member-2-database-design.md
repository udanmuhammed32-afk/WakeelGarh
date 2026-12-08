# Member 2 — Database Design (Clients and Advocates)

Member 2 owns two entities: **Client** (`clients` app) and **Advocate**
(`advocates` app). Both are stored in the project's SQLite database and are
read by the dashboard (Member 1), case management (Member 3) and hearings
(Member 5).

## 1. Client entity — `clients.Client`

| Attribute    | Django field                     | Required | Notes |
|--------------|----------------------------------|----------|-------|
| `id`         | `BigAutoField`                   | auto     | **Primary key** |
| `name`       | `CharField(150)`                 | yes      | Extra spaces are tidied on save |
| `phone`      | `CharField(20)`                  | yes      | Pakistani formats, e.g. `0300-1234567`, `+92 300 1234567`, `(042) 35761234` |
| `email`      | `EmailField`                     | no       | Format is validated |
| `address`    | `TextField`                      | yes      | |
| `created_at` | `DateTimeField(auto_now_add)`    | auto     | Shown as "Registration Date" |
| `updated_at` | `DateTimeField(auto_now)`        | auto     | Shown as "Last Updated" |

Default ordering: newest first (`-created_at`).

## 2. Advocate entity — `advocates.Advocate`

| Attribute                 | Django field                  | Required | Notes |
|---------------------------|-------------------------------|----------|-------|
| `id`                      | `BigAutoField`                | auto     | **Primary key** |
| `name`                    | `CharField(150)`              | yes      | Shown on the dashboard — do not rename |
| `phone`                   | `CharField(20)`               | yes      | Same phone validation as Client |
| `email`                   | `EmailField`                  | no       | |
| `bar_registration_number` | `CharField(50)`               | no       | **Unique when provided** (stored upper-case) |
| `specialization`          | `CharField(50)` with choices  | no       | Criminal, Civil, Family, Corporate, Constitutional, Property, Tax, Banking, Labour, Other |
| `address`                 | `TextField`                   | no       | |
| `created_at`              | `DateTimeField(auto_now_add)` | auto     | |
| `updated_at`              | `DateTimeField(auto_now)`     | auto     | |

Uniqueness of the bar number is enforced twice: by the form (friendly error
message, case-insensitive) and by a database `UniqueConstraint` that ignores
empty values, so several advocates may leave the field blank.

**Indexes:** no extra indexes were added. The tables are small, and searches
use `icontains` (a "contains" search), which a normal index cannot speed up.
The primary keys and the bar-number unique constraint are indexed automatically.

## 3. Relationships with other modules

Member 2 does **not** create any foreign keys. Other members point to these
tables:

| From (owner)              | Field      | To                   | Type | `on_delete` |
|---------------------------|------------|----------------------|------|-------------|
| `cases.CaseFile` (Member 3) | `client`   | `clients.Client`     | Many-to-one (`ForeignKey`) | `PROTECT` |
| `cases.CaseFile` (Member 3) | `advocate` | `advocates.Advocate` | Many-to-one (`ForeignKey`) | `PROTECT` |
| `hearings.Hearing` (Member 5) | `advocate` | `advocates.Advocate` | Many-to-one (`ForeignKey`) | `PROTECT` recommended |

## 4. One-to-many relationships explained

- **Client (1) → CaseFile (many):** one client can have many cases (for
  example a property dispute and a family matter), but each case belongs to
  exactly one client. The link is stored on the *many* side: every CaseFile
  row has a `client_id` column.
- **Advocate (1) → CaseFile (many):** one advocate handles many cases, and each
  case has one assigned advocate (`advocate_id` column on CaseFile).

Because Member 3 uses `on_delete=PROTECT`, Django refuses to delete a client
that still has cases. The client delete page catches this and shows:
*"Client … cannot be deleted because case files are linked to this client."*
Case files are never deleted silently.

## 5. ER diagram

```mermaid
erDiagram
    CLIENT ||--o{ CASEFILE : "has"
    ADVOCATE ||--o{ CASEFILE : "is assigned to"

    CLIENT {
        bigint id PK
        varchar name
        varchar phone
        varchar email "optional"
        text address
        datetime created_at
        datetime updated_at
    }
    ADVOCATE {
        bigint id PK
        varchar name
        varchar phone
        varchar email "optional"
        varchar bar_registration_number "optional, unique"
        varchar specialization "optional"
        text address "optional"
        datetime created_at
        datetime updated_at
    }
    CASEFILE {
        bigint id PK "implemented by Member 3"
        varchar case_number
        varchar title
        bigint client_id FK
        bigint advocate_id FK
    }
```

> **CASEFILE is implemented by Member 3**, not Member 2. It appears here only
> to show the agreed relationship.

## 6. URLs (namespace = app label)

| Name                | Path                       | Purpose |
|---------------------|----------------------------|---------|
| `clients:list`      | `/clients/`                | List + search (name, phone, email) |
| `clients:create`    | `/clients/add/`            | Add New Client |
| `clients:detail`    | `/clients/<id>/`           | Client details |
| `clients:update`    | `/clients/<id>/edit/`      | Edit client |
| `clients:delete`    | `/clients/<id>/delete/`    | Confirm page (GET), delete (POST) |
| `advocates:list`    | `/advocates/`              | List + search (name, phone, email, specialization) |
| `advocates:create`  | `/advocates/add/`          | Add New Advocate |
| `advocates:detail`  | `/advocates/<id>/`         | Advocate details |

URL *names* follow the shared contract (`create`/`update`), while the *paths*
use the friendlier words `add/` and `edit/`.

## 7. Sample data

```bash
uv run python manage.py seed_clients
uv run python manage.py seed_advocates
```

Both commands create a handful of entirely fictional records (emails use the
reserved `example.com` domain) and can be run repeatedly without creating
duplicates.
