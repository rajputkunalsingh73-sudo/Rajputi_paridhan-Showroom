from django.utils.functional import lazy

from .models import WishlistItem


def _ids(user):
    return set(WishlistItem.objects.filter(user=user).values_list("product_id", flat=True))


def wishlist(request):
    user = getattr(request, "user", None)
    if user is not None and user.is_authenticated:
        return {"wishlist_ids": lazy(_ids, set)(user)}
    return {"wishlist_ids": set()}
