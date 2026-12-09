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
        "not_staff": "This account does not have staff access to WakeelGarh.",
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


# ---------------------------------------------------------------------------
# Public self-registration (clients and lawyers). Super Admins are never
# created here: they are made with `manage.py createsuperuser`.
# ---------------------------------------------------------------------------


class RegistrationBaseForm(forms.Form):
    """Account fields shared by client and lawyer registration."""

    full_name = forms.CharField(label="Full name", max_length=150)
    username = forms.CharField(
        max_length=150,
        validators=[UnicodeUsernameValidator()],
        help_text="Letters, digits and @ . + - _ only.",
    )
    email = forms.EmailField(label="Email")
    phone = forms.CharField(
        label="Phone number",
        max_length=20,
        validators=[Client._meta.get_field("phone").validators[0]],
        widget=forms.TextInput(attrs={"placeholder": "e.g. 0300-1234567"}),
    )
    password1 = forms.CharField(
        label="Password",
        strip=False,
        widget=forms.PasswordInput(attrs={"autocomplete": "new-password"}),
    )
    password2 = forms.CharField(
        label="Confirm password",
        strip=False,
        widget=forms.PasswordInput(attrs={"autocomplete": "new-password"}),
    )

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields["password1"].help_text = password_rules_text()
        for field in self.fields.values():
            widget = field.widget
            if isinstance(widget, forms.CheckboxInput):
                widget.attrs.setdefault("class", "form-check-input")
            elif isinstance(widget, forms.Select):
                widget.attrs.setdefault("class", "form-select")
            else:
                widget.attrs.setdefault("class", "form-control")

    def clean_full_name(self):
        return " ".join(self.cleaned_data["full_name"].split())

    def clean_username(self):
        username = self.cleaned_data["username"].strip()
        if get_user_model().objects.filter(username__iexact=username).exists():
            raise forms.ValidationError("This username is already taken.")
        return username

    def clean_email(self):
        email = self.cleaned_data["email"].strip().lower()
        if get_user_model().objects.filter(email__iexact=email).exists():
            raise forms.ValidationError("An account with this email already exists.")
        return email

    def clean(self):
        cleaned = super().clean()
        password1, password2 = cleaned.get("password1"), cleaned.get("password2")
        if password1 and password2 and password1 != password2:
            self.add_error("password2", "The two passwords do not match.")
        elif password1:
            candidate = get_user_model()(
                username=cleaned.get("username", ""),
                email=cleaned.get("email", ""),
                first_name=cleaned.get("full_name", ""),
            )
            try:
                password_validation.validate_password(password1, candidate)
            except forms.ValidationError as error:
                self.add_error("password1", error)
        return cleaned

    def create_user(self):
        data = self.cleaned_data
        return get_user_model().objects.create_user(
            username=data["username"],
            email=data["email"],
            password=data["password1"],  # stored as a salted hash only
            first_name=data["full_name"][:150],
            is_staff=False,
        )


class ClientRegistrationForm(RegistrationBaseForm):
    city = forms.CharField(max_length=80)
    address = forms.CharField(
        label="Address (optional)",
        required=False,
        widget=forms.Textarea(attrs={"rows": 2}),
    )

    @transaction.atomic
    def save(self):
        data = self.cleaned_data
        user = self.create_user()
        client = Client.objects.create(
            name=data["full_name"],
            phone=data["phone"].strip(),
            email=data["email"],
            city=" ".join(data["city"].split()),
            address=data["address"].strip(),
        )
        UserProfile.objects.create(user=user, role=UserProfile.Role.CLIENT, client=client)
        return user


class LawyerRegistrationForm(RegistrationBaseForm):
    bar_registration_number = forms.CharField(label="Bar registration number", max_length=50)
    experience_years = forms.IntegerField(
        label="Years of professional experience", min_value=0, max_value=70
    )
    specialization = forms.ChoiceField(choices=[("", "Select a specialization")])
    city = forms.CharField(label="Practice city", max_length=80)
    address = forms.CharField(label="Office address", widget=forms.Textarea(attrs={"rows": 2}))
    bio = forms.CharField(
        label="Professional introduction",
        max_length=1500,
        widget=forms.Textarea(attrs={"rows": 4}),
        help_text="A short introduction shown on your public profile once verified.",
    )
    photo = forms.FileField(
        label="Profile photograph (optional)",
        required=False,
        validators=Advocate._meta.get_field("photo").validators,
        help_text=Advocate._meta.get_field("photo").help_text,
    )
    verification_document = forms.FileField(
        label="Verification document (optional)",
        required=False,
        validators=Advocate._meta.get_field("verification_document").validators,
        help_text=Advocate._meta.get_field("verification_document").help_text,
    )

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields["specialization"].choices = [("", "Select a specialization")] + list(
            Advocate.Specialization.choices
        )
        self.fields["photo"].widget.attrs["accept"] = ".jpg,.jpeg,.png,.webp"
        self.fields["verification_document"].widget.attrs["accept"] = ".pdf,.jpg,.jpeg,.png"

    def clean_bar_registration_number(self):
        number = " ".join(self.cleaned_data["bar_registration_number"].split()).upper()
        if Advocate.objects.filter(bar_registration_number__iexact=number).exists():
            raise forms.ValidationError(
                "A lawyer with this bar registration number already exists."
            )
        return number

    @transaction.atomic
    def save(self):
        data = self.cleaned_data
        user = self.create_user()
        advocate = Advocate.objects.create(
            name=data["full_name"],
            phone=data["phone"].strip(),
            email=data["email"],
            bar_registration_number=data["bar_registration_number"],
            specialization=data["specialization"],
            experience_years=data["experience_years"],
            city=" ".join(data["city"].split()),
            address=data["address"].strip(),
            bio=data["bio"].strip(),
            photo=data.get("photo") or "",
            verification_document=data.get("verification_document") or "",
            verification_status=Advocate.Verification.PENDING,
        )
        UserProfile.objects.create(user=user, role=UserProfile.Role.ADVOCATE, advocate=advocate)
        return user
