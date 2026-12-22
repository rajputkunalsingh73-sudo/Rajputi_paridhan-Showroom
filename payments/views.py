import json
import logging
from decimal import Decimal

from django.conf import settings
from django.contrib import messages
from django.http import Http404, HttpResponse, HttpResponseBadRequest
from django.shortcuts import get_object_or_404, redirect, render
from django.views.decorators.csrf import csrf_exempt
from django.views.decorators.http import require_POST

from core.utils import ratelimit
from orders.models import Order
from orders.views import can_view

from . import razorpay_client as rz
from .models import Payment
from .services import mark_failed, mark_paid, record_refund

logger = logging.getLogger(__name__)


@ratelimit("pay", 30, 600, methods=("GET", "POST"))
def pay(request, order_number):
    order = get_object_or_404(Order, order_number=order_number)
    if not can_view(request, order):
        raise Http404
    if not settings.RAZORPAY_ENABLED:
        messages.error(request, "Online payment is not available right now.")
        return redirect("orders:confirmation", order_number=order.order_number)
    if not order.needs_online_payment:
        return redirect("orders:confirmation", order_number=order.order_number)
    payment = order.payments.filter(status=Payment.Status.CREATED).first()
    if payment is None:
        try:
            remote = rz.create_order(order.total, receipt=order.order_number, notes={"order_number": order.order_number})
        except rz.RazorpayError as exc:
            logger.warning("Razorpay order creation failed for %s: %s", order.order_number, exc)
            messages.error(request, "We could not start the payment. Please try again in a moment.")
            return redirect("orders:confirmation", order_number=order.order_number)
        payment = Payment.objects.create(order=order, razorpay_order_id=remote["id"], amount=order.total)
    return render(request, "payments/pay.html", {
        "order": order, "payment": payment, "key_id": settings.RAZORPAY_KEY_ID,
        "amount_paise": rz.to_paise(order.total), "meta_title": "Pay securely",
    })


@require_POST
def verify(request):
    """Browser callback after Razorpay Checkout. Payment is accepted only if the signature verifies on the server."""
    order_id = request.POST.get("razorpay_order_id", "")
    payment_id = request.POST.get("razorpay_payment_id", "")
    signature = request.POST.get("razorpay_signature", "")
    payment = Payment.objects.filter(razorpay_order_id=order_id).select_related("order").first()
    if payment is None or not can_view(request, payment.order):
        raise Http404
    if not rz.verify_checkout_signature(order_id, payment_id, signature):
        logger.warning("Bad Razorpay signature for %s", order_id)
        messages.error(request, "We could not verify your payment. If money was deducted, it will be reconciled automatically; contact us with your order number.")
        return redirect("orders:confirmation", order_number=payment.order.order_number)
    mark_paid(order_id, payment_id, "checkout")
    messages.success(request, "Payment received. Thank you!")
    return redirect("orders:confirmation", order_number=payment.order.order_number)


@csrf_exempt
@require_POST
def webhook(request):
    """Razorpay server-to-server events. Authenticated by HMAC signature over the raw body."""
    if not settings.RAZORPAY_WEBHOOK_SECRET:
        return HttpResponse("Webhook not configured", status=503)
    body = request.body
    if not rz.verify_webhook_signature(body, request.headers.get("X-Razorpay-Signature", "")):
        return HttpResponse("Invalid signature", status=400)
    try:
        event = json.loads(body)
        kind = event["event"]
        payload = event.get("payload", {})
    except (ValueError, KeyError):
        return HttpResponseBadRequest("Bad payload")

    if kind in ("payment.captured", "order.paid"):
        entity = payload.get("payment", {}).get("entity", {})
        rz_order_id = entity.get("order_id") or payload.get("order", {}).get("entity", {}).get("id", "")
        if rz_order_id and entity.get("id"):
            mark_paid(rz_order_id, entity["id"], "webhook", amount_paise=entity.get("amount"))
    elif kind == "payment.failed":
        entity = payload.get("payment", {}).get("entity", {})
        if entity.get("order_id"):
            mark_failed(entity["order_id"], entity.get("id", ""))
    elif kind in ("refund.created", "refund.processed", "refund.failed"):
        entity = payload.get("refund", {}).get("entity", {})
        payment = Payment.objects.filter(razorpay_payment_id=entity.get("payment_id", "")).first()
        if payment:
            if kind == "refund.failed":
                payment.refund_status = Payment.RefundStatus.FAILED
                payment.save(update_fields=["refund_status", "updated_at"])
            else:
                record_refund(payment, entity.get("id", ""), Decimal(entity.get("amount", 0)) / 100, kind == "refund.processed")
    return HttpResponse("ok")
