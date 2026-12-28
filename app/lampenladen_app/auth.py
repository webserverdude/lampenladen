"""Registration, login, sessions, account and password reset."""

import functools
import hashlib
import re
import secrets
import sqlite3
import time
from datetime import timedelta

from flask import Blueprint, g, jsonify, request
from werkzeug.security import check_password_hash, generate_password_hash

from .database import get_db, timestamp, transaction
from .errors import ApiError, json_body, text_field

bp = Blueprint("auth", __name__, url_prefix="/api")

COOKIE = "session"
SESSION_LIFETIME = timedelta(hours=8)
RESET_LIFETIME = timedelta(minutes=30)
MIN_PASSWORD_LENGTH = 10
# Checked for unknown accounts, so that both cases take the same time.
DUMMY_HASH = generate_password_hash(secrets.token_hex())


def hash_token(token):
    return hashlib.sha256(token.encode()).hexdigest()


def load_user():
    g.user = None
    token = request.cookies.get(COOKIE)
    if token:
        g.user = get_db().execute(
            """SELECT users.* FROM sessions JOIN users ON users.id = sessions.user_id
               WHERE token_hash = ? AND expires_at > ?""", (hash_token(token), timestamp())).fetchone()


def login_required(view):
    @functools.wraps(view)
    def wrapper(*args, **kwargs):
        if g.user is None:
            raise ApiError("login_required", 401)
        return view(*args, **kwargs)
    return wrapper


def admin_required(view):
    @functools.wraps(view)
    @login_required
    def wrapper(*args, **kwargs):
        if not g.user["is_admin"]:
            raise ApiError("forbidden", 403)
        return view(*args, **kwargs)
    return wrapper


def email_field(data):
    email = text_field(data, "email").lower()
    if not re.fullmatch(r"[^@\s]+@[^@\s]+\.[^@\s]+", email):
        raise ApiError("invalid_email")
    return email


def password_field(data, name="password"):
    password = data.get(name)
    if not isinstance(password, str) or len(password) > 200:
        raise ApiError("invalid_password")
    return password


def new_password_field(data, name="password"):
    password = password_field(data, name)
    if len(password) < MIN_PASSWORD_LENGTH:
        raise ApiError("password_too_short")
    return password


def public_user(user):
    return {"email": user["email"], "name": user["name"], "address": user["address"],
            "is_admin": bool(user["is_admin"])}


def start_session(user_id):
    token = secrets.token_urlsafe(32)
    db = get_db()
    db.execute("DELETE FROM sessions WHERE expires_at <= ?", (timestamp(),))
    db.execute("INSERT INTO sessions VALUES (?, ?, ?)", (hash_token(token), user_id, timestamp(SESSION_LIFETIME)))
    user = db.execute("SELECT * FROM users WHERE id = ?", (user_id,)).fetchone()
    response = jsonify(user=public_user(user))
    # No Secure flag: the shop speaks plain HTTP, TLS ends at the WAF.
    response.set_cookie(COOKIE, token, max_age=int(SESSION_LIFETIME.total_seconds()), httponly=True, samesite="Lax")
    return response


@bp.post("/register")
def register():
    data = json_body()
    email, name, password = email_field(data), text_field(data, "name"), new_password_field(data)
    try:
        user_id = get_db().execute("INSERT INTO users (email, password_hash, name) VALUES (?, ?, ?)",
                                   (email, generate_password_hash(password), name)).lastrowid
    except sqlite3.IntegrityError:
        raise ApiError("email_taken", 409)
    return start_session(user_id), 201


@bp.post("/login")
def login():
    # Scenario 08 (A07 Authentication Failures, credential stuffing): login has
    # no rate limit, no account lock-out and no bot defence, so an attacker can
    # replay a leaked email/password list at any speed until reused credentials
    # let them in. (The uniform "login_failed" response and the dummy-hash
    # comparison below do prevent account enumeration, which is deliberate.) The
    # missing anti-automation controls are the flaw; see
    # docs/scenarios/08-credential-stuffing.en.md for how this would be fixed.
    data = json_body()
    email, password = email_field(data), password_field(data)
    user = get_db().execute("SELECT * FROM users WHERE email = ?", (email,)).fetchone()
    valid = check_password_hash(user["password_hash"] if user else DUMMY_HASH, password)
    if not user or not valid:
        raise ApiError("login_failed", 401)
    return start_session(user["id"])


