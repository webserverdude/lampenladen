"""Admin area: import a product image from a supplier URL."""

import urllib.error
import urllib.request
from urllib.parse import urlsplit

from flask import Blueprint, jsonify

from .auth import admin_required
from .database import get_db, transaction
from .errors import ApiError, json_body, text_field

bp = Blueprint("admin", __name__, url_prefix="/api/admin")

MAX_IMAGE_BYTES = 2_000_000

# An empty ProxyHandler ignores proxy settings from the environment. Redirects
# are followed (the default), which also lets a redirect send the request to a
# different host than the one the admin typed.
opener = urllib.request.build_opener(urllib.request.ProxyHandler({}))


def fetch_image(url):
    """Scenario 04 (A01 Broken Access Control, SSRF): fetch whatever URL the
    admin supplies, with no restriction on the destination host, and return the
    body and the server-reported content type. The server will request any
    address it can reach -- including internal-only services -- and the caller
    gets the response back. There is intentionally no allow-list, no block-list
    and no check that the result is actually an image.

    See docs/scenarios/04-ssrf.en.md for how this would be fixed. The container
    network blocks everything except the mock internal service, so the demo
    cannot reach the host, the LAN, cloud metadata or the internet.
    """
    try:
        scheme = urlsplit(url).scheme.lower()
    except ValueError:
        raise ApiError("image_fetch_failed", 502)
    if scheme not in ("http", "https"):
        raise ApiError("image_fetch_failed", 502)
    try:
        with opener.open(url, timeout=4) as response:
            data = response.read(MAX_IMAGE_BYTES + 1)
            content_type = response.headers.get("Content-Type") or "application/octet-stream"
    except (OSError, ValueError, urllib.error.URLError):
        raise ApiError("image_fetch_failed", 502)
    if len(data) > MAX_IMAGE_BYTES:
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
