"""
Activity logging and the case timeline.

Views call log_activity() right after a successful action, for example:

    log_activity(request.user, ActivityLog.Action.CLIENT_ADDED, obj=client)

The case timeline combines facts that are already stored on real records
(case created / filed, hearings scheduled) with ActivityLog entries recorded
from now on. Nothing is invented for older cases.
"""

import datetime

from django.contrib.contenttypes.models import ContentType
from django.utils import timezone

from .models import ActivityLog

Action = ActivityLog.Action

# These events are already shown from the records themselves, so their log
# entries are not repeated on the timeline.
_TIMELINE_DUPLICATES = {Action.CASE_REGISTERED, Action.HEARING_SCHEDULED}

_TIMELINE_TONES = {
    Action.CASE_CLOSED: "dark",
    Action.CASE_STATUS_CHANGED: "gold",
    Action.HEARING_COMPLETED: "success",
    Action.HEARING_ADJOURNED: "warning",
    Action.DOCUMENT_UPLOADED: "navy",
    Action.TASK_COMPLETED: "success",
}


def log_activity(user, action, obj=None, case=None, description=""):
    """Record one action. `user` may be anonymous or None (e.g. management commands)."""
    if user is not None and not getattr(user, "is_authenticated", False):
        user = None
    entry = ActivityLog(
        user=user,
        action=action,
        description=(description or (str(obj) if obj is not None else ""))[:255],
        case=case,
    )
    if obj is not None and obj.pk is not None:
        entry.content_type = ContentType.objects.get_for_model(obj)
        entry.object_id = obj.pk
        entry.object_repr = str(obj)[:200]
    entry.save()
    return entry


def recent_activity(limit=8):
    return list(
        ActivityLog.objects.select_related("user").prefetch_related("related_object")[:limit]
    )


def _start_of_day(day):
    return timezone.make_aware(datetime.datetime.combine(day, datetime.time.min))


def build_case_timeline(case):
    """Return the case's events, newest first. Each event is a dict:
    when, date_only, title, detail, icon, tone, user."""
    events = [
        {
            "when": case.created_at,
            "date_only": False,
            "title": "Case created",
            "detail": f"Case {case.case_number} was registered in WakeelGarh.",
            "icon": "bi-folder-plus",
            "tone": "navy",
            "user": None,
        },
        {
            "when": _start_of_day(case.filing_date),
            "date_only": True,
            "title": "Case filed",
            "detail": f"Filed in {case.court_name}.",
            "icon": "bi-bank",
            "tone": "gold",
            "user": None,
        },
    ]

    for hearing in case.hearings.select_related("advocate"):
        events.append(
            {
                "when": hearing.created_at,
                "date_only": False,
                "title": "Hearing scheduled",
                "detail": (
                    f"For {hearing.hearing_date:%d %b %Y}, "
                    f"{hearing.start_time:%I:%M %p}–{hearing.end_time:%I:%M %p}"
                    f" with {hearing.advocate.name}."
                ),
                "icon": "bi-calendar-plus",
                "tone": "navy",
                "user": None,
            }
        )

    logs = (
        ActivityLog.objects.filter(case=case)
        .exclude(action__in=_TIMELINE_DUPLICATES)
        .select_related("user")
    )
    for entry in logs:
        events.append(
            {
                "when": entry.created_at,
                "date_only": False,
                "title": entry.get_action_display(),
                "detail": entry.description,
                "icon": entry.icon,
                "tone": _TIMELINE_TONES.get(entry.action, "navy"),
                "user": entry.user,
            }
        )

    events.sort(key=lambda event: event["when"], reverse=True)
    return events
