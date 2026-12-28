# Scenario 09 — A07 Authentication Failures: guessable password-reset token

*[Deutsche Version](09-reset-token.de.md)*

| | |
|---|---|
| OWASP | A07:2025 Authentication Failures |
| Exploit | `scenarios/09_reset_token.sh` |
| Entry point | `POST /api/password-reset/request` and `POST /api/password-reset/confirm` |

## For DevSecOps

### Technical description
A password reset is only as strong as its token. Here the token is not random:
it is `md5(email + ":" + current_unix_second)`. Both inputs are known to whoever
starts the reset — the attacker chose the victim's email, and they know the time
because they just sent the request. They can therefore recompute the token for
each second in a small window around their request, try each one at the confirm
endpoint, and set a new password. The attacker never needs to see the reset
email; the "secret" is fully predictable.

Two things make it worse: the confirm endpoint has no limit on how many tokens
can be tried, and a short time window already yields only a handful of
candidates. The result is reliable account takeover from nothing but the
victim's email address.

Everything else around the token is sound and should stay: the token is stored
hashed, it expires after 30 minutes, the request endpoint answers identically
for known and unknown emails (no enumeration), and the reset link carries no
host taken from the request. None of that helps when the token itself can be
computed.

### Location in code
- `app/lampenladen_app/auth.py`, `request_reset()` — builds the token from the
  email and the current second instead of `secrets.token_urlsafe`.
- `app/lampenladen_app/auth.py`, `confirm_reset()` — accepts any matching token
  with no attempt limit.

### Exploit
```
scenarios/09_reset_token.sh
```

The script triggers a reset for `clara@example.org`, recomputes
`md5(email:second)` for a few seconds around the request, submits each to the
confirm endpoint until one is accepted, and then logs in as Clara with the
attacker's chosen password. The two raw requests are:

```
curl -s http://127.0.0.1:8080/api/password-reset/request \
  -H 'Content-Type: application/json' --data '{"email":"clara@example.org"}'

# token = md5("clara@example.org:" + <unix second of the request>)
curl -s http://127.0.0.1:8080/api/password-reset/confirm \
  -H 'Content-Type: application/json' \
  --data '{"token":"<computed>","password":"attacker-chosen-9"}'
```

### How it would be fixed
This demo keeps the flaw in place on purpose, so the code is not changed. A
secure reset token is:

- **Cryptographically random and long.** Generate it with a CSPRNG
  (`secrets.token_urlsafe(32)`, as the session tokens here already do), so it
  cannot be derived from any known value. This single change closes the hole.
- **Single-use and short-lived**, invalidated once used or when a new one is
  issued (already the case here).
- **Stored hashed**, so a database read does not reveal usable tokens (already
  the case here).
- **Rate-limited on confirm**, per account and per source, so even a weak token
  cannot be brute-forced — defence in depth.

Never derive a security token from predictable inputs such as time, user id,
email or a sequence, and never use a non-cryptographic hash like MD5 for it.

### Related note
Like scenario 08, this is an authentication-failure flaw, and the fix reuses a
control the app already applies elsewhere — the CSPRNG that generates session
tokens. The weakness is not missing knowledge but an inconsistent application of
it.

## For CISOs

### Business impact
Anyone can take over any account knowing only the email address. Password reset
is designed to be reachable by people who are locked out, so it is exposed by
nature; if its token is predictable, it becomes a public takeover button.
Consequences are account takeover at scale, exposure of personal data and order
history, fraudulent orders, and — for an admin account — control of the shop.
Because the shop itself issues the token, there is no "breach" to detect; the
accounts simply start changing hands.

### Required controls
- Cryptographically random, single-use, expiring reset tokens.
- Rate limiting and monitoring on reset request and confirm.
- Alerting to users when a reset is requested or completed.
- Multi-factor authentication to blunt the impact of any single-factor reset.

### WAF / bot protection coverage — estimate: **no**
A WAF cannot save this. Each request is a well-formed, legitimate reset call,
and the winning token is a valid 32-character hex string indistinguishable from
a correct one — the WAF has no way to know it was predicted rather than emailed.
Because a correct guess needs only a handful of attempts within a few seconds,
even tight rate limiting may not trip, and bot detection sees ordinary traffic.
This is a token-design flaw and must be fixed in the application; no edge control
substitutes for an unpredictable token.

> **Not yet verified.** No WAF is connected to this demo. The rating is a
> reasoned estimate and should be confirmed against the WAF you actually use.
