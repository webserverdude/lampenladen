"""Scenario 05 - A02 Security Misconfiguration: exposed debug endpoint.

GET /api/debug is an internal diagnostics endpoint left on the public API with
no authentication. These tests prove that anyone can read it and that it leaks
secrets from the environment, framework versions, the application config and
the database contents.
"""

import unittest

from stack import Stack, start_all

SHOP = Stack("s05", LISTEN_PORT="18096")
ANNA = ("anna@example.com", "sonnenschein1")
PATH = "/api/debug"


def setUpModule():
    start_all([SHOP])


class ScenarioMisconfigTest(unittest.TestCase):
    def test_debug_endpoint_needs_no_authentication(self):
        anon = SHOP.request("GET", PATH)
        self.assertEqual(anon.status, 200, anon.data)
        # A logged-in user gets the same thing; auth is simply not checked.
        self.assertEqual(SHOP.client(*ANNA).get(PATH).status, 200)

    def test_leaks_environment_secrets(self):
        env = SHOP.request("GET", PATH).json["environment"]
        self.assertEqual(env["PAYMENT_API_KEY"], "sk_test_demo-NOT-REAL-0000000000")
        self.assertEqual(env["INTERNAL_SIGNING_SECRET"], "demo-signing-secret-NOT-REAL-0000")

    def test_leaks_versions_config_and_database(self):
        body = SHOP.request("GET", PATH).json
        self.assertIn("flask", body["versions"])
        self.assertIn("python", body["versions"])
        # Full Flask config is dumped, e.g. the request size limit.
        self.assertIn("MAX_CONTENT_LENGTH", body["config"])
        # Database contents are counted; the seed has the demo accounts.
        self.assertGreaterEqual(body["database"]["tables"]["users"], 5)
        self.assertGreaterEqual(body["database"]["tables"]["orders"], 5)


if __name__ == "__main__":
    unittest.main()
