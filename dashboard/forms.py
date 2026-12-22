import secrets
import string

from django import forms
from django.core.exceptions import ValidationError
from django.utils import timezone

from catalog.models import Category, Color, Product, Size
from catalog.spin import MAX_FRAMES, MIN_FRAMES, prepare_frames
from core.models import ShopProfile


class MultipleFileInput(forms.ClearableFileInput):
    allow_multiple_selected = True


class MultipleImageField(forms.FileField):
    def __init__(self, *args, **kwargs):
        kwargs.setdefault("widget", MultipleFileInput(attrs={"accept": "image/jpeg,image/png,image/webp", "multiple": True}))
        super().__init__(*args, **kwargs)

    def clean(self, data, initial=None):
        single = super().clean
        if isinstance(data, (list, tuple)):
            return [single(d, initial) for d in data if d]
        return [single(data, initial)] if data else []


class ProductForm(forms.ModelForm):
    new_images = MultipleImageField(required=False, label="Add photographs", help_text="JPG, PNG or WebP, up to 5 MB each. You can pick several at once, straight from your phone gallery or camera.")

    class Meta:
        model = Product
        fields = ["name", "sku", "category", "description", "fabric_details", "embroidery", "care_instructions", "specifications", "price", "original_price",
                  "stock", "low_stock_threshold", "sizes", "colors", "is_featured", "is_published"]
        widgets = {
            "sizes": forms.CheckboxSelectMultiple, "colors": forms.CheckboxSelectMultiple,
            "description": forms.Textarea(attrs={"rows": 5}), "specifications": forms.Textarea(attrs={"rows": 4}),
        }

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields["category"].queryset = Category.objects.all()

    def clean_sku(self):
        return self.cleaned_data["sku"].strip().upper()

    def clean_new_images(self):
        files = self.cleaned_data.get("new_images") or []
        from catalog.images import process_upload

        for f in files:
            try:
                process_upload(f)  # validation pass; re-run when saving
            except ValidationError as exc:
                raise ValidationError(exc.messages)
            f.seek(0)
        return files


class CategoryForm(forms.ModelForm):
    class Meta:
        model = Category
        fields = ["name", "name_hindi", "description", "image", "position", "is_active"]


class SizeForm(forms.ModelForm):
    class Meta:
        model = Size
        fields = ["name", "position"]


class ColorForm(forms.ModelForm):
    class Meta:
        model = Color
        fields = ["name", "hex_code"]


class ShopSettingsForm(forms.ModelForm):
    class Meta:
        model = ShopProfile
        exclude = []
        widgets = {f: forms.Textarea(attrs={"rows": 4}) for f in ["about_text", "address", "business_hours", "shipping_policy", "return_policy", "privacy_policy", "terms"]}

    def clean_maps_embed_url(self):
        url = self.cleaned_data["maps_embed_url"]
        if url and not url.startswith("https://www.google.com/maps"):
            raise ValidationError("Use the Embed a map link from Google Maps (it starts with https://www.google.com/maps).")
        return url


class OrderUpdateForm(forms.Form):
    status = forms.ChoiceField(choices=[])
    note = forms.CharField(required=False, max_length=300)
    courier = forms.CharField(required=False, max_length=80)
    tracking_number = forms.CharField(required=False, max_length=80)

    def __init__(self, *args, **kwargs):
        from orders.models import Order

        super().__init__(*args, **kwargs)
        self.fields["status"].choices = Order.Status.choices


class RefundForm(forms.Form):
    amount = forms.DecimalField(max_digits=10, decimal_places=2, min_value=1)
    note = forms.CharField(required=False, max_length=300, help_text="For manual refunds (cash, bank transfer, UPI), write the reference here.")
    method = forms.ChoiceField(choices=[("razorpay", "Refund through Razorpay"), ("manual", "I refunded it manually")])


class QuickUploadForm(forms.ModelForm):
    """The simple 'Upload items' page: photos, a few details, and an optional 360° set. Phone friendly."""

    sku = forms.CharField(required=False, max_length=40, label="Item code (optional)", help_text="Leave blank and one is made for you, like RP-261219-K3F7.")
    new_images = MultipleImageField(required=False, label="Photos", help_text="JPG, PNG or WebP.")
    spin_photos = MultipleImageField(required=False, label="360° photos")
    reverse_spin = forms.BooleanField(required=False, label="Turn the other way (use this if the item spins backwards)")

    class Meta:
        model = Product
        fields = ["name", "category", "price", "original_price", "stock", "sizes", "colors", "description", "fabric_details", "embroidery", "care_instructions", "is_featured", "is_published"]
        widgets = {"sizes": forms.CheckboxSelectMultiple, "colors": forms.CheckboxSelectMultiple, "description": forms.Textarea(attrs={"rows": 3})}
        labels = {"price": "Selling price (INR)", "original_price": "Original price (INR), only if discounted", "stock": "How many in stock", "is_published": "Show on the website now", "is_featured": "Feature on the home page"}

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.processed_spin = []
        self.fields["category"].queryset = Category.objects.all()
        self.fields["category"].label_from_instance = lambda category: (
            f"{category.name_hindi} ({category.name})" if category.name_hindi else category.name
        )

    def clean_sku(self):
        sku = (self.cleaned_data.get("sku") or "").strip().upper()
        if sku:
            if Product.objects.filter(sku=sku).exists():
                raise ValidationError("An item with this code already exists.")
            return sku
        alphabet = string.ascii_uppercase + string.digits
        while True:
            sku = f"RP-{timezone.localdate():%y%m%d}-" + "".join(secrets.choice(alphabet) for _ in range(4))
            if not Product.objects.filter(sku=sku).exists():
                return sku

    def clean_new_images(self):
        from catalog.images import process_upload

        files = self.cleaned_data.get("new_images") or []
        if len(files) > 12:
            raise ValidationError("Please add at most 12 photos at a time. You can add more later from the product page.")
        for f in files:
            process_upload(f)
            f.seek(0)
        return files

    def clean(self):
        data = super().clean()
        try:
            self.processed_spin = prepare_frames(data.get("spin_photos") or [], reverse=bool(data.get("reverse_spin")))
        except ValidationError as exc:
            self.add_error("spin_photos", exc)
        return data

    def save(self, commit=True):
        self.instance.sku = self.cleaned_data["sku"]
        return super().save(commit)


class SpinForm(forms.Form):
    spin_photos = MultipleImageField(required=True, label="360° photos")
    reverse_spin = forms.BooleanField(required=False, label="Turn the other way")

    def clean(self):
        data = super().clean()
        if "spin_photos" in self.errors:
            return data
        try:
            self.processed = prepare_frames(data.get("spin_photos") or [], reverse=bool(data.get("reverse_spin")))
        except ValidationError as exc:
            self.add_error("spin_photos", exc)
        if not data.get("spin_photos"):
            self.add_error("spin_photos", "Choose the photos for the 360° view.")
        return data
