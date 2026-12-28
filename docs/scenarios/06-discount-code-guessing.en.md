# Scenario 06 — A06 Insecure Design: discount-code guessing

*[Deutsche Version](06-discount-code-guessing.de.md)*

| | |
|---|---|
| OWASP | A06:2025 Insecure Design |
| Exploit | `scenarios/06_discount_guessing.sh` |
| Entry point | `POST /api/cart/quote` (field `discount_code`) |

## For DevSecOps

### Technical description
The cart quote endpoint checks a discount code and reports the result: a valid
code comes back with the discount applied, an unknown code comes back as
`discount_invalid`. That makes the endpoint a reliable yes/no oracle for codes.
Three things turn this into an abuse: it needs **no authentication**, it has
**no rate limit and no lock-out**, and the codes follow a short, **guessable
pattern** (`LAMP-####`). An attacker can therefore run through the entire code
space automatically and keep every code that works.

This is an insecure-design flaw rather than a single coding bug: each piece of
code behaves "correctly", but the feature was designed without the controls that
a public, reward-bearing check needs. The key space is tiny (10000 four-digit
codes), the oracle is free to query, and nothing raises the cost of guessing.

### Location in code
- `app/lampenladen_app/orders.py`, the `quote` route — public, with no
  authentication and no rate limiting.
- `app/lampenladen_app/pricing.py`, `find_discount()` — returns the applied
  discount for a valid code and raises `discount_invalid` otherwise, which is
  the signal the attacker reads.
- `app/lampenladen_app/seed.py`, `DISCOUNT_CODES` — low-entropy codes in an
  obvious pattern.

### Exploit
```
scenarios/06_discount_guessing.sh
```

The script tries all 10000 `LAMP-####` codes against the quote endpoint,
unauthenticated, and prints the working ones — including the 30% and 50% codes
that were never issued to it. A single probe is just:

```
curl -s http://127.0.0.1:8080/api/cart/quote \
  -H 'Content-Type: application/json' \
  --data '{"items":[{"product_id":1,"quantity":1}],"discount_code":"LAMP-4096"}'
```

A valid code returns the discount; an invalid one returns `discount_invalid`.

### How it would be fixed
This demo keeps the flaw in place on purpose, so the code is not changed. A
secure design would combine several of:

- **High-entropy codes.** Issue long, random codes (for example 16+ random
  characters), so the space cannot be enumerated. This alone defeats guessing.
- **Single-use, bound codes.** Tie each code to an account, a campaign or a
  one-time use, so a leaked or guessed code has limited value and is traceable.
- **Rate limiting and lock-out** on code validation, per account and per source,
  so bulk trials are slowed and flagged. Behind a WAF this must key on the real
  client address, not a forgeable header.
- **No free oracle.** Validate codes only at a step that already needs a session
  (and ideally only at checkout), and return a uniform response that does not
  confirm which part failed.
- **Monitoring** of validation failure rates to detect enumeration early.

Because this is a design issue, no single toggle fixes it; the code-generation,
issuance and validation design all have to change together.

### Related note
The same missing controls — unauthenticated endpoint, no throttling — are what
make scenario 08 (credential stuffing) possible on the login endpoint. Rate
limiting and automation defence are cross-cutting design concerns, not per-
endpoint afterthoughts.

## For CISOs

### Business impact
Discount codes are money. Because the shop confirms whether any guessed code is
valid, and never limits how fast someone can guess, an attacker can discover
every promotion automatically — including high-value codes meant for a specific
campaign or customer. The result is margin lost to unintended discounts, codes
leaking to resale and coupon sites, and distorted campaign metrics. No insider
access or stolen credentials are needed; the shop hands out the answer.

### Required controls
- Long, random, single-use codes tied to a campaign or customer.
- Rate limiting, lock-out and bot detection on code validation.
- Validation only in an authenticated context, with uniform responses.
- Monitoring and alerting on spikes in failed or unusual code attempts.

### WAF / bot protection coverage — estimate: **partly**
This is the kind of volumetric automation that rate limiting and bot management
are built to catch: a fast run through 10000 codes from one source should be
throttled or blocked, and good bot detection will flag the scripted pattern. So
a WAF meaningfully raises the cost here. It does not fix the design, though: a
slow, distributed attack spread across many addresses can stay under the limits,
and a single lucky guess of a guessable code needs no volume at all. Treat bot
protection as a strong mitigation layered on top of a proper code design, not as
the fix.

> **Not yet verified.** No WAF is connected to this demo. The rating is a
> reasoned estimate and should be confirmed against the WAF you actually use.
