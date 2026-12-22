from django.conf import settings

from catalog.models import Category

from .models import ShopProfile


def shop(request):
    return {
        "shop": ShopProfile.load(),
        "razorpay_enabled": settings.RAZORPAY_ENABLED,
        "csp_nonce": getattr(request, "csp_nonce", ""),
        "footer_categories": Category.objects.filter(is_active=True)[:6],
    }
