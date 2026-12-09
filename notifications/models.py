from django.conf import settings
from django.contrib.contenttypes.fields import GenericForeignKey
from django.contrib.contenttypes.models import ContentType
from django.db import models


class Notification(models.Model):
    """A message for one user, stored in the database so it survives logout/login.

    Keep `title` and `message` free of confidential details: they appear in the
    notification bell. The linked page (`url`) applies its own access checks.
    """

    class Event(models.TextChoices):
        CLIENT_REGISTERED = "client_registered", "New client registration"
        LAWYER_REGISTERED = "lawyer_registered", "New lawyer registration"
        LAWYER_VERIFICATION = "lawyer_verification", "Lawyer verification result"
        REQUIREMENT_SUBMITTED = "requirement_submitted", "New legal requirement"
        APPOINTMENT_REQUESTED = "appointment_requested", "New appointment request"
        APPOINTMENT_ACCEPTED = "appointment_accepted", "Appointment accepted"
        APPOINTMENT_REJECTED = "appointment_rejected", "Appointment rejected"
        RESCHEDULE_REQUESTED = "reschedule_requested", "Reschedule request"
        RESCHEDULE_RESPONSE = "reschedule_response", "Reschedule response"
        APPOINTMENT_CANCELLED = "appointment_cancelled", "Appointment cancelled"
        APPOINTMENT_COMPLETED = "appointment_completed", "Appointment completed"
        MESSAGE_RECEIVED = "message_received", "New message"
        CASE_UPDATED = "case_updated", "Case update"
        ACCOUNT = "account", "Account"

    ICONS = {
        "client_registered": "bi-person-plus",
        "lawyer_registered": "bi-person-badge",
        "lawyer_verification": "bi-patch-check",
        "requirement_submitted": "bi-file-earmark-text",
        "appointment_requested": "bi-calendar-plus",
        "appointment_accepted": "bi-calendar-check",
        "appointment_rejected": "bi-calendar-x",
        "reschedule_requested": "bi-calendar2-week",
        "reschedule_response": "bi-calendar2-check",
        "appointment_cancelled": "bi-calendar-minus",
        "appointment_completed": "bi-check2-circle",
        "message_received": "bi-chat-left-text",
        "case_updated": "bi-briefcase",
        "account": "bi-person-gear",
    }

    recipient = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="notifications"
    )
    event = models.CharField("Event", max_length=40, choices=Event.choices)
    title = models.CharField("Title", max_length=150)
    message = models.CharField("Message", max_length=300, blank=True)
    url = models.CharField("Link", max_length=300, blank=True)
    content_type = models.ForeignKey(
        ContentType, on_delete=models.SET_NULL, null=True, blank=True, related_name="+"
    )
    object_id = models.PositiveBigIntegerField(null=True, blank=True)
    related_object = GenericForeignKey("content_type", "object_id")
    is_read = models.BooleanField("Read", default=False)
    read_at = models.DateTimeField(null=True, blank=True)
    created_at = models.DateTimeField(auto_now_add=True, db_index=True)

    class Meta:
        ordering = ["-created_at", "-id"]
        indexes = [models.Index(fields=["recipient", "is_read"], name="notif_recipient_read_idx")]

    def __str__(self):
        return f"{self.recipient} · {self.title}"

    @property
    def icon(self):
        return self.ICONS.get(self.event, "bi-bell")
