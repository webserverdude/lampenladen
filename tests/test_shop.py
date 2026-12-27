"""API tests for the shop, against real containers."""

import re
import unittest

from stack import Stack, start_all

SHOP = Stack("shop", LISTEN_PORT="18084", SCENARIO_A05_SQLI="fixed")
ANNA = ("anna@example.com", "sonnenschein1")
BEN = ("ben@example.com", "fussball2024")
ADMIN = ("admin@lampenladen.example", "demo-admin-not-real")


def setUpModule():
    start_all([SHOP])


class CatalogTest(unittest.TestCase):
    def names(self, query):
        return [p["name"]["en"] for p in SHOP.request("GET", "/api/products" + query).json["products"]]

    def test_list_filter_and_search(self):
        self.assertEqual(len(self.names("")), 12)
        self.assertEqual(self.names("?category=desk"), ["Night shift", "Reading room"])
        self.assertEqual(self.names("?q=vollmond"), ["Full moon"])
        self.assertEqual(self.names("?q=harbour"), ["Harbour"])

    def test_search_treats_input_as_text(self):
        for query in ("%25", "_", "'%20OR%201=1--", "x'%20UNION%20SELECT%201--"):
            self.assertEqual(self.names("?q=" + query), [], query)

    def test_product(self):
        self.assertEqual(SHOP.request("GET", "/api/products/2").json["product"]["name"]["de"], "Vollmond")
        self.assertEqual(SHOP.request("GET", "/api/products/999").status, 404)


class FrontendTest(unittest.TestCase):
    def test_pages_and_headers(self):
        page = SHOP.request("GET", "/")
        self.assertEqual(page.status, 200)
        self.assertIn("script-src 'self' 'unsafe-eval';", page.headers["Content-Security-Policy"])
        for path in re.findall(r'(?:src|href)="(/[^"]+)"', page.data.decode()):
            self.assertEqual(SHOP.request("GET", path).status, 200, path)


class AccountTest(unittest.TestCase):
    def test_register_login_logout(self):
        visitor = SHOP.client()
        self.assertIsNone(visitor.get("/api/me").json["user"])
        account = {"email": "Eva@Example.com", "name": "Eva", "password": "long-enough-1"}
        self.assertEqual(visitor.post("/api/register", {**account, "password": "short"}).json["error"], "password_too_short")
        response = visitor.post("/api/register", {**account, "is_admin": 1})
        self.assertEqual(response.status, 201)
        self.assertIn("HttpOnly", response.headers["Set-Cookie"])
        self.assertIn("SameSite=Lax", response.headers["Set-Cookie"])
        self.assertEqual(visitor.get("/api/me").json["user"],
                         {"email": "eva@example.com", "name": "Eva", "address": "", "is_admin": False})
        self.assertEqual(SHOP.client().post("/api/register", account).status, 409)
        old_cookie = visitor.cookie
        visitor.post("/api/logout", {})
        visitor.cookie = old_cookie
        self.assertIsNone(visitor.get("/api/me").json["user"])
        SHOP.client("eva@example.com", "long-enough-1")

    def test_login_failure_does_not_reveal_accounts(self):
        known = SHOP.client().post("/api/login", {"email": ANNA[0], "password": "wrong"})
        unknown = SHOP.client().post("/api/login", {"email": "nobody@example.com", "password": "wrong"})
        self.assertEqual((known.status, known.data), (unknown.status, unknown.data))
        self.assertEqual(known.status, 401)

    def test_form_posts_are_rejected(self):
        response = SHOP.request("POST", "/api/login", {"email": ANNA[0], "password": ANNA[1]},
                                {"Content-Type": "text/plain"})
        self.assertEqual(response.status, 400)

    def test_profile_and_password_change(self):
        first = SHOP.client()
        first.post("/api/register", {"email": "finn@example.com", "name": "Finn", "password": "long-enough-1"})
        second = SHOP.client("finn@example.com", "long-enough-1")
        updated = first.request("PATCH", "/api/me", {"name": "Finn F.", "address": "Weg 1"})
        self.assertEqual(updated.json["user"]["address"], "Weg 1")
        change = {"current_password": "wrong", "new_password": "long-enough-2"}
        self.assertEqual(first.post("/api/me/password", change).status, 403)
        self.assertEqual(first.post("/api/me/password", {**change, "current_password": "long-enough-1"}).status, 200)
        self.assertIsNotNone(first.get("/api/me").json["user"])
        self.assertIsNone(second.get("/api/me").json["user"])

    def test_password_reset(self):
        visitor = SHOP.client()
        visitor.post("/api/register", {"email": "gina@example.com", "name": "Gina", "password": "long-enough-1"})
        known = visitor.post("/api/password-reset/request", {"email": "gina@example.com"})
        unknown = visitor.post("/api/password-reset/request", {"email": "nobody@example.com"})
        self.assertEqual((known.status, known.data), (unknown.status, unknown.data))
        mails = SHOP.compose("exec", "-T", "app", "python", "-m", "lampenladen_app.manage", "outbox").stdout
        self.assertNotIn("nobody@example.com", mails)
        token = re.findall(r"token=([\w-]+)", mails.split("To: gina@example.com")[1])[0]
        confirm = {"token": token, "password": "long-enough-2"}
        self.assertEqual(visitor.post("/api/password-reset/confirm", {**confirm, "token": "x"}).status, 400)
        self.assertEqual(visitor.post("/api/password-reset/confirm", confirm).status, 200)
        self.assertEqual(visitor.post("/api/password-reset/confirm", confirm).json["error"], "reset_invalid")
        SHOP.client("gina@example.com", "long-enough-2")


