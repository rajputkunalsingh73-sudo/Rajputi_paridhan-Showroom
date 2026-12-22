from functools import wraps
from urllib.parse import quote

from django.conf import settings
from django.core.cache import cache
from django.http import HttpResponse


def client_ip(request):
    if settings.BEHIND_PROXY:
        forwarded = request.META.get("HTTP_X_FORWARDED_FOR", "")
        if forwarded:
            return forwarded.split(",")[0].strip()
    return request.META.get("REMOTE_ADDR", "unknown")


def ratelimit(name, limit, window, methods=("POST",)):
    """Simple per-IP fixed-window limiter. Uses Django's cache (use Redis/Memcached with several workers)."""

    def decorator(view):
        @wraps(view)
        def wrapped(request, *args, **kwargs):
            if request.method in methods:
                key = f"rl:{name}:{client_ip(request)}"
                cache.add(key, 0, window)
                try:
                    count = cache.incr(key)
                except ValueError:
                    cache.set(key, 1, window)
                    count = 1
                if count > limit:
                    return HttpResponse("Too many attempts. Please wait a few minutes and try again.", status=429, content_type="text/plain")
            return view(request, *args, **kwargs)

        return wrapped

    return decorator


def whatsapp_url(number, text):
    digits = "".join(ch for ch in (number or "") if ch.isdigit())
    if not digits:
        return ""
    return f"https://wa.me/{digits}?text={quote(text)}"
