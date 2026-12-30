# Scenario 10 — A09 Security Logging & Alerting Failures: attacks that nobody notices

*[Deutsche Version](10-security-logging-alerting.de.md)*

| | |
|---|---|
| OWASP | A09:2025 Security Logging & Alerting Failures |
| Exploit | none of its own; `scenarios/06_discount_guessing.sh` and `scenarios/08_credential_stuffing.sh` are the proof |
| Entry point | the whole app; most visible at `POST /api/cart/quote` and `POST /api/login` |

This scenario documents a gap, not a new flaw. [Scenario 06](06-discount-code-guessing.en.md)
and [scenario 08](08-credential-stuffing.en.md) already show attacks that run
unthrottled. This page is about why nobody would notice them.

## For DevSecOps

### Technical description
The app has a good baseline: for every request except the container health check,
it writes one entry to stdout with the resolved client address, the connecting
address, the raw `X-Forwarded-For` header, the method, the path and the status.
**But nothing evaluates these entries, and nobody is told about them.** What is
missing:

- **No counting of failed logins and no lock-out.** Each failed login is a
  separate entry with status 401. It does not say which account was tried.
- **No alert on access to `/api/debug`.** Reading the secrets in
  [scenario 05](05-security-misconfiguration.en.md) looks like any other
  successful request.
- **No alert on a blocked SSRF attempt.** If the container network stops the
  image import from [scenario 04](04-ssrf.en.md), the log shows only a status
  502, without the URL that was requested.
- **No severity.** A brute-force attempt and a page view look the same.
- **No central or tamper-evident storage.** The log exists only as container
  output. It is limited in size, so old lines are overwritten, and it is lost
  when the container is removed.
- **No alert channel.** The only messages the app can send are the simulated
  password-reset mails in the outbox.

### Location in code
- `app/lampenladen_app/__init__.py`, function `finish` — the access log line.
  This is all the logging the app has.
- `app/lampenladen_app/database.py`, `SCHEMA` — there is no audit or
  security-event table.
- `app/lampenladen_app/auth.py`, `request_reset` — the only place that writes to
  the `outbox` table, and only for password-reset mails.
- `app/lampenladen_app/auth.py`, `login` — a failed login returns
  `login_failed` and records nothing else.

### Exploit
There is no separate script. Run one of the existing attacks:

```
scenarios/06_discount_guessing.sh
scenarios/08_credential_stuffing.sh
```

Both run to the end without a lock-out, an alert or any change in how the shop
behaves. Then check whether anyone was told:

```
./lampenladen outbox
```

It shows no security notice. It is empty, unless someone requested a password
reset; then it shows that ordinary mail. The traces of the attack are only in
the access log, where someone would have to look for them:

```
docker compose logs app
```

Under parallel load, as in scenario 06, several entries can end up on the same
line. Tools that evaluate this log line by line would miscount them. For what each
log contains and how long it is kept, see [Logging](../../README.md#logging).

### How it would be fixed
This demo keeps the gap in place on purpose, so the code is not changed. A real
shop would add:

- **Structured security events**, separate from the access log: failed and
  successful logins, password resets, rejected discount codes, admin actions and
  failed image imports. Each event has a severity, the account and the resolved
  client address, but never passwords or tokens.
- **Thresholds and alerts** for repeated authentication failures, any access to
  the debug endpoint, and blocked SSRF attempts.
- **Central log storage with integrity protection**: logs leave the container
  immediately and go to a system where an attacker in the app cannot change or
  delete them, with a defined retention period.
- **Notification of a person** for the thresholds that matter, with a response
  plan. An alert that nobody receives is not an improvement.

Values that a client controls must be encoded before they are logged, so that
nobody can forge log entries. The access log already does this for the path and
the `X-Forwarded-For` header.

### Related note
Logging and alerting do not close any of the other flaws. They determine how
long an attack goes unnoticed, and whether it can be reconstructed afterwards.

## For CISOs

### Business impact
Every attack in this shop runs without anyone being alerted. Ten thousand
guessed discount codes or a replayed list of stolen passwords cause no alarm;
the company would learn about them from customers, from its accounts or from the
press. The longer an attacker stays unnoticed, the more data and money are lost
and the more expensive the breach becomes. Without reliable logs, it is also
hard to say afterwards what happened and who is affected.

This is also a compliance issue where these rules apply. PCI DSS requires logging
and monitoring of access to systems that handle card data. NIS2 requires an early
warning within 24 hours of becoming aware of a significant incident, and an
organisation that does not notice its incidents cannot manage them.

### Required controls
- Logging of security-relevant events, not only of web requests.
- Alerts with clear thresholds and a named person or team that receives them.
- Central, tamper-evident log storage with a defined retention period.
- A tested incident response plan, including the reporting deadlines.

### WAF / bot protection coverage — estimate: **partly**
A WAF or bot product can detect and report patterns that this app ignores: many
failed logins, mass guessing of codes, or requests to a debug path. It also keeps
its own log outside the app. That can close a large part of the alerting gap for
volumetric attacks. But it only sees the traffic. It cannot create an audit trail
of what happened inside the app, such as which admin changed what, and it does
not replace missing controls such as multi-factor authentication. Single,
ordinary-looking requests, such as reading another customer's order in
[scenario 03](03-order-idor.en.md), will hardly stand out there either. Its
alerts also help only if someone receives and handles them.

> **Not yet verified.** No WAF is connected to this demo. The rating is a
> reasoned estimate and should be confirmed against the WAF you actually use.
