"""
Dashboard data service.

The dashboard reads data from models that OTHER team members own. To avoid
import errors before those models exist, models are looked up by name through
Django's app registry instead of being imported directly.

    - Model not created yet        -> count is 0, module marked "pending"
    - Model exists, not migrated   -> count is 0, module marked "pending"
    - Model exists and migrated    -> real database values are shown

No changes are needed here when Members 2-5 add their models, as long as they
follow docs/integration-contract.md.
"""

import datetime
import logging

from django.apps import apps
from django.core.exceptions import FieldError
from django.db import DatabaseError, models, transaction
from django.utils import timezone

logger = logging.getLogger(__name__)

# key -> (app_label, model_name, card title). Names come from the integration contract.
MODULE_MODELS = {
    "clients": ("clients", "Client", "Total Clients"),
    "advocates": ("advocates", "Advocate", "Total Advocates"),
    "cases": ("cases", "CaseFile", "Total Cases"),
    "hearings": ("hearings", "Hearing", "Upcoming Hearings"),
}

UPCOMING_HEARINGS_LIMIT = 10


def get_model_or_none(app_label, model_name):
    """Return the model class if it is installed, otherwise None."""
    try:
        return apps.get_model(app_label, model_name)
    except LookupError:
        return None


def get_module_model(key):
    app_label, model_name, _title = MODULE_MODELS[key]
    return get_model_or_none(app_label, model_name)


def upcoming_hearings_queryset(hearing_model):
    """Hearings scheduled for today or later, earliest first."""
    today = timezone.localdate()
    return hearing_model.objects.filter(hearing_date__gte=today).order_by(
        "hearing_date", "start_time"
    )


def _safe_count(key, model):
    """Return (count, integrated) for one module without ever raising."""
    if model is None:
        return 0, False
    try:
        # The savepoint keeps a failed query from breaking the surrounding transaction.
        with transaction.atomic():
            if key == "hearings":
                return upcoming_hearings_queryset(model).count(), True
            return model.objects.count(), True
    except (DatabaseError, FieldError) as exc:
        # Usually means migrations have not been applied yet.
        logger.warning("Dashboard could not count %s: %s", key, exc)
        return 0, False


def get_summary_cards():
    """Data for the four summary cards, in display order."""
    cards = []
    for key, (_app_label, _model_name, title) in MODULE_MODELS.items():
        count, integrated = _safe_count(key, get_module_model(key))
        cards.append({"key": key, "title": title, "count": count, "integrated": integrated})
    return cards


def get_upcoming_hearings(limit=UPCOMING_HEARINGS_LIMIT):
    """
    Return (hearings, integrated).

    `hearings` is a list of upcoming Hearing objects (with case and advocate
    loaded), or an empty list when the hearings module is not available.
    """
    hearing_model = get_module_model("hearings")
    if hearing_model is None:
        return [], False
    try:
        with transaction.atomic():
            queryset = upcoming_hearings_queryset(hearing_model).select_related("case", "advocate")
            return list(queryset[:limit]), True
    except (DatabaseError, FieldError) as exc:
        logger.warning("Dashboard could not load upcoming hearings: %s", exc)
        return [], False


# ---------------------------------------------------------------------------
# Feature upgrade: extra metrics, charts and recent records.
# Every query goes through _safe(), so a missing or incompatible model simply
# gives an empty result instead of breaking the dashboard.
# ---------------------------------------------------------------------------

RECENT_LIMIT = 5
CHART_MONTHS = 6


def _safe(label, query, default):
    try:
        with transaction.atomic():
            return query()
    except (DatabaseError, FieldError, AttributeError, LookupError) as exc:
        logger.info("Dashboard could not load %s: %s", label, exc)
        return default


def _bars(rows):
    """[(label, count), ...] -> list of dicts with a width percentage for CSS bars."""
    top = max((count for _label, count in rows), default=0)
    return [
        {"label": label, "count": count, "pct": round(count * 100 / top) if top else 0}
        for label, count in rows
    ]


def get_case_metrics():
    case_model = get_model_or_none("cases", "CaseFile")
    if case_model is None:
        return {"active": 0, "closed": 0}
    objects = case_model.objects
    return {
        "active": _safe("active cases", lambda: objects.exclude(status="Closed").count(), 0),
        "closed": _safe("closed cases", lambda: objects.filter(status="Closed").count(), 0),
    }


