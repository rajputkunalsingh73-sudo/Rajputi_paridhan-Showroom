from datetime import timedelta

from django.contrib import messages
from django.contrib.auth import views as auth_views
from django.core.paginator import Paginator
from django.db import transaction
from django.db.models import Count, F, Q, Sum
from django.shortcuts import get_object_or_404, redirect, render
from django.utils import timezone
from django.utils.decorators import method_decorator
from django.views.decorators.http import require_POST

from catalog.models import Category, Color, Product, ProductImage, Size
from catalog.spin import MAX_FRAMES, MIN_FRAMES, clear_frames, replace_frames
from core.models import Enquiry, ShopProfile
from core.utils import ratelimit
from orders.models import Order
from orders.services import OrderError, cancel_order, log, set_status
from payments import razorpay_client as rz
from payments.models import Payment
from payments.services import record_refund

from django.core.exceptions import ValidationError
from django import forms as dj_forms

from .forms import CategoryForm, ColorForm, OrderUpdateForm, ProductForm, QuickUploadForm, RefundForm, ShopSettingsForm, SizeForm, SpinForm
from .permissions import shopkeeper_required


class DashboardAuthForm(auth_views.AuthenticationForm):
    username = dj_forms.CharField(label="Username or email", widget=dj_forms.TextInput(attrs={"autofocus": True}))

    def confirm_login_allowed(self, user):
        super().confirm_login_allowed(user)
        if not user.is_staff:
            raise ValidationError("This account does not have shopkeeper access.", code="no_access")


@method_decorator(ratelimit("dash-login", 10, 600), name="dispatch")
class DashboardLoginView(auth_views.LoginView):
    template_name = "dashboard/login.html"
    authentication_form = DashboardAuthForm
    redirect_authenticated_user = False

    def get_success_url(self):
        return self.get_redirect_url() or "/dashboard/"


@shopkeeper_required
def index(request):
    now = timezone.localtime()
    today = now.date()
    live = Order.objects.exclude(status=Order.Status.CANCELLED)
    paid_orders = live.filter(payment_status=Order.PaymentStatus.PAID)
    month_ago = timezone.now() - timedelta(days=30)
    low = Product.objects.filter(stock__lte=F("low_stock_threshold")).order_by("stock")
    open_statuses = [Order.Status.PENDING, Order.Status.CONFIRMED, Order.Status.PROCESSING]

    # last 7 days of orders (count and value) for the small bar chart
    days = []
    for back in range(6, -1, -1):
        d = today - timedelta(days=back)
        day_orders = live.filter(created_at__date=d)
        days.append({"label": d.strftime("%a"), "date": d, "count": day_orders.count(), "value": day_orders.aggregate(t=Sum("total"))["t"] or 0})
    peak = max((d["value"] for d in days), default=0) or 1
    for d in days:
        d["pct"] = int(d["value"] / peak * 100) if d["value"] else 0

    status_counts = {row["status"]: row["n"] for row in Order.objects.values("status").annotate(n=Count("id"))}
    pipeline = [(label, status_counts.get(value, 0), value) for value, label in Order.Status.choices if value != Order.Status.CANCELLED]
    stock_value = Product.objects.filter(stock__gt=0).aggregate(t=Sum(F("stock") * F("price")))["t"] or 0
    top = (Product.objects.filter(order_items__order__status__in=["PENDING", "CONFIRMED", "PROCESSING", "SHIPPED", "DELIVERED"])
           .annotate(sold=Sum("order_items__quantity")).filter(sold__gt=0).order_by("-sold")[:5])
    stats = {
        "products": Product.objects.count(),
        "published": Product.objects.filter(is_published=True).count(),
        "drafts": Product.objects.filter(is_published=False).count(),
        "out_of_stock": Product.objects.filter(stock=0).count(),
        "orders": Order.objects.count(),
        "orders_today": live.filter(created_at__date=today).count(),
        "pending": Order.objects.filter(status__in=open_statuses).count(),
        "completed": Order.objects.filter(status=Order.Status.DELIVERED).count(),
        "enquiries": Enquiry.objects.filter(is_handled=False).count(),
        "low_stock": low.count(),
        "stock_value": stock_value,
        "revenue_total": paid_orders.aggregate(t=Sum("total"))["t"] or 0,
        "revenue_30": paid_orders.filter(created_at__gte=month_ago).aggregate(t=Sum("total"))["t"] or 0,
        "week_orders": sum(d["count"] for d in days),
        "week_value": sum(d["value"] for d in days),
    }
    hour = now.hour
    return render(request, "dashboard/index.html", {
        "stats": stats, "days": days, "pipeline": pipeline, "top_products": top,
        "greeting": "Good morning" if hour < 12 else "Good afternoon" if hour < 17 else "Good evening",
        "low_products": low[:6], "recent_orders": Order.objects.all()[:6], "section": "home",
        "new_enquiries": Enquiry.objects.filter(is_handled=False)[:3],
    })


