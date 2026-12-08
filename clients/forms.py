from django import forms

from .models import Client


class BootstrapFormMixin:
    """Adds Bootstrap classes to widgets and marks fields with errors as invalid."""

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        for field in self.fields.values():
            css = "form-select" if isinstance(field.widget, forms.Select) else "form-control"
            field.widget.attrs.setdefault("class", css)

    def is_valid(self):
        valid = super().is_valid()
        for name in self.errors:
            if name in self.fields:
                widget = self.fields[name].widget
                classes = widget.attrs.get("class", "")
                if "is-invalid" not in classes:
                    widget.attrs["class"] = f"{classes} is-invalid".strip()
        return valid


class ClientForm(BootstrapFormMixin, forms.ModelForm):
    class Meta:
        model = Client
        fields = ["name", "phone", "email", "address"]
        widgets = {
            "name": forms.TextInput(attrs={"placeholder": "e.g. Ahmed Raza"}),
            "phone": forms.TextInput(attrs={"placeholder": "e.g. 0300-1234567"}),
            "email": forms.EmailInput(attrs={"placeholder": "Optional"}),
            "address": forms.Textarea(attrs={"rows": 3}),
        }

    def clean_name(self):
        return " ".join(self.cleaned_data["name"].split())  # tidy extra spaces
