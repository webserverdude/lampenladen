"""Admin area: import a product image from a supplier URL."""

import urllib.error
import urllib.request
from urllib.parse import urlsplit

from flask import Blueprint, jsonify

from .auth import admin_required
from .database import get_db, transaction
from .errors import ApiError, json_body, text_field

bp = Blueprint("admin", __name__, url_prefix="/api/admin")

ALLOWED_IMAGE_HOSTS = {"images.supplier.test"}
MAX_IMAGE_BYTES = 1_000_000
SIGNATURES = {b"\x89PNG\r\n\x1a\n": "image/png", b"\xff\xd8\xff": "image/jpeg"}


class NoRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, *args, **kwargs):
        return None


# An empty ProxyHandler ignores proxy settings from the environment.
opener = urllib.request.build_opener(urllib.request.ProxyHandler({}), NoRedirect)


def fetch_image(url):
    """Fetch an image from an allowed supplier. Returns (content type, bytes)."""
    try:
        parts = urlsplit(url)
        allowed = (parts.scheme == "http" and parts.hostname in ALLOWED_IMAGE_HOSTS
                   and parts.port in (None, 80) and parts.username is None)
    except ValueError:
        allowed = False
    if not allowed:
        raise ApiError("image_host_not_allowed")
    try:
        with opener.open(url, timeout=4) as response:
            data = response.read(MAX_IMAGE_BYTES + 1)
    except (OSError, ValueError, urllib.error.URLError):
        raise ApiError("image_fetch_failed", 502)
    content_type = next((t for s, t in SIGNATURES.items() if data.startswith(s)), None)
    if content_type is None or len(data) > MAX_IMAGE_BYTES:
        raise ApiError("image_invalid")
    return content_type, data


@bp.post("/products/<int:product_id>/image")
@admin_required
def import_image(product_id):
    url = text_field(json_body(), "url", 500)
    db = get_db()
    if db.execute("SELECT 1 FROM products WHERE id = ?", (product_id,)).fetchone() is None:
        raise ApiError("not_found", 404)
    content_type, data = fetch_image(url)
    with transaction(db):
        image_id = db.execute("INSERT INTO images (content_type, data) VALUES (?, ?)", (content_type, data)).lastrowid
        db.execute("UPDATE products SET image_id = ? WHERE id = ?", (image_id, product_id))
    return jsonify(image_url=f"/api/images/{image_id}")


@bp.delete("/products/<int:product_id>/image")
@admin_required
def remove_image(product_id):
    get_db().execute("UPDATE products SET image_id = NULL WHERE id = ?", (product_id,))
    return jsonify(image_url=None)
