"""Cart prices, checkout with simulated payment, order history."""

from flask import Blueprint, g, jsonify

from .auth import login_required
from .database import get_db, insert_order, timestamp, transaction
from .errors import ApiError, json_body, text_field
from .pricing import price_cart

bp = Blueprint("orders", __name__, url_prefix="/api")


@bp.post("/cart/quote")
def quote():
    # Scenario 06 (A06 Insecure Design, discount-code guessing): this endpoint
    # validates discount codes for anyone, with no authentication, no rate limit
    # and no lock-out, and returns a clear valid/invalid signal (an applied
    # discount versus a "discount_invalid" error). Combined with short, guessable
    # codes (LAMP-####), that lets an attacker enumerate the whole code space
    # automatically. The missing controls are intentional; see
    # docs/scenarios/06-discount-code-guessing.en.md for how this would be fixed.
    data = json_body()
    return jsonify(price_cart(get_db(), data.get("items"), data.get("discount_code", "")))


@bp.post("/orders")
@login_required
def create_order():
    data = json_body()
    name, address = text_field(data, "name"), text_field(data, "address", 300)
    db = get_db()
    cart = price_cart(db, data.get("items"), data.get("discount_code", ""))
    # Simulated payment: a choice of outcomes instead of card details, so that
    # nobody can enter real payment data.
    payment = data.get("payment")
    if payment == "demo_declined":
        raise ApiError("payment_declined", 402)
    if payment != "demo_ok":
        raise ApiError("invalid_payment")
    with transaction(db):
        order_id = insert_order(db, g.user["id"], timestamp(), name, address, cart)
    return jsonify(order_id=order_id, total_cents=cart["total_cents"]), 201


@bp.get("/orders")
@login_required
def list_orders():
    rows = get_db().execute("SELECT id, created_at, total_cents FROM orders WHERE user_id = ? ORDER BY id DESC",
                            (g.user["id"],)).fetchall()
    return jsonify(orders=[dict(row) for row in rows])


@bp.get("/orders/<int:order_id>")
@login_required
def get_order(order_id):
    # Scenario 03 (A01 Broken Access Control, IDOR): this looks up the order by
    # its id alone and never checks that it belongs to the logged-in user, so
    # any authenticated customer can read any order by changing the id. The
    # ownership check (AND user_id = g.user["id"]) is intentionally missing.
    # See docs/scenarios/03-order-idor.en.md for how this would be fixed.
    db = get_db()
    order = db.execute("SELECT * FROM orders WHERE id = ?", (order_id,)).fetchone()
    if order is None:
        raise ApiError("not_found", 404)
    items = db.execute(
        """SELECT product_id, quantity, order_items.price_cents, name_en, name_de FROM order_items
           JOIN products ON products.id = product_id WHERE order_id = ?""", (order_id,)).fetchall()
    result = {key: order[key] for key in order.keys() if key != "user_id"}
    result["items"] = [{"product_id": i["product_id"], "quantity": i["quantity"], "price_cents": i["price_cents"],
                        "name": {"en": i["name_en"], "de": i["name_de"]}} for i in items]
    return jsonify(order=result)
