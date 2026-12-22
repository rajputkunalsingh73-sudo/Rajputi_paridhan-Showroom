from collections import defaultdict
from decimal import Decimal

from django.conf import settings
from django.db import transaction

from catalog.models import Product

from .models import Order, OrderEvent, OrderItem


class OrderError(Exception):
    pass


def log(order, label, note="", by=None):
    OrderEvent.objects.create(order=order, label=label, note=note[:300], by=by if getattr(by, "pk", None) else None)


@transaction.atomic
def place_order(cart, data, user, payment_method, shop):
    """Create an order from the session cart. Prices and stock come from the database, never the browser."""
    lines = cart.lines()
    if not lines:
        raise OrderError("Your cart is empty.")
    if payment_method == Order.PaymentMethod.COD and not shop.cod_enabled:
        raise OrderError("Cash on Delivery is not available.")
    if payment_method == Order.PaymentMethod.ONLINE and not settings.RAZORPAY_ENABLED:
        raise OrderError("Online payment is not available right now.")
    if payment_method not in Order.PaymentMethod.values:
        raise OrderError("Choose a payment method.")

    needed = defaultdict(int)
    for line in lines:
        needed[line["product"].pk] += line["quantity"]
    products = {p.pk: p for p in Product.objects.select_for_update().filter(pk__in=needed, is_published=True)}
    for pid, qty in needed.items():
        product = products.get(pid)
        if product is None or product.stock < qty:
            name = product.name if product else "An item"
            raise OrderError(f"{name} does not have enough stock. Please update your cart.")

    subtotal = Decimal("0")
    discount = Decimal("0")
    for line in lines:
        product = products[line["product"].pk]
        subtotal += product.price * line["quantity"]
        if product.original_price and product.original_price > product.price:
            discount += (product.original_price - product.price) * line["quantity"]
    delivery = shop.delivery_for(subtotal)
    order = Order.objects.create(
        user=user if getattr(user, "is_authenticated", False) else None,
        full_name=data["full_name"], email=data["email"], phone=data["phone"],
        line1=data["line1"], line2=data.get("line2", ""), city=data["city"], state=data["state"], pincode=data["pincode"],
        notes=data.get("notes", ""), subtotal=subtotal, discount_amount=discount, delivery_charge=delivery,
        total=subtotal + delivery, payment_method=payment_method,
    )
    for line in lines:
        product = products[line["product"].pk]
        OrderItem.objects.create(
            order=order, product=product, name=product.name, sku=product.sku, size=line["size"], color=line["color"],
            unit_price=product.price, quantity=line["quantity"], line_total=product.price * line["quantity"],
        )
    for pid, qty in needed.items():
        product = products[pid]
        product.stock -= qty
        product.save(update_fields=["stock", "updated_at"])
    log(order, "Order placed", f"Payment method: {order.get_payment_method_display()}")
    cart.clear()
    return order


@transaction.atomic
def cancel_order(order_id, by=None, note=""):
    order = Order.objects.select_for_update().get(pk=order_id)
    if order.status == Order.Status.CANCELLED:
        return order
    if not order.can_cancel:
        raise OrderError("Shipped or delivered orders cannot be cancelled.")
    if not order.stock_restored:
        items = list(order.items.exclude(product=None))
        locked = {p.pk: p for p in Product.objects.select_for_update().filter(pk__in=[i.product_id for i in items])}
        for item in items:
            product = locked.get(item.product_id)
            if product:
                product.stock += item.quantity
                product.save(update_fields=["stock", "updated_at"])
        order.stock_restored = True
    order.status = Order.Status.CANCELLED
    if order.payment_status == Order.PaymentStatus.PAID:
        order.payment_status = Order.PaymentStatus.REFUND_DUE
    elif order.payment_status in (Order.PaymentStatus.PENDING, Order.PaymentStatus.FAILED):
        order.payment_status = Order.PaymentStatus.VOID
    order.save()
    log(order, "Order cancelled", note, by)
    if order.payment_status == Order.PaymentStatus.REFUND_DUE:
        log(order, "Refund due", "Customer paid online; refund must be issued.", by)
    return order


@transaction.atomic
def set_status(order_id, new_status, by=None, note=""):
    order = Order.objects.select_for_update().get(pk=order_id)
    if new_status not in Order.Status.values:
        raise OrderError("Unknown status.")
    if new_status == order.status:
        return order
    if new_status == Order.Status.CANCELLED:
        return cancel_order(order_id, by, note)
    if order.status == Order.Status.CANCELLED:
        raise OrderError("A cancelled order cannot be reopened. Ask the customer to place a new order.")
    if order.payment_method == Order.PaymentMethod.ONLINE and order.payment_status != Order.PaymentStatus.PAID and new_status != Order.Status.PENDING:
        raise OrderError("This online order has not been paid yet.")
    order.status = new_status
    if new_status == Order.Status.DELIVERED and order.payment_method == Order.PaymentMethod.COD and order.payment_status == Order.PaymentStatus.PENDING:
        order.payment_status = Order.PaymentStatus.PAID
        log(order, "Cash collected on delivery", "", by)
    order.save()
    log(order, f"Status changed to {order.get_status_display()}", note, by)
    return order


def release_unpaid(minutes):
    """Cancel online orders that were never paid and return their stock."""
    from datetime import timedelta

    from django.utils import timezone

    cutoff = timezone.now() - timedelta(minutes=minutes)
    stale = Order.objects.filter(
        payment_method=Order.PaymentMethod.ONLINE, payment_status__in=[Order.PaymentStatus.PENDING, Order.PaymentStatus.FAILED],
        status=Order.Status.PENDING, created_at__lt=cutoff,
    )
    count = 0
    for order in stale:
        cancel_order(order.pk, None, f"Payment not completed within {minutes} minutes")
        count += 1
    return count