# ---------- products ----------
@shopkeeper_required
def product_list(request):
    qs = Product.objects.select_related("category").prefetch_related("images")
    q = request.GET.get("q", "").strip()
    if q:
        qs = qs.filter(Q(name__icontains=q) | Q(sku__icontains=q))
    if request.GET.get("filter") == "low":
        qs = qs.filter(stock__lte=F("low_stock_threshold"))
    elif request.GET.get("filter") == "draft":
        qs = qs.filter(is_published=False)
    page = Paginator(qs, 20).get_page(request.GET.get("page"))
    return render(request, "dashboard/product_list.html", {"page": page, "q": q, "section": "products"})


def _save_images(request, product, files):
    added = 0
    for f in files:
        try:
            ProductImage.add_from_upload(product, f)
            added += 1
        except ValidationError as exc:
            messages.error(request, "; ".join(exc.messages))
    return added


@shopkeeper_required
def product_edit(request, pk=None):
    product = get_object_or_404(Product, pk=pk) if pk else None
    form = ProductForm(request.POST or None, request.FILES or None, instance=product)
    if request.method == "POST" and form.is_valid():
        saved = form.save()
        added = _save_images(request, saved, form.cleaned_data.get("new_images", []))
        messages.success(request, f"Product saved{f' with {added} new photo(s)' if added else ''}.")
        return redirect("dashboard:product_edit", pk=saved.pk)
    spin_urls = [f.image.url for f in product.spin_frames.all()] if product else []
    return render(request, "dashboard/product_form.html", {"form": form, "product": product, "section": "products", "spin_urls": spin_urls, "spin_min": MIN_FRAMES, "spin_max": MAX_FRAMES})


@shopkeeper_required
@require_POST
def product_delete(request, pk):
    product = get_object_or_404(Product, pk=pk)
    for image in list(product.images.all()):
        image.delete()
    if product.order_items.exists():
        product.is_published = False
        product.save(update_fields=["is_published"])
        messages.info(request, "This product appears in past orders, so it was unpublished instead of deleted.")
    else:
        product.delete()
        messages.success(request, "Product deleted.")
    return redirect("dashboard:product_list")


@shopkeeper_required
@require_POST
def product_toggle(request, pk, field):
    if field not in ("is_published", "is_featured"):
        return redirect("dashboard:product_list")
    product = get_object_or_404(Product, pk=pk)
    setattr(product, field, not getattr(product, field))
    product.save(update_fields=[field, "updated_at"])
    messages.success(request, f"{product.name}: {'on' if getattr(product, field) else 'off'}.")
    return redirect(request.POST.get("next") if request.POST.get("next", "").startswith("/dashboard/") else "dashboard:product_list")


@shopkeeper_required
@require_POST
def image_action(request, pk, action):
    image = get_object_or_404(ProductImage, pk=pk)
    product = image.product
    if action == "delete":
        image.delete()
        messages.info(request, "Photo removed.")
    elif action == "primary":
        product.images.update(is_primary=False)
        image.is_primary = True
        image.save(update_fields=["is_primary"])
        messages.success(request, "Main photo changed.")
    return redirect("dashboard:product_edit", pk=product.pk)


@shopkeeper_required
@require_POST
def product_stock(request, pk):
    product = get_object_or_404(Product, pk=pk)
    try:
        product.stock = max(int(request.POST.get("stock", "")), 0)
        product.save(update_fields=["stock", "updated_at"])
        messages.success(request, f"Stock for {product.name} is now {product.stock}.")
    except ValueError:
        messages.error(request, "Enter a whole number.")
    return redirect(request.POST.get("next") if request.POST.get("next", "").startswith("/dashboard/") else "dashboard:product_list")


# ---------- categories, sizes, colours ----------
def _simple_crud(request, model, form_class, template_title, section, pk=None, list_template="dashboard/simple_list.html"):
    instance = get_object_or_404(model, pk=pk) if pk else None
    form = form_class(request.POST or None, request.FILES or None, instance=instance)
    if request.method == "POST" and form.is_valid():
        form.save()
        messages.success(request, f"{template_title} saved.")
        return redirect(f"dashboard:{section}")
    return render(request, list_template, {
        "form": form, "items": model.objects.all(), "title": template_title, "section": section, "editing": instance,
        "edit_url": f"dashboard:{section}_edit", "delete_url": f"dashboard:{section}_delete",
    })


