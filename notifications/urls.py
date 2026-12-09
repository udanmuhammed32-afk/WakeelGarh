from django.urls import path

from . import views

app_name = "notifications"

urlpatterns = [
    path("", views.NotificationListView.as_view(), name="list"),
    path("feed/", views.NotificationFeedView.as_view(), name="feed"),
    path("read-all/", views.NotificationMarkAllReadView.as_view(), name="read_all"),
    path("<int:pk>/open/", views.NotificationOpenView.as_view(), name="open"),
    path("<int:pk>/read/", views.NotificationMarkReadView.as_view(), name="read"),
]
