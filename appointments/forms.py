import datetime

from django import forms
from django.utils import timezone

from cases.models import CaseFile
from requirements.models import LegalRequirement, MeetingMode


def styled(form):
    for field in form.fields.values():
        widget = field.widget
        if isinstance(widget, forms.Select):
            widget.attrs.setdefault("class", "form-select")
        else:
            widget.attrs.setdefault("class", "form-control")


class TimeRangeMixin:
    def clean(self):
        cleaned = super().clean()
        day, start, end = cleaned.get("date"), cleaned.get("start_time"), cleaned.get("end_time")
        if start and end and end <= start:
            self.add_error("end_time", "The end time must be later than the start time.")
        if day and day < timezone.localdate():
            self.add_error("date", "You cannot book an appointment in the past.")
        return cleaned


class BookingForm(TimeRangeMixin, forms.Form):
    requirement = forms.ModelChoiceField(
        queryset=LegalRequirement.objects.none(),
        required=False,
        label="Legal requirement",
        empty_label="No specific requirement (general consultation)",
    )
    date = forms.DateField(widget=forms.DateInput(attrs={"type": "date", "data-wg-field": "date"}))
    start_time = forms.TimeField(
        widget=forms.TimeInput(attrs={"type": "time", "data-wg-field": "start"})
    )
    end_time = forms.TimeField(
        widget=forms.TimeInput(attrs={"type": "time", "data-wg-field": "end"})
    )
    meeting_mode = forms.ChoiceField(label="Meeting venue / mode", choices=MeetingMode.choices)
    venue = forms.CharField(
        label="Venue address or meeting details",
        max_length=255,
        required=False,
        help_text="Required for meetings at your location or another agreed place.",
    )
    message = forms.CharField(
        label="Message to the lawyer (optional)",
        max_length=1000,
        required=False,
        widget=forms.Textarea(attrs={"rows": 3}),
    )

    def __init__(self, *args, client, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields["requirement"].queryset = LegalRequirement.objects.filter(
            client=client, status__in=LegalRequirement.OPEN_STATUSES
        )
        self.fields["requirement"].label_from_instance = lambda r: f"{r.reference} — {r.title}"
        self.fields["date"].widget.attrs["min"] = timezone.localdate().isoformat()
        styled(self)

    def clean(self):
        cleaned = super().clean()
        mode = cleaned.get("meeting_mode")
        if (
            mode in (MeetingMode.CLIENT_LOCATION, MeetingMode.OTHER)
            and not cleaned.get("venue", "").strip()
        ):
            self.add_error("venue", "Please give the meeting address.")
        return cleaned


class RescheduleForm(TimeRangeMixin, forms.Form):
    date = forms.DateField(widget=forms.DateInput(attrs={"type": "date", "data-wg-field": "date"}))
    start_time = forms.TimeField(
        widget=forms.TimeInput(attrs={"type": "time", "data-wg-field": "start"})
    )
    end_time = forms.TimeField(
        widget=forms.TimeInput(attrs={"type": "time", "data-wg-field": "end"})
    )
    note = forms.CharField(label="Note (optional)", max_length=300, required=False)

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        styled(self)


class CaseFromAppointmentForm(forms.ModelForm):
    """Lawyer opens a formal case file for a client they consulted."""

    class Meta:
        model = CaseFile
        fields = [
            "case_number",
            "title",
            "case_type",
            "court_name",
            "filing_date",
            "status",
            "priority",
            "description",
        ]
        widgets = {
            "filing_date": forms.DateInput(attrs={"type": "date"}),
            "description": forms.Textarea(attrs={"rows": 3}),
        }
        help_texts = {
            "court_name": "Write “Not yet filed” if the matter is not in court yet.",
            "description": "Internal summary. Not shown to the client.",
        }

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields["filing_date"].initial = timezone.localdate()
        self.fields["status"].initial = CaseFile.Status.DRAFTING
        styled(self)

    def clean_case_number(self):
        return CaseFile.normalize_case_number(self.cleaned_data["case_number"])


def default_end(start, minutes):
    if start is None:
        return None
    moment = datetime.datetime.combine(datetime.date.today(), start) + datetime.timedelta(
        minutes=minutes
    )
    return moment.time()
