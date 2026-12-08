"""Hearing business logic that is reused by models, forms, views and tests."""

from .models import Hearing


class ConflictDetector:
    """Finds hearings that would double-book an advocate.

    Two hearings of the same advocate on the same date overlap when

        existing_start < new_end  AND  existing_end > new_start

    so 10:00-11:00 and 10:30-11:30 overlap, while 10:00-11:00 and
    11:00-12:00 only touch at 11:00 and do NOT overlap.
    """

    ERROR_CODE = "hearing_conflict"

    @staticmethod
    def check_overlap(advocate, hearing_date, start_time, end_time, exclude_hearing_id=None):
        """Return a list of the advocate's overlapping hearings (empty list = no conflict)."""
        conflicts = Hearing.objects.filter(
            advocate=advocate,
            hearing_date=hearing_date,
            start_time__lt=end_time,
            end_time__gt=start_time,
        ).select_related("case")
        if exclude_hearing_id is not None:
            conflicts = conflicts.exclude(pk=exclude_hearing_id)  # the hearing being edited
        return list(conflicts.order_by("start_time"))

    @classmethod
    def has_conflict(cls, advocate, hearing_date, start_time, end_time, exclude_hearing_id=None):
        return bool(
            cls.check_overlap(advocate, hearing_date, start_time, end_time, exclude_hearing_id)
        )

    @staticmethod
    def describe(hearing):
        """Readable text such as 'case CR-1/2026 on 10 Jan 2026, 10:00-11:00'."""
        return (
            f"case {hearing.case.case_number} on {hearing.hearing_date:%d %b %Y}, "
            f"{hearing.start_time:%H:%M}-{hearing.end_time:%H:%M}"
        )
