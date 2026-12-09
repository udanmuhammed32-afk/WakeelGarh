from django.urls import path

from . import views

app_name = "accounts"

urlpatterns = [
    path("login/", views.LexLoginView.as_view(), name="login"),
    path("logout/", views.LexLogoutView.as_view(), name="logout"),
    path("home/", views.RoleHomeView.as_view(), name="home"),
    path("register/", views.RegisterChoiceView.as_view(), name="register"),
    path("register/client/", views.ClientRegisterView.as_view(), name="register_client"),
    path("register/lawyer/", views.LawyerRegisterView.as_view(), name="register_lawyer"),
    path("password/", views.LexPasswordChangeView.as_view(), name="password_change"),
    path("password/done/", views.LexPasswordChangeDoneView.as_view(), name="password_change_done"),
    # Admin-only user account management
    path("users/", views.AccountListView.as_view(), name="users"),
    path("users/add/<str:role>/", views.AccountCreateView.as_view(), name="user_create"),
    path("users/<int:pk>/toggle/", views.AccountToggleActiveView.as_view(), name="user_toggle"),
    path(
        "users/<int:pk>/password/", views.AccountPasswordResetView.as_view(), name="user_password"
    ),
]
