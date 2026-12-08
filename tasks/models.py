from django.conf import settings
from django.db import models
from django.urls import reverse
from django.utils import timezone


class TaskQuerySet(models.QuerySet):
    def open(self):
        """Tasks that are not completed (Pending or In Progress)."""
        return self.exclude(status=Task.Status.COMPLETED)

    def overdue(self):
        return self.open().filter(due_date__lt=timezone.localdate())

    def completed(self):
        return self.filter(status=Task.Status.COMPLETED)


class Task(models.Model):
    """A to-do item or reminder for the chamber, optionally tied to a case or advocate."""

    class Priority(models.TextChoices):
        LOW = "Low"
        MEDIUM = "Medium"
        HIGH = "High"

    class Status(models.TextChoices):
        PENDING = "Pending"
        IN_PROGRESS = "In Progress"
        COMPLETED = "Completed"

    title = models.CharField("Task Title", max_length=200)
    description = models.TextField("Description", blank=True)
    case = models.ForeignKey(
        "cases.CaseFile",
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="tasks",
        verbose_name="Related Case",
    )
    advocate = models.ForeignKey(
        "advocates.Advocate",
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="tasks",
        verbose_name="Assigned Advocate",
    )
    due_date = models.DateField("Due Date")
    priority = models.CharField(
        "Priority", max_length=10, choices=Priority.choices, default=Priority.MEDIUM
    )
    status = models.CharField(
        "Status", max_length=20, choices=Status.choices, default=Status.PENDING
    )
    completed_at = models.DateTimeField("Completed At", null=True, blank=True)
    created_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="created_tasks",
    )
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    objects = TaskQuerySet.as_manager()

    class Meta:
        ordering = ["due_date", "id"]

    def __str__(self):
        return self.title

    def save(self, *args, **kwargs):
        # Keep completed_at consistent when the status is changed through the form.
        if self.is_completed and self.completed_at is None:
            self.completed_at = timezone.now()
        elif not self.is_completed:
            self.completed_at = None
        super().save(*args, **kwargs)

    def get_absolute_url(self):
        return reverse("tasks:list")

    @property
    def is_completed(self):
        return self.status == self.Status.COMPLETED

    @property
    def is_overdue(self):
        return not self.is_completed and self.due_date < timezone.localdate()

    def mark_complete(self):
        """Mark as completed. Returns False if it was already completed."""
        if self.is_completed:
            return False
        self.status = self.Status.COMPLETED
        self.completed_at = timezone.now()
        self.save(update_fields=["status", "completed_at", "updated_at"])
        return True
