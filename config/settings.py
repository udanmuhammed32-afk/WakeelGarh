"""
Django settings for the WakeelGarh project.

Configuration values that differ between machines (secret key, debug flag,
allowed hosts) are read from environment variables. For local development,
copy `.env.example` to `.env` and adjust the values there.
"""

import os
from pathlib import Path

from django.core.exceptions import ImproperlyConfigured
from dotenv import load_dotenv

BASE_DIR = Path(__file__).resolve().parent.parent

# Load variables from the local .env file (never committed to Git).
load_dotenv(BASE_DIR / ".env")


def env_bool(name, default=False):
    """Read a true/false environment variable."""
    value = os.environ.get(name)
    if value is None:
        return default
    return value.strip().lower() in {"1", "true", "yes", "on"}


def env_list(name, default=""):
    """Read a comma-separated environment variable as a list."""
    value = os.environ.get(name, default)
    return [item.strip() for item in value.split(",") if item.strip()]


# ---------------------------------------------------------------------------
# Core security settings
# ---------------------------------------------------------------------------

# Debug is OFF unless explicitly enabled (safe production default).
DEBUG = env_bool("DJANGO_DEBUG", default=False)

SECRET_KEY = os.environ.get("DJANGO_SECRET_KEY", "")
if not SECRET_KEY:
    if DEBUG:
        # Local development only. Never used when DEBUG is False.
        SECRET_KEY = "django-insecure-local-development-key-change-me"
    else:
        raise ImproperlyConfigured(
            "DJANGO_SECRET_KEY is not set. Copy .env.example to .env for local "
            "development, or provide a real secret key in production."
        )

ALLOWED_HOSTS = env_list("DJANGO_ALLOWED_HOSTS", "localhost,127.0.0.1")
CSRF_TRUSTED_ORIGINS = env_list("DJANGO_CSRF_TRUSTED_ORIGINS", "")

# ---------------------------------------------------------------------------
# Applications
# ---------------------------------------------------------------------------

DJANGO_APPS = [
    "django.contrib.admin",
    "django.contrib.auth",
    "django.contrib.contenttypes",
    "django.contrib.sessions",
    "django.contrib.messages",
    "django.contrib.staticfiles",
]

LEXCHAMBER_APPS = [
    "accounts",  # Member 1 - authentication
    "dashboard",  # Member 1 - dashboard
    "clients",  # Member 2
    "advocates",  # Member 2
    "cases",  # Member 3
    "legal_sections",  # Member 4
    "hearings",  # Member 5
    # --- Chamber features added in the UI redesign / feature upgrade ---
    "activity",  # activity log and case timeline
    "courts",  # court directory
    "tasks",  # tasks and reminders
    "documents",  # case documents (private uploads)
    "notes",  # internal case notes
    "portal",  # advocate and client portals (role-based access)
    # --- WakeelGarh platform ---
    "notifications",  # stored notifications + bell (polling)
    "requirements",  # client legal requirements (reference numbers)
    "lawyers",  # public directory, verification, availability, favourites
    "appointments",  # consultation booking with conflict prevention
    "messaging",  # client <-> lawyer private messages
]

INSTALLED_APPS = DJANGO_APPS + LEXCHAMBER_APPS

MIDDLEWARE = [
    "django.middleware.security.SecurityMiddleware",
    "django.contrib.sessions.middleware.SessionMiddleware",
    "django.middleware.common.CommonMiddleware",
    "django.middleware.csrf.CsrfViewMiddleware",
    "django.contrib.auth.middleware.AuthenticationMiddleware",
    "django.contrib.messages.middleware.MessageMiddleware",
    "django.middleware.clickjacking.XFrameOptionsMiddleware",
]

ROOT_URLCONF = "config.urls"

TEMPLATES = [
    {
        "BACKEND": "django.template.backends.django.DjangoTemplates",
        # Shared templates (base.html) live in the project-level templates/ folder.
        "DIRS": [BASE_DIR / "templates"],
        "APP_DIRS": True,
        "OPTIONS": {
            "context_processors": [
                "django.template.context_processors.request",
                "django.contrib.auth.context_processors.auth",
                "django.contrib.messages.context_processors.messages",
                # Sidebar highlight and breadcrumbs for every page.
                "dashboard.context_processors.navigation",
            ],
        },
    },
]

WSGI_APPLICATION = "config.wsgi.application"
ASGI_APPLICATION = "config.asgi.application"

# ---------------------------------------------------------------------------
# Database (SQLite)
# ---------------------------------------------------------------------------

DATABASES = {
    "default": {
        "ENGINE": "django.db.backends.sqlite3",
        "NAME": BASE_DIR / "db.sqlite3",
        "OPTIONS": {
            # Booking safety: every transaction.atomic() block starts with BEGIN IMMEDIATE,
            # so simultaneous bookings are written one at a time (see appointments/services.py).
            "transaction_mode": "IMMEDIATE",
            "timeout": 20,  # seconds to wait for the write lock
        },
    }
}

DEFAULT_AUTO_FIELD = "django.db.models.BigAutoField"

# ---------------------------------------------------------------------------
# Authentication
# ---------------------------------------------------------------------------

AUTH_PASSWORD_VALIDATORS = [
    {"NAME": "django.contrib.auth.password_validation.UserAttributeSimilarityValidator"},
    {"NAME": "django.contrib.auth.password_validation.MinimumLengthValidator"},
    {"NAME": "django.contrib.auth.password_validation.CommonPasswordValidator"},
    {"NAME": "django.contrib.auth.password_validation.NumericPasswordValidator"},
]

LOGIN_URL = "accounts:login"
LOGIN_REDIRECT_URL = "dashboard:home"
LOGOUT_REDIRECT_URL = "accounts:login"

# ---------------------------------------------------------------------------
# Internationalisation and time zone
# ---------------------------------------------------------------------------

LANGUAGE_CODE = "en-us"
TIME_ZONE = "Asia/Karachi"
USE_I18N = True
USE_TZ = True

# ---------------------------------------------------------------------------
# Static files (CSS, JavaScript, images)
# ---------------------------------------------------------------------------

STATIC_URL = "static/"
STATICFILES_DIRS = [BASE_DIR / "static"]
STATIC_ROOT = BASE_DIR / "staticfiles"  # used only by `collectstatic`

# ---------------------------------------------------------------------------
# Uploaded case documents
# ---------------------------------------------------------------------------
# Files are stored in media/ (ignored by Git). There is deliberately NO public
# MEDIA_URL route: documents are only downloadable through the staff-only
# documents:download view, which checks the login first.
MEDIA_ROOT = BASE_DIR / "media"
DOCUMENT_MAX_UPLOAD_MB = 10

# ---------------------------------------------------------------------------
# Production security defaults (active whenever DEBUG is False)
# ---------------------------------------------------------------------------

SESSION_COOKIE_HTTPONLY = True
SECURE_CONTENT_TYPE_NOSNIFF = True
X_FRAME_OPTIONS = "DENY"

if not DEBUG:
    SESSION_COOKIE_SECURE = env_bool("DJANGO_SECURE_COOKIES", default=True)
    CSRF_COOKIE_SECURE = env_bool("DJANGO_SECURE_COOKIES", default=True)
    SECURE_SSL_REDIRECT = env_bool("DJANGO_SECURE_SSL_REDIRECT", default=False)
    SECURE_REFERRER_POLICY = "same-origin"
