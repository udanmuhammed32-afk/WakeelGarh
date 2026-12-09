# WakeelGarh — Setup Guide

## 1. Install

```bash
uv sync                       # installs Django and python-dotenv into .venv
cp .env.example .env          # then edit .env (never commit it)
```

For local development set `DJANGO_DEBUG=True` in `.env`. In production set a
long random `DJANGO_SECRET_KEY` and `DJANGO_ALLOWED_HOSTS`.

## 2. Database

```bash
uv run python manage.py migrate
uv run python manage.py load_legal_sections   # verified legal reference data (optional)
```

## 3. Create the Super Admin

There is no public admin sign-up. Create the account on the server:

```bash
uv run python manage.py createsuperuser
```

Choose your own username and a strong password; none are built in.

## 4. Run

```bash
uv run python manage.py runserver
```

Open <http://127.0.0.1:8000/>. Visitors see the landing page; the Super Admin
logs in at `/accounts/login/`.

## 5. First steps

1. A lawyer registers at **Register → Join as a Lawyer** and sets working hours
   under **Availability**.
2. The Super Admin opens **Lawyer Verification**, reviews the bar registration
   number and document, and clicks **Verify**. Only then does the lawyer appear
   in the directory and accept bookings.
3. A client registers, submits a legal requirement, finds the lawyer and books a
   free slot.

Uploaded files (photos, verification documents, case and requirement documents)
are stored under `MEDIA_ROOT` (`media/`, not committed) and are only served
through permission-checked views.

## 6. Checks

```bash
uv run python manage.py check
uv run python manage.py makemigrations --check --dry-run
uv run python manage.py test
uv run ruff check . && uv run ruff format --check .
```
