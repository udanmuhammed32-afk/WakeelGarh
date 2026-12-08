from django import template

from activity.services import build_case_timeline

register = template.Library()


@register.inclusion_tag("activity/case_timeline.html")
def case_timeline(case, events=None):
    """'Case Timeline' card for the case detail page."""
    return {"case": case, "events": events if events is not None else build_case_timeline(case)}
