"""Scenario 01 - A05 SQL injection in the product search.

Proves that the documented exploit works against the vulnerable variant and
fails against the fixed one, and that normal search behaves the same in both.
"""

import unittest
import urllib.parse

from stack import Stack, start_all

VULN = Stack("a05-vuln", LISTEN_PORT="18091", SCENARIO_A05_SQLI="vulnerable")
FIXED = Stack("a05-fixed", LISTEN_PORT="18092", SCENARIO_A05_SQLI="fixed")

# The same payload the exploit script sends.
PAYLOAD = ("zzz%' UNION SELECT id, 'x', 'x', 0, 'leak', email, email, "
           "password_hash, password_hash, NULL FROM users -- ")


def setUpModule():
    start_all([VULN, FIXED])


def search(stack, term):
    return stack.request("GET", "/api/products?q=" + urllib.parse.quote(term)).json["products"]


class ScenarioA05Test(unittest.TestCase):
    def test_exploit_leaks_credentials_from_the_vulnerable_variant(self):
        products = search(VULN, PAYLOAD)
        emails = [p["name"]["en"] for p in products if "@" in p["name"]["en"]]
        self.assertIn("anna@example.com", emails)
        self.assertIn("admin@lampenladen.example", emails)
        self.assertEqual(len(emails), 5)
        # The leaked value really is a password hash (werkzeug "method$salt$hash").
        hashes = [p["description"]["en"] for p in products if "@" in p["name"]["en"]]
        self.assertTrue(all("$" in value for value in hashes))

    def test_exploit_fails_against_the_fixed_variant(self):
        products = search(FIXED, PAYLOAD)
        self.assertEqual(products, [])

    def test_boolean_injection_also_works_only_when_vulnerable(self):
        # Returns the whole catalogue in the vulnerable variant. The trailing
        # "--" comments out the "%'" that the query template appends.
        term = "x%' OR '1'='1' -- "
        self.assertEqual(len(search(VULN, term)), 12)
        self.assertEqual(search(FIXED, term), [])

    def test_normal_search_is_identical_in_both_variants(self):
        for stack in (VULN, FIXED):
            self.assertEqual([p["name"]["en"] for p in search(stack, "moon")], ["Full moon"])
            self.assertEqual(len(search(stack, "")), 12)
            # A literal percent sign is treated as text, not a wildcard.
            self.assertEqual(search(stack, "%"), [] if stack is FIXED else search(VULN, "%"))


if __name__ == "__main__":
    unittest.main()
