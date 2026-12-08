"""
Shared access-control helpers for every LexChamber module.

Other members should protect their views with these, so the whole project
uses one consistent rule: the user must be logged in AND be staff.

Class-based views:
    from accounts.permissions import StaffRequiredMixin

    class ClientListView(StaffRequiredMixin, ListView):
        ...

Function-based views:
    from accounts.permissions import staff_required

    @staff_required
    def client_list(request):
        ...
"""

from django.contrib.auth.decorators import login_required, user_passes_test
from django.contrib.auth.mixins import LoginRequiredMixin, UserPassesTestMixin
from django.core.exceptions import PermissionDenied


def is_staff_user(user):
    return user.is_authenticated and user.is_active and user.is_staff


class StaffRequiredMixin(LoginRequiredMixin, UserPassesTestMixin):
    """Anonymous users are sent to the login page; non-staff users get 403."""

    def test_func(self):
        return is_staff_user(self.request.user)


def _staff_or_403(user):
    if not is_staff_user(user):
        raise PermissionDenied
    return True


def staff_required(view_func):
    """Function-view equivalent of StaffRequiredMixin."""
    return login_required(user_passes_test(_staff_or_403)(view_func))
