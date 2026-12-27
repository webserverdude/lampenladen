# Scenario 02 — A05 Injection: DOM-based XSS in the product search

*[Deutsche Version](02-dom-xss.de.md)*

| | |
|---|---|
| OWASP | A05:2025 Injection (Cross-Site Scripting) |
| Exploit | `scenarios/02_dom_xss.sh` (builds the attack URL) |
| Entry point | `GET /#/?q=` — the URL **fragment**, in the browser only |

## For DevSecOps

### Technical description
The search results heading is built in the browser by pasting the search term
into a Vue component template, which Vue compiles at runtime. The
term is therefore evaluated as a Vue expression, not shown as text. This is
client-side template injection (CSTI), a DOM-based cross-site scripting flaw.

A term such as `{{$emit.constructor("…code…")()}}` runs in the visitor's
browser: `$emit` is a method on every component instance, so `$emit.constructor`
is the JavaScript `Function` constructor, which turns the string into running
code. The content security policy allows `'unsafe-eval'` because Vue's runtime
compiler needs it, and that is also what lets the injected expression run.
Inline-handler payloads such as `<img onerror=…>` would instead be blocked by
the policy, which is why the Vue-specific vector is the one that works here.

The search term is taken from the URL **fragment** (everything after `#`), which
the single-page app reads from `location.hash`. Browsers never send the fragment
to the server, so the payload stays entirely in the browser.

### Location in code
- `app/lampenladen_app/static/views.js`, the `SearchHeading` component — the
  term is concatenated into a component `template`, which Vue compiles and
  renders through `<component :is>`.
- `app/lampenladen_app/static/store.js`, `readRoute()` — the term is read from
  `location.hash`, the fragment.

### Exploit
```
scenarios/02_dom_xss.sh
```

The script prints a ready-to-open URL whose fragment carries a harmless,
visible marker (it sets the tab title to `XSS scenario-02` and shows a red
banner). Open the URL in a browser — through your SSH tunnel if the shop listens
on loopback — and the banner appears. The script then shows that a browser
opening that URL sends the server only `GET /`: the payload never leaves the
browser.

Because the payload is in the fragment, it cannot be reproduced with `curl`,
and nothing about it reaches the server logs.

Note: typing an active payload into the search box also makes the app send it
to `/api/products?q=`, where scenario 01's SQL injection reacts to the quotes
and returns HTTP 500, so the product list fails to load. That is a second,
independent flaw firing at the same time; the XSS banner still appears, because
the heading is rendered from the fragment in the browser regardless of the API.

### How it would be fixed
This demo keeps the flaw in place on purpose, so the code is not changed. In a
real application the fix is never to compile or build templates from user input.
The search term should be rendered as text through normal Vue interpolation
(`{{ query }}`) or bound with `textContent`, so the framework escapes it and it
can only ever appear as characters on the page, never as code. `Vue.compile`,
`v-html` and any `innerHTML` assignment must never receive user-controlled data.
Removing the runtime compiler (a build step that pre-compiles templates) lets
the content security policy drop `'unsafe-eval'`, which closes this class of
attack as a second layer.

## For CISOs

### Business impact
An attacker crafts a link to the shop that carries hidden code in the part of
the address after the `#`. Anyone who clicks it runs that code in their own
browser, in the context of the shop: the attacker can read the victim's session,
act as them, steal what they type, or show a fake login form on the real site to
harvest passwords. Delivered by email or a message, this targets customers and
staff directly, and it needs no flaw on the server to reach them.

### Required controls
- A frontend framework used safely: never render user input as markup or
  template; escape by default. Enforced in code review.
- A strong content security policy, and a build that removes the need for
  `'unsafe-eval'`.
- Security training so links with unusual fragments are treated with suspicion.
- Customer-facing guidance to reach the shop through bookmarks, not links.

### WAF / bot protection coverage — estimate: **no**
A WAF sits between the browser and the server and inspects requests. The payload
here lives in the URL fragment, which the browser never transmits, so the WAF
never receives it and cannot inspect, log or block it. Bot protection does not
help either: a real person clicking a link is not a bot. This flaw must be fixed
in the frontend; network controls cannot mitigate it.

> **Not yet verified.** No WAF is connected to this demo. The rating is a
> reasoned estimate and should be confirmed against the WAF you actually use —
> though the fragment never reaching the server is a property of HTTP, not of
> any particular WAF.
