"""Small display helpers shared by all templates: {% load lex_ui %}."""

from django import template
from django.utils.text import slugify

register = template.Library()


@register.filter
def status_badge(value):
    """CSS classes for a status or priority value, e.g. 'Filed' -> 'lex-badge lex-badge-filed'."""
    return f"lex-badge lex-badge-{slugify(value or 'none')}"


@register.filter
def initials(name):
    """'Adv. Ayesha Malik' -> 'AM' (titles such as Adv./Mr./Ms. are skipped)."""
    skip = {"adv", "mr", "mrs", "ms", "dr", "barrister"}
    words = [w for w in str(name or "").replace(".", " ").split() if w.lower() not in skip]
    return "".join(w[0] for w in words[:2]).upper() or "?"
