"""Keeps the Postman collection from drifting away from the API.

Every request the collection targets must be a path in the OpenAPI spec, a known
shadow endpoint (/api/debug), the single-page-app root served by Flask, or the
runtime-resolved SSRF image URL. The scenario 06 data file must parse and use
the variable name that the collection's scenario 06 request fills in.

Standard library only; it needs no containers.
"""

import ast
import json
import pathlib
import re
import unittest

ROOT = pathlib.Path(__file__).resolve().parent.parent
POSTMAN = ROOT / "postman"
COLLECTION = json.loads((POSTMAN / "lampenladen-exploits.postman_collection.json").read_text())
SPEC = json.loads((ROOT / "app/lampenladen_app/static/openapi.json").read_text())
METHODS = {"GET", "POST", "PUT", "PATCH", "DELETE"}


def seed_users():
    """(email, password, is_admin) for every demo user, read from seed.py."""
    tree = ast.parse((ROOT / "app/lampenladen_app/seed.py").read_text())
    for node in tree.body:
        if isinstance(node, ast.Assign) and node.targets[0].id == "USERS":
            return [(row[0], row[1], bool(row[4])) for row in ast.literal_eval(node.value)]
    raise AssertionError("USERS not found in seed.py")


def folder_body_variables(prefix):
    """The {{variables}} used in the request bodies of one scenario folder."""
    variables = set()
    for folder, item in requests(COLLECTION["item"]):
        if folder.startswith(prefix):
            body = item["request"].get("body", {}).get("raw", "")
            variables |= set(re.findall(r"\{\{(\w+)\}\}", body))
    return variables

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
        variables = folder_body_variables("06")
        self.assertEqual(variables, {"discountCode"}, "scenario 06 request variable changed")

        rows = json.loads((POSTMAN / "discount-codes.json").read_text())
        self.assertIsInstance(rows, list)
        self.assertEqual(len(rows), 10000)
        keys = {key for row in rows for key in row}
        self.assertEqual(keys, variables, "data file columns differ from the request variable")
        self.assertEqual(rows[0]["discountCode"], "LAMP-0000")
        self.assertEqual(rows[-1]["discountCode"], "LAMP-9999")

    def test_scenario_08_data_file_matches_the_collection_and_seed(self):
        variables = folder_body_variables("08")
        self.assertEqual(variables, {"stuffEmail", "stuffPassword"}, "scenario 08 request variables changed")

        rows = json.loads((POSTMAN / "credential-list.json").read_text())
        self.assertIsInstance(rows, list)
        self.assertTrue(all(isinstance(row, dict) for row in rows))
        keys = {key for row in rows for key in row}
        self.assertEqual(keys, variables, "data file columns differ from the request variables")

        pairs = {(row["stuffEmail"], row["stuffPassword"]) for row in rows}
        users = seed_users()
        # Every ordinary customer's real credentials must be in the list, so a
        # seed password change that breaks the attack makes this test fail.
        customers = [(email, password) for email, password, admin in users if not admin]
        self.assertTrue(customers, "no non-admin users in seed")
        missing = [email for email, password in customers if (email, password) not in pairs]
        self.assertEqual(missing, [], "working customer credentials missing from the list")
        # The admin's real credentials must not be there: stuffing targets users.
        admin = [(email, password) for email, password, is_admin in users if is_admin]
        self.assertEqual([pair for pair in admin if pair in pairs], [],
                         "admin credentials must not be in the stuffing list")


if __name__ == "__main__":
    unittest.main()
