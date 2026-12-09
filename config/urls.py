"""
Root URL configuration for WakeelGarh.

Each team member adds ONE line for their own app below (see
docs/integration-contract.md). Every app must define `app_name` in its
urls.py so its URLs are namespaced, e.g. "clients:list".
"""

from django.contrib import admin
from django.urls import include, path

urlpatterns = [
    path("admin/", admin.site.urls),
    path("accounts/", include("accounts.urls")),
    # --- Team module URLs: uncomment when your app's urls.py is ready ---
    path("clients/", include("clients.urls")),  # Member 2
    path("advocates/", include("advocates.urls")),  # Member 2
    path("cases/", include("cases.urls")),  # Member 3
    path("legal-sections/", include("legal_sections.urls")),  # Member 4
    path("hearings/", include("hearings.urls")),  # Member 5
    # --- Feature upgrade modules ---
    path("courts/", include("courts.urls")),
    path("tasks/", include("tasks.urls")),
    path("documents/", include("documents.urls")),
    path("notes/", include("notes.urls")),
    path("activity/", include("activity.urls")),
    path("portal/", include("portal.urls")),  # advocate and client portals
    path("notifications/", include("notifications.urls")),
    path("requirements/", include("requirements.urls")),
    path("lawyers/", include("lawyers.urls")),
    path("appointments/", include("appointments.urls")),
    path("messages/", include("messaging.urls")),
    path("", include("dashboard.urls")),
]
