from django.db import models
from django.db.models import Q
from django.urls import reverse

from clients.validators import phone_validator


class Advocate(models.Model):
    """A lawyer working in the chamber.

    Member 3's CaseFile and Member 5's Hearing link here with ForeignKeys.
    The dashboard shows `name`, so that field name must not change.
    """

    class Specialization(models.TextChoices):
        CRIMINAL = "Criminal Law"
        CIVIL = "Civil Law"
        FAMILY = "Family Law"
        CORPORATE = "Corporate Law"
        CONSTITUTIONAL = "Constitutional Law"
        PROPERTY = "Property Law"
        TAX = "Tax Law"
        BANKING = "Banking Law"
        LABOUR = "Labour Law"
        OTHER = "Other"

    name = models.CharField("Advocate Name", max_length=150)
    phone = models.CharField("Phone Number", max_length=20, validators=[phone_validator])
    email = models.EmailField("Email Address", blank=True)
    bar_registration_number = models.CharField(
        "Bar Registration Number",
        max_length=50,
        blank=True,
        help_text="Optional. Must be unique if provided.",
    )
    specialization = models.CharField(
        "Specialization", max_length=50, choices=Specialization.choices, blank=True
    )
    address = models.TextField("Address", blank=True)
    created_at = models.DateTimeField("Registration Date", auto_now_add=True)
    updated_at = models.DateTimeField("Last Updated", auto_now=True)

    class Meta:
        ordering = ["-created_at", "-id"]  # newest first
        constraints = [
            # Bar numbers are optional, so only non-empty values must be unique.
            models.UniqueConstraint(
                fields=["bar_registration_number"],
                condition=~Q(bar_registration_number=""),
                name="unique_bar_registration_number",
            )
        ]

    def __str__(self):
        return self.name

    def get_absolute_url(self):
        return reverse("advocates:detail", args=[self.pk])
