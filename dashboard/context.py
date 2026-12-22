from core.models import Enquiry
from orders.models import Order


def nav_badges(request):
    """Small counters for the dashboard menu. Only computed for signed-in staff inside /dashboard/."""
    user = getattr(request, "user", None)
    if not (user and user.is_authenticated and user.is_staff and request.path.startswith("/dashboard/")):
        return {}
    return {
        "nav_open_orders": Order.objects.filter(status__in=[Order.Status.PENDING, Order.Status.CONFIRMED, Order.Status.PROCESSING]).count(),
        "nav_new_enquiries": Enquiry.objects.filter(is_handled=False).count(),
    }
