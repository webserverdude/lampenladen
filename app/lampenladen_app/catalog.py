"""Product catalog, search and product images."""

from flask import Blueprint, Response, jsonify, request

from .database import get_db
from .errors import ApiError

bp = Blueprint("catalog", __name__, url_prefix="/api")


def public_product(row):
    return {
        "id": row["id"], "shape": row["shape"], "colour": row["colour"],
        "price_cents": row["price_cents"], "category": row["category"],
        "name": {"en": row["name_en"], "de": row["name_de"]},
        "description": {"en": row["description_en"], "de": row["description_de"]},
        "image_url": f"/api/images/{row['image_id']}" if row["image_id"] else None,
    }


@bp.get("/products")
def products():
    query, category = request.args.get("q", "").strip()[:200], request.args.get("category", "")
    pattern = "%" + query.replace("\\", "\\\\").replace("%", "\\%").replace("_", "\\_") + "%"
    rows = get_db().execute(
        """SELECT * FROM products WHERE (? = '' OR category = ?) AND
           (name_en LIKE ? ESCAPE '\\' OR name_de LIKE ? ESCAPE '\\'
            OR description_en LIKE ? ESCAPE '\\' OR description_de LIKE ? ESCAPE '\\') ORDER BY id""",
        (category, category, pattern, pattern, pattern, pattern)).fetchall()
    return jsonify(products=[public_product(row) for row in rows])


@bp.get("/products/<int:product_id>")
def product(product_id):
    row = get_db().execute("SELECT * FROM products WHERE id = ?", (product_id,)).fetchone()
    if row is None:
        raise ApiError("not_found", 404)
    return jsonify(product=public_product(row))


@bp.get("/images/<int:image_id>")
def image(image_id):
    row = get_db().execute("SELECT * FROM images WHERE id = ?", (image_id,)).fetchone()
    if row is None:
        raise ApiError("not_found", 404)
    return Response(row["data"], content_type=row["content_type"])
