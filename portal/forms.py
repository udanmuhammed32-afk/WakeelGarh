from django import forms
from django.contrib.auth import get_user_model

from cases.models import CaseFile
from clients.models import Client
from documents.models import ALLOWED_EXTENSIONS, Document

from .models import ClientUpdate


class ClientUpdateForm(forms.ModelForm):
    class Meta:
        model = ClientUpdate
        fields = ["title", "message"]
        widgets = {
            "title": forms.TextInput(
                attrs={"class": "form-control", "placeholder": "e.g. Next hearing confirmed"}
            ),
            "message": forms.Textarea(
                attrs={
                    "class": "form-control",
                    "rows": 3,
                    "maxlength": 1000,
                    "placeholder": "Message the client will see in their portal",
                }
            ),
        }

    def clean_title(self):
        return " ".join(self.cleaned_data["title"].split())


class ClientProfileForm(forms.ModelForm):
    """A client edits their own contact details (name, phone, email, city, address)."""

    class Meta:
        model = Client
        fields = ["name", "phone", "email", "city", "address"]
        labels = {"name": "Full name"}
        widgets = {"address": forms.Textarea(attrs={"rows": 2})}

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        for field in self.fields.values():
            field.widget.attrs.setdefault("class", "form-control")
        self.fields["email"].required = True

    def clean_email(self):
        email = self.cleaned_data["email"].strip()
        user = getattr(getattr(self.instance, "user_profile", None), "user", None)
        others = get_user_model().objects.filter(email__iexact=email)
        if user is not None:
            others = others.exclude(pk=user.pk)
        if others.exists():
            raise forms.ValidationError("Another account already uses this email.")
        return email


class CaseNoteForm(forms.Form):
    body = forms.CharField(
        label="Internal note",
        max_length=2000,
        widget=forms.Textarea(attrs={"rows": 3, "class": "form-control"}),
    )


class CaseStatusForm(forms.Form):
    status = forms.ChoiceField(
        choices=CaseFile.Status.choices, widget=forms.Select(attrs={"class": "form-select"})
    )
    message = forms.CharField(
        label="Update for the client (optional)",
        max_length=1000,
        required=False,
        widget=forms.Textarea(attrs={"rows": 2, "class": "form-control"}),
    )


class AdvocateDocumentForm(forms.ModelForm):
    class Meta:
        model = Document
        fields = ["title", "category", "file", "remarks", "shared_with_client"]
        labels = {"shared_with_client": "Share with the client (otherwise internal)"}

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        for name, field in self.fields.items():
            css = "form-check-input" if name == "shared_with_client" else "form-control"
            if name == "category":
                css = "form-select"
            field.widget.attrs.setdefault("class", css)
        self.fields["file"].widget.attrs["accept"] = ",".join(
            f".{ext}" for ext in ALLOWED_EXTENSIONS
        )
