"""lampenladen: an intentionally vulnerable demo shop. Never use in production."""

import os

from flask import Flask, g, jsonify, request
from werkzeug.exceptions import HTTPException

from . import admin, auth, catalog, debug, orders
from .client_address import parse_networks, resolve_client
from .database import close_db
from .errors import ApiError

# Vue compiles its templates in the browser, which needs 'unsafe-eval'.
CONTENT_SECURITY_POLICY = (
    "default-src 'self'; script-src 'self' 'unsafe-eval'; object-src 'none'; "
    "base-uri 'none'; form-action 'self'; frame-ancestors 'none'"
)


def create_app():
    app = Flask(__name__)
    app.config["MAX_CONTENT_LENGTH"] = 64 * 1024
    trusted = parse_networks(os.environ.get("TRUSTED_WAF_ADDRS", ""))

    @app.before_request
    def set_client_address():
        # The gateway always sets X-Gateway-Peer and overwrites client copies.
        # Rate limits must use g.client_address, never the raw headers.
        g.client_address = resolve_client(
            request.headers.get("X-Gateway-Peer") or request.remote_addr,
            request.headers.get("X-Forwarded-For", ""),
            trusted,
        )
        if request.path.startswith("/api/") and request.path != "/api/health":
            auth.load_user()

    @app.after_request
    def finish(response):
        response.headers["Content-Security-Policy"] = CONTENT_SECURITY_POLICY
        response.headers["X-Content-Type-Options"] = "nosniff"
        response.headers["Referrer-Policy"] = "same-origin"
        # No-store for the app shell, the SPA assets and the API, so a rebuilt
        # frontend is always fetched fresh. Product images may be cached.
        if not request.path.startswith("/api/images/"):
            response.headers["Cache-Control"] = "no-store"
        if request.path != "/api/health":
            # peer and xff are the raw inputs behind the resolved client address.
            # xff is client-controlled, so it is quoted like the path: a forged
            # value cannot imitate other fields of the line.
            peer = request.headers.get("X-Gateway-Peer") or request.remote_addr
            forwarded_for = request.headers.get("X-Forwarded-For")
            xff = repr(forwarded_for) if forwarded_for else "-"
            print(f"client={g.client_address} peer={peer} xff={xff} "
                  f"{request.method} {request.path!r} {response.status_code}", flush=True)
        return response

    @app.errorhandler(ApiError)
    def api_error(error):
        return jsonify(error=error.code), error.status

    @app.errorhandler(HTTPException)
    def http_error(error):
        code = {404: "not_found", 405: "not_found", 413: "invalid_request"}.get(error.code, "server_error")
        return jsonify(error=code), error.code

    app.teardown_appcontext(close_db)
    for module in (auth, catalog, orders, admin, debug):
        app.register_blueprint(module.bp)

    @app.get("/api/health")
    def health():
        return jsonify(status="ok")

    @app.get("/")
    def index():
        return app.send_static_file("index.html")

    return app
