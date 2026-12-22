from django.urls import path

from . import views

app_name = "orders"
urlpatterns = [
    path("checkout/", views.checkout, name="checkout"),
    path("track/", views.track, name="track"),
    path("history/", views.history, name="history"),
    path("<str:order_number>/", views.detail, name="detail"),
    path("<str:order_number>/confirmation/", views.confirmation, name="confirmation"),
    path("<str:order_number>/cancel/", views.customer_cancel, name="cancel"),
]
