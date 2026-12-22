from django.contrib import messages
from django.contrib.auth import login
from django.contrib.auth.decorators import login_required
from django.contrib.auth.views import LoginView
from django.http import JsonResponse
from django.shortcuts import get_object_or_404, redirect, render
from django.utils.decorators import method_decorator
from django.views.decorators.http import require_POST

from catalog.models import Product
from core.utils import ratelimit

from .forms import AddressForm, EmailLoginForm, ProfileForm, RegisterForm
from .models import Address, Profile, WishlistItem


@ratelimit("register", 10, 3600)
def register(request):
    if request.user.is_authenticated:
        return redirect("accounts:profile")
    form = RegisterForm(request.POST or None)
    if request.method == "POST" and form.is_valid():
        user = form.save()
        login(request, user)
        messages.success(request, "Your account is ready.")
        return redirect(request.GET.get("next") if request.GET.get("next", "").startswith("/") and not request.GET.get("next", "").startswith("//") else "accounts:profile")
    return render(request, "accounts/register.html", {"form": form, "meta_title": "Create account"})


@method_decorator(ratelimit("login", 15, 600), name="dispatch")
class CustomerLoginView(LoginView):
    template_name = "accounts/login.html"
    authentication_form = EmailLoginForm
    redirect_authenticated_user = True
    extra_context = {"meta_title": "Sign in"}


@login_required
def profile(request):
    profile_obj, _ = Profile.objects.get_or_create(user=request.user)
    form = ProfileForm(request.POST or None, initial={"full_name": request.user.first_name, "phone": profile_obj.phone})
    if request.method == "POST" and form.is_valid():
        request.user.first_name = form.cleaned_data["full_name"]
        request.user.save(update_fields=["first_name"])
        profile_obj.phone = form.cleaned_data["phone"]
        profile_obj.save(update_fields=["phone"])
        messages.success(request, "Profile updated.")
        return redirect("accounts:profile")
    return render(request, "accounts/profile.html", {"form": form, "meta_title": "Your account"})


@login_required
def addresses(request):
    return render(request, "accounts/addresses.html", {"addresses": request.user.addresses.all(), "meta_title": "Saved addresses"})


@login_required
def address_edit(request, pk=None):
    instance = get_object_or_404(Address, pk=pk, user=request.user) if pk else None
    form = AddressForm(request.POST or None, instance=instance)
    if request.method == "POST" and form.is_valid():
        address = form.save(commit=False)
        address.user = request.user
        address.save()
        messages.success(request, "Address saved.")
        return redirect("accounts:addresses")
    return render(request, "accounts/address_form.html", {"form": form, "meta_title": "Address"})


@login_required
@require_POST
def address_delete(request, pk):
    get_object_or_404(Address, pk=pk, user=request.user).delete()
    messages.info(request, "Address removed.")
    return redirect("accounts:addresses")


@login_required
def wishlist(request):
    items = WishlistItem.objects.filter(user=request.user, product__is_published=True).select_related("product__category").prefetch_related("product__images")
    return render(request, "accounts/wishlist.html", {"products": [i.product for i in items], "meta_title": "Wishlist"})


@require_POST
def wishlist_toggle(request):
    wants_json = request.headers.get("x-requested-with") == "XMLHttpRequest"
    if not request.user.is_authenticated:
        if wants_json:
            return JsonResponse({"ok": False, "login": True}, status=401)
        return redirect(f"/account/login/?next={request.POST.get('next', '/')}")
    product = get_object_or_404(Product.objects.published(), pk=request.POST.get("product_id") or 0)
    item, created = WishlistItem.objects.get_or_create(user=request.user, product=product)
    if not created:
        item.delete()
    if wants_json:
        return JsonResponse({"ok": True, "wished": created})
    nxt = request.POST.get("next", "")
    return redirect(nxt if nxt.startswith("/") and not nxt.startswith("//") else "accounts:wishlist")
