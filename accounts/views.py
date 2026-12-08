from django.contrib import messages
from django.contrib.auth import views as auth_views
from django.contrib.auth.mixins import LoginRequiredMixin
from django.core.exceptions import PermissionDenied
from django.db.models import Q
from django.http import Http404
from django.shortcuts import get_object_or_404, redirect
from django.urls import reverse, reverse_lazy
from django.views import View
from django.views.generic import FormView, ListView

from advocates.models import Advocate
from clients.models import Client

from .forms import (
    AdminSetPasswordForm,
    LexPasswordChangeForm,
    PortalAccountForm,
    StaffAuthenticationForm,
)
from .models import UserProfile
from .permissions import StaffRequiredMixin, get_role_home_url


class LexLoginView(auth_views.LoginView):
    """One login page for all roles. Each role lands on its own dashboard."""

    template_name = "accounts/login.html"
    authentication_form = StaffAuthenticationForm
    redirect_authenticated_user = True

    def get_default_redirect_url(self):
        return get_role_home_url(self.request.user) or reverse("accounts:login")


class LexLogoutView(auth_views.LogoutView):
    """Logout (POST only, CSRF-protected). Redirects to LOGOUT_REDIRECT_URL."""


class RoleHomeView(LoginRequiredMixin, View):
    """/accounts/home/ sends any logged-in user to their own dashboard."""

    def get(self, request):
        url = get_role_home_url(request.user)
        if not url:
            raise PermissionDenied
        return redirect(url)


class LexPasswordChangeView(auth_views.PasswordChangeView):
    """Any logged-in user changes their own password (keeps them logged in)."""

    template_name = "accounts/password_change.html"
    form_class = LexPasswordChangeForm
    success_url = reverse_lazy("accounts:password_change_done")


class LexPasswordChangeDoneView(auth_views.PasswordChangeDoneView):
    template_name = "accounts/password_change_done.html"


# ---------------------------------------------------------------------------
# User account management (Admin = staff only)
# ---------------------------------------------------------------------------


def get_portal_profile(pk):
    """A manageable account: advocate/client logins only, never staff accounts."""
    profile = get_object_or_404(UserProfile.objects.select_related("user"), pk=pk)
    if profile.user.is_staff or profile.user.is_superuser:
        raise Http404("Staff accounts are managed in the Django admin site.")
    return profile


class AccountListView(StaffRequiredMixin, ListView):
    template_name = "accounts/account_list.html"
    context_object_name = "profiles"
    paginate_by = 20

    def get_queryset(self):
        profiles = UserProfile.objects.select_related("user", "advocate", "client")
        role = self.request.GET.get("role", "")
        if role in UserProfile.Role.values:
            profiles = profiles.filter(role=role)
        query = self.request.GET.get("q", "").strip()
        if query:
            profiles = profiles.filter(
                Q(user__username__icontains=query)
                | Q(advocate__name__icontains=query)
                | Q(client__name__icontains=query)
            )
        return profiles

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        context["roles"] = UserProfile.Role.choices
        context["selected_role"] = self.request.GET.get("role", "")
        context["query"] = self.request.GET.get("q", "").strip()
        context["advocates_without_login"] = Advocate.objects.filter(
            user_profile__isnull=True
        ).count()
        context["clients_without_login"] = Client.objects.filter(user_profile__isnull=True).count()
        return context


class AccountCreateView(StaffRequiredMixin, FormView):
    template_name = "accounts/account_form.html"
    form_class = PortalAccountForm

    def dispatch(self, request, *args, **kwargs):
        if kwargs["role"] not in UserProfile.Role.values:
            raise Http404("Unknown role.")
        self.role = kwargs["role"]
        return super().dispatch(request, *args, **kwargs)

    def get_form_kwargs(self):
        kwargs = super().get_form_kwargs()
        kwargs["role"] = self.role
        return kwargs

    def get_initial(self):
        initial = super().get_initial()
        record_id = self.request.GET.get("record", "")
        if record_id.isdigit():
            initial["record"] = record_id
        return initial

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        context["role"] = self.role
        context["role_label"] = UserProfile.Role(self.role).label
        return context

    def form_valid(self, form):
        profile = form.save(created_by=self.request.user)
        messages.success(
            self.request,
            f"{profile.get_role_display()} login “{profile.user.get_username()}” was created "
            f"for {profile.linked_record}. Give the password to them privately and ask them "
            "to change it after their first login.",
        )
        return redirect("accounts:users")

    def form_invalid(self, form):
        messages.error(self.request, "Please correct the errors below.")
        return super().form_invalid(form)


class AccountToggleActiveView(StaffRequiredMixin, View):
    """POST only: activate or deactivate an advocate/client login."""

    http_method_names = ["post"]

    def post(self, request, pk):
        profile = get_portal_profile(pk)
        user = profile.user
        user.is_active = not user.is_active
        user.save(update_fields=["is_active"])
        state = "activated" if user.is_active else "deactivated"
        messages.success(request, f"Account “{user.get_username()}” was {state}.")
        return redirect("accounts:users")


class AccountPasswordResetView(StaffRequiredMixin, FormView):
    """Admin sets a new password. Passwords are validated and stored hashed only."""

    template_name = "accounts/account_password.html"
    form_class = AdminSetPasswordForm

    def dispatch(self, request, *args, **kwargs):
        self.profile = get_portal_profile(kwargs["pk"])
        return super().dispatch(request, *args, **kwargs)

    def get_form_kwargs(self):
        kwargs = super().get_form_kwargs()
        kwargs["user"] = self.profile.user
        return kwargs

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        context["profile"] = self.profile
        return context

    def form_valid(self, form):
        form.save()  # also ends the user's other logged-in sessions
        messages.success(
            self.request,
            f"Password for “{self.profile.user.get_username()}” was reset. Share it privately "
            "and ask the user to change it after logging in.",
        )
        return redirect("accounts:users")
