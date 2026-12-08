from django.conf import settings
from django.core.exceptions import ValidationError
from django.db import models
from django.db.models import Q


class UserProfile(models.Model):
    """Links a non-staff login to exactly one existing Advocate or Client record.

    Roles:
    - Admin    = Django staff user (``is_staff``). Needs no profile; unchanged.
    - Advocate = profile with role "advocate" linked to an ``advocates.Advocate``.
    - Client   = profile with role "client" linked to a ``clients.Client``.

    Passwords are never stored here. Django's ``User`` keeps only a salted hash.
    """

    class Role(models.TextChoices):
        ADVOCATE = "advocate", "Advocate"
        CLIENT = "client", "Client"

    user = models.OneToOneField(
        settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="profile"
    )
    role = models.CharField("Role", max_length=20, choices=Role.choices)
    advocate = models.OneToOneField(
        "advocates.Advocate",
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="user_profile",
        verbose_name="Advocate record",
    )
    client = models.OneToOneField(
        "clients.Client",
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="user_profile",
        verbose_name="Client record",
    )
    created_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="+",
    )
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["user__username"]
        verbose_name = "user profile"
        constraints = [
            models.CheckConstraint(
                condition=~(Q(advocate__isnull=False) & Q(client__isnull=False)),
                name="profile_links_one_record",
            )
        ]

    def __str__(self):
        return f"{self.user.get_username()} ({self.get_role_display()})"

    def clean(self):
        if self.role == self.Role.ADVOCATE and (not self.advocate_id or self.client_id):
            raise ValidationError("An advocate account must be linked to one advocate record.")
        if self.role == self.Role.CLIENT and (not self.client_id or self.advocate_id):
            raise ValidationError("A client account must be linked to one client record.")

    @property
    def linked_record(self):
        return self.advocate if self.role == self.Role.ADVOCATE else self.client
