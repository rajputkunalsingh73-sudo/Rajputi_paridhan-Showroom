def cart(request):
    data = request.session.get("cart", {}) if hasattr(request, "session") else {}
    return {"cart_count": sum(item.get("q", 0) for item in data.values())}
