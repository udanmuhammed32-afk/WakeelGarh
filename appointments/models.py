import datetime

from django.conf import settings
from django.db import models
from django.db.models import F, Q
from django.urls import reverse
from django.utils import timezone

from requirements.models import MeetingMode


class Appointment(models.Model):
    """A client–lawyer consultation. NOT a court hearing (see hearings.Hearing).

    Pending, confirmed and reschedule-requested appointments reserve their time:
    no other active appointment of the same lawyer may overlap them
    (rule enforced in appointments.services, inside a database transaction).
    """

    class Status(models.TextChoices):
        PENDING = "Pending", "Pending Lawyer Response"
        CONFIRMED = "Confirmed", "Confirmed"
        RESCHEDULE_REQUESTED = "Reschedule Requested", "Reschedule Requested"
        REJECTED = "Rejected", "Rejected"
        CANCELLED = "Cancelled", "Cancelled"
        COMPLETED = "Completed", "Completed"
        EXPIRED = "Expired", "Expired (no response)"

    class Party(models.TextChoices):
        CLIENT = "client", "Client"
        LAWYER = "lawyer", "Lawyer"

    # Statuses that reserve the lawyer's time.
    ACTIVE_STATUSES = [Status.PENDING, Status.CONFIRMED, Status.RESCHEDULE_REQUESTED]
    PENDING_RESPONSE_HOURS = 48

    client = models.ForeignKey(
        "clients.Client", on_delete=models.PROTECT, related_name="appointments"
    )
    advocate = models.ForeignKey(
        "advocates.Advocate",
        on_delete=models.PROTECT,
        related_name="appointments",
        verbose_name="Lawyer",
    )
    requirement = models.ForeignKey(
        "requirements.LegalRequirement",
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="appointments",
        verbose_name="Legal Requirement",
    )
    case = models.ForeignKey(
        "cases.CaseFile",
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="appointments",
        verbose_name="Linked Case",
    )
    date = models.DateField("Date")
    start_time = models.TimeField("Start Time")
    end_time = models.TimeField("End Time")
    meeting_mode = models.CharField("Meeting Mode", max_length=30, choices=MeetingMode.choices)
    venue = models.CharField(
        "Venue / Meeting Details",
        max_length=255,
        blank=True,
        help_text="Address for in-person meetings, or how the online meeting will happen.",
    )
    message = models.TextField("Message to the Lawyer", max_length=1000, blank=True)
    status = models.CharField(
        "Status", max_length=30, choices=Status.choices, default=Status.PENDING, db_index=True
    )
    expires_at = models.DateTimeField("Request Expires", null=True, blank=True)

    # Reschedule proposal (the original time stays reserved until it is accepted).
    proposed_date = models.DateField("Proposed Date", null=True, blank=True)
    proposed_start = models.TimeField("Proposed Start", null=True, blank=True)
    proposed_end = models.TimeField("Proposed End", null=True, blank=True)
    reschedule_requested_by = models.CharField(max_length=10, choices=Party.choices, blank=True)
    status_before_reschedule = models.CharField(max_length=30, choices=Status.choices, blank=True)
    reschedule_note = models.CharField("Reschedule Note", max_length=300, blank=True)

    response_note = models.CharField("Lawyer's Note / Rejection Reason", max_length=300, blank=True)
    cancellation_reason = models.CharField("Cancellation Reason", max_length=300, blank=True)
    cancelled_by = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.SET_NULL, null=True, blank=True, related_name="+"
    )
    created_by = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.SET_NULL, null=True, blank=True, related_name="+"
    )
    responded_at = models.DateTimeField(null=True, blank=True)
    created_at = models.DateTimeField("Requested On", auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ["date", "start_time"]
        constraints = [
            models.CheckConstraint(
                condition=Q(end_time__gt=F("start_time")), name="appointment_end_after_start"
            ),
            models.CheckConstraint(
                condition=Q(proposed_date__isnull=True) | Q(proposed_end__gt=F("proposed_start")),
                name="appointment_proposed_end_after_start",
            ),
            # Database-level guard against two active bookings starting at the same
            # moment. Partial overlaps are prevented by the booking service.
            models.UniqueConstraint(
                fields=["advocate", "date", "start_time"],
                condition=Q(status__in=["Pending", "Confirmed", "Reschedule Requested"]),
                name="unique_active_appointment_start",
            ),
        ]
        indexes = [
            models.Index(fields=["advocate", "date", "status"], name="appt_advocate_date_idx"),
            models.Index(fields=["client", "status"], name="appt_client_status_idx"),
        ]

    def __str__(self):
        return f"{self.client} with {self.advocate} on {self.date:%d %b %Y} {self.start_time:%H:%M}"

    def get_absolute_url(self):
        return reverse("appointments:detail", args=[self.pk])

    # --- helpers -----------------------------------------------------------
    @staticmethod
    def aware(day, time):
        return timezone.make_aware(datetime.datetime.combine(day, time))

    @property
    def starts_at(self):
        return self.aware(self.date, self.start_time)

    @property
    def ends_at(self):
        return self.aware(self.date, self.end_time)

    @property
    def is_active(self):
        return self.status in self.ACTIVE_STATUSES

    @property
    def is_past(self):
        return self.ends_at <= timezone.now()

    @property
    def has_proposal(self):
        return self.status == self.Status.RESCHEDULE_REQUESTED and self.proposed_date is not None

    @property
    def duration_minutes(self):
        start = datetime.datetime.combine(self.date, self.start_time)
        end = datetime.datetime.combine(self.date, self.end_time)
        return int((end - start).total_seconds() // 60)
