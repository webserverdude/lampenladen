"""Scenario 02 - A05 DOM-based XSS in the product search.

The payload only executes inside a browser, so these tests do not run it (that
is confirmed manually). Instead they prove the two conditions that make the
scenario real and that make it invisible to a WAF:

  1. structural  - the search term flows unescaped into the template-compile
                   sink, and the term is read from the URL fragment
                   (location.hash);
  2. blindness   - a browser opening the attack URL sends the server only the
                   fragment-less path, so the payload never reaches the server,
                   while an ordinary query string that does reach it is logged.
"""

import pathlib
import unittest

from stack import Stack, start_all

STATIC = pathlib.Path(__file__).resolve().parent.parent / "app/lampenladen_app/static"
VIEWS = (STATIC / "views.js").read_text()
STORE = (STATIC / "store.js").read_text()

SHOP = Stack("s02", LISTEN_PORT="18093")
FRAGMENT_MARKER = "scenario-02-in-fragment"
SERVER_MARKER = "scenario-02-on-server"


def setUpModule():
    start_all([SHOP])


class StructuralTest(unittest.TestCase):
    def test_search_term_is_compiled_as_a_template_unescaped(self):
        # The sink: the query is pasted into a component template that Vue
        # compiles at runtime, and that component is rendered dynamically.
        self.assertRegex(VIEWS, r"template: `<h1[^`]*\$\{this\.query\}")
        self.assertIn('<component :is="heading">', VIEWS)
        # The results heading goes through that sink, not escaped interpolation.
        self.assertIn('<search-heading :label="t(\'search.results\')" :query="query">', VIEWS)
        self.assertNotIn("“{{ query }}”", VIEWS)

    def test_search_term_comes_from_the_url_fragment(self):
        # location.hash is the fragment; its content is never sent to the server.
        self.assertIn("location.hash", STORE)
        self.assertRegex(STORE, r"function readRoute\(\)")


class ServerBlindnessTest(unittest.TestCase):
    def gateway_log(self):
        return SHOP.compose("logs", "--no-log-prefix", "gateway").stdout

    def test_fragment_payload_never_reaches_the_server(self):
        # A browser opening /#/?q=<FRAGMENT_MARKER...> requests only "/".
        self.assertEqual(SHOP.request("GET", "/").status, 200)
        # For contrast, a term sent as a real query string does reach the server.
        self.assertEqual(SHOP.request("GET", "/api/products?q=" + SERVER_MARKER).status, 200)
        log = self.gateway_log()
        self.assertIn("GET / ", log)
        self.assertIn(SERVER_MARKER, log)       # query strings that arrive are logged
        self.assertNotIn(FRAGMENT_MARKER, log)  # the fragment never arrived at all


if __name__ == "__main__":
    unittest.main()
