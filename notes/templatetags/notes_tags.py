from django import template

from notes.forms import CaseNoteForm

register = template.Library()


@register.inclusion_tag("notes/case_notes_card.html", takes_context=True)
def case_notes(context, case):
    """'Internal Notes' card for the case detail page."""
    user = context["request"].user
    notes = list(case.notes.select_related("author"))
    for note in notes:
        note.user_can_edit = note.can_edit(user)
    return {"case": case, "notes": notes, "form": CaseNoteForm(), "request": context["request"]}
