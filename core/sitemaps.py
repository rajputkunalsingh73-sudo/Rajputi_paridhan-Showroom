from django.contrib.sitemaps import Sitemap
from django.urls import reverse

from catalog.models import Category, Product


class StaticSitemap(Sitemap):
    priority = 0.6

    def items(self):
        return ["core:home", "core:about", "core:contact", "catalog:shop", "catalog:collections"]

    def location(self, item):
        return reverse(item)


class ProductSitemap(Sitemap):
    priority = 0.8

    def items(self):
        return Product.objects.published()

    def lastmod(self, obj):
        return obj.updated_at


class CategorySitemap(Sitemap):
    priority = 0.7

    def items(self):
        return Category.objects.filter(is_active=True)
