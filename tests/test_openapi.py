"""Compares the OpenAPI spec with the Flask routes in the source code. Needs no containers."""

import ast
import json
import pathlib
import re
import unittest

APP = pathlib.Path(__file__).resolve().parent.parent / "app/lampenladen_app"
SPEC = json.loads((APP / "static/openapi.json").read_text())
METHODS = {"get", "post", "put", "patch", "delete"}
# Scenario 05: the debug endpoint is left out of the spec on purpose.
UNDOCUMENTED = {("GET", "/api/debug")}


def flask_routes():
    """Read (method, path) of every /api route from the route decorators."""
    routes = set()
    for file in APP.glob("*.py"):
        tree = ast.parse(file.read_text())
        prefixes = {"app": ""}
        for node in ast.walk(tree):
            if isinstance(node, ast.Assign) and isinstance(node.value, ast.Call) \
                    and getattr(node.value.func, "id", "") == "Blueprint":
                prefix = [k.value.value for k in node.value.keywords if k.arg == "url_prefix"]
                prefixes[node.targets[0].id] = prefix[0] if prefix else ""
        for node in ast.walk(tree):
            for call in getattr(node, "decorator_list", []):
                if not isinstance(call, ast.Call) or not isinstance(call.func, ast.Attribute):
                    continue
                if call.func.attr not in METHODS | {"route"}:
                    continue
                methods = [call.func.attr]
                if call.func.attr == "route":
                    methods = next((ast.literal_eval(k.value) for k in call.keywords if k.arg == "methods"), ["get"])
                path = prefixes[call.func.value.id] + call.args[0].value
                path = re.sub(r"<(?:\w+:)?(\w+)>", r"{\1}", path)  # <int:id> becomes {id}
                if path.startswith("/api"):
                    routes |= {(method.upper(), path) for method in methods}
    return routes


def spec_routes():
    return {(method.upper(), path) for path, item in SPEC["paths"].items() for method in item if method in METHODS}


def schemas_in(node):
    """Yield every schema below a node and follow the references."""
    if isinstance(node, list):
        for value in node:
            yield from schemas_in(value)
    elif isinstance(node, dict):
        if "$ref" in node:
            yield from schemas_in(SPEC["components"]["schemas"][node["$ref"].rsplit("/", 1)[1]])
            return
        yield node
        for value in node.values():
            yield from schemas_in(value)


class OpenApiTest(unittest.TestCase):
    def test_spec_matches_the_routes(self):
        code = flask_routes()
        self.assertEqual(code - spec_routes(), UNDOCUMENTED, "routes missing from openapi.json")
        self.assertEqual(spec_routes() - code, set(), "openapi.json describes routes that do not exist")

    def test_routes_are_only_declared_with_decorators(self):
        # flask_routes() would not see a route that is added in another way.
        source = "".join(file.read_text() for file in APP.glob("*.py"))
        self.assertNotRegex(source, r"add_url_rule|register_blueprint\([^)]*url_prefix")

    def test_request_bodies_are_strict_and_have_no_price(self):
        bodies = [operation["requestBody"] for item in SPEC["paths"].values() for operation in item.values()
                  if "requestBody" in operation]
        objects = [schema for schema in schemas_in(bodies) if schema.get("type") == "object"]
        names = {name for schema in objects for name in schema.get("properties", {})}
        self.assertIn("product_id", names)  # The search does reach the cart items.
        self.assertNotIn("price_cents", names)
        for schema in objects:
            self.assertIs(schema.get("additionalProperties"), False, schema)

    def test_server_is_relative(self):
        self.assertEqual(SPEC["servers"], [{"url": "/"}])


if __name__ == "__main__":
    unittest.main()
