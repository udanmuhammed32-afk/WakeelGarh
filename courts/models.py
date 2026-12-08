from django.apps import apps
from django.core.exceptions import ValidationError
from django.db import models
from django.urls import reverse


class Court(models.Model):
    """A court in the chamber's directory (reference information only).

    CaseFile keeps its own `court_name` text field (Member 3). The case form
    suggests names from this directory, and a court's page lists the cases
    whose court name matches, so existing cases keep working unchanged.
    """

    class CourtType(models.TextChoices):
        SUPREME = "Supreme Court"
        FEDERAL_SHARIAT = "Federal Shariat Court"
        HIGH = "High Court"
        DISTRICT_SESSIONS = "District & Sessions Court"
        CIVIL = "Civil Court"
        FAMILY = "Family Court"
        BANKING = "Banking Court"
        ANTI_TERRORISM = "Anti-Terrorism Court"
        TRIBUNAL = "Special Court / Tribunal"
        OTHER = "Other"

    name = models.CharField("Court Name", max_length=150, unique=True)
    court_type = models.CharField("Court Type", max_length=40, choices=CourtType.choices)
    city = models.CharField("City", max_length=80)
    address = models.TextField("Address", blank=True)
    description = models.TextField("Description", blank=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ["name"]

    def __str__(self):
        return self.name

    def get_absolute_url(self):
        return reverse("courts:detail", args=[self.pk])

    def clean(self):
        super().clean()
        self.name = " ".join((self.name or "").split())
        self.city = " ".join((self.city or "").split())
        duplicates = Court.objects.filter(name__iexact=self.name)
        if self.pk:
            duplicates = duplicates.exclude(pk=self.pk)
        if self.name and duplicates.exists():
            raise ValidationError({"name": "A court with this name already exists."})

    def related_cases(self):
        """Cases whose court name matches this court (case-insensitive)."""
        case_model = apps.get_model("cases", "CaseFile")
        return case_model.objects.filter(court_name__iexact=self.name).select_related("client")
