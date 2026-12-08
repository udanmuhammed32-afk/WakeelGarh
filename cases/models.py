from django.core.exceptions import ValidationError
from django.db import models
from django.db.models import Q
from django.urls import reverse
from django.utils import timezone

from .domain import build_case


class CaseFile(models.Model):
    """One legal case handled by the chamber (the central case record).

    Business rules live here (encapsulation) so every form, view, admin page
    and command applies them the same way.
    """

    class CaseType(models.TextChoices):
        CRIMINAL = "Criminal"
        CIVIL = "Civil"
        FAMILY = "Family"

    class Status(models.TextChoices):
        DRAFTING = "Drafting"
        FILED = "Filed"
        HEARING = "Hearing"
        ADJOURNED = "Adjourned"
        DECIDED = "Decided"
        CLOSED = "Closed"

    class Priority(models.TextChoices):
        NORMAL = "Normal"
        IMPORTANT = "Important"
        URGENT = "Urgent"

    STATUS_BADGES = {
        Status.DRAFTING: "text-bg-secondary",
        Status.FILED: "text-bg-primary",
        Status.HEARING: "text-bg-info",
        Status.ADJOURNED: "text-bg-warning",
        Status.DECIDED: "text-bg-success",
        Status.CLOSED: "text-bg-dark",
    }

    case_number = models.CharField(
        "Case Number",
        max_length=50,
        unique=True,
        help_text="Unique number, e.g. CR-101/2026. Stored in upper case.",
        error_messages={"unique": "A case with this case number already exists."},
    )
    title = models.CharField("Case Title", max_length=200)
    client = models.ForeignKey(
        "clients.Client",
        on_delete=models.PROTECT,  # a client with cases cannot be deleted
        related_name="cases",
        verbose_name="Client",
    )
    advocate = models.ForeignKey(
        "advocates.Advocate",
        on_delete=models.PROTECT,  # an advocate with cases cannot be deleted
        related_name="cases",
        verbose_name="Advocate",
    )
    case_type = models.CharField("Case Type", max_length=20, choices=CaseType.choices)
    court_name = models.CharField("Court Name", max_length=150)
    filing_date = models.DateField("Filing Date")
    # Default is "Filed" because a filing date is required for every case.
    status = models.CharField("Status", max_length=20, choices=Status.choices, default=Status.FILED)
    description = models.TextField("Description", blank=True)
    # Added in the feature upgrade; existing cases default to Normal.
    priority = models.CharField(
        "Priority", max_length=20, choices=Priority.choices, default=Priority.NORMAL
    )
    created_at = models.DateTimeField("Created", auto_now_add=True)
    updated_at = models.DateTimeField("Last Updated", auto_now=True)

    class Meta:
        verbose_name = "case file"
        ordering = ["-filing_date", "-created_at"]  # most recently filed first
        constraints = [
            models.CheckConstraint(
                condition=Q(case_type__in=["Criminal", "Civil", "Family"]),
                name="casefile_valid_case_type",
            ),
            models.CheckConstraint(
                condition=Q(
                    status__in=["Drafting", "Filed", "Hearing", "Adjourned", "Decided", "Closed"]
                ),
                name="casefile_valid_status",
            ),
        ]

    def __str__(self):
        return f"{self.case_number} — {self.title}"

    def get_absolute_url(self):
        return reverse("cases:detail", args=[self.pk])

    # --- validation (runs for ModelForms and admin) -----------------------
    @staticmethod
    def normalize_case_number(value):
        return " ".join(value.split()).upper()

    def clean(self):
        super().clean()
        errors = {}
        if self.case_number:
            self.case_number = self.normalize_case_number(self.case_number)
            duplicates = CaseFile.objects.filter(case_number__iexact=self.case_number)
            if self.pk:
                duplicates = duplicates.exclude(pk=self.pk)
            if duplicates.exists():
                errors["case_number"] = "A case with this case number already exists."
        if self.filing_date and self.filing_date > timezone.localdate():
            errors["filing_date"] = "Filing date cannot be in the future."
        if errors:
            raise ValidationError(errors)

    # --- status rules ------------------------------------------------------
    @property
    def is_closed(self):
        return self.status == self.Status.CLOSED

    @property
    def can_be_closed(self):
        return not self.is_closed

    def close(self):
        """Mark the case as Closed. Returns False if it was already closed."""
        if not self.can_be_closed:
            return False
        self.status = self.Status.CLOSED
        self.save(update_fields=["status", "updated_at"])
        return True

    @property
    def is_active(self):
        """Any case that is not Closed counts as active."""
        return not self.is_closed

    @property
    def status_badge_class(self):
        return self.STATUS_BADGES.get(self.status, "text-bg-secondary")

    # --- OOP bridge ----------------------------------------------------------
    def as_case_object(self):
        """Return a CriminalCase / CivilCase / BaseCase wrapping this record."""
        return build_case(self)
