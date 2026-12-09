from django.urls import path

from . import views

app_name = "requirements"

urlpatterns = [
    path("", views.RequirementListView.as_view(), name="list"),
    path("new/", views.RequirementCreateView.as_view(), name="create"),
    path("<int:pk>/", views.RequirementDetailView.as_view(), name="detail"),
    path("<int:pk>/status/", views.RequirementStatusView.as_view(), name="status"),
    path(
        "<int:pk>/documents/add/", views.RequirementDocumentAddView.as_view(), name="add_document"
    ),
    path(
        "documents/<int:pk>/download/",
        views.RequirementDocumentDownloadView.as_view(),
        name="document",
    ),
]
