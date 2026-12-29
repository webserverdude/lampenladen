"""Keeps the Postman collection from drifting away from the API.

Every request the collection targets must be a path in the OpenAPI spec, a known
shadow endpoint (/api/debug), the single-page-app root served by Flask, or the
runtime-resolved SSRF image URL. The scenario 06 data file must parse and use
the variable name that the collection's scenario 06 request fills in.

Standard library only; it needs no containers.
"""

import json
import pathlib
import re
import unittest

ROOT = pathlib.Path(__file__).resolve().parent.parent
POSTMAN = ROOT / "postman"
COLLECTION = json.loads((POSTMAN / "lampenladen-exploits.postman_collection.json").read_text())
SPEC = json.loads((ROOT / "app/lampenladen_app/static/openapi.json").read_text())
METHODS = {"GET", "POST", "PUT", "PATCH", "DELETE"}

# Requests that are not API paths in the spec, with why each is allowed.
SHADOW = {("GET", "/api/debug")}          # scenario 05: undocumented on purpose
FRONTEND = {("GET", "/")}                 # the SPA shell, served by Flask, not the API
# Resolved at run time by a collection script to /api/images/{image_id}.
DYNAMIC = {("GET", "/{{ssrfImageUrl}}")}


def canonical(path):
    """Collapse path parameters and numeric ids to a single placeholder."""
    return re.sub(r"\{[^}]+\}|(?<=/)\d+(?=/|$)", "{}", path)


def spec_paths():
    return {(method.upper(), canonical(path))
            for path, item in SPEC["paths"].items() for method in item if method.upper() in METHODS}


def requests(items, folder=""):
    for item in items:
        if "item" in item:
            yield from requests(item["item"], item["name"])
        else:
            yield folder, item


def request_path(item):
    segments = item["request"].get("url", {}).get("path", [])
    return "/" + "/".join(segments)


class PostmanCollectionTest(unittest.TestCase):
    def test_every_request_targets_a_known_endpoint(self):
        allowed = spec_paths() | {(m, canonical(p)) for m, p in SHADOW} | FRONTEND | DYNAMIC
        unknown = []
        for _folder, item in requests(COLLECTION["item"]):
            method = item["request"]["method"].upper()
            path = request_path(item)
            if "{{" in path:  # a whole-path variable, e.g. {{ssrfImageUrl}}
                key = (method, path)
            else:
                key = (method, canonical(path))
            if key not in allowed:
                unknown.append(f"{method} {path}")
        self.assertEqual(unknown, [], "collection targets endpoints not in the API")

    def test_shadow_endpoint_is_really_outside_the_spec(self):
        # Guards the premise of the test above: /api/debug must stay undocumented.
        documented = {(m.upper(), p) for p, item in SPEC["paths"].items() for m in item}
        self.assertNotIn(("GET", "/api/debug"), documented)

    def test_scenario_06_data_file_matches_the_collection_variable(self):
        variables = set()
        for folder, item in requests(COLLECTION["item"]):
            if folder.startswith("06"):
                body = item["request"].get("body", {}).get("raw", "")
                variables |= set(re.findall(r"\{\{(\w+)\}\}", body))
        self.assertEqual(variables, {"discountCode"}, "scenario 06 request variable changed")

        rows = json.loads((POSTMAN / "discount-codes.json").read_text())
        self.assertIsInstance(rows, list)
        self.assertEqual(len(rows), 10000)
        keys = {key for row in rows for key in row}
        self.assertEqual(keys, variables, "data file columns differ from the request variable")
        self.assertEqual(rows[0]["discountCode"], "LAMP-0000")
        self.assertEqual(rows[-1]["discountCode"], "LAMP-9999")


if __name__ == "__main__":
    unittest.main()
