from django import forms
from django.contrib.auth import get_user_model, password_validation
from django.contrib.auth.forms import AuthenticationForm, PasswordChangeForm, SetPasswordForm
from django.contrib.auth.validators import UnicodeUsernameValidator
from django.db import transaction

from advocates.models import Advocate
from clients.models import Client

from .models import UserProfile
from .permissions import get_user_role


class StaffAuthenticationForm(AuthenticationForm):
    """Django's login form, shared by all three roles.

    Allowed: active staff (Admin), and active advocate/client accounts that are
    linked to their record. Everyone else is refused with the same message.
    """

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
        if get_user_role(user) is None:
            raise forms.ValidationError(self.error_messages["not_staff"], code="not_staff")


def password_rules_text():
    """Password rules as plain text (the shared form template escapes HTML)."""
    return " ".join(password_validation.password_validators_help_texts())


class StyledPasswordFormMixin:
    """Bootstrap classes for Django's password forms."""

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        for name, field in self.fields.items():
            field.widget.attrs.setdefault("class", "form-control")
            if name == "new_password1":
                field.help_text = password_rules_text()


class LexPasswordChangeForm(StyledPasswordFormMixin, PasswordChangeForm):
    """A user changes their own password (old password required)."""


class AdminSetPasswordForm(StyledPasswordFormMixin, SetPasswordForm):
    """An Admin sets a new password for an advocate/client account."""


class PortalAccountForm(forms.Form):
    """Admin creates a login for an existing Advocate or Client record."""

    username = forms.CharField(
        max_length=150,
        validators=[UnicodeUsernameValidator()],
        help_text="Letters, digits and @ . + - _ only.",
    )
    email = forms.EmailField(label="Email (optional)", required=False)
    record = forms.ModelChoiceField(queryset=Advocate.objects.none())
    password1 = forms.CharField(
        label="Initial password",
        strip=False,
        widget=forms.PasswordInput(attrs={"autocomplete": "new-password"}),
    )
    password2 = forms.CharField(
        label="Confirm password",
        strip=False,
        widget=forms.PasswordInput(attrs={"autocomplete": "new-password"}),
    )

    def __init__(self, *args, role, **kwargs):
        super().__init__(*args, **kwargs)
        self.role = role
        if role == UserProfile.Role.ADVOCATE:
            queryset = Advocate.objects.filter(user_profile__isnull=True).order_by("name")
            label, empty = "Advocate record", "Select an advocate without a login"
        else:
            queryset = Client.objects.filter(user_profile__isnull=True).order_by("name")
            label, empty = "Client record", "Select a client without a login"
        self.fields["password1"].help_text = password_rules_text()
        self.fields["record"].queryset = queryset
        self.fields["record"].label = label
        self.fields["record"].empty_label = empty
        for name, field in self.fields.items():
            css = "form-select" if name == "record" else "form-control"
            field.widget.attrs.setdefault("class", css)

    def clean_username(self):
        username = self.cleaned_data["username"].strip()
        if get_user_model().objects.filter(username__iexact=username).exists():
            raise forms.ValidationError("This username is already taken.")
        return username

    def clean(self):
        cleaned = super().clean()
        password1, password2 = cleaned.get("password1"), cleaned.get("password2")
        if password1 and password2 and password1 != password2:
            self.add_error("password2", "The two passwords do not match.")
        elif password1:
            candidate = get_user_model()(
                username=cleaned.get("username", ""), email=cleaned.get("email", "")
            )
            try:
                password_validation.validate_password(password1, candidate)
            except forms.ValidationError as error:
                self.add_error("password1", error)
        return cleaned

    @transaction.atomic
    def save(self, created_by):
        data = self.cleaned_data
        user = get_user_model().objects.create_user(
            username=data["username"],
            email=data["email"],
            password=data["password1"],  # stored as a salted hash only
            is_staff=False,
        )
        link = {"advocate" if self.role == UserProfile.Role.ADVOCATE else "client": data["record"]}
        return UserProfile.objects.create(user=user, role=self.role, created_by=created_by, **link)
