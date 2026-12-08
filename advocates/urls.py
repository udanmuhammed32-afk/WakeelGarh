from django.urls import path

from . import views

app_name = "advocates"

# URL names follow docs/integration-contract.md. Advocates only need add/list/view.
urlpatterns = [
    path("", views.AdvocateListView.as_view(), name="list"),
    path("add/", views.AdvocateCreateView.as_view(), name="create"),
    path("<int:pk>/", views.AdvocateDetailView.as_view(), name="detail"),
]
