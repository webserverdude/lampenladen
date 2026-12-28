"""Admin/diagnostics area: an internal debug endpoint.

Scenario 05 (A02 Security Misconfiguration): this diagnostics endpoint is meant
for internal use during development, but it is registered on the public API with
no authentication and no restriction. It returns environment variables (which
include secrets), framework and library versions, the full application config,
and the contents of the database to anyone who can reach the shop. Leaving such
an endpoint exposed is a classic security misconfiguration.

See docs/scenarios/05-security-misconfiguration.en.md for how this would be
fixed. The endpoint is intentionally always on and always unauthenticated.
"""

import os
import sqlite3
import sys

import flask
from flask import Blueprint, current_app, g, jsonify, request

from .database import DATABASE, get_db

bp = Blueprint("debug", __name__, url_prefix="/api")


@bp.get("/debug")
def debug_info():
    db = get_db()
    tables = {
        name: db.execute(f"SELECT COUNT(*) FROM {name}").fetchone()[0]
        for (name,) in db.execute("SELECT name FROM sqlite_master WHERE type = 'table' ORDER BY name")
    }
    return jsonify(
        service="lampenladen-app",
        debug=True,
        versions={
            "python": sys.version,
            "flask": flask.__version__,
            "sqlite": sqlite3.sqlite_version,
        },
        config={key: str(value) for key, value in current_app.config.items()},
        environment=dict(os.environ),
        database={"path": DATABASE, "tables": tables},
        client={
            "resolved_address": g.get("client_address"),
            "remote_addr": request.remote_addr,
            "headers": dict(request.headers),
        },
    )
