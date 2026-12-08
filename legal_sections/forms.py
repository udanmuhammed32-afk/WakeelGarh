from django import forms

from .models import LegalAct, LegalSection


class SectionSearchForm(forms.Form):
    """GET form used on the search page and the Manage Legal Sections page."""

    q = forms.CharField(
        label="Search",
        required=False,
        widget=forms.TextInput(
            attrs={
                "class": "form-control",
                "placeholder": "Act, abbreviation, section number, heading or keyword",
                "type": "search",
            }
        ),
    )
    act = forms.ModelChoiceField(
        label="Legal Act",
        queryset=LegalAct.objects.all(),
        required=False,
        empty_label="All acts",
        widget=forms.Select(attrs={"class": "form-select"}),
    )


class LinkSectionsForm(forms.Form):
    """POST form: which sections to link to a case, plus an optional note."""

    sections = forms.ModelMultipleChoiceField(
        queryset=LegalSection.objects.filter(is_active=True),
        error_messages={"required": "Select at least one legal section to link."},
    )
    notes = forms.CharField(
        label="Note (optional)",
        required=False,
        max_length=255,
        widget=forms.TextInput(
            attrs={
                "class": "form-control",
                "placeholder": "Why are these sections relevant? (saved with each link)",
            }
        ),
    )
