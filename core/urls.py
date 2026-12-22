from django.contrib.sitemaps.views import sitemap
from django.urls import path

from . import views
from .sitemaps import CategorySitemap, ProductSitemap, StaticSitemap

app_name = "core"
SITEMAPS = {"static": StaticSitemap, "products": ProductSitemap, "categories": CategorySitemap}

urlpatterns = [
    path("", views.home, name="home"),
    path("showroom/", views.showroom, name="showroom"),
    path("about/", views.about, name="about"),
    path("contact/", views.contact, name="contact"),
    path("policies/<slug:slug>/", views.policy, name="policy"),
    path("robots.txt", views.robots_txt, name="robots"),
    path("sitemap.xml", sitemap, {"sitemaps": SITEMAPS}, name="sitemap"),
]
