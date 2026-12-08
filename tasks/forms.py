from django import forms

from advocates.models import Advocate
from cases.models import CaseFile
from clients.forms import BootstrapFormMixin

from .models import Task


class CaseChoiceField(forms.ModelChoiceField):
    def label_from_instance(self, obj):
        return f"{obj.case_number} — {obj.title}"


class TaskForm(BootstrapFormMixin, forms.ModelForm):
    case = CaseChoiceField(
        queryset=CaseFile.objects.none(), required=False, empty_label="No related case"
    )

    class Meta:
        model = Task
        fields = ["title", "description", "case", "advocate", "due_date", "priority", "status"]
        widgets = {
            "title": forms.TextInput(attrs={"placeholder": "e.g. File reply to notice"}),
            "description": forms.Textarea(attrs={"rows": 3, "placeholder": "Optional details"}),
            "due_date": forms.DateInput(attrs={"type": "date"}, format="%Y-%m-%d"),
        }

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields["case"].queryset = CaseFile.objects.order_by("case_number")
        self.fields["advocate"].queryset = Advocate.objects.order_by("name")
        self.fields["advocate"].empty_label = "Not assigned"

    def clean_title(self):
        return " ".join(self.cleaned_data["title"].split())
