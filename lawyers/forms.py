from django import forms
from django.utils import timezone

from advocates.models import Advocate

from .models import TimeOff, WeeklySchedule


def styled(form):
    for field in form.fields.values():
        widget = field.widget
        if isinstance(widget, forms.CheckboxInput):
            widget.attrs.setdefault("class", "form-check-input")
        elif isinstance(widget, forms.Select):
            widget.attrs.setdefault("class", "form-select")
        else:
            widget.attrs.setdefault("class", "form-control")


class DaySchedule(forms.Form):
    """One weekday row of the weekly working-hours form."""

    working = forms.BooleanField(required=False)
    start_time = forms.TimeField(required=False, widget=forms.TimeInput(attrs={"type": "time"}))
    end_time = forms.TimeField(required=False, widget=forms.TimeInput(attrs={"type": "time"}))
    break_start = forms.TimeField(required=False, widget=forms.TimeInput(attrs={"type": "time"}))
    break_end = forms.TimeField(required=False, widget=forms.TimeInput(attrs={"type": "time"}))

    def __init__(self, *args, weekday, **kwargs):
        super().__init__(*args, **kwargs)
        self.weekday = weekday
        self.day_name = WeeklySchedule.Weekday(weekday).label
        styled(self)

    def clean(self):
        cleaned = super().clean()
        if not cleaned.get("working"):
            return cleaned
        start, end = cleaned.get("start_time"), cleaned.get("end_time")
        b_start, b_end = cleaned.get("break_start"), cleaned.get("break_end")
        if not start or not end:
            raise forms.ValidationError(f"{self.day_name}: enter working hours.")
        if end <= start:
            raise forms.ValidationError(f"{self.day_name}: the day must end after it starts.")
        if bool(b_start) != bool(b_end):
            raise forms.ValidationError(f"{self.day_name}: give both break times or neither.")
        if b_start and (b_end <= b_start or b_start < start or b_end > end):
            raise forms.ValidationError(f"{self.day_name}: the break must be inside working hours.")
        return cleaned


class AppointmentSettingsForm(forms.ModelForm):
    class Meta:
        model = Advocate
        fields = ["appointment_minutes", "accepting_appointments"]

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        styled(self)


class TimeOffForm(forms.ModelForm):
    class Meta:
        model = TimeOff
        fields = ["date", "start_time", "end_time", "reason"]
        widgets = {
            "date": forms.DateInput(attrs={"type": "date"}),
            "start_time": forms.TimeInput(attrs={"type": "time"}),
            "end_time": forms.TimeInput(attrs={"type": "time"}),
        }
        help_texts = {"start_time": "Leave both times empty to block the whole day."}

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        styled(self)

    def clean_date(self):
        day = self.cleaned_data["date"]
        if day < timezone.localdate():
            raise forms.ValidationError("Choose today or a future date.")
        return day


class LawyerProfileForm(forms.ModelForm):
    """A lawyer edits their own profile."""

    class Meta:
        model = Advocate
        fields = [
            "name",
            "phone",
            "email",
            "bar_registration_number",
            "specialization",
            "experience_years",
            "city",
            "address",
            "bio",
            "photo",
            "verification_document",
        ]
        labels = {"address": "Office Address", "name": "Full Name"}
        widgets = {
            "address": forms.Textarea(attrs={"rows": 2}),
            "bio": forms.Textarea(attrs={"rows": 4}),
        }

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        for name in ("bar_registration_number", "specialization", "experience_years", "city"):
            self.fields[name].required = True
        if self.instance.is_verified:
            # Changing the verified bar number would need a new verification.
            self.fields["bar_registration_number"].disabled = True
            self.fields[
                "bar_registration_number"
            ].help_text = "Verified. Contact the Super Admin to change it."
        styled(self)
        for name in ("photo", "verification_document"):
            self.fields[name].widget.attrs["class"] = "form-control"

    def clean_name(self):
        return " ".join(self.cleaned_data["name"].split())

    def clean_bar_registration_number(self):
        number = " ".join((self.cleaned_data["bar_registration_number"] or "").split()).upper()
        duplicates = Advocate.objects.filter(bar_registration_number__iexact=number).exclude(
            pk=self.instance.pk
        )
        if number and duplicates.exists():
            raise forms.ValidationError(
                "A lawyer with this bar registration number already exists."
            )
        return number


class VerificationDecisionForm(forms.Form):
    decision = forms.ChoiceField(choices=[("verify", "Verify"), ("reject", "Reject")])
    note = forms.CharField(max_length=300, required=False)

    def clean(self):
        cleaned = super().clean()
        if cleaned.get("decision") == "reject" and not cleaned.get("note", "").strip():
            raise forms.ValidationError("Please give a reason for rejecting the verification.")
        return cleaned
