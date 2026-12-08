from django import template

register = template.Library()


@register.inclusion_tag("hearings/case_hearing_history.html")
def case_hearing_history(case):
    """Render the "Hearing History" card on a case detail page.

    Usage: {% load hearings_tags %} ... {% case_hearing_history case %}
    """
    hearings = case.hearings.select_related("advocate").order_by("hearing_date", "start_time")
    return {"case": case, "hearings": hearings}
