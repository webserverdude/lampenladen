# Scenario 03 — A01 Broken Access Control: reading another customer's order

*[Deutsche Version](03-order-idor.de.md)*

| | |
|---|---|
| OWASP | A01:2025 Broken Access Control (IDOR) |
| Exploit | `scenarios/03_order_idor.sh` |
| Entry point | `GET /api/orders/<id>` |

## For DevSecOps

### Technical description
The order detail endpoint requires a logged-in user but then looks up the order
by its id alone, without checking who owns it. Any authenticated customer can
therefore read any order by changing the id in the URL. This is an insecure
direct object reference (IDOR), a form of broken access control. Order ids are
sequential (1001, 1002, …), so one account can walk the whole range and harvest
every order: each one reveals the customer's name, shipping address and items.

The order *list* (`GET /api/orders`) is correctly scoped to the logged-in user;
only the detail endpoint is broken. That contrast is deliberate — access control
has to be enforced on every object access, not just the obvious listing.

### Location in code
- `app/lampenladen_app/orders.py`, `get_order()` — the query is
  `SELECT * FROM orders WHERE id = ?`, missing the `AND user_id = ?` that the
  list endpoint and the correct design use.

### Exploit
```
scenarios/03_order_idor.sh
```

The script logs in as `ben@example.com`, an ordinary customer, then requests
orders 1001 to 1005 with his own session and prints each customer's name and
address. All five come back, including orders that belong to Anna, Clara and
David.

A single request is enough to see it:

```
# as a logged-in user, with the session cookie, ask for someone else's order
curl -b cookies.txt http://127.0.0.1:8080/api/orders/1001
```

### How it would be fixed
This demo keeps the flaw in place on purpose, so the code is not changed. The
fix is to enforce ownership on every object access: look the order up with both
its id and the current user (`WHERE id = ? AND user_id = ?`), or load it and
then check `order.user_id == current_user.id` before returning it, answering
404 or 403 otherwise. The same check belongs on every per-object route (order
detail, invoices, downloads), ideally through a shared helper so it cannot be
forgotten. Non-sequential, unguessable ids (for example UUIDs) raise the bar for
enumeration but are not a substitute for the ownership check: the authorization
decision, not the shape of the id, is what protects the data.

## For CISOs

### Business impact
Any registered customer — which anyone can become by signing up — can read every
other customer's orders simply by changing a number in the address. That exposes
names, postal addresses and purchase histories for the entire customer base.
This is a reportable personal-data breach, and because the ids run in sequence,
one account can download the lot in seconds. The data also enables convincing
follow-on fraud and phishing against those customers.

### Required controls
- An authorization check on every request that returns a specific record, not
  only on lists and menus, verified in code review and tested.
- Automated tests that one user cannot read another user's objects.
- Logging and alerting on one account fetching many records in sequence.
- Data minimisation, so an exposed order reveals as little as possible.

### WAF / bot protection coverage — estimate: **no** (bulk scraping: partly)
Each request here is a valid, authenticated call for a real order; nothing in it
looks malicious to a WAF, which cannot know that this user is not allowed to see
this order. So a WAF does not block the core flaw. Bot protection and rate
limiting can slow or flag the *bulk* enumeration — one session fetching hundreds
of orders quickly — which turns a full dump into a slower, noisier attack. It
does nothing against a targeted read of one known order, and it is not a
substitute for the authorization check, which must be fixed in the application.

> **Not yet verified.** No WAF is connected to this demo. The rating is a
> reasoned estimate and should be confirmed against the WAF you actually use.