def get_task_metrics():
    task_model = get_model_or_none("tasks", "Task")
    if task_model is None:
        return {"pending": 0, "overdue": 0}
    return {
        "pending": _safe("pending tasks", lambda: task_model.objects.open().count(), 0),
        "overdue": _safe("overdue tasks", lambda: task_model.objects.overdue().count(), 0),
    }


def get_metric_cards():
    """The second row of dashboard cards (real counts only)."""
    cases = get_case_metrics()
    tasks = get_task_metrics()
    return [
        {
            "key": "active_cases",
            "title": "Active Cases",
            "count": cases["active"],
            "icon": "bi-folder2-open",
            "url_name": "cases:list",
            "tone": "navy",
        },
        {
            "key": "closed_cases",
            "title": "Closed Cases",
            "count": cases["closed"],
            "icon": "bi-folder-check",
            "url_name": "cases:list",
            "tone": "slate",
        },
        {
            "key": "pending_tasks",
            "title": "Pending Tasks",
            "count": tasks["pending"],
            "icon": "bi-list-check",
            "url_name": "tasks:list",
            "tone": "gold",
        },
        {
            "key": "overdue_tasks",
            "title": "Overdue Tasks",
            "count": tasks["overdue"],
            "icon": "bi-exclamation-octagon",
            "url_name": "tasks:list",
            "tone": "danger",
        },
    ]


def _count_by(model, field, choices):
    counts = {value: 0 for value in choices}
    for row in model.objects.values(field).annotate(total=models.Count("id")):
        counts[row[field]] = row["total"]
    return list(counts.items())


def get_chart_data():
    """Data for the four dashboard charts. Empty lists when cases are unavailable."""
    case_model = get_model_or_none("cases", "CaseFile")
    advocate_model = get_model_or_none("advocates", "Advocate")
    charts = {"by_status": [], "by_type": [], "monthly": [], "workload": []}
    if case_model is None:
        return charts

    status_choices = getattr(getattr(case_model, "Status", None), "values", [])
    type_choices = getattr(getattr(case_model, "CaseType", None), "values", [])
    charts["by_status"] = _bars(
        _safe("cases by status", lambda: _count_by(case_model, "status", status_choices), [])
    )
    charts["by_type"] = _bars(
        _safe("cases by type", lambda: _count_by(case_model, "case_type", type_choices), [])
    )

    # Cases filed per month for the last CHART_MONTHS months (by filing date).
    today = timezone.localdate()
    months = []
    year, month = today.year, today.month
    for _ in range(CHART_MONTHS):
        months.append((year, month))
        year, month = (year, month - 1) if month > 1 else (year - 1, 12)
    months.reverse()
    first_day = datetime.date(months[0][0], months[0][1], 1)

    def monthly():
        counts = {key: 0 for key in months}
        dates = case_model.objects.filter(filing_date__gte=first_day).values_list(
            "filing_date", flat=True
        )
        for filed in dates:
            if (filed.year, filed.month) in counts:
                counts[(filed.year, filed.month)] += 1
        return [
            (datetime.date(y, m, 1).strftime("%b %Y"), total) for (y, m), total in counts.items()
        ]

    charts["monthly"] = _bars(_safe("monthly cases", monthly, []))

    if advocate_model is not None:
        charts["workload"] = _bars(
            _safe(
                "advocate workload",
                lambda: [
                    (a.name, a.open_cases)
                    for a in advocate_model.objects.annotate(
                        open_cases=models.Count("cases", filter=~models.Q(cases__status="Closed"))
                    ).order_by("-open_cases", "name")[:6]
                ],
                [],
            )
        )
    return charts


def get_todays_hearings():
    hearing_model = get_module_model("hearings")
    if hearing_model is None:
        return []
    today = timezone.localdate()
    return _safe(
        "today's hearings",
        lambda: list(
            hearing_model.objects.filter(hearing_date=today)
            .select_related("case", "advocate")
            .order_by("start_time")
        ),
        [],
    )


