"""Minimal Razorpay REST client + signature checks. Secrets are read from settings (environment variables)."""
import hashlib
import hmac
from decimal import Decimal

import requests
from django.conf import settings

API = "https://api.razorpay.com/v1"
TIMEOUT = 15


class RazorpayError(Exception):
    pass


def to_paise(amount):
    return int((Decimal(amount) * 100).quantize(Decimal("1")))


def _post(path, payload):
    try:
        response = requests.post(f"{API}{path}", json=payload, auth=(settings.RAZORPAY_KEY_ID, settings.RAZORPAY_KEY_SECRET), timeout=TIMEOUT)
    except requests.RequestException as exc:
        raise RazorpayError("Could not reach the payment provider.") from exc
    if response.status_code >= 400:
        raise RazorpayError(f"Payment provider error ({response.status_code}).")
    return response.json()


def create_order(amount, receipt, notes=None):
    return _post("/orders", {"amount": to_paise(amount), "currency": "INR", "receipt": receipt, "notes": notes or {}})


def refund_payment(payment_id, amount):
    return _post(f"/payments/{payment_id}/refund", {"amount": to_paise(amount)})


def verify_checkout_signature(razorpay_order_id, razorpay_payment_id, signature, secret=None):
    """Razorpay signs 'order_id|payment_id' with the key secret (HMAC-SHA256, hex)."""
    secret = secret if secret is not None else settings.RAZORPAY_KEY_SECRET
    if not (secret and razorpay_order_id and razorpay_payment_id and signature):
        return False
    expected = hmac.new(secret.encode(), f"{razorpay_order_id}|{razorpay_payment_id}".encode(), hashlib.sha256).hexdigest()
    return hmac.compare_digest(expected, signature)


def verify_webhook_signature(body: bytes, signature, secret=None):
    secret = secret if secret is not None else settings.RAZORPAY_WEBHOOK_SECRET
    if not (secret and signature):
        return False
    expected = hmac.new(secret.encode(), body, hashlib.sha256).hexdigest()
    return hmac.compare_digest(expected, signature)
