# Scenario 08 — A07 Authentication Failures: credential stuffing

*[Deutsche Version](08-credential-stuffing.de.md)*

| | |
|---|---|
| OWASP | A07:2025 Authentication Failures |
| Exploit | `scenarios/08_credential_stuffing.sh` |
| Entry point | `POST /api/login` |

## For DevSecOps

### Technical description
The login endpoint accepts an email and password and returns a session on
success. It has **no rate limit, no account lock-out, no step-up challenge and
no bot defence**. An attacker who holds a list of credentials leaked from some
other breached site can replay the whole list against this shop at any speed.
Wherever a customer reused a password, the matching account is taken over; the
attacker gets a valid session and full access to the account — order history,
saved address, profile.

This is the classic credential-stuffing design: the shop itself was never
breached and every individual request is a normal login attempt, but nothing
limits how many attempts can be made or notices that one source is working
through thousands of accounts.

Note one thing the login does **well**: it returns the same `login_failed`
response whether the email is unknown or the password is wrong, and it compares
against a dummy hash for unknown users so the timing matches. That prevents
account enumeration — the attacker cannot use this endpoint to learn which
emails are registered. The missing piece is purely the anti-automation controls.

### Location in code
- `app/lampenladen_app/auth.py`, the `login` route — no throttling, lock-out or
  bot defence around the password check.
- `app/lampenladen_app/auth.py`, `DUMMY_HASH` and the uniform `login_failed`
  error — the deliberate anti-enumeration measure that is already in place.

### Exploit
```
scenarios/08_credential_stuffing.sh
```

The script replays a stand-in "leaked" credential list. For each hit it uses the
returned session cookie to call `/api/me` and prints the account it has taken
over. A single attempt is just:

```
curl -s http://127.0.0.1:8080/api/login \
  -H 'Content-Type: application/json' \
  --data '{"email":"anna@example.com","password":"sonnenschein1"}'
```

A wrong attempt returns `login_failed`; a correct one returns the user and sets
a session cookie.

### How it would be fixed
This demo keeps the flaw in place on purpose, so the code is not changed. Strong
authentication design layers several controls:

- **Rate limiting and lock-out** on login, per account and per source address,
  with exponential back-off. Behind a WAF this must key on the real client
  address (this project already resolves it and never trusts a raw
  `X-Forwarded-For`), not a forgeable header.
- **Bot defence**: a challenge (CAPTCHA or proof-of-work) that triggers on risky
  patterns such as many failures or many accounts from one source.
- **Multi-factor authentication**, which makes a stolen password alone useless —
  the single most effective control against stuffing.
- **Breached-password screening** at registration and login, so reused leaked
  passwords are rejected.
- **Detection and response**: monitor failed-login and success-after-many-
  failures rates, and notify users of new-device logins.

Keep the anti-enumeration behaviour (uniform responses, dummy-hash comparison)
while adding these.

### Related note
Scenario 06 (discount-code guessing) is the same missing-control pattern on a
different endpoint: unauthenticated, unthrottled, automatable. Anti-automation
is a cross-cutting design concern, not a per-endpoint afterthought.

## For CISOs

### Business impact
Customers reuse passwords, so a list leaked from any unrelated site can be tried
against this shop. Because nothing limits login attempts, an attacker can test
millions of combinations and take over every account whose owner reused a
password. A taken-over account exposes personal data and order history, enables
fraudulent orders and stored-value theft, and damages trust even though the shop
itself was never "hacked". Credential stuffing is one of the most common attacks
against consumer sites today.

### Required controls
- Rate limiting, lock-out and bot detection on authentication.
- Multi-factor authentication, especially for admin and high-value accounts.
- Screening against known-breached passwords.
- Monitoring and user notification for suspicious logins.

### WAF / bot protection coverage — estimate: **partly**
This is a primary use case for bot management, and a good WAF/bot product
meaningfully reduces the risk: it can rate-limit logins, fingerprint automation,
and challenge suspicious sources, turning a fast mass replay into a slow, costly
one. But it is not a complete fix. A patient, low-and-slow attack distributed
across many residential IPs and realistic clients can stay under the thresholds,
and nothing at the edge helps once a correct password is tried — only
multi-factor authentication defeats a valid stolen credential. Treat bot
protection as a strong layer in front of MFA and breached-password screening,
not as a replacement for them.

> **Not yet verified.** No WAF is connected to this demo. The rating is a
> reasoned estimate and should be confirmed against the WAF you actually use.
