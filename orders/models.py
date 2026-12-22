import secrets
import string

from django.conf import settings
from django.core.validators import MinValueValidator
from django.db import models
from django.utils import timezone

from accounts.models import pincode_validator
from core.models import phone_validator


def generate_order_number():
    alphabet = string.ascii_uppercase + string.digits
    return "RJ" + timezone.localdate().strftime("%y%m%d") + "".join(secrets.choice(alphabet) for _ in range(5))


class Order(models.Model):
    class Status(models.TextChoices):
        PENDING = "PENDING", "Pending"
        CONFIRMED = "CONFIRMED", "Confirmed"
        PROCESSING = "PROCESSING", "Being prepared"
        SHIPPED = "SHIPPED", "Shipped"
        DELIVERED = "DELIVERED", "Delivered"
        CANCELLED = "CANCELLED", "Cancelled"

    class PaymentMethod(models.TextChoices):
        COD = "COD", "Cash on Delivery"
        ONLINE = "ONLINE", "Online payment (UPI, card, net banking)"

    class PaymentStatus(models.TextChoices):
        PENDING = "PENDING", "Payment pending"
        PAID = "PAID", "Paid"
        FAILED = "FAILED", "Payment failed"
        REFUND_DUE = "REFUND_DUE", "Refund due"
        REFUNDED = "REFUNDED", "Refunded"
        VOID = "VOID", "Not charged"

    order_number = models.CharField(max_length=16, unique=True, default=generate_order_number, editable=False)
    user = models.ForeignKey(settings.AUTH_USER_MODEL, null=True, blank=True, on_delete=models.SET_NULL, related_name="orders")
    full_name = models.CharField(max_length=100)
    email = models.EmailField()
    phone = models.CharField(max_length=20, validators=[phone_validator])
    line1 = models.CharField(max_length=200)
    line2 = models.CharField(max_length=200, blank=True)
    city = models.CharField(max_length=80)
    state = models.CharField(max_length=80)
    pincode = models.CharField(max_length=6, validators=[pincode_validator])
    notes = models.TextField(blank=True, max_length=500)

    subtotal = models.DecimalField(max_digits=10, decimal_places=2, validators=[MinValueValidator(0)])
    discount_amount = models.DecimalField(max_digits=10, decimal_places=2, default=0)
    delivery_charge = models.DecimalField(max_digits=8, decimal_places=2, default=0)
    total = models.DecimalField(max_digits=10, decimal_places=2, validators=[MinValueValidator(0)])

    status = models.CharField(max_length=12, choices=Status.choices, default=Status.PENDING, db_index=True)
    payment_method = models.CharField(max_length=8, choices=PaymentMethod.choices)
    payment_status = models.CharField(max_length=12, choices=PaymentStatus.choices, default=PaymentStatus.PENDING, db_index=True)
    courier = models.CharField(max_length=80, blank=True)
    tracking_number = models.CharField(max_length=80, blank=True)
    stock_restored = models.BooleanField(default=False)
    created_at = models.DateTimeField(auto_now_add=True, db_index=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ["-created_at"]

    def __str__(self):
        return self.order_number

    @property
    def can_cancel(self):
        return self.status in (self.Status.PENDING, self.Status.CONFIRMED, self.Status.PROCESSING)

    @property
    def needs_online_payment(self):
        return (self.payment_method == self.PaymentMethod.ONLINE and self.payment_status in (self.PaymentStatus.PENDING, self.PaymentStatus.FAILED)
                and self.status != self.Status.CANCELLED)

    @property
    def address_lines(self):
        return [x for x in [self.line1, self.line2, f"{self.city}, {self.state} {self.pincode}"] if x]


class OrderItem(models.Model):
    order = models.ForeignKey(Order, on_delete=models.CASCADE, related_name="items")
    product = models.ForeignKey("catalog.Product", null=True, on_delete=models.SET_NULL, related_name="order_items")
    name = models.CharField(max_length=200)
    sku = models.CharField(max_length=40)
    size = models.CharField(max_length=30, blank=True)
    color = models.CharField(max_length=40, blank=True)
    unit_price = models.DecimalField(max_digits=10, decimal_places=2)
    quantity = models.PositiveIntegerField()
    line_total = models.DecimalField(max_digits=10, decimal_places=2)

    def __str__(self):
        return f"{self.quantity} x {self.name}"


class OrderEvent(models.Model):
    """Order history: every status/payment change with who made it."""

    order = models.ForeignKey(Order, on_delete=models.CASCADE, related_name="events")
    label = models.CharField(max_length=200)
    note = models.CharField(max_length=300, blank=True)
    by = models.ForeignKey(settings.AUTH_USER_MODEL, null=True, blank=True, on_delete=models.SET_NULL)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["created_at", "id"]