@bp.post("/logout")
def logout():
    json_body()
    get_db().execute("DELETE FROM sessions WHERE token_hash = ?", (hash_token(request.cookies.get(COOKIE, "")),))
    response = jsonify(user=None)
    response.delete_cookie(COOKIE, httponly=True, samesite="Lax")
    return response


@bp.get("/me")
def me():
    return jsonify(user=public_user(g.user) if g.user else None)


@bp.patch("/me")
@login_required
def update_me():
    data = json_body()
    name, address = text_field(data, "name"), text_field(data, "address", 300, required=False)
    db = get_db()
    db.execute("UPDATE users SET name = ?, address = ? WHERE id = ?", (name, address, g.user["id"]))
    return jsonify(user=public_user(db.execute("SELECT * FROM users WHERE id = ?", (g.user["id"],)).fetchone()))


def set_password(db, user_id, password):
    """Change the password and end every session and open reset of the user."""
    password_hash = generate_password_hash(password)
    with transaction(db):
        db.execute("UPDATE users SET password_hash = ? WHERE id = ?", (password_hash, user_id))
        db.execute("DELETE FROM sessions WHERE user_id = ?", (user_id,))
        db.execute("DELETE FROM password_resets WHERE user_id = ?", (user_id,))


@bp.post("/me/password")
@login_required
def change_password():
    data = json_body()
    if not check_password_hash(g.user["password_hash"], password_field(data, "current_password")):
        raise ApiError("wrong_password", 403)
    set_password(get_db(), g.user["id"], new_password_field(data, "new_password"))
    return start_session(g.user["id"])


@bp.post("/password-reset/request")
def request_reset():
    email = email_field(json_body())
    db = get_db()
    user = db.execute("SELECT id FROM users WHERE email = ?", (email,)).fetchone()
    if user:
        # Scenario 09 (A07 Authentication Failures, guessable reset token): the
        # token is derived from the email and the current second instead of a
        # cryptographically random value. Anyone who triggers the reset knows
        # both inputs, so they can recompute the token within a small time window
        # and take the account over without ever seeing the email. (It is still
        # stored hashed and still expires; the weakness is the predictable
        # generation.) See docs/scenarios/09-reset-token.en.md for the fix.
        token = hashlib.md5(f"{email}:{int(time.time())}".encode()).hexdigest()
        with transaction(db):
            db.execute("DELETE FROM password_resets WHERE user_id = ?", (user["id"],))
            db.execute("INSERT INTO password_resets VALUES (?, ?, ?)",
                       (hash_token(token), user["id"], timestamp(RESET_LIFETIME)))
            # The link has no host: building it from the Host header would let
            # an attacker redirect it.
            db.execute("INSERT INTO outbox (created_at, recipient, subject, body) VALUES (?, ?, ?, ?)",
                       (timestamp(), email, "lampenladen: reset your password / Passwort zurücksetzen",
                        f"Open this path in the shop / Diesen Pfad im Shop öffnen:\n/#/reset?token={token}"))
    # Same answer either way, so that accounts cannot be discovered.
    return jsonify(status="sent")


@bp.post("/password-reset/confirm")
def confirm_reset():
    data = json_body()
    token, password = text_field(data, "token"), new_password_field(data)
    db = get_db()
    row = db.execute("SELECT user_id FROM password_resets WHERE token_hash = ? AND expires_at > ?",
                     (hash_token(token), timestamp())).fetchone()
    if row is None:
        raise ApiError("reset_invalid")
    set_password(db, row["user_id"], password)
    return jsonify(status="changed")
