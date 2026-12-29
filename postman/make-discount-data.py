#!/usr/bin/env python3
"""Generate the Collection Runner data file for scenario 06 (discount-code
guessing): every LAMP-#### candidate as one row.

Run from anywhere; it writes discount-codes.json next to this script:

    python3 postman/make-discount-data.py

The key must match the {{discountCode}} variable that the scenario 06 request
in lampenladen-exploits.postman_collection.json fills in. tests/test_postman_
collection.py checks that it still does.
"""

import json
import pathlib

VARIABLE = "discountCode"
COUNT = 10000  # the whole LAMP-#### space
OUTPUT = pathlib.Path(__file__).resolve().parent / "discount-codes.json"


def rows():
    return [{VARIABLE: "LAMP-%04d" % number} for number in range(COUNT)]


def main():
    OUTPUT.write_text(json.dumps(rows(), indent=2) + "\n")
    print(f"Wrote {COUNT} rows to {OUTPUT}")


if __name__ == "__main__":
    main()
