from django import forms

from advocates.models import Advocate
from cases.models import CaseFile
from clients.forms import BootstrapFormMixin  # shared helper documented in the contract

from .models import Hearing


class CaseChoiceField(forms.ModelChoiceField):
    def label_from_instance(self, obj):
        return f"{obj.case_number} — {obj.title}"


class HearingForm(BootstrapFormMixin, forms.ModelForm):
    """Used for both Add and Edit. All rules (times, advocate, conflicts) are
    enforced by Hearing.clean(), which Django runs as part of form validation."""

    case = CaseChoiceField(queryset=CaseFile.objects.none(), empty_label="Select a case")

    class Meta:
        model = Hearing
        fields = [
            "case",
            "advocate",
            "hearing_date",
            "start_time",
            "end_time",
            "courtroom",
            "remarks",
        ]
        widgets = {
            "hearing_date": forms.DateInput(attrs={"type": "date"}, format="%Y-%m-%d"),
            "start_time": forms.TimeInput(attrs={"type": "time"}, format="%H:%M"),
            "end_time": forms.TimeInput(attrs={"type": "time"}, format="%H:%M"),
            "courtroom": forms.TextInput(
                attrs={"placeholder": "e.g. Court Room 4, Sessions Court"}
            ),
            "remarks": forms.TextInput(attrs={"placeholder": "Optional short note"}),
        }

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        # Open cases only — plus the current case when editing an existing hearing.
        cases = CaseFile.objects.exclude(status=CaseFile.Status.CLOSED)
        if self.instance.pk:
            cases = cases | CaseFile.objects.filter(pk=self.instance.case_id)
        self.fields["case"].queryset = cases.select_related("advocate").order_by("case_number")
        self.fields["advocate"].queryset = Advocate.objects.order_by("name")
        self.fields["advocate"].empty_label = "Select an advocate"
        self.fields["advocate"].help_text = "Must be the advocate assigned to the case."

    def case_advocate_map(self):
        """{case id: assigned advocate id} — used by the page to preselect the advocate."""
        return {str(c.pk): c.advocate_id for c in self.fields["case"].queryset}
