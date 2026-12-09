from django import forms
from django.utils import timezone

from documents.models import ALLOWED_EXTENSIONS, Document

from .models import LegalRequirement, MeetingMode


class MultipleFileInput(forms.ClearableFileInput):
    allow_multiple_selected = True


class MultipleFileField(forms.FileField):
    """Accepts several files; each one is validated like a normal document."""

    def __init__(self, *args, **kwargs):
        kwargs.setdefault("widget", MultipleFileInput())
        super().__init__(*args, **kwargs)

    def clean(self, data, initial=None):
        single = super().clean
        if isinstance(data, (list, tuple)):
            return [single(item, initial) for item in data if item]
        return [single(data, initial)] if data else []


def styled(form):
    for field in form.fields.values():
        widget = field.widget
        if isinstance(widget, forms.Select):
            widget.attrs.setdefault("class", "form-select")
        elif not isinstance(widget, forms.CheckboxInput):
            widget.attrs.setdefault("class", "form-control")


class RequirementForm(forms.ModelForm):
    documents = MultipleFileField(
        label="Supporting documents (optional)",
        required=False,
        validators=Document._meta.get_field("file").validators,
        help_text="Up to 5 files. PDF, Word, Excel, text or images; 10 MB each. "
        "Only you, the lawyers you engage and the Super Admin can open them.",
    )

    class Meta:
        model = LegalRequirement
        fields = [
            "title",
            "category",
            "description",
            "city",
            "meeting_type",
            "preferred_date",
            "preferred_time",
            "budget",
            "additional_requirements",
        ]
        widgets = {
            "title": forms.TextInput(
                attrs={"placeholder": "e.g. Dispute over shop rent agreement"}
            ),
            "description": forms.Textarea(
                attrs={"rows": 6, "placeholder": "Explain what happened and what help you need."}
            ),
            "preferred_date": forms.DateInput(attrs={"type": "date"}),
            "preferred_time": forms.TimeInput(attrs={"type": "time"}),
            "additional_requirements": forms.Textarea(attrs={"rows": 3}),
        }

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields["category"].choices = [("", "Select a category")] + list(
            LegalRequirement.Category.choices
        )
        self.fields["meeting_type"].choices = [("", "Select a meeting type")] + list(
            MeetingMode.choices
        )
        self.fields["budget"].required = False
        self.fields["documents"].widget.attrs["accept"] = ",".join(
            f".{ext}" for ext in ALLOWED_EXTENSIONS
        )
        styled(self)

    def clean_title(self):
        return " ".join(self.cleaned_data["title"].split())

    def clean_preferred_date(self):
        day = self.cleaned_data.get("preferred_date")
        if day and day < timezone.localdate():
            raise forms.ValidationError("The preferred date cannot be in the past.")
        return day

    def clean_documents(self):
        files = self.cleaned_data.get("documents") or []
        if len(files) > 5:
            raise forms.ValidationError("You can attach at most 5 files.")
        return files


class RequirementDocumentForm(forms.Form):
    title = forms.CharField(max_length=200)
    file = forms.FileField(validators=Document._meta.get_field("file").validators)

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        styled(self)
