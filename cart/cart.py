from decimal import Decimal

from catalog.models import Product

SESSION_KEY = "cart"
MAX_LINE_QTY = 20


class CartError(Exception):
    pass


class Cart:
    """Session cart. Stores only ids/choices/quantities; prices and stock are always read from the database."""

    def __init__(self, request):
        self.session = request.session
        self.data = self.session.get(SESSION_KEY, {})
        self._lines = None

    @staticmethod
    def make_key(product_id, size, color):
        return f"{product_id}|{size}|{color}"

    def _save(self):
        self.session[SESSION_KEY] = self.data
        self.session.modified = True
        self._lines = None

    def __len__(self):
        return sum(item["q"] for item in self.data.values())

    def add(self, product, size, color, quantity):
        if not product.is_published or not product.category.is_active:
            raise CartError("This product is not available.")
        if not product.in_stock:
            raise CartError("Sorry, this product is out of stock.")
        sizes = [s.name for s in product.sizes.all()]
        colors = [c.name for c in product.colors.all()]
        if sizes and size not in sizes:
            raise CartError("Please choose a size.")
        if colors and color not in colors:
            raise CartError("Please choose a colour.")
        size = size if sizes else ""
        color = color if colors else ""
        try:
            quantity = int(quantity)
        except (TypeError, ValueError):
            raise CartError("Enter a valid quantity.")
        if quantity < 1:
            raise CartError("Quantity must be at least 1.")
        key = self.make_key(product.pk, size, color)
        existing = self.data.get(key, {}).get("q", 0)
        # Stock is shared by every size/colour of the product, so count all lines of this product.
        in_cart_other = sum(i["q"] for k, i in self.data.items() if i["p"] == product.pk and k != key)
        allowed = min(product.stock - in_cart_other, MAX_LINE_QTY)
        if existing + quantity > allowed:
            raise CartError(f"Only {max(allowed - existing, 0)} more can be added (stock: {product.stock}).")
        self.data[key] = {"p": product.pk, "s": size, "c": color, "q": existing + quantity}
        self._save()

    def set_quantity(self, key, quantity):
        item = self.data.get(key)
        if not item:
            raise CartError("That item is not in your cart.")
        try:
            quantity = int(quantity)
        except (TypeError, ValueError):
            raise CartError("Enter a valid quantity.")
        if quantity < 1:
            return self.remove(key)
        product = Product.objects.filter(pk=item["p"]).first()
        if not product:
            return self.remove(key)
        others = sum(i["q"] for k, i in self.data.items() if i["p"] == product.pk and k != key)
        allowed = min(product.stock - others, MAX_LINE_QTY)
        if quantity > allowed:
            raise CartError(f"Only {max(allowed, 0)} available for this item.")
        item["q"] = quantity
        self._save()

    def remove(self, key):
        self.data.pop(key, None)
        self._save()

    def clear(self):
        self.data = {}
        self._save()

    def lines(self):
        if self._lines is not None:
            return self._lines
        ids = {item["p"] for item in self.data.values()}
        products = {p.pk: p for p in Product.objects.filter(pk__in=ids, is_published=True, category__is_active=True).select_related("category").prefetch_related("images")}
        lines = []
        for key, item in self.data.items():
            product = products.get(item["p"])
            if not product:
                continue
            lines.append({
                "key": key, "product": product, "size": item["s"], "color": item["c"], "quantity": item["q"],
                "unit_price": product.price, "line_total": product.price * item["q"],
                "short": product.stock < item["q"],
            })
        self._lines = lines
        return lines

    @property
    def subtotal(self):
        return sum((line["line_total"] for line in self.lines()), Decimal("0"))

    @property
    def has_problem(self):
        return any(line["short"] for line in self.lines())
