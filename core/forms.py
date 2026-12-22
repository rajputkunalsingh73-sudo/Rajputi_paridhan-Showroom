from django import forms

from .models import Enquiry


class EnquiryForm(forms.ModelForm):
    website = forms.CharField(required=False, widget=forms.TextInput(attrs={"tabindex": "-1", "autocomplete": "off"}))  # honeypot

    class Meta:
        model = Enquiry
        fields = ["name", "phone", "email", "message"]
        widgets = {"message": forms.Textarea(attrs={"rows": 5})}

    def clean(self):
        data = super().clean()
        if data.get("website"):
            raise forms.ValidationError("Spam detected.")
        if not data.get("phone") and not data.get("email"):
            raise forms.ValidationError("Please give a phone number or an email so we can reply.")
        return data
