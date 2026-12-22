from django.contrib import messages
from django.http import JsonResponse
from django.shortcuts import get_object_or_404, redirect, render
from django.views.decorators.http import require_POST

from catalog.models import Product
from core.models import ShopProfile

from .cart import Cart, CartError


def _wants_json(request):
    return request.headers.get("x-requested-with") == "XMLHttpRequest"


def detail(request):
    cart = Cart(request)
    shop = ShopProfile.load()
    subtotal = cart.subtotal
    delivery = shop.delivery_for(subtotal) if cart.lines() else 0
    threshold = shop.free_delivery_above
    free_ship = None
    if cart.lines() and threshold and shop.delivery_charge:
        free_ship = {"remaining": max(threshold - subtotal, 0), "percent": int(min(subtotal / threshold, 1) * 100), "reached": subtotal >= threshold}
    return render(request, "cart/detail.html", {
        "free_ship": free_ship,
        "lines": cart.lines(), "subtotal": subtotal, "delivery": delivery, "total": subtotal + delivery,
        "has_problem": cart.has_problem, "meta_title": "Your cart",
    })


@require_POST
def add(request):
    cart = Cart(request)
    product = get_object_or_404(Product.objects.prefetch_related("sizes", "colors").select_related("category"), pk=request.POST.get("product_id") or 0)
    try:
        cart.add(product, request.POST.get("size", ""), request.POST.get("color", ""), request.POST.get("quantity", 1))
    except CartError as exc:
        if _wants_json(request):
            return JsonResponse({"ok": False, "message": str(exc)}, status=400)
        messages.error(request, str(exc))
        return redirect(product.get_absolute_url())
    if _wants_json(request):
        return JsonResponse({"ok": True, "count": len(cart), "message": f"{product.name} added to your cart."})
    if request.POST.get("buy_now"):
        return redirect("orders:checkout")
    messages.success(request, f"{product.name} added to your cart.")
    return redirect("cart:detail")


@require_POST
def update(request):
    cart = Cart(request)
    try:
        cart.set_quantity(request.POST.get("key", ""), request.POST.get("quantity", 1))
    except CartError as exc:
        messages.error(request, str(exc))
    return redirect("cart:detail")


@require_POST
def remove(request):
    Cart(request).remove(request.POST.get("key", ""))
    messages.info(request, "Item removed from your cart.")
    return redirect("cart:detail")