@shopkeeper_required
def categories(request, pk=None):
    return _simple_crud(request, Category, CategoryForm, "Category", "categories", pk)


@shopkeeper_required
def sizes(request, pk=None):
    return _simple_crud(request, Size, SizeForm, "Size", "sizes", pk)


@shopkeeper_required
def colors(request, pk=None):
    return _simple_crud(request, Color, ColorForm, "Colour", "colors", pk)


def _delete(request, model, pk, redirect_name, label):
    obj = get_object_or_404(model, pk=pk)
    try:
        obj.delete()
        messages.success(request, f"{label} deleted.")
    except Exception:
        messages.error(request, f"This {label.lower()} is in use and cannot be deleted. Unpublish or edit it instead.")
    return redirect(redirect_name)


@shopkeeper_required
@require_POST
def category_delete(request, pk):
    return _delete(request, Category, pk, "dashboard:categories", "Category")


@shopkeeper_required
@require_POST
def size_delete(request, pk):
    return _delete(request, Size, pk, "dashboard:sizes", "Size")


@shopkeeper_required
@require_POST
def color_delete(request, pk):
    return _delete(request, Color, pk, "dashboard:colors", "Colour")


# ---------- orders ----------
@shopkeeper_required
def order_list(request):
    qs = Order.objects.prefetch_related("items")
    status = request.GET.get("status", "")
    if status in Order.Status.values:
        qs = qs.filter(status=status)
    pay = request.GET.get("payment", "")
    if pay in Order.PaymentStatus.values:
        qs = qs.filter(payment_status=pay)
    q = request.GET.get("q", "").strip()
    if q:
        qs = qs.filter(Q(order_number__icontains=q) | Q(full_name__icontains=q) | Q(phone__icontains=q) | Q(email__icontains=q))
    page = Paginator(qs, 20).get_page(request.GET.get("page"))
    return render(request, "dashboard/order_list.html", {
        "page": page, "status": status, "payment": pay, "q": q, "statuses": Order.Status.choices,
        "payment_statuses": Order.PaymentStatus.choices, "section": "orders",
    })


@shopkeeper_required
def order_detail(request, order_number):
    order = get_object_or_404(Order.objects.prefetch_related("items", "events", "payments"), order_number=order_number)
    update_form = OrderUpdateForm(initial={"status": order.status, "courier": order.courier, "tracking_number": order.tracking_number})
    payment = order.payments.filter(status=Payment.Status.PAID).first()
    refund_form = RefundForm(initial={"amount": order.total, "method": "razorpay" if payment else "manual"})
    return render(request, "dashboard/order_detail.html", {
        "order": order, "update_form": update_form, "refund_form": refund_form, "paid_payment": payment, "section": "orders",
    })


@shopkeeper_required
@require_POST
def order_update(request, order_number):
    order = get_object_or_404(Order, order_number=order_number)
    form = OrderUpdateForm(request.POST)
    if form.is_valid():
        d = form.cleaned_data
        try:
            if d["courier"] != order.courier or d["tracking_number"] != order.tracking_number:
                order.courier, order.tracking_number = d["courier"], d["tracking_number"]
                order.save(update_fields=["courier", "tracking_number", "updated_at"])
                log(order, "Shipping details updated", f"{d['courier']} {d['tracking_number']}".strip(), request.user)
            set_status(order.pk, d["status"], request.user, d["note"])
            messages.success(request, "Order updated.")
        except OrderError as exc:
            messages.error(request, str(exc))
    else:
        messages.error(request, "Could not update the order. Check the fields.")
    return redirect("dashboard:order_detail", order_number=order_number)


@shopkeeper_required
@require_POST
def order_cancel(request, order_number):
    order = get_object_or_404(Order, order_number=order_number)
    try:
        cancel_order(order.pk, request.user, request.POST.get("note", "Cancelled by shopkeeper"))
        messages.success(request, "Order cancelled and stock returned.")
    except OrderError as exc:
        messages.error(request, str(exc))
    return redirect("dashboard:order_detail", order_number=order_number)


