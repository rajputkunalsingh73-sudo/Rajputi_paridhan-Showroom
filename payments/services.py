from decimal import Decimal

from django.db import transaction

from orders.models import Order
from orders.services import log

from .models import Payment


@transaction.atomic
def mark_paid(razorpay_order_id, razorpay_payment_id, via, amount_paise=None):
    """Idempotently record a verified payment. Returns the Payment, or None if unknown or the amount is wrong."""
    payment = Payment.objects.select_for_update().filter(razorpay_order_id=razorpay_order_id).first()
    if payment is None:
        return None
    if amount_paise is not None and int(amount_paise) != int((payment.amount * 100).quantize(Decimal("1"))):
        return None  # amount mismatch: never mark paid
    if payment.status == Payment.Status.PAID:
        return payment
    order = Order.objects.select_for_update().get(pk=payment.order_id)
    payment.status = Payment.Status.PAID
    payment.razorpay_payment_id = razorpay_payment_id
    payment.signature_verified = via == "checkout"
    payment.paid_via = via
    payment.save()
    if order.status == Order.Status.CANCELLED:
        order.payment_status = Order.PaymentStatus.REFUND_DUE
        order.save(update_fields=["payment_status", "updated_at"])
        log(order, "Payment received after cancellation", "Refund due.")
        return payment
    order.payment_status = Order.PaymentStatus.PAID
    if order.status == Order.Status.PENDING:
        order.status = Order.Status.CONFIRMED
    order.save(update_fields=["payment_status", "status", "updated_at"])
    log(order, "Payment received", f"Razorpay payment {razorpay_payment_id} ({via})")
    return payment


@transaction.atomic
def mark_failed(razorpay_order_id, razorpay_payment_id=""):
    payment = Payment.objects.select_for_update().filter(razorpay_order_id=razorpay_order_id).first()
    if payment is None or payment.status == Payment.Status.PAID:
        return payment
    payment.status = Payment.Status.FAILED
    if razorpay_payment_id:
        payment.razorpay_payment_id = razorpay_payment_id
    payment.save()
    order = payment.order
    if order.payment_status == Order.PaymentStatus.PENDING:
        order.payment_status = Order.PaymentStatus.FAILED
        order.save(update_fields=["payment_status", "updated_at"])
        log(order, "Payment failed", "The customer can retry from the order page.")
    return payment


@transaction.atomic
def record_refund(payment, refund_id, amount, processed, by=None, note=""):
    payment = Payment.objects.select_for_update().get(pk=payment.pk)
    payment.refund_id = refund_id or payment.refund_id
    payment.refund_amount = Decimal(amount)
    payment.refund_status = Payment.RefundStatus.PROCESSED if processed else Payment.RefundStatus.PENDING
    payment.save()
    order = Order.objects.select_for_update().get(pk=payment.order_id)
    if processed:
        order.payment_status = Order.PaymentStatus.REFUNDED
        order.save(update_fields=["payment_status", "updated_at"])
        log(order, f"Refund of ₹{Decimal(amount):.2f} processed", note, by)
    else:
        log(order, f"Refund of ₹{Decimal(amount):.2f} initiated", note, by)
    return payment
