# Scenario 05 — A02 Security Misconfiguration: exposed debug endpoint

*[Deutsche Version](05-security-misconfiguration.de.md)*

| | |
|---|---|
| OWASP | A02:2025 Security Misconfiguration |
| Exploit | `scenarios/05_security_misconfiguration.sh` |
| Entry point | `GET /api/debug` |

## For DevSecOps

### Technical description
`GET /api/debug` is an internal diagnostics endpoint. It is useful during
development — it reports the running versions, the configuration and the state
of the database — but it was registered on the public API and never gated behind
authentication or an environment check. Anyone who can reach the shop can call
it, with no login, and receive:

- every environment variable, including secrets such as the payment API key and
  an internal signing secret, and the configured WAF/origin addresses;
- the Python, Flask and SQLite versions, which let an attacker look up known
  vulnerabilities for those exact releases (fingerprinting);
- the full Flask application configuration;
- the database path and a row count for every table, revealing the data model
  and how many users and orders exist.

This is a security misconfiguration: a debugging feature shipped and left
reachable in a running deployment. The same class of flaw includes a framework
left in debug mode, default or sample accounts left enabled, directory listings,
and verbose error pages that print stack traces.

### Location in code
- `app/lampenladen_app/debug.py` — the `/api/debug` route, registered with no
  authentication decorator.
- `app/lampenladen_app/__init__.py` — registers the `debug` blueprint
  unconditionally, in every environment.
- `compose.yaml` — the app service carries the (fake) secrets in its
  environment, which the endpoint then dumps.

### Exploit
```
scenarios/05_security_misconfiguration.sh
```

The script makes one unauthenticated request and prints the leaked secrets,
versions, config and table counts. The raw call is simply:

```
curl http://127.0.0.1:8080/api/debug
```

### How it would be fixed
This demo keeps the flaw in place on purpose, so the code is not changed. In a
real system the fix is:

- Do not ship diagnostics endpoints to production at all; register them only
  when an explicit, off-by-default debug flag is set, and never on the public
  API surface.
- If an operational health or metrics endpoint is genuinely needed, require
  authentication and restrict it to an internal network or admin role, and have
  it return only what is necessary — never secrets, full config or data.
- Keep secrets out of plain environment dumps; use a secrets manager and never
  serialise the whole environment into a response.
- Return generic error pages in production; log stack traces server-side only.
- Treat configuration as code: review it, scan images for debug settings, and
  fail the build if a debug endpoint or debug mode is enabled.

### Related note
Because secrets live in the process environment, this one endpoint also hands
over the payment API key used elsewhere in the system. A leak like this is
rarely isolated: the disclosed versions and data counts feed directly into the
next stage of an attack.

## For CISOs

### Business impact
A diagnostics page that was meant for developers is reachable by anyone on the
internet and hands out the application's secrets, its exact software versions
and a map of its data. With the payment key an attacker may be able to act
against the payment provider; with the version numbers they can target known
exploits; with the data counts and model they can plan theft or fraud. No
attack skill is required — the information is served on request. Exposed debug
and admin interfaces are a recurring cause of real breaches.

### Required controls
- A hardening standard that forbids debug and diagnostics endpoints in
  production, enforced in the build pipeline.
- Secrets held in a managed vault, not in plain environment variables, and never
  returned by the application.
- Configuration review and automated scanning as part of releases.
- Network segmentation so any internal tooling is not reachable from outside.

### WAF / bot protection coverage — estimate: **partly**
A WAF can block requests to the known path `/api/debug` once someone identifies
it, which is useful virtual patching while the endpoint is removed. It cannot
fix the underlying misconfiguration, and it will not know about other debug or
admin paths, differently named diagnostics endpoints, or a framework left in
debug mode. Blocking one URL is a stop-gap, not a remedy; the endpoint must not
be exposed in the first place.

**With the OpenAPI spec:** `GET /api/debug` is deliberately missing from the
[OpenAPI spec](../../app/lampenladen_app/static/openapi.json). A WAF that enforces the
spec and blocks undocumented endpoints may stop this request without anyone
having to identify the path first. That may change this estimate; it has not
been tested.

> **Not yet verified.** No WAF is connected to this demo. The rating is a
> reasoned estimate and should be confirmed against the WAF you actually use.
