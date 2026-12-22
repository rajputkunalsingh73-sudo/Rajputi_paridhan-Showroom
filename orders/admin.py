from django.contrib import admin

from .models import Order, OrderEvent, OrderItem


class ItemInline(admin.TabularInline):
    model = OrderItem
    extra = 0


@admin.register(Order)
class OrderAdmin(admin.ModelAdmin):
    list_display = ("order_number", "full_name", "total", "status", "payment_status", "created_at")
    list_filter = ("status", "payment_status", "payment_method")
    search_fields = ("order_number", "full_name", "phone", "email")
    inlines = [ItemInline]


admin.site.register(OrderEvent)
