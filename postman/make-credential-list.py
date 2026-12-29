#!/usr/bin/env python3
"""Generate the Collection Runner data file for scenario 08 (credential
stuffing): a realistic "leaked" email/password list in which most pairs are
wrong and a few work because the demo customers reused their passwords.

Run from anywhere; it writes credential-list.json next to this script:

    python3 postman/make-credential-list.py

The working pairs are the real demo customer credentials, read from
app/lampenladen_app/seed.py so they cannot drift. The admin account is left out:
credential stuffing targets ordinary users. The wrong pairs use common,
low-entropy passwords so the file reads like a breach dump without carrying any
real secret.

The two keys match the {{stuffEmail}} and {{stuffPassword}} variables that the
scenario 08 request in lampenladen-exploits.postman_collection.json fills in.
tests/test_postman_collection.py checks that they still do and that every
working pair matches a seed user.
"""

import ast
import json
import pathlib
import random

HERE = pathlib.Path(__file__).resolve().parent
SEED = HERE.parent / "app/lampenladen_app/seed.py"
OUTPUT = HERE / "credential-list.json"
EMAIL_KEY, PASSWORD_KEY = "stuffEmail", "stuffPassword"
SEED_VALUE = 1337  # fixed, so the list is deterministic and reviewable

# Common, low-entropy passwords, the kind a real breach dump is full of. None of
# these is a demo password, so no wrong pair can accidentally succeed.
COMMON_PASSWORDS = [
    "123456", "password", "123456789", "12345678", "qwerty", "hunter2",
    "letmein", "111111", "iloveyou", "admin", "welcome", "monkey", "dragon",
    "football", "abc123", "123123", "sunshine", "princess", "qwerty123",
    "000000", "baseball", "superman", "trustno1", "master", "shadow",
    "summer2021", "hello123", "whatever", "starwars", "login",
]

# Fictitious addresses that are not in the shop, so these pairs can never match.
STRANGER_NAMES = [
    "john", "mary", "peter", "laura", "tom", "julia", "mike", "sara", "chris",
    "nina", "paul", "emma", "mark", "lisa", "kevin", "anja", "felix", "jonas",
    "lena", "tim", "vera", "nick", "rosa", "sven", "mia", "dirk", "tina",
    "olaf", "ines", "udo", "gabi", "ralf", "petra", "uwe", "sonja", "jens",
    "katja", "bernd", "heike", "wim",
]
STRANGER_DOMAINS = ["example.com", "example.net", "example.org", "mail.example", "webmail.test"]


def seed_users():
    """(email, password, is_admin) for every demo user, read from seed.py."""
    tree = ast.parse(SEED.read_text())
    for node in tree.body:
        if isinstance(node, ast.Assign) and node.targets[0].id == "USERS":
            return [(row[0], row[1], bool(row[4])) for row in ast.literal_eval(node.value)]
    raise SystemExit("USERS not found in seed.py")


def build():
    users = seed_users()
    seed_emails = [email for email, _password, _admin in users]
    # The working pairs: real credentials of the ordinary customers only.
    working = [(email, password) for email, password, admin in users if not admin]

    pairs = list(working)
    # Real demo emails (admin included) with wrong, common passwords.
    for email in seed_emails:
        for password in COMMON_PASSWORDS[:12]:
            pairs.append((email, password))
    # Strangers who are not in the shop at all, with common passwords.
    strangers = [f"{name}@{STRANGER_DOMAINS[i % len(STRANGER_DOMAINS)]}"
                 for i, name in enumerate(STRANGER_NAMES)]
    assert not (set(strangers) & set(seed_emails)), "a stranger collides with a demo email"
    for i, email in enumerate(strangers):
        for j in range(8):
            pairs.append((email, COMMON_PASSWORDS[(i * 3 + j) % len(COMMON_PASSWORDS)]))

    pairs = list(dict.fromkeys(pairs))  # drop duplicates, keep order
    random.Random(SEED_VALUE).shuffle(pairs)
    return working, [{EMAIL_KEY: email, PASSWORD_KEY: password} for email, password in pairs]


def main():
    working, rows = build()
    OUTPUT.write_text(json.dumps(rows, indent=2) + "\n")
    print(f"Wrote {len(rows)} rows to {OUTPUT}")
    print(f"{len(working)} are expected to succeed (reused demo customer passwords).")


if __name__ == "__main__":
    main()
