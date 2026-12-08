from django.contrib.auth import views as auth_views

from .forms import StaffAuthenticationForm


class LexLoginView(auth_views.LoginView):
    """Login page. Already-logged-in users are redirected to the dashboard."""

    template_name = "accounts/login.html"
    authentication_form = StaffAuthenticationForm
    redirect_authenticated_user = True


class LexLogoutView(auth_views.LogoutView):
    """Logout (POST only, CSRF-protected). Redirects to LOGOUT_REDIRECT_URL."""
