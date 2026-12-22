import uuid
from decimal import Decimal

from django.core.exceptions import ValidationError
from django.core.validators import MinValueValidator
from django.db import models
from django.db.models import Q
from django.urls import reverse
from django.utils.text import slugify

from .images import process_upload


def _unique_slug(model, base, instance_pk=None, field="slug"):
    base = slugify(base)[:180] or "item"
    slug, n = base, 2
    while model.objects.filter(**{field: slug}).exclude(pk=instance_pk).exists():
        slug = f"{base}-{n}"
        n += 1
    return slug


class Category(models.Model):
    name = models.CharField(max_length=100, unique=True)
    name_hindi = models.CharField("Name in Hindi", max_length=100, blank=True)
    slug = models.SlugField(max_length=120, unique=True, blank=True)
    description = models.TextField(blank=True)
    image = models.ImageField(upload_to="categories/", blank=True)
    is_active = models.BooleanField(default=True)
    position = models.PositiveIntegerField(default=0)

    class Meta:
        ordering = ["position", "name"]
        verbose_name_plural = "categories"

    def __str__(self):
        return self.name

    def save(self, *args, **kwargs):
        if not self.slug:
            self.slug = _unique_slug(Category, self.name, self.pk)
        super().save(*args, **kwargs)

    def get_absolute_url(self):
        return reverse("catalog:category", args=[self.slug])

    @property
    def cover(self):
        """Category photo if the shopkeeper uploaded one, else the first published product's photo."""
        if self.image:
            return self.image
        for product in self.products.all():
            if product.is_published and product.primary_image:
                return product.primary_image.image
        return None


class Size(models.Model):
    name = models.CharField(max_length=30, unique=True)
    position = models.PositiveIntegerField(default=0)

    class Meta:
        ordering = ["position", "name"]

    def __str__(self):
        return self.name


class Color(models.Model):
    name = models.CharField(max_length=40, unique=True)
    hex_code = models.CharField(max_length=7, blank=True, help_text="Optional, e.g. #7a1f2e")

    class Meta:
        ordering = ["name"]

    def __str__(self):
        return self.name

    def clean(self):
        if self.hex_code and not (len(self.hex_code) == 7 and self.hex_code.startswith("#") and all(c in "0123456789abcdefABCDEF" for c in self.hex_code[1:])):
            raise ValidationError({"hex_code": "Use a colour like #7a1f2e."})


class ProductQuerySet(models.QuerySet):
    def published(self):
        return self.filter(is_published=True, category__is_active=True)


