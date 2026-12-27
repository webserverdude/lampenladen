"""Scenario 04 - A01 Broken Access Control: SSRF in admin image import.

POST /api/admin/products/<id>/image fetches any URL the admin supplies, with no
restriction on the destination, and serves the response back. These tests prove
the server can be made to read an internal-only service, that the response is
handed back to the caller, and - per the project's safety rules - that the
container network still blocks the host, the LAN, cloud metadata and the
internet, so SSRF can reach only the mock internal service.
"""

import unittest

from stack import Stack, start_all

SHOP = Stack("s04", LISTEN_PORT="18095")
ANNA = ("anna@example.com", "sonnenschein1")
ADMIN = ("admin@lampenladen.example", "demo-admin-not-real")
PATH = "/api/admin/products/3/image"

# Targets that must NOT be reachable from the app container.
BLOCKED = [
    "http://169.254.169.254/latest/meta-data/",   # cloud metadata
    "http://1.1.1.1/",                             # internet
    "http://10.0.2.2/",                            # the VM host via slirp
    "http://example.com/",                         # external DNS + internet
]


def setUpModule():
    start_all([SHOP])


class ScenarioSsrfTest(unittest.TestCase):
    def test_server_fetches_internal_service_and_returns_it(self):
        admin = SHOP.client(*ADMIN)
        imported = admin.post(PATH, {"url": "http://mock-internal/internal/metadata"})
        self.assertEqual(imported.status, 200, imported.data)
        # The fetched internal response is served straight back to the caller.
        leaked = SHOP.request("GET", imported.json["image_url"])
        self.assertEqual(leaked.headers["Content-Type"], "application/json")
        body = leaked.data.decode()
        self.assertIn("INTERNAL ONLY", body)
        self.assertIn("demo-internal-key-NOT-REAL-0000", body)

    def test_ssrf_cannot_escape_the_container_network(self):
        admin = SHOP.client(*ADMIN)
        for url in BLOCKED:
            with self.subTest(url=url):
                response = admin.post(PATH, {"url": url})
                self.assertEqual(response.json.get("error"), "image_fetch_failed", url)

    def test_feature_is_admin_only(self):
        payload = {"url": "http://mock-internal/"}
        self.assertEqual(SHOP.client().post(PATH, payload).status, 401)
        self.assertEqual(SHOP.client(*ANNA).post(PATH, payload).status, 403)

    def test_legitimate_image_import_still_works(self):
        admin = SHOP.client(*ADMIN)
        url = admin.post(PATH, {"url": "http://images.supplier.test/copper.png"}).json["image_url"]
        image = SHOP.request("GET", url)
        self.assertEqual((image.headers["Content-Type"], image.data[:4]), ("image/png", b"\x89PNG"))


if __name__ == "__main__":
    unittest.main()
