from django.contrib.auth.views import LogoutView
from django.urls import path

from . import views

app_name = "dashboard"
urlpatterns = [
    path("login/", views.DashboardLoginView.as_view(), name="login"),
    path("logout/", LogoutView.as_view(next_page="dashboard:login"), name="logout"),
    path("", views.index, name="index"),
    path("upload/", views.upload_items, name="upload"),
    path("products/", views.product_list, name="product_list"),
    path("products/<int:pk>/spin/<str:action>/", views.product_spin, name="product_spin"),
    path("products/new/", views.product_edit, name="product_new"),
    path("products/<int:pk>/", views.product_edit, name="product_edit"),
    path("products/<int:pk>/delete/", views.product_delete, name="product_delete"),
    path("products/<int:pk>/toggle/<str:field>/", views.product_toggle, name="product_toggle"),
    path("products/<int:pk>/stock/", views.product_stock, name="product_stock"),
    path("images/<int:pk>/<str:action>/", views.image_action, name="image_action"),
    path("categories/", views.categories, name="categories"),
    path("categories/<int:pk>/", views.categories, name="categories_edit"),
    path("categories/<int:pk>/delete/", views.category_delete, name="categories_delete"),
    path("sizes/", views.sizes, name="sizes"),
    path("sizes/<int:pk>/", views.sizes, name="sizes_edit"),
    path("sizes/<int:pk>/delete/", views.size_delete, name="sizes_delete"),
    path("colors/", views.colors, name="colors"),
    path("colors/<int:pk>/", views.colors, name="colors_edit"),
    path("colors/<int:pk>/delete/", views.color_delete, name="colors_delete"),
    path("orders/", views.order_list, name="order_list"),
    path("orders/<str:order_number>/", views.order_detail, name="order_detail"),
    path("orders/<str:order_number>/update/", views.order_update, name="order_update"),
    path("orders/<str:order_number>/cancel/", views.order_cancel, name="order_cancel"),
    path("orders/<str:order_number>/refund/", views.order_refund, name="order_refund"),
    path("enquiries/", views.enquiries, name="enquiries"),
    path("enquiries/<int:pk>/toggle/", views.enquiry_toggle, name="enquiry_toggle"),
    path("settings/", views.settings_view, name="settings"),
]
