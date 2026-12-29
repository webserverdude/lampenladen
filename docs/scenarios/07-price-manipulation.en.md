# Scenario 07 — A06 Insecure Design: price manipulation at checkout

*[Deutsche Version](07-price-manipulation.de.md)*

| | |
|---|---|
| OWASP | A06:2025 Insecure Design |
| Exploit | `scenarios/07_price_manipulation.sh` |
| Entry point | `POST /api/orders` and `POST /api/cart/quote` (per-item `price_cents`) |

## For DevSecOps

### Technical description
When the cart is priced, each line item may carry a `price_cents` value. If the
client sends one, the server trusts it instead of looking up the catalogue
price; it only checks that the product exists. A logged-in customer can
therefore send any price they like — one cent for a €219 lamp — and the order is
calculated, accepted and stored at that price. The simulated payment confirms,
and the order appears in the customer's history as a normal, paid order.

This is an insecure-design flaw: the price is a server-owned fact, but the
design lets the client assert it. The request is otherwise completely valid —
correct product, sensible quantity, well-formed JSON — so nothing downstream has
any reason to reject it. Only the application knows what the price should be,
and here it chose to believe the client.

### Location in code
- `app/lampenladen_app/pricing.py`, `price_cart()` — uses the client's
  `price_cents` when present instead of `product["price_cents"]`.
- `app/lampenladen_app/orders.py`, the `create_order` route — stores the order
  at whatever `price_cart` returns.

### Exploit
```
scenarios/07_price_manipulation.sh
```

The script logs in as an ordinary customer, shows the real catalogue total for
the €219 floor lamp, then checks out sending `price_cents: 1` and is charged one
cent plus flat shipping. The raw checkout request is:

```
curl -b cookies.txt -X POST http://127.0.0.1:8080/api/orders \
  -H 'Content-Type: application/json' \
  --data '{"items":[{"product_id":3,"quantity":1,"price_cents":1}],
           "name":"Ben","address":"Weg 2","payment":"demo_ok"}'
```

### How it would be fixed
This demo keeps the flaw in place on purpose, so the code is not changed. The
fix is a design rule:

- **Price only from the server's own data.** Look up every unit price from the
  catalogue by product id and ignore any price, subtotal, discount amount or
  total supplied by the client. The client sends product ids and quantities and
  nothing else that affects money.
- Re-price the cart again at the moment of payment and charge exactly that
  amount, so a price cannot drift between display and capture.
- Validate against the real payment: the amount captured must equal the amount
  the server computed, reconciled server-side.
- Treat every money value crossing the trust boundary as untrusted input.

Because the price is authoritative on the server, there is simply no field for
the client to tamper with once the design is correct.

### Related note
Scenario 06 (discount-code guessing) is the other half of the checkout's money
handling: there the client guesses a server secret, here the client overrides a
server value. Both come down to the same design question — what does the server
let the client decide?

## For CISOs

### Business impact
A customer can decide what they pay. By sending their own price, anyone with an
account can buy any product for a token amount, and the shop records the order
as legitimately paid. At scale this is direct revenue loss and inventory walking
out of the door at a fraction of its value, with orders that look entirely
normal in reports. Price and parameter tampering of this kind is a well-known
cause of real losses in online retail.

### Required controls
- Server-authoritative pricing: never accept prices, totals or discount amounts
  from the client.
- Re-price and reconcile at payment capture; charge the server-computed amount.
- Back-office checks that flag orders priced far below catalogue value.
- Security review of any endpoint that moves money, as a design gate.

### WAF / bot protection coverage — estimate: **no**
A WAF cannot catch this. The request is valid in every way a WAF can see — a
real product, a normal quantity, well-formed JSON, an authenticated session.
Whether one cent is the right price for this lamp is business logic that lives
only in the application; a network filter has no catalogue to compare against.
Neither rate limiting nor bot detection helps, because a single ordinary-looking
request does the damage. This flaw must be fixed in the application's design;
there is no edge control that substitutes for server-authoritative pricing.

**With the OpenAPI spec:** the reasoning above assumes a WAF that does not know
the API contract. The [OpenAPI spec](../../app/lampenladen_app/static/openapi.json)
defines no `price_cents` in requests and allows no additional fields. A WAF that
enforces it may reject this exploit, although it still does not know the right
price. That may change this estimate; it has not been tested.

> **Not yet verified.** No WAF is connected to this demo. The rating is a
> reasoned estimate and should be confirmed against the WAF you actually use.
