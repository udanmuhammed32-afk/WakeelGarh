from django import forms

from .models import ClientUpdate


class ClientUpdateForm(forms.ModelForm):
    class Meta:
        model = ClientUpdate
        fields = ["title", "message"]
        widgets = {
            "title": forms.TextInput(
                attrs={"class": "form-control", "placeholder": "e.g. Next hearing confirmed"}
            ),
            "message": forms.Textarea(
                attrs={
                    "class": "form-control",
                    "rows": 3,
                    "maxlength": 1000,
                    "placeholder": "Message the client will see in their portal",
                }
            ),
        }

    def clean_title(self):
        return " ".join(self.cleaned_data["title"].split())
