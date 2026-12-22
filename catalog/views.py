import json
from decimal import Decimal, InvalidOperation

from django.core.paginator import Paginator
from django.db.models import Q
from django.shortcuts import get_object_or_404, render

from .models import Category, Color, Product, Size

PER_PAGE = 12
# General body-measurement guide in inches (default content; shown with a "general guide" note on the product page).
SIZE_GUIDE = [
    ("XS", "32", "26", "35"), ("S", "34", "28", "37"), ("M", "36", "30", "39"),
    ("L", "38", "32", "41"), ("XL", "40", "34", "43"), ("XXL", "42", "36", "45"),
]
SORTS = {
    "new": "-created_at",
    "price_low": "price",
    "price_high": "-price",
    "name": "name",
}


def _decimal(value):
    try:
        number = Decimal(value)
        return number if number >= 0 else None
    except (InvalidOperation, TypeError):
        return None


def _selected(request, key, valid):
    """Multi-value GET parameter limited to known values (ignores anything made up)."""
    return [v for v in dict.fromkeys(request.GET.getlist(key)) if v in valid]


def product_list(request, category_slug=None):
    products = Product.objects.published().select_related("category").prefetch_related("images", "sizes", "colors")
    category = None
    if category_slug:
        category = get_object_or_404(Category, slug=category_slug, is_active=True)
        products = products.filter(category=category)
    elif request.GET.get("category"):
        category = Category.objects.filter(slug=request.GET["category"], is_active=True).first()
        if category:
            products = products.filter(category=category)

    q = request.GET.get("q", "").strip()[:100]
    if q:
        products = products.filter(Q(name__icontains=q) | Q(description__icontains=q) | Q(sku__icontains=q) | Q(fabric_details__icontains=q))
    min_price, max_price = _decimal(request.GET.get("min_price")), _decimal(request.GET.get("max_price"))
    if min_price is not None:
        products = products.filter(price__gte=min_price)
    if max_price is not None:
        products = products.filter(price__lte=max_price)
    availability = request.GET.get("availability", "")
    if availability == "in_stock":
        products = products.filter(stock__gt=0)

    all_sizes, all_colors = list(Size.objects.all()), list(Color.objects.all())
    sel_sizes = _selected(request, "size", {s.name for s in all_sizes})
    sel_colors = _selected(request, "color", {c.name for c in all_colors})
    if sel_sizes:
        products = products.filter(sizes__name__in=sel_sizes)
    if sel_colors:
        products = products.filter(colors__name__in=sel_colors)
    if sel_sizes or sel_colors:
        products = products.distinct()

    sort = request.GET.get("sort", "new")
    products = products.order_by(SORTS.get(sort, "-created_at"), "-id")

    page = Paginator(products, PER_PAGE).get_page(request.GET.get("page"))
    query = request.GET.copy()
    query.pop("page", None)

    # Removable "active filter" chips: each carries the URL that drops just that one filter.
    def without(key, value=None):
        params = request.GET.copy()
        params.pop("page", None)
        if isinstance(key, tuple):
            for k in key:
                params.pop(k, None)
        elif value is None:
            params.pop(key, None)
        else:
            kept = [v for v in params.getlist(key) if v != value]
            params.setlist(key, kept)
        qs = params.urlencode()
        base = request.path
        return f"{base}?{qs}" if qs else base

    chips = []
    if q:
        chips.append((f"Search: {q}", without("q")))
    if category and not category_slug:
        chips.append((category.name, without("category")))
    for name in sel_sizes:
        chips.append((f"Size {name}", without("size", name)))
    for name in sel_colors:
        chips.append((name, without("color", name)))
    if min_price is not None or max_price is not None:
        low = f"₹{int(min_price)}" if min_price is not None else "₹0"
        high = f"₹{int(max_price)}" if max_price is not None else "any"
        chips.append((f"Price {low} to {high}", without(("min_price", "max_price"))))
    if availability == "in_stock":
        chips.append(("In stock", without("availability")))

    return render(request, "catalog/product_list.html", {
        "page": page,
        "category": category,
        "categories": Category.objects.filter(is_active=True),
        "all_sizes": all_sizes, "all_colors": all_colors,
        "sel_sizes": sel_sizes, "sel_colors": sel_colors,
        "chips": chips, "filter_count": len(chips) - (1 if q else 0),
        "q": q, "min_price": request.GET.get("min_price", ""), "max_price": request.GET.get("max_price", ""),
        "availability": availability, "sort": sort,
        "querystring": query.urlencode(),
        "meta_title": category.name if category else ("Search results" if q else "Shop"),
        "meta_description": (category.description[:155] if category and category.description else "Browse traditional Rajputi clothing, sarees, dupattas and fabrics."),
    })


def collections(request):
    return render(request, "catalog/collections.html", {
        "categories": Category.objects.filter(is_active=True).prefetch_related("products__images"),
        "meta_title": "Collections",
    })


def product_detail(request, slug):
    product = get_object_or_404(Product.objects.published().select_related("category").prefetch_related("images", "sizes", "colors", "spin_frames"), slug=slug)
    base = Product.objects.published().exclude(pk=product.pk).select_related("category").prefetch_related("images", "sizes", "colors")
    similar = list(base.filter(category=product.category)[:4])
    if len(similar) < 4:
        similar += list(base.exclude(pk__in=[p.pk for p in similar]).filter(is_featured=True)[: 4 - len(similar)])
    primary = product.primary_image
    data = {
        "@context": "https://schema.org", "@type": "Product", "name": product.name, "sku": product.sku,
        "description": product.description[:500] or product.name,
        "image": [request.build_absolute_uri(i.image.url) for i in product.images.all()],
        "offers": {
            "@type": "Offer", "priceCurrency": "INR", "price": str(product.price),
            "availability": "https://schema.org/InStock" if product.in_stock else "https://schema.org/OutOfStock",
            "url": request.build_absolute_uri(product.get_absolute_url()),
        },
    }
    return render(request, "catalog/product_detail.html", {
        "product": product, "similar": similar, "size_guide": SIZE_GUIDE,
        "spin_urls": [f.image.url for f in product.spin_frames.all()] if product.has_spin else [],
        "jsonld": json.dumps(data).replace("</", "<\\/"),
        "meta_title": product.name,
        "meta_description": (product.description or f"{product.name} - {product.category.name}")[:155],
        "og_image": primary.image.url if primary else "",
        "og_type": "product",
    })


def quick_view(request, slug):
    product = get_object_or_404(Product.objects.published().prefetch_related("images", "sizes", "colors"), slug=slug)
    return render(request, "catalog/_quick_view.html", {"product": product})
