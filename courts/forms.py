from django import forms

from clients.forms import BootstrapFormMixin

from .models import Court


class CourtForm(BootstrapFormMixin, forms.ModelForm):
    class Meta:
        model = Court
        fields = ["name", "court_type", "city", "address", "description"]
        widgets = {
            "name": forms.TextInput(attrs={"placeholder": "e.g. District & Sessions Court Lahore"}),
            "city": forms.TextInput(attrs={"placeholder": "e.g. Lahore"}),
            "address": forms.Textarea(attrs={"rows": 2, "placeholder": "Optional"}),
            "description": forms.Textarea(attrs={"rows": 3, "placeholder": "Optional notes"}),
        }

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields["court_type"].choices = [("", "Select a court type")] + list(
            Court.CourtType.choices
        )
