"""Cart prices. Always calculated from the database, never from the client."""

from .errors import ApiError

SHIPPING_CENTS = 490
FREE_SHIPPING_FROM_CENTS = 10000
MAX_QUANTITY = 10
MAX_LINES = 20


def find_discount(db, code):
    row = db.execute("SELECT code, percent FROM discount_codes WHERE code = ?", (code.strip().upper(),)).fetchone()
    if row is None:
        raise ApiError("discount_invalid")
    return row


def price_cart(db, items, discount_code=""):
    if not isinstance(items, list) or not 1 <= len(items) <= MAX_LINES or not isinstance(discount_code, str):
        raise ApiError("invalid_cart")
    lines = []
    for item in items:
        if not isinstance(item, dict):
            raise ApiError("invalid_cart")
        product_id, quantity = item.get("product_id"), item.get("quantity")
        if type(product_id) is not int or type(quantity) is not int or not 1 <= quantity <= MAX_QUANTITY:
            raise ApiError("invalid_cart")
        product = db.execute("SELECT * FROM products WHERE id = ?", (product_id,)).fetchone()
        if product is None or any(line["product_id"] == product_id for line in lines):
            raise ApiError("invalid_cart")
        lines.append({
            "product_id": product_id,
            "name": {"en": product["name_en"], "de": product["name_de"]},
            "quantity": quantity,
            "price_cents": product["price_cents"],
        })
    subtotal = sum(line["price_cents"] * line["quantity"] for line in lines)
    discount = find_discount(db, discount_code) if discount_code.strip() else None
    discount_cents = subtotal * discount["percent"] // 100 if discount else 0
    shipping = 0 if subtotal - discount_cents >= FREE_SHIPPING_FROM_CENTS else SHIPPING_CENTS
    return {
        "items": lines,
        "subtotal_cents": subtotal,
        "discount_code": discount["code"] if discount else None,
        "discount_cents": discount_cents,
        "shipping_cents": shipping,
        "total_cents": subtotal - discount_cents + shipping,
    }
