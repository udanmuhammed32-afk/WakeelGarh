from django import forms

from advocates.models import Advocate
from clients.forms import BootstrapFormMixin  # shared helper documented in the contract
from clients.models import Client

from .models import CaseFile


class CaseFileForm(BootstrapFormMixin, forms.ModelForm):
    """Used for both Add Case and Edit Case, so both share the same rules.

    Validation rules themselves (unique case number, no future filing date)
    live in CaseFile.clean().
    """

    class Meta:
        model = CaseFile
        fields = [
            "case_number",
            "title",
            "client",
            "advocate",
            "case_type",
            "court_name",
            "filing_date",
            "description",
            "status",
        ]
        widgets = {
            "case_number": forms.TextInput(attrs={"placeholder": "e.g. CR-101/2026"}),
            "title": forms.TextInput(attrs={"placeholder": "e.g. State vs Ahmed Raza"}),
            "court_name": forms.TextInput(attrs={"placeholder": "e.g. Sessions Court Lahore"}),
            "filing_date": forms.DateInput(attrs={"type": "date"}, format="%Y-%m-%d"),
            "description": forms.Textarea(attrs={"rows": 4, "placeholder": "Optional"}),
        }

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields["client"].queryset = Client.objects.order_by("name")
        self.fields["advocate"].queryset = Advocate.objects.order_by("name")
        self.fields["client"].empty_label = "Select a client"
        self.fields["advocate"].empty_label = "Select an advocate"
        self.fields["case_type"].choices = [("", "Select a case type")] + list(
            CaseFile.CaseType.choices
        )

    def clean_title(self):
        return " ".join(self.cleaned_data["title"].split())
