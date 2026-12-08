from django import forms

from cases.models import CaseFile
from clients.forms import BootstrapFormMixin

from .models import ALLOWED_EXTENSIONS, Document


class CaseChoiceField(forms.ModelChoiceField):
    def label_from_instance(self, obj):
        return f"{obj.case_number} — {obj.title}"


class DocumentForm(BootstrapFormMixin, forms.ModelForm):
    case = CaseChoiceField(queryset=CaseFile.objects.none(), empty_label="Select a case")

    class Meta:
        model = Document
        fields = ["case", "title", "category", "file", "remarks", "shared_with_client"]
        widgets = {
            "title": forms.TextInput(attrs={"placeholder": "e.g. Plaint filed on 10 Jan 2026"}),
            "remarks": forms.TextInput(attrs={"placeholder": "Optional short note"}),
        }

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields["case"].queryset = CaseFile.objects.order_by("case_number")
        self.fields["category"].choices = [("", "Select a category")] + list(
            Document.Category.choices
        )
        self.fields["shared_with_client"].widget.attrs["class"] = "form-check-input"
        self.fields["file"].widget.attrs["accept"] = ",".join(
            f".{ext}" for ext in ALLOWED_EXTENSIONS
        )

    def clean_title(self):
        return " ".join(self.cleaned_data["title"].split())
