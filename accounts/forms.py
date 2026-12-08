from django import forms
from django.contrib.auth.forms import AuthenticationForm


class StaffAuthenticationForm(AuthenticationForm):
    """Django's login form, restricted to active staff accounts."""

    error_messages = {
        **AuthenticationForm.error_messages,
        "invalid_login": "Invalid username or password. Please try again.",
        "not_staff": "This account does not have staff access to LexChamber.",
    }

    def __init__(self, request=None, *args, **kwargs):
        super().__init__(request, *args, **kwargs)
        self.fields["username"].widget.attrs.update(
            {"class": "form-control", "placeholder": "Enter your username", "autofocus": True}
        )
        self.fields["password"].widget.attrs.update(
            {"class": "form-control", "placeholder": "Enter your password"}
        )

    def confirm_login_allowed(self, user):
        super().confirm_login_allowed(user)  # rejects inactive users
        if not user.is_staff:
            raise forms.ValidationError(self.error_messages["not_staff"], code="not_staff")
