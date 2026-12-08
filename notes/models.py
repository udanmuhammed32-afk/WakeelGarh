from django.conf import settings
from django.db import models


class CaseNote(models.Model):
    """An internal chamber note on a case. Visible to staff only; never shown to clients."""

    case = models.ForeignKey(
        "cases.CaseFile",
        on_delete=models.CASCADE,  # notes belong to their case
        related_name="notes",
        verbose_name="Case",
    )
    author = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="case_notes",
        verbose_name="Author",
    )
    body = models.TextField("Note", max_length=2000)
    created_at = models.DateTimeField("Created", auto_now_add=True)
    updated_at = models.DateTimeField("Last Edited", auto_now=True)

    class Meta:
        ordering = ["-created_at", "-id"]
        verbose_name = "internal case note"

    def __str__(self):
        return f"Note on {self.case.case_number} by {self.author or 'unknown'}"

    def get_absolute_url(self):
        return self.case.get_absolute_url() + "#case-notes"

    def can_edit(self, user):
        """Authors edit and delete their own notes; superusers may manage any note."""
        return user.is_superuser or (self.author_id is not None and self.author_id == user.pk)

    @property
    def was_edited(self):
        return (self.updated_at - self.created_at).total_seconds() > 1
