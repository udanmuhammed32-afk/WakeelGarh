from django.urls import path

from . import views

app_name = "accounts"

urlpatterns = [
    path("login/", views.LexLoginView.as_view(), name="login"),
    path("logout/", views.LexLogoutView.as_view(), name="logout"),
]
