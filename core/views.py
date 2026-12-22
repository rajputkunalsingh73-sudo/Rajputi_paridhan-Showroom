import json

from django.contrib import messages
from django.http import Http404, HttpResponse
from django.shortcuts import redirect, render
from django.urls import reverse
from django.views.decorators.http import require_GET

from django.db.models import Sum

from catalog.models import Category, Product

from .forms import EnquiryForm
from .models import ShopProfile
from .utils import ratelimit


CAPTIONS = [
    ("हर रंग के कपड़े", "Fabrics in every colour", "Folded and stacked, shelf after shelf.", 0.16, 0.38),
    ("कढ़ाई वाले सेट", "Embroidered sets", "Look closer at the work on each piece.", 0.42, 0.70),
    ("चूड़ियाँ और बहुत कुछ", "Bangles and more", "Find the finishing touches at the back.", 0.74, 0.90),
    ("हमसे मिलने आइए", "Visit us", "See the fabrics in person.", 0.93, 1.0),
]
CHAPTER_IMAGES = ["showroom/images/ch-left.webp", "showroom/images/ch-right.webp", "showroom/images/ch-rear.webp", "showroom/images/ch-front.webp"]


# The five collections shown as big cards on the home page: (category name, label shown, Hindi label, short line).
# They are matched to real categories by name, so renaming or hiding a category in the dashboard just drops its card.
HOME_COLLECTIONS = [
    ("Dulhan Poshak", "Bridal Poshak", "दुल्हन पोशाक", "Heavy zari and gota work for the wedding day."),
    ("Rajputi Poshak", "Rajputi Poshak", "राजपूती पोशाक", "The classic five-piece look, made the traditional way."),
    ("Cotton Suit", "Cotton Suits", "कॉटन सूट", "Soft, breathable sets for every day."),
    ("Odhni", "Odhni", "ओढ़नी", "Bandhani, lehariya and embroidered odhnis."),
    ("Festive Wear", "Festive Wear", "त्योहार पोशाक", "Pieces for Teej, Gangaur, Diwali and family functions."),
]


def _collection_cards():
    by_name = {c.name.lower(): c for c in Category.objects.filter(is_active=True).prefetch_related("products__images")}
    cards = []
    for name, label, hindi, blurb in HOME_COLLECTIONS:
        category = by_name.get(name.lower())
        if category:
            cards.append({"category": category, "label": label, "hindi": hindi, "blurb": blurb, "cover": category.cover,
                          "count": sum(1 for p in category.products.all() if p.is_published)})
    return cards


def _bestsellers(limit=4):
    """Products with the most units sold in real, non-cancelled orders. Empty until the shop has sales."""
    rows = (Product.objects.published()
            .filter(order_items__order__status__in=["PENDING", "CONFIRMED", "PROCESSING", "SHIPPED", "DELIVERED"])
            .annotate(sold=Sum("order_items__quantity")).filter(sold__gt=0).order_by("-sold", "-id")[:limit])
    ids = [p.pk for p in rows]
    products = {p.pk: p for p in Product.objects.filter(pk__in=ids).select_related("category").prefetch_related("images", "sizes", "colors")}
    return [products[i] for i in ids if i in products]


def home(request):
    base = Product.objects.published().select_related("category").prefetch_related("images", "sizes", "colors")
    featured = list(base.filter(is_featured=True)[:8])
    featured_is_curated = bool(featured)
    featured = featured or list(base[:8])
    new_arrivals = list(base.order_by("-created_at", "-id")[:4])
    categories = Category.objects.filter(is_active=True).prefetch_related("products__images")[:6]
    shop = ShopProfile.load()
    jsonld = json.dumps({"@context": "https://schema.org", "@type": "ClothingStore", "name": shop.shop_name,
                         "url": request.build_absolute_uri("/")}).replace("</", "<\\/")
    return render(request, "core/home.html", {
        "featured": featured,
        "featured_is_curated": featured_is_curated,
        "new_arrivals": new_arrivals,
        "bestsellers": _bestsellers(),
        "collection_cards": _collection_cards(),
        "categories": categories,
        "captions": CAPTIONS,
        "chapter_images": CHAPTER_IMAGES,
        "jsonld": jsonld,
    })


def showroom(request):
    """The 3D showroom is the opening of the home page; the old URL simply points there."""
    return redirect(f"{reverse('core:home')}#showroom", permanent=True)


def about(request):
    return render(request, "core/about.html", {"meta_title": "About us"})


@ratelimit("contact", 5, 600)
def contact(request):
    form = EnquiryForm(request.POST or None)
    if request.method == "POST" and form.is_valid():
        enquiry = form.save(commit=False)
        enquiry.save()
        messages.success(request, "Thank you. We have your message and will reply soon.")
        return redirect("core:contact")
    return render(request, "core/contact.html", {"form": form, "meta_title": "Contact"})


POLICIES = {
    "shipping": ("Shipping policy", "shipping_policy"),
    "returns": ("Returns and refunds", "return_policy"),
    "privacy": ("Privacy policy", "privacy_policy"),
    "terms": ("Terms and conditions", "terms"),
}


def policy(request, slug):
    if slug not in POLICIES:
        raise Http404
    title, field = POLICIES[slug]
    return render(request, "core/policy.html", {
        "title": title, "body": getattr(ShopProfile.load(), field), "meta_title": title,
    })


@require_GET
def robots_txt(request):
    lines = [
        "User-agent: *",
        "Disallow: /dashboard/",
        "Disallow: /cart/",
        "Disallow: /orders/",
        "Disallow: /payments/",
        "Disallow: /account/",
        f"Sitemap: {request.build_absolute_uri('/sitemap.xml')}",
    ]
    return HttpResponse("\n".join(lines) + "\n", content_type="text/plain")
