"""Lawyer availability and client favourites.

The lawyer profile itself is the existing advocates.Advocate model (no duplicate).
"""

from django.core.exceptions import ValidationError
from django.db import models
from django.db.models import F, Q


class WeeklySchedule(models.Model):
    """A lawyer's working hours for one weekday (no row = not working that day)."""

    class Weekday(models.IntegerChoices):
        MONDAY = 0, "Monday"
        TUESDAY = 1, "Tuesday"
        WEDNESDAY = 2, "Wednesday"
        THURSDAY = 3, "Thursday"
        FRIDAY = 4, "Friday"
        SATURDAY = 5, "Saturday"
        SUNDAY = 6, "Sunday"

    advocate = models.ForeignKey(
        "advocates.Advocate", on_delete=models.CASCADE, related_name="weekly_schedule"
    )
    weekday = models.PositiveSmallIntegerField("Day", choices=Weekday.choices)
    start_time = models.TimeField("From")
    end_time = models.TimeField("To")
    break_start = models.TimeField("Break from", null=True, blank=True)
    break_end = models.TimeField("Break to", null=True, blank=True)

    class Meta:
        ordering = ["advocate", "weekday"]
        constraints = [
            models.UniqueConstraint(fields=["advocate", "weekday"], name="one_schedule_per_day"),
            models.CheckConstraint(
                condition=Q(end_time__gt=F("start_time")), name="schedule_end_after_start"
            ),
        ]

    def __str__(self):
        hours = f"{self.start_time:%H:%M}-{self.end_time:%H:%M}"
        return f"{self.advocate} · {self.get_weekday_display()} {hours}"

    def clean(self):
        if self.start_time and self.end_time and self.end_time <= self.start_time:
            raise ValidationError("The end of the working day must be after the start.")
        if bool(self.break_start) != bool(self.break_end):
            raise ValidationError("Give both the start and the end of the break, or neither.")
        if self.break_start and self.break_end:
            if self.break_end <= self.break_start:
                raise ValidationError("The break must end after it starts.")
            if self.break_start < self.start_time or self.break_end > self.end_time:
                raise ValidationError("The break must be inside the working hours.")


class TimeOff(models.Model):
    """An unavailable date or a blocked time on one date."""

    advocate = models.ForeignKey(
        "advocates.Advocate", on_delete=models.CASCADE, related_name="time_off"
    )
    date = models.DateField("Date")
    start_time = models.TimeField("From", null=True, blank=True)
    end_time = models.TimeField("To", null=True, blank=True)
    reason = models.CharField("Reason (private)", max_length=150, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["date", "start_time"]
        verbose_name = "time off"
        verbose_name_plural = "time off"
        constraints = [
            models.CheckConstraint(
                condition=(Q(start_time__isnull=True) & Q(end_time__isnull=True))
                | Q(end_time__gt=F("start_time")),
                name="timeoff_whole_day_or_valid_range",
            )
        ]
        indexes = [models.Index(fields=["advocate", "date"], name="timeoff_advocate_date_idx")]

    def __str__(self):
        if self.is_full_day:
            return f"{self.date:%d %b %Y} (whole day)"
        return f"{self.date:%d %b %Y} {self.start_time:%H:%M}-{self.end_time:%H:%M}"

    @property
    def is_full_day(self):
        return self.start_time is None

    def clean(self):
        if bool(self.start_time) != bool(self.end_time):
            raise ValidationError("Leave both times empty for a whole day, or give both.")
        if self.start_time and self.end_time and self.end_time <= self.start_time:
            raise ValidationError("The blocked time must end after it starts.")


class FavouriteLawyer(models.Model):
    """A client's saved lawyer."""

    client = models.ForeignKey(
        "clients.Client", on_delete=models.CASCADE, related_name="favourite_lawyers"
    )
    advocate = models.ForeignKey(
        "advocates.Advocate", on_delete=models.CASCADE, related_name="favourited_by"
    )
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-created_at"]
        constraints = [
            models.UniqueConstraint(fields=["client", "advocate"], name="unique_favourite_lawyer")
        ]

    def __str__(self):
        return f"{self.client} ♥ {self.advocate}"
