from django.urls import path

from . import views

app_name = "portal"

urlpatterns = [
    # Advocate portal
    path("advocate/", views.AdvocateDashboardView.as_view(), name="advocate_dashboard"),
    path("advocate/cases/", views.AdvocateCaseListView.as_view(), name="advocate_cases"),
    path("advocate/cases/<int:pk>/", views.AdvocateCaseDetailView.as_view(), name="advocate_case"),
    path(
        "advocate/cases/<int:pk>/note/", views.AdvocateCaseNoteView.as_view(), name="advocate_note"
    ),
    path(
        "advocate/cases/<int:pk>/status/",
        views.AdvocateCaseStatusView.as_view(),
        name="advocate_case_status",
    ),
    path(
        "advocate/cases/<int:pk>/document/",
        views.AdvocateCaseDocumentView.as_view(),
        name="advocate_upload",
    ),
    path(
        "advocate/documents/<int:pk>/download/",
        views.AdvocateDocumentDownloadView.as_view(),
        name="advocate_document",
    ),
    # Client portal
    path("client/", views.ClientDashboardView.as_view(), name="client_dashboard"),
    path("client/profile/", views.ClientProfileView.as_view(), name="client_profile"),
    path("client/cases/<int:pk>/", views.ClientCaseDetailView.as_view(), name="client_case"),
    path(
        "client/documents/<int:pk>/download/",
        views.ClientDocumentDownloadView.as_view(),
        name="client_document",
    ),
    # Staff: share updates with a case's client
    path(
        "updates/case/<int:case_id>/add/",
        views.ClientUpdateCreateView.as_view(),
        name="update_create",
    ),
    path("updates/<int:pk>/delete/", views.ClientUpdateDeleteView.as_view(), name="update_delete"),
]
