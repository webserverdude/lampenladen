# Scenario 04 — A01 Broken Access Control: SSRF in "import image from URL"

*[Deutsche Version](04-ssrf.de.md)*

| | |
|---|---|
| OWASP | A01:2025 Broken Access Control (Server-Side Request Forgery) |
| Exploit | `scenarios/04_ssrf.sh` |
| Entry point | `POST /api/admin/products/<id>/image` (field `url`) |

## For DevSecOps

### Technical description
The admin feature "import product image from URL" fetches whatever URL is
supplied and stores the response as the product image. It places no restriction
on the destination: no allow-list of hosts, no block-list of internal addresses,
and no check that the result is really an image. The server therefore makes a
request to any address it can reach, and the response — whatever it is — is
served back from `/api/images/<id>`. That is server-side request forgery (SSRF):
the attacker uses the server as a proxy into places they cannot reach directly.

In this demo the server's network is locked down (see the project's safety
rules), so the only internal thing it can reach is the mock inventory service.
Pointing the importer at `http://mock-internal/` returns that service's
(fake) credentials, which are then readable through the product image URL. On a
real network the same flaw would reach internal admin panels, databases, cloud
metadata endpoints (for example `http://169.254.169.254/`), and other services
behind the firewall.

Redirects are followed, so a permitted-looking URL that redirects to an internal
address would also work — one reason host checks alone are hard to get right.

### Location in code
- `app/lampenladen_app/admin.py`, `fetch_image()` — opens the supplied URL with
  no destination checks and returns the body and server-reported content type.
- `app/lampenladen_app/catalog.py`, the `/api/images/<id>` route — serves the
  stored bytes back, which is how the attacker reads the SSRF response.

### Exploit
```
scenarios/04_ssrf.sh
```

The script logs in as the admin, imports `http://mock-internal/internal/metadata`
as a product image, then fetches that image URL and prints the internal
service's fake secrets. It then shows the same feature failing against cloud
metadata, an internet address and the host, because the container network
blocks them.

A single request, as a logged-in admin:

```
curl -b cookies.txt -X POST http://127.0.0.1:8080/api/admin/products/3/image \
  -H 'Content-Type: application/json' --data '{"url":"http://mock-internal/"}'
```

### How it would be fixed
This demo keeps the flaw in place on purpose, so the code is not changed. The
fix has layers, and the application layer is the one that matters most:

- Resolve the host and check the resolved IP against a deny-list of private,
  loopback, link-local and metadata ranges, then connect to that exact IP; do
  not re-resolve (which allows DNS rebinding). Prefer a strict allow-list of
  supplier hosts over a deny-list.
- Do not follow redirects, or re-apply the same checks to every redirect hop.
- Require the response to be an image (content type and magic bytes) and cap its
  size; never serve an arbitrary fetched body back to users.
- Send the request through an egress proxy that can only reach approved hosts,
  as defence in depth.

The network controls this demo already uses — blocking the app from the host,
the LAN, metadata and the internet — are the reason the blast radius here is a
single mock service rather than the whole network. They are a mitigation, not a
fix: the application must still validate the destination.

## For CISOs

### Business impact
A feature meant only to copy a picture from a supplier can be turned into a way
to reach the company's internal network from the outside. The server fetches
addresses on the attacker's behalf and returns what it finds, so an attacker can
probe and read internal systems — admin tools, databases, cloud metadata that
can yield access keys — that are otherwise unreachable. SSRF is a common first
step in major cloud breaches. Here the damage is contained to a mock service by
strict network isolation, which demonstrates why that isolation matters.

### Required controls
- Validate and restrict the destination of every server-side fetch; prefer an
  allow-list of known suppliers.
- Egress filtering so application servers can only reach what they must.
- No direct route from application servers to cloud metadata endpoints.
- Logging and alerting on outbound requests to internal or unusual addresses.

### WAF / bot protection coverage — estimate: **partly**
The target URL arrives in the request body, so a WAF can inspect it and block
obvious SSRF payloads: literal metadata IPs (`169.254.169.254`), `localhost`,
and private address ranges. That stops the easy cases. It does not stop requests
to internal services addressed by name (as in this demo), URLs that redirect to
an internal address after passing the check, or encodings and DNS tricks that
hide the real target. A WAF is a useful filter in front of this flaw but cannot
replace destination validation in the application.

> **Not yet verified.** No WAF is connected to this demo. The rating is a
> reasoned estimate and should be confirmed against the WAF you actually use.
