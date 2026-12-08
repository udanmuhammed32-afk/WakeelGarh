from django import forms

from clients.forms import BootstrapFormMixin

from .models import Advocate


class AdvocateForm(BootstrapFormMixin, forms.ModelForm):
    class Meta:
        model = Advocate
        fields = [
            "name",
            "phone",
            "email",
            "bar_registration_number",
            "specialization",
            "address",
        ]
        widgets = {
            "name": forms.TextInput(attrs={"placeholder": "e.g. Adv. Sana Qureshi"}),
            "phone": forms.TextInput(attrs={"placeholder": "e.g. 0321-7654321"}),
            "email": forms.EmailInput(attrs={"placeholder": "Optional"}),
            "bar_registration_number": forms.TextInput(attrs={"placeholder": "Optional"}),
            "address": forms.Textarea(attrs={"rows": 3, "placeholder": "Optional"}),
        }

    def clean_name(self):
        return " ".join(self.cleaned_data["name"].split())

    def clean_bar_registration_number(self):
        number = self.cleaned_data["bar_registration_number"].strip().upper()
        if number:
            duplicates = Advocate.objects.filter(bar_registration_number__iexact=number)
            if self.instance.pk:
                duplicates = duplicates.exclude(pk=self.instance.pk)
            if duplicates.exists():
                raise forms.ValidationError(
                    "An advocate with this bar registration number already exists."
                )
        return number
