from django import template

register = template.Library()


@register.inclusion_tag("legal_sections/case_sections_card.html", takes_context=True)
def case_legal_sections(context, case):
    """Render the "Linked Legal Sections" card on a case detail page.

    Usage: {% load legal_sections_tags %} ... {% case_legal_sections case %}
    """
    links = case.section_links.select_related("legal_section__act")
    return {"case": case, "links": links, "csrf_token": context.get("csrf_token")}
