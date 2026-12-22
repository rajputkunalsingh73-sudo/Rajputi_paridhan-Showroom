from decimal import Decimal

from django import template

from core.utils import whatsapp_url

register = template.Library()


def _indian_group(number_str):
    if len(number_str) <= 3:
        return number_str
    head, tail = number_str[:-3], number_str[-3:]
    parts = []
    while len(head) > 2:
        parts.insert(0, head[-2:])
        head = head[:-2]
    if head:
        parts.insert(0, head)
    return ",".join(parts) + "," + tail


@register.filter
def inr(value):
    """Format a number as Indian rupees: 1234567.5 -> ₹12,34,567.50 (drops .00)."""
    try:
        amount = Decimal(value).quantize(Decimal("0.01"))
    except Exception:
        return ""
    whole, _, frac = f"{amount:.2f}".partition(".")
    text = _indian_group(whole)
    if frac != "00":
        text += "." + frac
    return "₹" + text


@register.simple_tag(takes_context=True)
def wa_product_link(context, product, size="", color="", quantity=1):
    shop = context.get("shop")
    request = context.get("request")
    if not shop or not shop.whatsapp_number:
        return ""
    url = request.build_absolute_uri(product.get_absolute_url()) if request else product.get_absolute_url()
    lines = [f"Hello! I am interested in: {product.name}", f"Price: {inr(product.price)}"]
    if size:
        lines.append(f"Size: {size}")
    if color:
        lines.append(f"Colour: {color}")
    lines.append(f"Quantity: {quantity}")
    lines.append(url)
    return whatsapp_url(shop.whatsapp_number, "\n".join(lines))


@register.filter
def index(sequence, i):
    try:
        return sequence[int(i)]
    except (IndexError, TypeError, ValueError):
        return ""


@register.simple_tag(takes_context=True)
def wa_link(context, message="Hello! I would like to know more about your collection."):
    """General WhatsApp chat link for the shop (no product). Empty when no WhatsApp number is set."""
    shop = context.get("shop")
    if not shop or not shop.whatsapp_number:
        return ""
    return whatsapp_url(shop.whatsapp_number, message)
