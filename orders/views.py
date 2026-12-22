from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.http import Http404
from django.shortcuts import get_object_or_404, redirect, render
from django.views.decorators.http import require_POST

from accounts.models import Address
from cart.cart import Cart
from core.models import ShopProfile
from core.utils import ratelimit

from .forms import CheckoutForm, TrackForm
from .models import Order
from .services import OrderError, cancel_order, place_order

SESSION_ORDERS = "my_orders"


def _remember(request, order):
    ids = request.session.get(SESSION_ORDERS, [])
    if order.pk not in ids:
        ids.append(order.pk)
    request.session[SESSION_ORDERS] = ids[-20:]


def can_view(request, order):
    if request.user.is_authenticated and order.user_id == request.user.pk:
        return True
    return order.pk in request.session.get(SESSION_ORDERS, [])


def _initial(user):
    if not user.is_authenticated:
        return {}
    initial = {"full_name": user.first_name, "email": user.email}
    profile = getattr(user, "profile", None)
    if profile:
        initial["phone"] = profile.phone
    address = user.addresses.first()
    if address:
        initial.update(full_name=address.full_name, phone=address.phone, line1=address.line1, line2=address.line2,
                       city=address.city, state=address.state, pincode=address.pincode)
    return initial


@ratelimit("checkout", 30, 600)
def checkout(request):
    cart = Cart(request)
    shop = ShopProfile.load()
    if not cart.lines():
        messages.info(request, "Your cart is empty.")
        return redirect("catalog:shop")
    if cart.has_problem:
        messages.error(request, "Some items are no longer available in the quantity you chose. Please update your cart.")
        return redirect("cart:detail")
    form = CheckoutForm(request.POST or None, shop=shop, initial=_initial(request.user))
    if request.method == "POST" and form.is_valid():
        data = form.cleaned_data
        try:
            order = place_order(cart, data, request.user, data["payment_method"], shop)
        except OrderError as exc:
            messages.error(request, str(exc))
            return redirect("cart:detail")
        _remember(request, order)
        if request.user.is_authenticated and data.get("save_address") and not request.user.addresses.filter(line1=data["line1"], pincode=data["pincode"]).exists():
            Address.objects.create(user=request.user, full_name=data["full_name"], phone=data["phone"], line1=data["line1"],
                                   line2=data.get("line2", ""), city=data["city"], state=data["state"], pincode=data["pincode"],
                                   is_default=not request.user.addresses.exists())
        if order.payment_method == Order.PaymentMethod.ONLINE:
            return redirect("payments:pay", order_number=order.order_number)
        return redirect("orders:confirmation", order_number=order.order_number)
    subtotal = cart.subtotal
    delivery = shop.delivery_for(subtotal)
    return render(request, "orders/checkout.html", {
        "form": form, "lines": cart.lines(), "subtotal": subtotal, "delivery": delivery, "total": subtotal + delivery,
        "meta_title": "Checkout", "no_payment_method": not form.fields["payment_method"].choices,
    })


def confirmation(request, order_number):
    order = get_object_or_404(Order.objects.prefetch_related("items"), order_number=order_number)
    if not can_view(request, order):
        raise Http404
    return render(request, "orders/confirmation.html", {"order": order, "meta_title": f"Order {order.order_number}"})


@login_required
def history(request):
    orders = request.user.orders.prefetch_related("items")
    return render(request, "orders/history.html", {"orders": orders, "meta_title": "Your orders"})


@login_required
def detail(request, order_number):
    order = get_object_or_404(request.user.orders.prefetch_related("items", "events"), order_number=order_number)
    return render(request, "orders/detail.html", {"order": order, "meta_title": f"Order {order.order_number}"})


@ratelimit("track", 10, 600)
def track(request):
    form = TrackForm(request.POST or None)
    order = None
    if request.method == "POST" and form.is_valid():
        digits = "".join(ch for ch in form.cleaned_data["phone"] if ch.isdigit())[-10:]
        candidate = Order.objects.filter(order_number=form.cleaned_data["order_number"]).prefetch_related("items", "events").first()
        if candidate and digits and "".join(ch for ch in candidate.phone if ch.isdigit())[-10:] == digits:
            order = candidate
        else:
            messages.error(request, "We could not find an order with those details. Check the order number and phone number.")
    return render(request, "orders/track.html", {"form": form, "order": order, "meta_title": "Track your order"})


@require_POST
def customer_cancel(request, order_number):
    order = get_object_or_404(Order, order_number=order_number)
    if not can_view(request, order):
        raise Http404
    try:
        cancel_order(order.pk, None, "Cancelled by customer")
        messages.success(request, "Your order has been cancelled.")
    except OrderError as exc:
        messages.error(request, str(exc))
    return redirect("orders:confirmation", order_number=order.order_number)
