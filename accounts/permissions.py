"""
Shared access-control helpers for every WakeelGarh module.

There are three roles (see accounts/models.py):

- "admin"    — chamber staff (``is_staff``). All existing management pages.
- "advocate" — an advocate's own login. Only the advocate portal.
- "client"   — a client's own login. Only the client portal.

Management views keep using the original staff rule:

    from accounts.permissions import StaffRequiredMixin

    class ClientListView(StaffRequiredMixin, ListView):
        ...

Function-based views:
    from accounts.permissions import staff_required

Portal views use AdvocateRequiredMixin / ClientRequiredMixin and must still
filter every query by the logged-in user's own record.
"""

from django.contrib.auth.decorators import login_required, user_passes_test
from django.contrib.auth.mixins import LoginRequiredMixin, UserPassesTestMixin
from django.core.exceptions import PermissionDenied
from django.urls import reverse

ROLE_ADMIN = "admin"
ROLE_ADVOCATE = "advocate"
ROLE_CLIENT = "client"

ROLE_LABELS = {ROLE_ADMIN: "Administrator", ROLE_ADVOCATE: "Advocate", ROLE_CLIENT: "Client"}

ROLE_HOME_URLS = {
    ROLE_ADMIN: "dashboard:home",
    ROLE_ADVOCATE: "portal:advocate_dashboard",
    ROLE_CLIENT: "portal:client_dashboard",
}


def is_staff_user(user):
    return user.is_authenticated and user.is_active and user.is_staff


def get_user_profile(user):
    """The user's UserProfile, or None."""
    if not user.is_authenticated:
        return None
    return getattr(user, "profile", None)


def get_user_role(user):
    """Return "admin", "advocate", "client" or None (no access)."""
    if not user.is_authenticated or not user.is_active:
        return None
    if user.is_staff:
        return ROLE_ADMIN
    profile = get_user_profile(user)
    if profile is None:
        return None
    if profile.role == ROLE_ADVOCATE and profile.advocate_id:
        return ROLE_ADVOCATE
    if profile.role == ROLE_CLIENT and profile.client_id:
        return ROLE_CLIENT
    return None  # profile exists but its record was removed


def get_role_home_url(user):
    role = get_user_role(user)
    return reverse(ROLE_HOME_URLS[role]) if role else ""


class StaffRequiredMixin(LoginRequiredMixin, UserPassesTestMixin):
    """Anonymous users are sent to the login page; non-staff users get 403."""

    def test_func(self):
        return is_staff_user(self.request.user)


class RoleRequiredMixin(LoginRequiredMixin, UserPassesTestMixin):
    """Anonymous users go to the login page; users with another role get 403."""

    allowed_roles = ()

    def test_func(self):
        return get_user_role(self.request.user) in self.allowed_roles


class AdvocateRequiredMixin(RoleRequiredMixin):
    allowed_roles = (ROLE_ADVOCATE,)

    @property
    def advocate(self):
        """The logged-in user's own Advocate record. Filter every query by it."""
        return self.request.user.profile.advocate


class ClientRequiredMixin(RoleRequiredMixin):
    allowed_roles = (ROLE_CLIENT,)

    @property
    def client_record(self):
        """The logged-in user's own Client record. Filter every query by it."""
        return self.request.user.profile.client


def _staff_or_403(user):
    if not is_staff_user(user):
        raise PermissionDenied
    return True


def staff_required(view_func):
    """Function-view equivalent of StaffRequiredMixin."""
    return login_required(user_passes_test(_staff_or_403)(view_func))


def client_of(user):
    """The logged-in user's own Client record (or None)."""
    return user.profile.client if get_user_role(user) == ROLE_CLIENT else None


def advocate_of(user):
    """The logged-in user's own Advocate record (or None)."""
    return user.profile.advocate if get_user_role(user) == ROLE_ADVOCATE else None


class AnyRoleRequiredMixin(RoleRequiredMixin):
    """Any of the three roles (users without a role get 403)."""

    allowed_roles = (ROLE_ADMIN, ROLE_ADVOCATE, ROLE_CLIENT)

    @property
    def role(self):
        return get_user_role(self.request.user)