def get_recent_records():
    case_model = get_model_or_none("cases", "CaseFile")
    client_model = get_model_or_none("clients", "Client")
    task_model = get_model_or_none("tasks", "Task")
    activity_model = get_model_or_none("activity", "ActivityLog")
    recent = {"cases": [], "clients": [], "tasks": [], "activities": []}
    if case_model is not None:
        recent["cases"] = _safe(
            "recent cases",
            lambda: list(
                case_model.objects.select_related("client").order_by("-created_at")[:RECENT_LIMIT]
            ),
            [],
        )
    if client_model is not None:
        recent["clients"] = _safe(
            "recent clients",
            lambda: list(client_model.objects.order_by("-created_at")[:RECENT_LIMIT]),
            [],
        )
    if task_model is not None:
        recent["tasks"] = _safe(
            "pending tasks",
            lambda: list(
                task_model.objects.open().select_related("case").order_by("due_date")[:RECENT_LIMIT]
            ),
            [],
        )
    if activity_model is not None:
        recent["activities"] = _safe(
            "recent activity",
            lambda: list(
                activity_model.objects.select_related("user").prefetch_related("related_object")[:8]
            ),
            [],
        )
    return recent


def get_dashboard_context():
    cards = get_summary_cards()
    hearings, hearings_integrated = get_upcoming_hearings()
    recent = get_recent_records()
    return {
        "summary_cards": cards,
        "module_status": {card["key"]: card["integrated"] for card in cards},
        "upcoming_hearings": hearings,
        "hearings_integrated": hearings_integrated,
        # Feature upgrade
        "metric_cards": get_metric_cards(),
        "charts": get_chart_data(),
        "todays_hearings": get_todays_hearings(),
        "recent_cases": recent["cases"],
        "recent_clients": recent["clients"],
        "pending_tasks": recent["tasks"],
        "recent_activities": recent["activities"],
        "today": timezone.localdate(),
        **get_platform_context(),
    }


# ---------------------------------------------------------------------------
# WakeelGarh platform overview for the Super Admin
# ---------------------------------------------------------------------------


def get_platform_context():
    """Lawyer verification, requirements, bookings and conflict alerts."""
    Advocate = get_model_or_none("advocates", "Advocate")
    Client = get_model_or_none("clients", "Client")
    Requirement = get_model_or_none("requirements", "LegalRequirement")
    Appointment = get_model_or_none("appointments", "Appointment")
    if not all([Advocate, Client, Requirement, Appointment]):
        return {"platform": None}

    from django.contrib.auth import get_user_model

    from appointments.services import conflict_alerts, expire_stale

    expire_stale()
    today = timezone.localdate()
    status = Appointment.Status
    verification = Advocate.Verification
    stats = {
        "clients": Client.objects.count(),
        "lawyers": Advocate.objects.count(),
        "verified_lawyers": Advocate.objects.filter(
            verification_status=verification.VERIFIED
        ).count(),
        "pending_lawyers": Advocate.objects.filter(
            verification_status=verification.PENDING
        ).count(),
        "requirements": Requirement.objects.count(),
        "open_requirements": Requirement.objects.filter(
            status__in=Requirement.OPEN_STATUSES
        ).count(),
        "pending_appointments": Appointment.objects.filter(status=status.PENDING).count(),
        "confirmed_appointments": Appointment.objects.filter(
            status=status.CONFIRMED, date__gte=today
        ).count(),
        "todays_appointments": Appointment.objects.filter(
            date=today, status__in=Appointment.ACTIVE_STATUSES
        ).count(),
        "completed_appointments": Appointment.objects.filter(status=status.COMPLETED).count(),
    }
    users = (
        get_user_model()
        .objects.filter(is_staff=False)
        .select_related("profile__client", "profile__advocate")
    )
    return {
        "platform": stats,
        "conflict_alerts": _safe("conflict alerts", conflict_alerts, []),
        "verification_requests": Advocate.objects.filter(
            verification_status=verification.PENDING
        ).order_by("created_at")[:6],
        "latest_bookings": Appointment.objects.select_related("client", "advocate").order_by(
            "-created_at"
        )[:8],
        "recent_registrations": users.order_by("-date_joined")[:6],
        "latest_requirements": Requirement.objects.select_related("client").order_by("-created_at")[
            :6
        ],
    }
