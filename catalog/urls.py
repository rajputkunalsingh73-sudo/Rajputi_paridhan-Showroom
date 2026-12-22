from django.urls import path

from . import views

app_name = "catalog"
urlpatterns = [
    path("shop/", views.product_list, name="shop"),
    path("collections/", views.collections, name="collections"),
    path("collections/<slug:category_slug>/", views.product_list, name="category"),
    path("products/<slug:slug>/", views.product_detail, name="detail"),
    path("products/<slug:slug>/quick/", views.quick_view, name="quick"),
]
