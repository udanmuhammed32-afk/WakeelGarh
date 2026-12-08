from django.conf import settings
from django.db import models


class ClientUpdate(models.Model):
    """A short message the chamber deliberately shares with a case's client.

    Internal notes (notes.CaseNote) are never shown to clients; only these
    updates and documents marked "Share with client" appear in the client portal.
    """

    case = models.ForeignKey(
        "cases.CaseFile", on_delete=models.CASCADE, related_name="client_updates"
    )
    title = models.CharField("Title", max_length=150)
    message = models.TextField("Message", max_length=1000)
    created_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="+",
    )
    created_at = models.DateTimeField("Shared on", auto_now_add=True)

    class Meta:
        ordering = ["-created_at", "-id"]
        verbose_name = "client update"

    def __str__(self):
        return f"{self.case.case_number}: {self.title}"
