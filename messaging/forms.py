from django import forms


class MessageForm(forms.Form):
    body = forms.CharField(
        label="Message",
        max_length=2000,
        widget=forms.Textarea(
            attrs={"rows": 3, "class": "form-control", "placeholder": "Write a message…"}
        ),
    )

    def clean_body(self):
        body = self.cleaned_data["body"].strip()
        if not body:
            raise forms.ValidationError("Please write a message.")
        return body
