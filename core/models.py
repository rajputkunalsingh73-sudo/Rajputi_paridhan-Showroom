from decimal import Decimal

from django.core.validators import MinValueValidator, RegexValidator
from django.db import models

phone_validator = RegexValidator(r"^\+?[0-9 ]{8,15}$", "Enter a valid phone number (digits, optional +).")


class ShopProfile(models.Model):
    """Single-row table holding everything the shopkeeper edits under Dashboard > Shop settings."""

    shop_name = models.CharField(max_length=120, default="Rajputi Paridhan")
    shop_name_hindi = models.CharField("Shop name in Hindi", max_length=120, blank=True)
    tagline = models.CharField(max_length=200, default="Exquisite Rajputi Poshak & Ethnic Wear", blank=True)
    tagline_hindi = models.CharField("Tagline in Hindi", max_length=200, blank=True)
    owner_name = models.CharField(max_length=120, blank=True)
    logo = models.ImageField(upload_to="shop/", blank=True)
    hero_image = models.ImageField(
        upload_to="shop/", blank=True,
        help_text="Large portrait or landscape photo of a bridal poshak for the top of the home page. Leave blank to use the default artwork.",
    )
    about_text = models.TextField(blank=True, help_text="Your story, in your own words. Shown on the About page and homepage.")
    address = models.TextField(blank=True)
    phone = models.CharField(max_length=20, blank=True, validators=[phone_validator])
    phone_secondary = models.CharField("Second phone", max_length=20, blank=True, validators=[phone_validator])
    whatsapp_number = models.CharField(
        max_length=20, blank=True, validators=[phone_validator],
        help_text="With country code, e.g. 919876543210. Used for all WhatsApp buttons.",
    )
    email = models.EmailField(blank=True)
    business_hours = models.TextField(blank=True, help_text="One line per day or range, e.g. Mon-Sat: 10:00 - 20:00")
    instagram_url = models.URLField(blank=True)
    facebook_url = models.URLField(blank=True)
    maps_url = models.URLField("Google Maps link", blank=True, max_length=500, help_text="Opens the shop in Google Maps (Share > Copy link).")
    maps_embed_url = models.URLField(
        "Map shown on the site", blank=True, max_length=800,
        help_text="Google Maps > Share > Embed a map > copy the src URL (starts with https://www.google.com/maps).",
    )
    whatsapp_group_url = models.URLField("WhatsApp group invite link", blank=True, max_length=300)
    delivery_charge = models.DecimalField(max_digits=8, decimal_places=2, default=Decimal("0.00"), validators=[MinValueValidator(0)])
    free_delivery_above = models.DecimalField(
        max_digits=10, decimal_places=2, null=True, blank=True, validators=[MinValueValidator(0)],
        help_text="Orders at or above this subtotal get free delivery. Leave blank for no free-delivery threshold.",
    )
    cod_enabled = models.BooleanField(default=True, verbose_name="Cash on Delivery available")
    shipping_policy = models.TextField(blank=True)
    return_policy = models.TextField(blank=True)
    privacy_policy = models.TextField(blank=True)
    terms = models.TextField(blank=True, verbose_name="Terms and conditions")

    class Meta:
        verbose_name = "Shop settings"
        verbose_name_plural = "Shop settings"

    def __str__(self):
        return self.shop_name

    def save(self, *args, **kwargs):
        self.pk = 1
        super().save(*args, **kwargs)

    @classmethod
    def load(cls):
        obj, _ = cls.objects.get_or_create(pk=1)
        return obj

    def delivery_for(self, subtotal):
        if self.free_delivery_above is not None and subtotal >= self.free_delivery_above:
            return Decimal("0.00")
        return self.delivery_charge

    @property
    def display_name(self):
        return self.shop_name_hindi or self.shop_name

    @property
    def hindi_first(self):
        return self.shop_name_hindi.split(" ", 1)[0] if self.shop_name_hindi else ""

    @property
    def hindi_rest(self):
        parts = self.shop_name_hindi.split(" ", 1)
        return parts[1] if len(parts) > 1 else ""

    @property
    def maps_embed_safe(self):
        url = self.maps_embed_url
        return url if url.startswith("https://www.google.com/maps") else ""


class Enquiry(models.Model):
    name = models.CharField(max_length=100)
    phone = models.CharField(max_length=20, blank=True, validators=[phone_validator])
    email = models.EmailField(blank=True)
    message = models.TextField(max_length=2000)
    product = models.ForeignKey("catalog.Product", null=True, blank=True, on_delete=models.SET_NULL, related_name="enquiries")
    is_handled = models.BooleanField(default=False)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-created_at"]
        verbose_name_plural = "enquiries"

    def __str__(self):
        return f"{self.name} ({self.created_at:%d %b %Y})"


class MediaFile(models.Model):
    """An uploaded photo (see core/storage.py)."""
    name = models.CharField(max_length=255, unique=True)
    data = models.BinaryField()

    def __str__(self):
        return self.name