class Product(models.Model):
    name = models.CharField(max_length=200)
    slug = models.SlugField(max_length=220, unique=True, blank=True)
    sku = models.CharField("SKU", max_length=40, unique=True)
    category = models.ForeignKey(Category, on_delete=models.PROTECT, related_name="products")
    description = models.TextField(blank=True)
    fabric_details = models.CharField(max_length=300, blank=True)
    embroidery = models.CharField(max_length=200, blank=True, help_text="e.g. Zari and gota patti work on the border")
    care_instructions = models.CharField(max_length=300, blank=True, help_text="e.g. Dry clean only")
    specifications = models.TextField(blank=True, help_text="One per line, as Label: value")
    price = models.DecimalField("Selling price (INR)", max_digits=10, decimal_places=2, validators=[MinValueValidator(Decimal("1"))])
    original_price = models.DecimalField("Original price (INR)", max_digits=10, decimal_places=2, null=True, blank=True, help_text="Fill in to show a discount.")
    stock = models.PositiveIntegerField(default=0)
    low_stock_threshold = models.PositiveIntegerField(default=3)
    sizes = models.ManyToManyField(Size, blank=True, related_name="products")
    colors = models.ManyToManyField(Color, blank=True, related_name="products")
    is_featured = models.BooleanField(default=False)
    is_published = models.BooleanField(default=True)
    spin_count = models.PositiveSmallIntegerField(default=0, editable=False, help_text="Number of 360° frames (0 = no 360° view)")
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    objects = ProductQuerySet.as_manager()

    class Meta:
        ordering = ["-created_at"]
        indexes = [models.Index(fields=["is_published", "-created_at"])]

    def __str__(self):
        return f"{self.name} ({self.sku})"

    def clean(self):
        if self.original_price is not None and self.price is not None and self.original_price < self.price:
            raise ValidationError({"original_price": "Original price must not be lower than the selling price."})

    def save(self, *args, **kwargs):
        if not self.slug:
            self.slug = _unique_slug(Product, self.name, self.pk)
        super().save(*args, **kwargs)

    def get_absolute_url(self):
        return reverse("catalog:detail", args=[self.slug])

    @property
    def discount_percent(self):
        if self.original_price and self.original_price > self.price:
            return int(round((self.original_price - self.price) / self.original_price * 100))
        return 0

    @property
    def has_spin(self):
        return self.spin_count >= 8

    @property
    def in_stock(self):
        return self.stock > 0

    @property
    def is_low_stock(self):
        return 0 < self.stock <= self.low_stock_threshold

    @property
    def availability_label(self):
        if not self.in_stock:
            return "Out of stock"
        if self.is_low_stock:
            return f"Only {self.stock} left"
        return "In stock"

    @property
    def primary_image(self):
        images = list(self.images.all())  # uses prefetch cache when present
        if not images:
            return None
        for image in images:
            if image.is_primary:
                return image
        return images[0]

    @property
    def secondary_image(self):
        images = list(self.images.all())
        primary = self.primary_image
        for image in images:
            if image is not primary and image.pk != getattr(primary, "pk", None):
                return image
        return None

    @property
    def spec_lines(self):
        pairs = []
        for line in self.specifications.splitlines():
            if ":" in line:
                label, value = line.split(":", 1)
                pairs.append((label.strip(), value.strip()))
        return pairs


def product_image_path(instance, filename):
    return f"products/{uuid.uuid4().hex}.webp"


def product_thumb_path(instance, filename):
    return f"products/thumbs/{uuid.uuid4().hex}.webp"


class ProductImage(models.Model):
    product = models.ForeignKey(Product, on_delete=models.CASCADE, related_name="images")
    image = models.ImageField(upload_to=product_image_path)
    thumb = models.ImageField(upload_to=product_thumb_path, blank=True)
    alt_text = models.CharField(max_length=200, blank=True)
    position = models.PositiveIntegerField(default=0)
    is_primary = models.BooleanField(default=False)

    class Meta:
        ordering = ["-is_primary", "position", "id"]

    def __str__(self):
        return f"Photo of {self.product.name}"

    @classmethod
    def add_from_upload(cls, product, uploaded):
        main, thumb, stem = process_upload(uploaded)
        has_any = product.images.exists()
        obj = cls(product=product, alt_text=product.name, is_primary=not has_any, position=product.images.count())
        obj.image.save(f"{stem}.webp", main, save=False)
        obj.thumb.save(f"{stem}-thumb.webp", thumb, save=False)
        obj.save()
        return obj

    def delete(self, *args, **kwargs):
        was_primary = self.is_primary
        product = self.product
        image_name, thumb_name = self.image.name, self.thumb.name
        super().delete(*args, **kwargs)
        for name in (image_name, thumb_name):
            if name:
                self.image.storage.delete(name)
        if was_primary:
            first = product.images.first()
            if first:
                first.is_primary = True
                first.save(update_fields=["is_primary"])


def spin_frame_path(instance, filename):
    return f"spin/{instance.product_id}/{uuid.uuid4().hex}.webp"


class Product360Frame(models.Model):
    """One photo of a 360-degree turn around a product."""

    product = models.ForeignKey(Product, on_delete=models.CASCADE, related_name="spin_frames")
    image = models.ImageField(upload_to=spin_frame_path)
    position = models.PositiveIntegerField(default=0)

    class Meta:
        ordering = ["position", "id"]

    def __str__(self):
        return f"360° frame {self.position} of {self.product_id}"
