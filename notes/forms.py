from django import forms

from clients.forms import BootstrapFormMixin

from .models import CaseNote


class CaseNoteForm(BootstrapFormMixin, forms.ModelForm):
    class Meta:
        model = CaseNote
        fields = ["body"]
        labels = {"body": "Internal note"}
        widgets = {
            "body": forms.Textarea(
                attrs={"rows": 3, "placeholder": "Visible to chamber staff only", "maxlength": 2000}
            )
        }

    def clean_body(self):
        body = self.cleaned_data["body"].strip()
        if not body:
            raise forms.ValidationError("The note cannot be empty.")
        return body