@shopkeeper_required
@require_POST
def order_refund(request, order_number):
    order = get_object_or_404(Order, order_number=order_number)
    form = RefundForm(request.POST)
    payment = order.payments.filter(status=Payment.Status.PAID).first()
    if not form.is_valid():
        messages.error(request, "Enter a valid refund amount.")
    elif form.cleaned_data["amount"] > order.total:
        messages.error(request, "The refund cannot be more than the order total.")
    elif form.cleaned_data["method"] == "razorpay":
        if not payment:
            messages.error(request, "There is no online payment on this order. Use a manual refund instead.")
        else:
            try:
                remote = rz.refund_payment(payment.razorpay_payment_id, form.cleaned_data["amount"])
                record_refund(payment, remote.get("id", ""), form.cleaned_data["amount"], remote.get("status") == "processed", request.user, form.cleaned_data["note"])
                messages.success(request, "Refund requested from Razorpay. The status updates when Razorpay confirms it.")
            except rz.RazorpayError as exc:
                messages.error(request, f"Razorpay refund failed: {exc}")
    else:
        if payment:
            record_refund(payment, "", form.cleaned_data["amount"], True, request.user, form.cleaned_data["note"] or "Refunded manually")
        else:
            order.payment_status = Order.PaymentStatus.REFUNDED
            order.save(update_fields=["payment_status", "updated_at"])
            log(order, f"Refund of ₹{form.cleaned_data['amount']:.2f} recorded", form.cleaned_data["note"] or "Refunded manually", request.user)
        messages.success(request, "Refund recorded.")
    return redirect("dashboard:order_detail", order_number=order_number)


# ---------- enquiries and settings ----------
@shopkeeper_required
def enquiries(request):
    page = Paginator(Enquiry.objects.select_related("product"), 20).get_page(request.GET.get("page"))
    return render(request, "dashboard/enquiries.html", {"page": page, "section": "enquiries"})


@shopkeeper_required
@require_POST
def enquiry_toggle(request, pk):
    enquiry = get_object_or_404(Enquiry, pk=pk)
    enquiry.is_handled = not enquiry.is_handled
    enquiry.save(update_fields=["is_handled"])
    return redirect("dashboard:enquiries")


@shopkeeper_required
def settings_view(request):
    shop = ShopProfile.load()
    form = ShopSettingsForm(request.POST or None, request.FILES or None, instance=shop)
    if request.method == "POST" and form.is_valid():
        form.save()
        messages.success(request, "Shop settings saved.")
        return redirect("dashboard:settings")
    groups = [
        ("Shop identity", "Name, logo and the home page picture.", ["shop_name", "shop_name_hindi", "tagline", "tagline_hindi", "owner_name", "logo", "hero_image", "about_text"]),
        ("Contact and showroom", "Shown in the footer, the contact page and on product pages.", ["address", "phone", "phone_secondary", "whatsapp_number", "email", "business_hours", "maps_url", "maps_embed_url"]),
        ("Social links", "", ["instagram_url", "facebook_url", "whatsapp_group_url"]),
        ("Delivery and payment", "Cash on Delivery can be switched off here. Online payment is set up separately.", ["delivery_charge", "free_delivery_above", "cod_enabled"]),
        ("Policies", "Shown on the Shipping, Returns, Privacy and Terms pages.", ["shipping_policy", "return_policy", "privacy_policy", "terms"]),
    ]
    used = {n for _, _, names in groups for n in names}
    return render(request, "dashboard/settings.html", {"form": form, "section": "settings", "groups": groups, "ungrouped": [f for f in form if f.name not in used]})


# ---------- the simple upload page and 360° views ----------
@shopkeeper_required
def upload_items(request):
    form = QuickUploadForm(request.POST or None, request.FILES or None)
    if request.method == "POST" and form.is_valid():
        with transaction.atomic():
            product = form.save()
            added = _save_images(request, product, form.cleaned_data.get("new_images", []))
            if form.processed_spin:
                replace_frames(product, form.processed_spin)
        extra = f" and a 360° view of {product.spin_count} photos" if product.spin_count else ""
        messages.success(request, f"“{product.name}” was added with {added} photo(s){extra}. You can add the next item below.")
        request.session["just_published"] = product.pk
        return redirect("dashboard:upload")
    recent = Product.objects.select_related("category").prefetch_related("images").order_by("-created_at")[:6]
    published = None
    if request.method == "GET" and request.session.get("just_published"):
        published = Product.objects.filter(pk=request.session.pop("just_published")).select_related("category").prefetch_related("images").first()
        if published:
            list(messages.get_messages(request))  # the success panel replaces the plain message
    return render(request, "dashboard/upload.html", {"form": form, "recent": recent, "published": published, "section": "upload", "spin_min": MIN_FRAMES, "spin_max": MAX_FRAMES})


@shopkeeper_required
@require_POST
def product_spin(request, pk, action):
    product = get_object_or_404(Product, pk=pk)
    if action == "delete":
        clear_frames(product)
        messages.info(request, "The 360° view was removed.")
    elif action == "replace":
        form = SpinForm(request.POST, request.FILES)
        if form.is_valid():
            replace_frames(product, form.processed)
            messages.success(request, f"360° view saved with {product.spin_count} photos.")
        else:
            for errors in form.errors.values():
                for error in errors:
                    messages.error(request, error)
    return redirect("dashboard:product_edit", pk=product.pk)
