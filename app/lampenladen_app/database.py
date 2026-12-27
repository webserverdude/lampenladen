"""SQLite access, schema, seeding and the maintenance commands.

Usage inside the container: python -m lampenladen_app.database init|reset|outbox
"""

import os
import sqlite3
import sys
from datetime import datetime, timedelta, timezone

from flask import g
from werkzeug.security import generate_password_hash

from . import seed

DATABASE = os.environ.get("DATABASE", "/data/shop.db")
FIRST_ORDER_ID = 1001

SCHEMA = {
    "users": """id INTEGER PRIMARY KEY, email TEXT NOT NULL UNIQUE, password_hash TEXT NOT NULL,
        name TEXT NOT NULL, address TEXT NOT NULL DEFAULT '', is_admin INTEGER NOT NULL DEFAULT 0""",
    "sessions": """token_hash TEXT PRIMARY KEY, user_id INTEGER NOT NULL REFERENCES users(id),
        expires_at TEXT NOT NULL""",
    "images": "id INTEGER PRIMARY KEY, content_type TEXT NOT NULL, data BLOB NOT NULL",
    "products": """id INTEGER PRIMARY KEY, shape TEXT NOT NULL, colour TEXT NOT NULL,
        price_cents INTEGER NOT NULL, category TEXT NOT NULL, name_en TEXT NOT NULL, name_de TEXT NOT NULL,
        description_en TEXT NOT NULL, description_de TEXT NOT NULL, image_id INTEGER REFERENCES images(id)""",
    "discount_codes": "code TEXT PRIMARY KEY, percent INTEGER NOT NULL",
    "orders": """id INTEGER PRIMARY KEY, user_id INTEGER NOT NULL REFERENCES users(id), created_at TEXT NOT NULL,
        ship_name TEXT NOT NULL, ship_address TEXT NOT NULL, subtotal_cents INTEGER NOT NULL,
        discount_code TEXT, discount_cents INTEGER NOT NULL, shipping_cents INTEGER NOT NULL,
        total_cents INTEGER NOT NULL""",
    "order_items": """order_id INTEGER NOT NULL REFERENCES orders(id),
        product_id INTEGER NOT NULL REFERENCES products(id), quantity INTEGER NOT NULL,
        price_cents INTEGER NOT NULL""",
    "password_resets": """token_hash TEXT PRIMARY KEY, user_id INTEGER NOT NULL REFERENCES users(id),
        expires_at TEXT NOT NULL""",
    "outbox": """id INTEGER PRIMARY KEY, created_at TEXT NOT NULL, recipient TEXT NOT NULL,
        subject TEXT NOT NULL, body TEXT NOT NULL""",
}


def connect():
    # Autocommit mode: writes that belong together use "with transaction(db)".
    db = sqlite3.connect(DATABASE, timeout=5, isolation_level=None)
    db.row_factory = sqlite3.Row
    db.execute("PRAGMA foreign_keys = ON")
    return db


class transaction:
    """Run several statements atomically."""

    def __init__(self, db):
        self.db = db

    def __enter__(self):
        self.db.execute("BEGIN IMMEDIATE")

    def __exit__(self, error_type, *_):
        self.db.execute("ROLLBACK" if error_type else "COMMIT")


def get_db():
    if "db" not in g:
        g.db = connect()
    return g.db


def close_db(_error=None):
    db = g.pop("db", None)
    if db is not None:
        db.close()


def timestamp(offset=timedelta()):
    return (datetime.now(timezone.utc) + offset).strftime("%Y-%m-%dT%H:%M:%SZ")


def insert_order(db, user_id, created_at, name, address, cart):
    order_id = db.execute(
        """INSERT INTO orders (user_id, created_at, ship_name, ship_address, subtotal_cents, discount_code,
           discount_cents, shipping_cents, total_cents) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)""",
        (user_id, created_at, name, address, cart["subtotal_cents"], cart["discount_code"],
         cart["discount_cents"], cart["shipping_cents"], cart["total_cents"]),
    ).lastrowid
    db.executemany(
        "INSERT INTO order_items VALUES (?, ?, ?, ?)",
        [(order_id, i["product_id"], i["quantity"], i["price_cents"]) for i in cart["items"]],
    )
    return order_id


def rebuild(db):
    """Drop everything and load the seed data, in one transaction."""
    from .pricing import price_cart

    users = [(e, generate_password_hash(p), n, a, admin) for e, p, n, a, admin in seed.USERS]
    db.execute("PRAGMA foreign_keys = OFF")
    with transaction(db):
        for table in SCHEMA:
            db.execute(f"DROP TABLE IF EXISTS {table}")
        for table, columns in SCHEMA.items():
            db.execute(f"CREATE TABLE {table} ({columns})")
        db.executemany("INSERT INTO users (email, password_hash, name, address, is_admin) VALUES (?, ?, ?, ?, ?)", users)
        db.executemany(
            """INSERT INTO products (shape, colour, price_cents, category, name_en, name_de,
               description_en, description_de) VALUES (?, ?, ?, ?, ?, ?, ?, ?)""", seed.PRODUCTS)
        db.executemany("INSERT INTO discount_codes VALUES (?, ?)", seed.DISCOUNT_CODES)
        for number, (email, created_at, items) in enumerate(seed.ORDERS):
            user = db.execute("SELECT * FROM users WHERE email = ?", (email,)).fetchone()
            cart = price_cart(db, [{"product_id": p, "quantity": q} for p, q in items])
            order_id = insert_order(db, user["id"], created_at, user["name"], user["address"], cart)
            if number == 0:
                # Start with realistic order numbers; later ones count up.
                db.execute("UPDATE orders SET id = ? WHERE id = ?", (FIRST_ORDER_ID, order_id))
                db.execute("UPDATE order_items SET order_id = ? WHERE order_id = ?", (FIRST_ORDER_ID, order_id))
    db.execute("PRAGMA foreign_keys = ON")


def main(command):
    db = connect()
    if command == "init":
        if not db.execute("SELECT 1 FROM sqlite_master WHERE name = 'users'").fetchone():
            rebuild(db)
    elif command == "reset":
        rebuild(db)
        print("Database reset to the seed data. All sessions are logged out.")
    elif command == "outbox":
        rows = db.execute("SELECT * FROM outbox ORDER BY id").fetchall()
        for row in rows:
            print(f"--- {row['created_at']}  To: {row['recipient']}\nSubject: {row['subject']}\n\n{row['body']}\n")
        if not rows:
            print("The outbox is empty.")
    else:
        sys.exit("usage: python -m lampenladen_app.database init|reset|outbox")


if __name__ == "__main__":
    main(sys.argv[1] if len(sys.argv) == 2 else "")
