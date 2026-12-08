from django.urls import path

from . import views

app_name = "notes"

urlpatterns = [
    path("case/<int:case_id>/add/", views.NoteCreateView.as_view(), name="create"),
    path("<int:pk>/edit/", views.NoteUpdateView.as_view(), name="update"),
    path("<int:pk>/delete/", views.NoteDeleteView.as_view(), name="delete"),
]
