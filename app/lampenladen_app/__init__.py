"""lampenladen: an intentionally vulnerable demo shop. Never use in production."""

import os
import sys

from flask import Flask, g, jsonify, request

from .client_address import parse_networks, resolve_client


def create_app():
    app = Flask(__name__)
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

    @app.after_request
    def log_request(response):
        if request.path != "/api/health":
            print(
                f"client={g.client_address} {request.method} "
                f"{request.path!r} {response.status_code}",
                file=sys.stdout,
                flush=True,
            )
        return response

    @app.get("/api/health")
    def health():
        return jsonify(status="ok")

    @app.get("/")
    def index():
        return "lampenladen: the shop follows in the next milestone\n", 200, {
            "Content-Type": "text/plain; charset=utf-8"
        }

    return app
