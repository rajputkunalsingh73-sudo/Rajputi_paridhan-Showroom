from django import forms
from django.conf import settings

from accounts.models import pincode_validator
from core.models import phone_validator

from .models import Order


class CheckoutForm(forms.Form):
    full_name = forms.CharField(max_length=100)
    email = forms.EmailField()
    phone = forms.CharField(max_length=20, validators=[phone_validator])
    line1 = forms.CharField(label="Address line 1", max_length=200)
    line2 = forms.CharField(label="Address line 2", max_length=200, required=False)
    city = forms.CharField(max_length=80)
    state = forms.CharField(max_length=80)
    pincode = forms.CharField(max_length=6, validators=[pincode_validator])
    notes = forms.CharField(label="Order notes (optional)", max_length=500, required=False, widget=forms.Textarea(attrs={"rows": 2}))
    payment_method = forms.ChoiceField(choices=Order.PaymentMethod.choices, widget=forms.RadioSelect)
    save_address = forms.BooleanField(required=False, label="Save this address to my account")

    def __init__(self, *args, shop=None, **kwargs):
        super().__init__(*args, **kwargs)
        hints = {"full_name": {"autocomplete": "name"}, "email": {"autocomplete": "email", "inputmode": "email"},
                 "phone": {"autocomplete": "tel", "inputmode": "tel", "placeholder": "10-digit mobile number"},
                 "line1": {"autocomplete": "address-line1"}, "line2": {"autocomplete": "address-line2"},
                 "city": {"autocomplete": "address-level2"}, "state": {"autocomplete": "address-level1"},
                 "pincode": {"autocomplete": "postal-code", "inputmode": "numeric", "maxlength": "6", "placeholder": "6-digit PIN code"}}
        for name, attrs in hints.items():
            self.fields[name].widget.attrs.update(attrs)
        methods = []
        if settings.RAZORPAY_ENABLED:
            methods.append((Order.PaymentMethod.ONLINE.value, Order.PaymentMethod.ONLINE.label))
        if shop is None or shop.cod_enabled:
            methods.append((Order.PaymentMethod.COD.value, Order.PaymentMethod.COD.label))
        self.fields["payment_method"].choices = methods
        if methods:
            self.fields["payment_method"].initial = methods[0][0]


class TrackForm(forms.Form):
    order_number = forms.CharField(max_length=16)
    phone = forms.CharField(max_length=20, label="Phone used for the order")

    def clean_order_number(self):
        return self.cleaned_data["order_number"].strip().upper()