class OrderTest(unittest.TestCase):
    def test_quote(self):
        def quote(items, code=""):
            return SHOP.request("POST", "/api/cart/quote", {"items": items, "discount_code": code}).json

        one = [{"product_id": 5, "quantity": 1}]
        self.assertEqual(quote(one)["total_cents"], 3900 + 490)
        self.assertEqual(quote([{**one[0], "price_cents": 1}])["total_cents"], 3900 + 490)
        discounted = quote([{"product_id": 1, "quantity": 1}], "lamp-2718")
        self.assertEqual((discounted["discount_cents"], discounted["shipping_cents"]), (2580, 0))
        self.assertEqual(quote(one, "LAMP-0000")["error"], "discount_invalid")
        for bad in ([], "x", [{"product_id": 5, "quantity": -1}], [{"product_id": 5, "quantity": 1.5}],
                    [{"product_id": 5, "quantity": True}], [{"product_id": 999, "quantity": 1}], one * 2):
            self.assertEqual(quote(bad).get("error"), "invalid_cart", bad)

    def test_checkout_and_history(self):
        order = {"items": [{"product_id": 2, "quantity": 2}], "name": "Ben", "address": "Weg 2", "payment": "demo_ok"}
        self.assertEqual(SHOP.client().post("/api/orders", order).status, 401)
        ben = SHOP.client(*BEN)
        before = len(ben.get("/api/orders").json["orders"])
        self.assertEqual(ben.post("/api/orders", {**order, "payment": "demo_declined"}).status, 402)
        self.assertEqual(ben.post("/api/orders", {**order, "payment": "x"}).status, 400)
        created = ben.post("/api/orders", order)
        self.assertEqual((created.status, created.json["total_cents"]), (201, 17800))
        orders = ben.get("/api/orders").json["orders"]
        self.assertEqual((len(orders), orders[0]["id"]), (before + 1, created.json["order_id"]))
        detail = ben.get(f"/api/orders/{created.json['order_id']}").json["order"]
        self.assertEqual((detail["ship_name"], detail["items"][0]["quantity"]), ("Ben", 2))

    def test_orders_of_others_are_hidden(self):
        self.assertEqual(SHOP.client(*ANNA).get("/api/orders/1001").status, 200)
        self.assertEqual(SHOP.client(*BEN).get("/api/orders/1001").status, 404)


class AdminTest(unittest.TestCase):
    PATH = "/api/admin/products/3/image"
    IMAGE = {"url": "http://images.supplier.test/copper.png"}

    def test_admin_only(self):
        self.assertEqual(SHOP.client().post(self.PATH, self.IMAGE).status, 401)
        self.assertEqual(SHOP.client(*ANNA).post(self.PATH, self.IMAGE).status, 403)

    def test_import_and_remove(self):
        admin = SHOP.client(*ADMIN)
        url = admin.post(self.PATH, self.IMAGE).json["image_url"]
        image = SHOP.request("GET", url)
        self.assertEqual((image.headers["Content-Type"], image.data[:4]), ("image/png", b"\x89PNG"))
        self.assertEqual(admin.request("DELETE", self.PATH).status, 200)
        self.assertIsNone(SHOP.request("GET", "/api/products/3").json["product"]["image_url"])

    def test_other_urls_are_rejected(self):
        admin = SHOP.client(*ADMIN)
        for url in ("http://mock-internal/", "http://127.0.0.1:8000/api/health", "file:///etc/passwd", "http://[",
                    "http://images.supplier.test@mock-internal/", "http://images.supplier.test:8000/copper.png"):
            self.assertEqual(admin.post(self.PATH, {"url": url}).json["error"], "image_host_not_allowed", url)
        missing = {"url": "http://images.supplier.test/missing.png"}
        self.assertEqual(admin.post(self.PATH, missing).json["error"], "image_fetch_failed")


class ZResetTest(unittest.TestCase):
    """Runs last (alphabetical order), because it discards the other data."""

    def test_reset_restores_seed_data(self):
        anna = SHOP.client(*ANNA)
        anna.post("/api/register", {"email": "temp@example.com", "name": "T", "password": "long-enough-1"})
        result = SHOP.compose("exec", "-T", "app", "python", "-m", "lampenladen_app.manage", "reset")
        self.assertEqual(result.returncode, 0, result.stdout)
        self.assertIsNone(anna.get("/api/me").json["user"])
        self.assertEqual(anna.post("/api/login", {"email": "temp@example.com", "password": "long-enough-1"}).status, 401)
        orders = SHOP.client(*ANNA).get("/api/orders").json["orders"]
        self.assertEqual([o["id"] for o in orders], [1005, 1001])


if __name__ == "__main__":
    unittest.main()
