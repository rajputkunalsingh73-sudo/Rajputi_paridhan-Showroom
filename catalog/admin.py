from django.contrib import admin

from .models import Category, Color, Product, Product360Frame, ProductImage, Size


class ProductImageInline(admin.TabularInline):
    model = ProductImage
    extra = 0


@admin.register(Product)
class ProductAdmin(admin.ModelAdmin):
    list_display = ("name", "sku", "category", "price", "stock", "is_published", "is_featured")
    list_filter = ("category", "is_published", "is_featured")
    search_fields = ("name", "sku")
    inlines = [ProductImageInline]


admin.site.register(Category)
admin.site.register(Size)
admin.site.register(Color)

admin.site.register(Product360Frame)
