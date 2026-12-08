from django.urls import path

from . import views

app_name = "courts"

urlpatterns = [
    path("", views.CourtListView.as_view(), name="list"),
    path("add/", views.CourtCreateView.as_view(), name="create"),
    path("<int:pk>/", views.CourtDetailView.as_view(), name="detail"),
    path("<int:pk>/edit/", views.CourtUpdateView.as_view(), name="update"),
]
