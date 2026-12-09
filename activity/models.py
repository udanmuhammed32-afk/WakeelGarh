from django.conf import settings
from django.contrib.contenttypes.fields import GenericForeignKey
from django.contrib.contenttypes.models import ContentType
from django.db import models


class ActivityLog(models.Model):
    """One important action performed by a user (staff, lawyer or client).

    Entries are only ever created by real actions (see activity.services.log_activity);
    no historical activity is invented for records that existed before this log.
    """

    class Action(models.TextChoices):
        CLIENT_ADDED = "client_added", "Client added"
        ADVOCATE_ADDED = "advocate_added", "Advocate added"
        CASE_REGISTERED = "case_registered", "Case registered"
        CASE_UPDATED = "case_updated", "Case updated"
        CASE_STATUS_CHANGED = "case_status_changed", "Case status changed"
        CASE_CLOSED = "case_closed", "Case closed"
        HEARING_SCHEDULED = "hearing_scheduled", "Hearing scheduled"
        HEARING_COMPLETED = "hearing_completed", "Hearing completed"
        HEARING_ADJOURNED = "hearing_adjourned", "Hearing adjourned"
        DOCUMENT_UPLOADED = "document_uploaded", "Document uploaded"
        TASK_COMPLETED = "task_completed", "Task completed"
        # WakeelGarh platform events
        CLIENT_REGISTERED = "client_registered", "Client registered"
        LAWYER_REGISTERED = "lawyer_registered", "Lawyer registered"
        LAWYER_VERIFIED = "lawyer_verified", "Lawyer verified"
        LAWYER_REJECTED = "lawyer_rejected", "Lawyer verification rejected"
        ACCOUNT_STATUS = "account_status", "Account activated/suspended"
        REQUIREMENT_SUBMITTED = "requirement_submitted", "Legal requirement submitted"
        APPOINTMENT_REQUESTED = "appointment_requested", "Appointment requested"
        APPOINTMENT_CONFIRMED = "appointment_confirmed", "Appointment confirmed"
        APPOINTMENT_REJECTED = "appointment_rejected", "Appointment rejected"
        APPOINTMENT_CANCELLED = "appointment_cancelled", "Appointment cancelled"
        APPOINTMENT_RESCHEDULED = "appointment_rescheduled", "Appointment rescheduled"
        APPOINTMENT_COMPLETED = "appointment_completed", "Appointment completed"

    user = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="activities",
        verbose_name="User",
    )
    action = models.CharField("Action", max_length=40, choices=Action.choices)
    description = models.CharField("Description", max_length=255)

    # The related object (client, case, hearing, document, task, ...).
    content_type = models.ForeignKey(ContentType, on_delete=models.SET_NULL, null=True, blank=True)
    object_id = models.PositiveBigIntegerField(null=True, blank=True)
    related_object = GenericForeignKey("content_type", "object_id")
    object_repr = models.CharField("Object", max_length=200, blank=True)

    # Set when the action belongs to a case, so the case timeline can show it.
    case = models.ForeignKey(
        "cases.CaseFile",
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="activities",
        verbose_name="Case",
    )
    created_at = models.DateTimeField("Time", auto_now_add=True, db_index=True)

    class Meta:
        ordering = ["-created_at", "-id"]
        verbose_name = "activity"
        verbose_name_plural = "activity log"

    def __str__(self):
        return f"{self.get_action_display()}: {self.description}"

    @property
    def target_url(self):
        """Link to the related object, or "" if it no longer exists."""
        obj = self.related_object
        if obj is not None and hasattr(obj, "get_absolute_url"):
            return obj.get_absolute_url()
        return ""

    @property
    def icon(self):
        return ACTION_ICONS.get(self.action, "bi-dot")


ACTION_ICONS = {
    ActivityLog.Action.CLIENT_ADDED: "bi-person-plus",
    ActivityLog.Action.ADVOCATE_ADDED: "bi-person-badge",
    ActivityLog.Action.CASE_REGISTERED: "bi-folder-plus",
    ActivityLog.Action.CASE_UPDATED: "bi-pencil-square",
    ActivityLog.Action.CASE_STATUS_CHANGED: "bi-arrow-left-right",
    ActivityLog.Action.CASE_CLOSED: "bi-folder-check",
    ActivityLog.Action.HEARING_SCHEDULED: "bi-calendar-plus",
    ActivityLog.Action.HEARING_COMPLETED: "bi-calendar-check",
    ActivityLog.Action.HEARING_ADJOURNED: "bi-calendar-x",
    ActivityLog.Action.DOCUMENT_UPLOADED: "bi-file-earmark-arrow-up",
    ActivityLog.Action.TASK_COMPLETED: "bi-check2-square",
    ActivityLog.Action.CLIENT_REGISTERED: "bi-person-plus",
    ActivityLog.Action.LAWYER_REGISTERED: "bi-person-badge",
    ActivityLog.Action.LAWYER_VERIFIED: "bi-patch-check",
    ActivityLog.Action.LAWYER_REJECTED: "bi-patch-exclamation",
    ActivityLog.Action.ACCOUNT_STATUS: "bi-person-gear",
    ActivityLog.Action.REQUIREMENT_SUBMITTED: "bi-file-earmark-text",
    ActivityLog.Action.APPOINTMENT_REQUESTED: "bi-calendar-plus",
    ActivityLog.Action.APPOINTMENT_CONFIRMED: "bi-calendar-check",
    ActivityLog.Action.APPOINTMENT_REJECTED: "bi-calendar-x",
    ActivityLog.Action.APPOINTMENT_CANCELLED: "bi-calendar-minus",
    ActivityLog.Action.APPOINTMENT_RESCHEDULED: "bi-calendar2-week",
    ActivityLog.Action.APPOINTMENT_COMPLETED: "bi-check2-circle",
}
