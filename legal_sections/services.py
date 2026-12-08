"""Search and case-linking logic, kept out of the views so it is easy to test."""

from django.db.models import Q

from .models import CaseLegalSection, LegalSection


def search_sections(query="", act_id=None, include_inactive=False):
    """
    Case-insensitive search across act name, act abbreviation, section number,
    heading, summary and keywords. An empty query returns every section
    (optionally limited to one act).
    """
    sections = LegalSection.objects.select_related("act")
    if not include_inactive:
        sections = sections.filter(is_active=True)
    if act_id:
        sections = sections.filter(act_id=act_id)
    query = (query or "").strip()
    if query:
        sections = sections.filter(
            Q(act__name__icontains=query)
            | Q(act__short_name__icontains=query)
            | Q(section_number__istartswith=LegalSection.normalize_section_number(query))
            | Q(heading__icontains=query)
            | Q(summary__icontains=query)
            | Q(keywords__icontains=query)
        )
    return sections


def link_sections_to_case(case, sections, notes=""):
    """
    Link each section to the case. Sections that are already linked are left
    unchanged (no duplicates). Returns (linked, already_linked) lists.
    """
    linked, already_linked = [], []
    for section in sections:
        _link, created = CaseLegalSection.objects.get_or_create(
            case=case, legal_section=section, defaults={"notes": notes.strip()}
        )
        (linked if created else already_linked).append(section)
    return linked, already_linked
