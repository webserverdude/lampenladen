"""Scenario 08 - A07 Authentication Failures: credential stuffing.

POST /api/login has no rate limit, no account lock-out and no bot defence, so a
leaked email/password list can be replayed until reused credentials work. These
tests prove the absence of throttling and lock-out, that stuffing recovers the
reused accounts, and that failures stay uniform (no account enumeration).
"""

import unittest

from stack import Stack, start_all

SHOP = Stack("s08", LISTEN_PORT="18099")

# A stand-in for credentials "leaked" from some other breached site.
LEAKED = [
    ("anna@example.com", "hunter2"),
    ("anna@example.com", "sonnenschein1"),   # reused -> works
    ("ben@example.com", "fussball2024"),      # reused -> works
    ("ben@example.com", "letmein"),
    ("clara@example.org", "password1"),
    ("nobody@example.net", "qwerty"),
]


def setUpModule():
    start_all([SHOP])


def login(email, password):
    return SHOP.request("POST", "/api/login", {"email": email, "password": password})


class ScenarioCredentialStuffingTest(unittest.TestCase):
    def test_no_rate_limit_or_lockout(self):
        for _ in range(30):  # many consecutive failures for a real account
            self.assertEqual(login("anna@example.com", "wrong-password").json["error"], "login_failed")
        # The account is not locked: the correct password still works right after.
        self.assertEqual(login("anna@example.com", "sonnenschein1").status, 200)

    def test_stuffing_recovers_reused_accounts(self):
        taken = {email for email, password in LEAKED if login(email, password).status == 200}
        self.assertEqual(taken, {"anna@example.com", "ben@example.com"})

    def test_failures_are_uniform_no_enumeration(self):
        wrong_password = login("anna@example.com", "definitely-wrong")   # real account
        no_such_user = login("ghost@example.net", "definitely-wrong")    # unknown account
        self.assertEqual(wrong_password.status, no_such_user.status, 401)
        self.assertEqual(wrong_password.json, no_such_user.json)
        self.assertEqual(wrong_password.json["error"], "login_failed")


if __name__ == "__main__":
    unittest.main()
