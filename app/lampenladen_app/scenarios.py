"""Switches between the vulnerable and fixed variant of each scenario.

Every scenario is controlled by an environment variable SCENARIO_<ID>, set to
"vulnerable" (the default) or "fixed". The value is read per request, so a
restart with a changed .env is enough to switch; no rebuild is needed.
"""

import os

VULNERABLE = "vulnerable"
FIXED = "fixed"


def variant(scenario_id):
    value = os.environ.get("SCENARIO_" + scenario_id, VULNERABLE).strip().lower()
    return value if value in (VULNERABLE, FIXED) else VULNERABLE


def is_vulnerable(scenario_id):
    return variant(scenario_id) == VULNERABLE
