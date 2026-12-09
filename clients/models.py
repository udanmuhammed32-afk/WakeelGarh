from django.db import models
from django.urls import reverse

from .validators import phone_validator


class Client(models.Model):
    """A person or organisation the chamber represents.

    Member 3's CaseFile links here with
    ForeignKey("clients.Client", on_delete=models.PROTECT), so a client that
    has cases cannot be deleted by accident.
    """

    name = models.CharField("Client Name", max_length=150)
    phone = models.CharField("Phone Number", max_length=20, validators=[phone_validator])
    email = models.EmailField("Email Address", blank=True)
    address = models.TextField("Address")
    city = models.CharField("City", max_length=80, blank=True)
    created_at = models.DateTimeField("Registration Date", auto_now_add=True)
    updated_at = models.DateTimeField("Last Updated", auto_now=True)

    class Meta:
        ordering = ["-created_at", "-id"]  # newest first

    def __str__(self):
        return self.name

    def get_absolute_url(self):
        return reverse("clients:detail", args=[self.pk])

    def profile_completion(self):
        """Percentage of the client profile that is filled in."""
        fields = [self.name, self.phone, self.email, self.city, self.address]
        return round(100 * sum(1 for value in fields if value) / len(fields))
