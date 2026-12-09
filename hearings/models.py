from django.core.exceptions import ValidationError
from django.db import models
from django.db.models import F, Q
from django.urls import reverse
from django.utils import timezone


class Hearing(models.Model):
    """One court hearing of a case, attended by an advocate.

    Rules (checked in clean(), so forms and the admin both enforce them):
    - end time must be later than start time;
    - the advocate must be the advocate assigned to the case;
    - new hearings cannot be scheduled for a closed case;
    - the advocate must not already have an overlapping hearing (ConflictDetector).
    """

    class Status(models.TextChoices):
        SCHEDULED = "Scheduled"
        COMPLETED = "Completed"
        ADJOURNED = "Adjourned"

    case = models.ForeignKey(
        "cases.CaseFile",
        on_delete=models.PROTECT,  # a case with hearings cannot be deleted by accident
        related_name="hearings",
        verbose_name="Case",
    )
    advocate = models.ForeignKey(
        "advocates.Advocate",
        on_delete=models.PROTECT,
        related_name="hearings",
        verbose_name="Advocate",
    )
    hearing_date = models.DateField("Hearing Date")
    start_time = models.TimeField("Start Time")
    end_time = models.TimeField("End Time")
    courtroom = models.CharField(
        "Courtroom", max_length=150, blank=True, help_text="Optional court or courtroom."
    )
    remarks = models.CharField("Remarks", max_length=255, blank=True)
    # Outcome, recorded with the "Mark Completed / Adjourned" buttons (not part of the form).
    status = models.CharField(
        "Status", max_length=20, choices=Status.choices, default=Status.SCHEDULED
    )
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ["hearing_date", "start_time"]
        constraints = [
            models.CheckConstraint(
                condition=Q(end_time__gt=F("start_time")),
                name="hearing_end_after_start",
                violation_error_message="End time must be later than start time.",
            )
        ]

    def __str__(self):
        return (
            f"{self.case.case_number} — {self.hearing_date:%d %b %Y} "
            f"{self.start_time:%H:%M}-{self.end_time:%H:%M}"
        )

    def get_absolute_url(self):
        return self.case.get_absolute_url()

    def get_detail_url(self):
        return reverse("hearings:detail", args=[self.pk])

    @property
    def timing(self):
        """'past', 'today' or 'upcoming' — used for calendar colours."""
        today = timezone.localdate()
        if self.hearing_date < today:
            return "past"
        return "today" if self.hearing_date == today else "upcoming"

    def clean(self):
        super().clean()
        errors = {}

        if self.start_time and self.end_time and self.end_time <= self.start_time:
            errors["end_time"] = "End time must be later than start time."

        if self.case_id:
            if self.advocate_id and self.advocate_id != self.case.advocate_id:
                errors["advocate"] = (
                    f"Case {self.case.case_number} is assigned to {self.case.advocate}. "
                    "Choose that advocate, or change the case's advocate first."
                )
            if self.pk is None and self.case.is_closed:
                errors["case"] = (
                    f"Case {self.case.case_number} is closed; hearings cannot be added."
                )

        if errors:
            raise ValidationError(errors)

        # Only check for double-booking once the basic fields are valid.
        if self.advocate_id and self.hearing_date and self.start_time and self.end_time:
            from .services import ConflictDetector  # local import avoids a circular import

            conflicts = ConflictDetector.check_overlap(
                self.advocate,
                self.hearing_date,
                self.start_time,
                self.end_time,
                exclude_hearing_id=self.pk,
            )
            if conflicts:
                details = "; ".join(ConflictDetector.describe(h) for h in conflicts)
                raise ValidationError(
                    f"{self.advocate} already has a hearing during this time: {details}.",
                    code=ConflictDetector.ERROR_CODE,
                )
            # WakeelGarh: a lawyer cannot be in court during a reserved client consultation.
            from django.apps import apps

            appointment_model = apps.get_model("appointments", "Appointment")
            clash = (
                appointment_model.objects.filter(
                    advocate_id=self.advocate_id,
                    date=self.hearing_date,
                    status__in=appointment_model.ACTIVE_STATUSES,
                    start_time__lt=self.end_time,
                    end_time__gt=self.start_time,
                )
                .order_by("start_time")
                .first()
            )
            if clash:
                raise ValidationError(
                    f"{self.advocate} has a client consultation from "
                    f"{clash.start_time:%H:%M} to {clash.end_time:%H:%M} on this date. "
                    "Reschedule or cancel it first.",
                    code="appointment_conflict",
                )
