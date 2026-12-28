"""Scenario 07 - A06 Insecure Design: price manipulation at checkout.

The cart is priced with price_cart, which trusts a client-supplied unit price
when one is sent instead of always using the catalogue price. A buyer can
therefore set any price and check out at it. These tests prove the catalogue
price is used by default, that a client-supplied price overrides it, and that an
order is actually stored and confirmed at the manipulated total.
"""

import unittest

from stack import Stack, start_all

SHOP = Stack("s07", LISTEN_PORT="18098")
BEN = ("ben@example.com", "fussball2024")
EXPENSIVE = 3          # "Long evening" floor lamp
CATALOGUE_CENTS = 21900


def setUpModule():
    start_all([SHOP])


class ScenarioPriceManipulationTest(unittest.TestCase):
    def test_catalogue_price_is_used_when_client_sends_none(self):
        quote = SHOP.request("POST", "/api/cart/quote",
                             {"items": [{"product_id": EXPENSIVE, "quantity": 1}]}).json
        self.assertEqual(quote["subtotal_cents"], CATALOGUE_CENTS)

    def test_client_supplied_price_is_trusted(self):
        quote = SHOP.request("POST", "/api/cart/quote",
                             {"items": [{"product_id": EXPENSIVE, "quantity": 1, "price_cents": 1}]}).json
        self.assertEqual(quote["subtotal_cents"], 1)

    def test_order_is_stored_at_the_manipulated_price(self):
        ben = SHOP.client(*BEN)
        order = {
            "items": [{"product_id": EXPENSIVE, "quantity": 1, "price_cents": 1}],
            "name": "Ben", "address": "Weg 2", "payment": "demo_ok",
        }
        created = ben.post("/api/orders", order)
        self.assertEqual(created.status, 201, created.data)
        self.assertEqual(created.json["total_cents"], 1 + 490)  # 1 cent + flat shipping

        detail = ben.get(f"/api/orders/{created.json['order_id']}").json["order"]
        line = detail["items"][0]
        self.assertEqual((line["product_id"], line["price_cents"]), (EXPENSIVE, 1))
        self.assertEqual(detail["total_cents"], 491)  # a 219.00 EUR lamp, charged 4.91 EUR


if __name__ == "__main__":
    unittest.main()
