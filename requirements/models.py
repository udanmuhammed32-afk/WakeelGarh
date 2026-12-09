from django.db import models
from django.urls import reverse
from django.utils import timezone


class MeetingMode(models.TextChoices):
    """Shared by legal requirements (preference) and appointments (actual mode)."""

    LAWYER_OFFICE = "Lawyer Office", "At the lawyer's office"
    CLIENT_LOCATION = "Client Location", "At the client's location"
    ONLINE = "Online Meeting", "Online meeting"
    OTHER = "Other", "Other mutually agreed location"


class LegalRequirement(models.Model):
    """What legal help a client needs, described before choosing a lawyer.

    WakeelGarh never assigns legal sections or gives advice from this text;
    it only helps the client find and brief a lawyer.
    """

    class Category(models.TextChoices):
        CRIMINAL = "Criminal Law"
        CIVIL = "Civil Law"
        FAMILY = "Family Law"
        PROPERTY = "Property Law"
        CONTRACT = "Contract Law"
        CORPORATE = "Corporate Law"
        EMPLOYMENT = "Employment Law"
        OTHER = "Other"

    class Status(models.TextChoices):
        SUBMITTED = "Submitted"
        LAWYER_SELECTED = "Lawyer Selected"
        APPOINTMENT_PENDING = "Appointment Pending"
        IN_PROGRESS = "In Progress"
        RESOLVED = "Resolved"
        CANCELLED = "Cancelled"

    class Budget(models.TextChoices):
        UNDER_25K = "Under PKR 25,000"
        FROM_25K = "PKR 25,000 – 50,000"
        FROM_50K = "PKR 50,000 – 100,000"
        FROM_100K = "PKR 100,000 – 250,000"
        ABOVE_250K = "Above PKR 250,000"
        DISCUSS = "To be discussed"

    OPEN_STATUSES = [
        Status.SUBMITTED,
        Status.LAWYER_SELECTED,
        Status.APPOINTMENT_PENDING,
        Status.IN_PROGRESS,
    ]

    reference = models.CharField("Reference No.", max_length=20, unique=True, blank=True, null=True)
    client = models.ForeignKey(
        "clients.Client", on_delete=models.PROTECT, related_name="requirements"
    )
    title = models.CharField("Requirement Title", max_length=200)
    category = models.CharField("Legal Category", max_length=30, choices=Category.choices)
    description = models.TextField("Detailed Description", max_length=5000)
    city = models.CharField("City", max_length=80)
    meeting_type = models.CharField(
        "Preferred Meeting Type", max_length=30, choices=MeetingMode.choices
    )
    preferred_date = models.DateField("Preferred Date", null=True, blank=True)
    preferred_time = models.TimeField("Preferred Time", null=True, blank=True)
    budget = models.CharField("Budget Range", max_length=40, choices=Budget.choices, blank=True)
    additional_requirements = models.TextField(
        "Additional Requirements", max_length=2000, blank=True
    )
    status = models.CharField(
        "Status", max_length=30, choices=Status.choices, default=Status.SUBMITTED, db_index=True
    )
    selected_advocate = models.ForeignKey(
        "advocates.Advocate",
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="selected_requirements",
        verbose_name="Selected Lawyer",
    )
    case = models.ForeignKey(
        "cases.CaseFile",
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="requirements",
        verbose_name="Linked Case",
    )
    created_at = models.DateTimeField("Submitted On", auto_now_add=True)
    updated_at = models.DateTimeField("Last Updated", auto_now=True)

    class Meta:
        ordering = ["-created_at", "-id"]
        indexes = [models.Index(fields=["client", "status"], name="requirement_client_status_idx")]

    def __str__(self):
        return f"{self.reference or 'New'} — {self.title}"

    def save(self, *args, **kwargs):
        super().save(*args, **kwargs)
        if not self.reference:
            # Unique, readable reference based on the database id, e.g. WG-2026-00042.
            year = (self.created_at or timezone.now()).year
            self.reference = f"WG-{year}-{self.pk:05d}"
            LegalRequirement.objects.filter(pk=self.pk).update(reference=self.reference)

    def get_absolute_url(self):
        return reverse("requirements:detail", args=[self.pk])

    @property
    def is_open(self):
        return self.status in self.OPEN_STATUSES
