from django.urls import path

from . import views

app_name = "hearings"

# URL names follow docs/integration-contract.md: list / create / update / delete.
urlpatterns = [
    path("", views.HearingListView.as_view(), name="list"),
    path("add/", views.HearingCreateView.as_view(), name="create"),
    path("<int:pk>/edit/", views.HearingUpdateView.as_view(), name="update"),
    path("<int:pk>/delete/", views.HearingDeleteView.as_view(), name="delete"),
]
