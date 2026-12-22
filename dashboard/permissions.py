from functools import wraps

from django.contrib.auth import REDIRECT_FIELD_NAME
from django.contrib.auth.views import redirect_to_login
from django.core.exceptions import PermissionDenied


def shopkeeper_required(view):
    """Only signed-in staff (shopkeepers) may use the dashboard. Customers get a 403; anonymous users go to the dashboard login."""

    @wraps(view)
    def wrapped(request, *args, **kwargs):
        if not request.user.is_authenticated:
            return redirect_to_login(request.get_full_path(), "dashboard:login", REDIRECT_FIELD_NAME)
        if not (request.user.is_staff and request.user.is_active):
            raise PermissionDenied
        return view(request, *args, **kwargs)

    return wrapped
