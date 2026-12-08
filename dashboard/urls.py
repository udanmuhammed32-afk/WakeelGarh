from django.urls import path

from . import views

app_name = "dashboard"

urlpatterns = [
    path("", views.DashboardView.as_view(), name="home"),
    path("search/", views.GlobalSearchView.as_view(), name="search"),
    path("reports/", views.ReportsView.as_view(), name="reports"),
]
