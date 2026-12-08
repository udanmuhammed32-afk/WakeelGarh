from django import template

from portal.forms import ClientUpdateForm

register = template.Library()


@register.inclusion_tag("portal/client_updates_card.html", takes_context=True)
def client_updates_card(context, case):
    """Staff card on the case page: updates shared with the client."""
    return {
        "case": case,
        "updates": case.client_updates.select_related("created_by"),
        "form": ClientUpdateForm(),
        "request": context["request"],
    }
