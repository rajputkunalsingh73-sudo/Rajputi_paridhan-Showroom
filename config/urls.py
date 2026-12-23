from django.conf import settings
from django.conf.urls.static import static
from django.contrib import admin
from django.urls import include, path

from core.storage import serve_media

urlpatterns = [
    path("django-admin/", admin.site.urls),  # superuser-only; the shopkeeper uses /dashboard/
    path("dashboard/", include("dashboard.urls")),
    path("account/", include("accounts.urls")),
    path("cart/", include("cart.urls")),
    path("orders/", include("orders.urls")),
    path("payments/", include("payments.urls")),
    path("", include("catalog.urls")),
    path("", include("core.urls")),
]
if settings.STORAGES["default"]["BACKEND"] == "core.storage.DatabaseStorage":
    urlpatterns.insert(0, path("media/<path:path>", serve_media))
elif settings.DEBUG:
    urlpatterns += static(settings.MEDIA_URL, document_root=settings.MEDIA_ROOT)
