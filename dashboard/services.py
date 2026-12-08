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

import logging

from django.apps import apps
from django.core.exceptions import FieldError
from django.db import DatabaseError, transaction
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
        "hearing_date", "hearing_time"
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


def get_dashboard_context():
    cards = get_summary_cards()
    hearings, hearings_integrated = get_upcoming_hearings()
    return {
        "summary_cards": cards,
        "module_status": {card["key"]: card["integrated"] for card in cards},
        "upcoming_hearings": hearings,
        "hearings_integrated": hearings_integrated,
    }
