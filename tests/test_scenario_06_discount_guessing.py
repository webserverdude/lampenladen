"""Scenario 06 - A06 Insecure Design: discount-code guessing.

POST /api/cart/quote validates discount codes for anyone, with no
authentication, no rate limit and no lock-out, and returns a clear valid/invalid
signal. With short, guessable codes (LAMP-####) that lets an attacker enumerate
the whole code space automatically. These tests prove the oracle, the absence of
throttling, and that enumeration recovers codes the attacker was never given.
"""

import unittest

from stack import Stack, start_all

SHOP = Stack("s06", LISTEN_PORT="18097")
CART = [{"product_id": 1, "quantity": 1}]  # product 1 costs 12900 cents


def setUpModule():
    start_all([SHOP])


def guess(code):
    return SHOP.request("POST", "/api/cart/quote", {"items": CART, "discount_code": code})


class ScenarioDiscountGuessingTest(unittest.TestCase):
    def test_quote_is_an_unauthenticated_oracle(self):
        invalid = guess("LAMP-0000")
        self.assertEqual((invalid.status, invalid.json["error"]), (400, "discount_invalid"))
        valid = guess("LAMP-2718")  # a code the attacker happens to know
        self.assertEqual(valid.status, 200)
        self.assertEqual((valid.json["discount_code"], valid.json["discount_cents"]), ("LAMP-2718", 2580))

    def test_repeated_wrong_guesses_are_never_throttled(self):
        results = [guess("LAMP-%04d" % n) for n in range(9000, 9200)]  # 200 wrong guesses in a row
        self.assertTrue(all((r.status, r.json.get("error")) == (400, "discount_invalid") for r in results))

    def test_enumeration_recovers_a_code_by_pattern(self):
        # An attacker who spots the LAMP-#### pattern enumerates it with no prior
        # knowledge of which numbers are valid. This scans only a slice to keep
        # the suite light; scenarios/06_discount_guessing.sh covers all 10000.
        found = set()
        for n in range(4050, 4150):
            code = "LAMP-%04d" % n
            response = guess(code)
            if response.status == 200 and response.json.get("discount_code"):
                found.add(code)
        self.assertEqual(found, {"LAMP-4096"})  # a 30% code never issued to the attacker


if __name__ == "__main__":
    unittest.main()
