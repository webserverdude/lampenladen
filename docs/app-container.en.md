# Inside the app container

*[Deutsche Version](app-container.de.md)*

This page shows how the `app` container handles a request. The
[network diagram in the README](../README.md#architecture) shows what surrounds
it: requests arrive from `gateway` over the `front` network, and the admin image
import leaves for `mock-internal` over the `back` network.

```mermaid
flowchart LR
    client(["Client<br/>(browser, runs the SPA)"])
    gateway["<b>Container: gateway</b><br/>nginx, enforces the ACL"]
    mock["<b>Container: mock-internal</b><br/>fake data, SSRF target"]

    subgraph appbox["<b>Container: app</b>"]
        gunicorn["<b>gunicorn</b><br/>binds 0.0.0.0:8000<br/>2 workers, 4 threads each"]

        subgraph flaskapp["Flask app from create_app()"]
            before["<b>before_request</b><br/>resolve the client address,<br/>load the session user for /api/*<br/>(except /api/health)"]

            subgraph routes["Routes"]
                subgraph blueprints["Blueprints"]
                    auth["<b>auth</b>: /api<br/>login, account,<br/>password reset"]
                    catalog["<b>catalog</b>: /api<br/>products, search, images"]
                    orders["<b>orders</b>: /api<br/>cart, checkout, order history"]
                    admin["<b>admin</b>: /api/admin<br/>product image import"]
                    debug["<b>debug</b>: /api<br/>diagnostics (/api/debug)"]
                end
                health["<b>GET /api/health</b><br/>health check"]
                index["<b>GET /</b><br/>serves the SPA page"]
                static["<b>GET /static/...</b><br/>Flask static route"]
            end

            after["<b>after_request</b><br/>CSP and security headers,<br/>no-store (except product images),<br/>access log (except /api/health)"]
        end

        db[("<b>SQLite</b><br/>/data/shop.db<br/>on the shop-data volume")]
        assets["<b>Static files</b><br/>index.html<br/>store.js, views.js, app.js<br/>Vue 3, style.css<br/>i18n/en.json, i18n/de.json<br/>openapi.json"]
    end

    client <-->|"HTTP, directly<br/>or through the WAF"| gateway
    gateway -->|"request<br/>front network (isolated)"| gunicorn
    gunicorn --> before
    before --> routes
    before -->|"session lookup"| db
    blueprints -->|"read and write"| db
    index --> assets
    static --> assets
    routes --> after
    after -->|"response"| gateway
    admin -->|"fetches the image URL<br/>back network (isolated)"| mock

    classDef container fill:#dbeafe,stroke:#1d4ed8,stroke-width:3px,color:#111827
    classDef part fill:#ffffff,stroke:#64748b,color:#111827
    classDef group fill:#f1f5f9,stroke:#64748b,color:#111827
    class gateway,mock,appbox container
    class gunicorn,before,after,auth,catalog,orders,admin,debug,health,index,static,db,assets part
    class flaskapp,routes,blueprints group
    linkStyle default stroke:#64748b,stroke-width:2px
```

## Request lifecycle

1. **Gateway:** nginx checks the ACL, if enabled, and forwards the request to
   `app:8000`. It sets `X-Gateway-Peer` to the real address of the connection,
   overwriting any copy the client sent.
2. **gunicorn:** 2 worker processes with 4 threads each, so up to 8 requests run
   in parallel. Each worker builds its own Flask app with `create_app()`. The
   bind address `0.0.0.0:8000` applies inside the container only; the port is
   not published.
3. **`before_request`:** see below.
4. **Route:** a blueprint, the index route, the health check or Flask's static
   route produces the response. Errors become JSON in the form
   `{"error": "<code>"}`.
5. **`after_request`:** see below. It also runs for error responses.
6. **Cleanup:** the database connection is closed if the request opened one.

Request bodies are limited to 64 KiB (`MAX_CONTENT_LENGTH`).

## Before and after each request

Both steps are in `app/lampenladen_app/__init__.py`.

**`before_request`**
- Resolves the client address. This is the address from `X-Gateway-Peer`.
  `X-Forwarded-For` counts only if that address is listed in
  `TRUSTED_WAF_ADDRS`.
- For `/api/*`, except `/api/health`, looks up the user for the `session`
  cookie. Only a SHA-256 hash of the session token is stored in the database.
  This step does not reject anyone: the routes that need a login or admin
  rights check that themselves.

**`after_request`**
- Sets `Content-Security-Policy`, `X-Content-Type-Options: nosniff` and
  `Referrer-Policy: same-origin`.
- Sets `Cache-Control: no-store`, except for `/api/images/*`.
- Writes an access log line with the resolved client address, the connecting
  address, the raw `X-Forwarded-For` header, method, path and status, except for
  `/api/health`.

## Blueprints and routes

| Blueprint | Prefix | Serves |
|---|---|---|
| `auth` | `/api` | `/register`, `/login`, `/logout`, `/me`, `/me/password`, `/password-reset/request`, `/password-reset/confirm` |
| `catalog` | `/api` | `/products` (list and search), `/products/<id>`, `/images/<id>` |
| `orders` | `/api` | `/cart/quote`, `/orders` (checkout and order history), `/orders/<id>` |
| `admin` | `/api/admin` | `/products/<id>/image`: import an image from a URL, or remove it. Admins only. |
| `debug` | `/api` | `/debug`: diagnostics |

Each blueprint is a module of the same name in `app/lampenladen_app/`. Two more
routes are defined directly in `create_app()`: `GET /` returns the SPA page, and
`GET /api/health` answers the container health check.

The image import is the only route that makes an outgoing request. The app
fetches the URL and stores the response in the database. The browser then loads
it from `/api/images/<id>`.

## Database

All data is in one SQLite file, `/data/shop.db`, on the Docker volume
`shop-data`: users, sessions, products, images, discount codes, orders, password
resets and the simulated email outbox. The volume keeps the data when the
container is replaced; the rest of the container's file system is read-only,
apart from in-memory mounts such as `/tmp`.

Before gunicorn starts, `python -m lampenladen_app.manage init` creates and
seeds the database if it is empty. `./lampenladen reset` restores the seed data.
Each request that needs the database opens its own connection.

## Frontend

The SPA has no build step. `GET /` returns `index.html`, and the browser loads
everything else from `/static/`:

- `vendor/`: Vue 3, served locally
- `store.js`: shared state, API calls, translations and formatting
- `views.js`: the pages of the shop
- `app.js`: routing, page frame and startup
- `i18n/en.json` and `i18n/de.json`: the translations
- `style.css` and `favicon.svg`

Page routing uses the part of the URL after `#`, which the browser does not send
to the server. The [OpenAPI spec](../app/lampenladen_app/static/openapi.json) is
served from the same folder at `/static/openapi.json`, but the SPA does not use
it.
