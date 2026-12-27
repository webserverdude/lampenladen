"""Product catalog, search and product images."""

from flask import Blueprint, Response, jsonify, request

from .database import get_db
from .errors import ApiError

SEARCH_COLUMNS = ("name_en", "name_de", "description_en", "description_de")

bp = Blueprint("catalog", __name__, url_prefix="/api")


def public_product(row):
    return {
        "id": row["id"], "shape": row["shape"], "colour": row["colour"],
        "price_cents": row["price_cents"], "category": row["category"],
        "name": {"en": row["name_en"], "de": row["name_de"]},
        "description": {"en": row["description_en"], "de": row["description_de"]},
        "image_url": f"/api/images/{row['image_id']}" if row["image_id"] else None,
    }


def search_products(db, query, category):
    """Scenario A05 (SQL injection): the search term is concatenated straight
    into the SQL, which is the intentional, always-on weakness. A crafted term
    such as "x' UNION SELECT ... FROM users --" changes the query and reads
    other tables. SQLite runs one statement per execute(), so stacked
    statements (a second query after ";") do not work, but UNION-based reads do.

    See docs/scenarios/01-sql-injection.en.md for how this would be fixed.
    """
    where = " OR ".join(f"{column} LIKE '%{query}%'" for column in SEARCH_COLUMNS)
    if category:
        where = f"category = '{category}' AND ({where})"
    return db.execute(f"SELECT * FROM products WHERE {where} ORDER BY id").fetchall()


@bp.get("/products")
def products():
    query = request.args.get("q", "").strip()[:200]
    category = request.args.get("category", "")
    rows = search_products(get_db(), query, category)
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
