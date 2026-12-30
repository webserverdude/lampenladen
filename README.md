# lampenladen

*[Deutsche Version](README.de.md)*

> **WARNING: intentionally vulnerable. Never use in production.**
> This fictitious lamp shop contains deliberate security weaknesses. Run it only
> in an isolated demo VM, never on the internet, and never enter real data.

A demo shop with weaknesses from the OWASP Top 10:2025. It shows attacks, how a
WAF and bot protection can mitigate them, and where they cannot.

**Status:** the shop works and all ten OWASP Top 10:2025 scenarios are in place
— see [Scenarios](#scenarios). Each is always vulnerable by design; the fix is
described in its documentation, not implemented.

- [Architecture](#architecture)
- [Requirements](#requirements)
- [Rootless Docker setup](#rootless-docker-setup)
- [Network settings (`.env`)](#network-settings-env)
- [Usage](#usage)
- [Demo accounts](#demo-accounts)
- [API specification (OpenAPI)](#api-specification-openapi)
- [Scenarios](#scenarios)
- [Postman](#postman)
- [License](#license)

## Architecture

- **gateway** (nginx): the only published port. Enforces the ACL.
- **app** (Flask, Vue 3, SQLite): on internal networks only. Cannot reach the VM, the local
  network, cloud metadata addresses or the internet.
- **mock-internal**: supplier images and the only target SSRF can reach. Holds
  fake data.

```mermaid
flowchart LR
    client(["Client"])
    waf(["WAF, listed in the ACL<br/>(optional, not included)<br/>terminates TLS"])
    listed(["Client listed<br/>in the ACL"])
    unlisted(["Client not listed<br/>in the ACL"])

    subgraph vm["VM with rootless Docker"]
        entry{{"LISTEN_ADDR:LISTEN_PORT<br/>127.0.0.1 or private IP<br/><b>ACL check</b> (if enabled)<br/>on the real connection address"}}
        gateway["<b>Container: gateway</b><br/>nginx, enforces the ACL"]
        app["<b>Container: app</b><br/>Flask, Vue 3, SQLite"]
        mock["<b>Container: mock-internal</b><br/>fake data, SSRF target"]
    end

    outside["VM host, local network,<br/>cloud metadata, internet"]

    client -->|HTTPS| waf
    waf -->|"allowed"| entry
    listed -->|"allowed"| entry
    unlisted -.-x|"blocked by ACL (403)"| entry
    entry -->|"allowed only<br/>(edge network)"| gateway
    gateway -->|"front network<br/>(isolated)"| app
    app -->|"back network<br/>(isolated)"| mock
    gateway -.-x|"no shared network"| mock
    app -.-x|blocked| outside
    mock -.-x|blocked| outside

    classDef container fill:#dbeafe,stroke:#1d4ed8,stroke-width:3px,color:#111827
    class gateway,app,mock container
    style waf stroke-dasharray: 5 5
    linkStyle 3,7,8,9 stroke:#dc2626,stroke-width:2px,color:#dc2626
```

For how the app container works internally, see [the app container](docs/app-container.en.md).

## Requirements

- A dedicated **Ubuntu 26.04 VM**, kept off the public internet. The shop is
  intentionally vulnerable, so never expose it beyond a trusted network.
- Recommended VM size: 4 vCPUs, 4 GB of memory and 25 GB of disk, see [VM requirements](docs/vm-requirements.en.md).
- A normal user with `sudo` rights, logged in directly (console or SSH, not `su`).
- `git`, to clone this repository: `sudo apt-get install git`
- **Python 3** (already present on Ubuntu) for the `./lampenladen` control script.

`setup-host.sh` installs everything else from the Ubuntu repositories: Docker
with Compose and Buildx, the packages for rootless mode, and `gitleaks` for
secret scans.

## Rootless Docker setup

```
git clone https://github.com/webserverdude/lampenladen.git
cd lampenladen
./setup-host.sh
./setup-host.sh --check  # reports what is missing, changes nothing
```

The script is safe to run again: it skips finished steps.

To install by hand instead, see [Manual setup](docs/manual-setup.en.md).

## Network settings (`.env`)

The shop needs to know the address it listens on. Once an ACL or a WAF is in
front of it, it also needs to know which addresses to allow or trust, so that
access control and the client addresses in the log are correct.

- `LISTEN_ADDR`: `127.0.0.1` (default) or the private RFC1918 address of the VM,
  which a WAF uses as its origin server. Anything else is rejected.
- `LISTEN_PORT`: 1024 or higher.
- `ACL_ENABLED`, `ACL_ALLOW`: optional access control list, off by default. It
  checks the real connection address, never a header. The VM itself is always
  allowed. Behind a WAF, list the address of the WAF.
- `TRUSTED_WAF_ADDRS`: `X-Forwarded-For` counts only for connections from these
  addresses. Without it, all visitors behind a WAF look like one client.

The access log of the `app` container shows the resolved client address
(`client=`), the address that connected (`peer=`) and the unchecked
`X-Forwarded-For` header (`xff=`, or `-` if absent).

To serve the shop on the local network without an SSH tunnel, set in `.env`:

```
LISTEN_ADDR=<the VM's own private IP>    # e.g. its 10.x / 172.16-31.x / 192.168.x address
ACL_ENABLED=true                         # with no WAF in front, keep the ACL on
ACL_ALLOW=198.51.100.0/24                # hosts allowed to connect; the VM is always allowed
```

Then `./lampenladen up` and open `http://<the VM's own private IP>:8080/` from an
allowed host. With `LISTEN_ADDR` not on loopback and the ACL off, startup prints
a clear warning.

The shop speaks plain HTTP; the WAF terminates TLS.

## Usage

```
cp .env.example .env     # optional; the defaults listen on 127.0.0.1:8080
./lampenladen up
./lampenladen test       # runs separate stacks, does not touch a running demo
./lampenladen outbox     # shows simulated mails, such as password reset links
./lampenladen reset      # restores the seed data and logs everyone out
./lampenladen down       # stops the shop, keeps the data
```

To reach a shop that listens on loopback from another computer, use an SSH
tunnel: `ssh -L 8080:127.0.0.1:8080 <user>@<vm>`, then http://127.0.0.1:8080/.
To serve it on the network directly instead, set `LISTEN_ADDR` to the VM's
private IP in `.env` — see [Network settings](#network-settings-env).

### Logging

Run these in the repository folder, as the user who runs the shop:

```
docker compose logs app                # requests as the app sees them
docker compose logs -f -t app          # follow live, with timestamps
docker compose logs -f -t gateway      # requests as they arrive at the gateway
docker compose logs -t app > app.log   # save before stopping the shop
```

- **app:** resolved client address, connecting address (`peer`), raw
  `X-Forwarded-For`, method, path without the query string, and status.
- **gateway:** connecting address, `X-Forwarded-For`, the full request line
  including the query string, and status.

Neither log contains request bodies. An app entry behind a WAF looks like this:

```
client=203.0.113.9 peer=192.0.2.20 xff='203.0.113.9' GET '/api/products' 200
```

Each container keeps at most two log files of 5 MB. The logs are lost when the
container is removed: by `./lampenladen down`, and by every `./lampenladen up`,
which recreates the containers. A saved `app.log` contains IP addresses, so do
not commit it.

## Demo accounts

All people and data are fictitious. The passwords are public and deliberately weak.

- `admin@lampenladen.example` / `demo-admin-not-real` (admin area)
- `anna@example.com` / `sonnenschein1`
- `ben@example.com` / `fussball2024`

`WELCOME-DEMO` gives a 10% discount. Payment is simulated; the shop never asks
for card details.

## API specification (OpenAPI)

The API is described in OpenAPI 3.0.3 in
[`app/lampenladen_app/static/openapi.json`](app/lampenladen_app/static/openapi.json).

A running shop also serves it at
`http://<ip-address>:<port>/static/openapi.json` (default port: 8080).

You can import the file
into a WAF that supports OpenAPI. It covers only paths below `/api/`, so do not
let the WAF block the frontend (`/` and `/static/`) as unknown.

The spec describes the intended API, not the flaws. Two things are left out on
purpose:

- `GET /api/debug` ([scenario 05](docs/scenarios/05-security-misconfiguration.en.md)),
  which makes it an undocumented "shadow" endpoint.
- `price_cents` in the cart items of a request
  ([scenario 07](docs/scenarios/07-price-manipulation.en.md)). Request bodies
  allow no additional fields.

The shop itself does not enforce the spec, so all exploits still work when it is
accessed directly.

## Scenarios

Each scenario ships only the vulnerable behaviour, always on, with a reproducible
exploit in `scenarios/` and bilingual documentation in `docs/scenarios/`:
technical detail and the code location for DevSecOps, business impact for CISOs,
and an honest estimate of WAF / bot-protection coverage. Run an exploit against a
running demo, for example `scenarios/01_sql_injection.sh` (each script takes an
optional base URL and targets only this shop).

| # | OWASP Top 10:2025 | Scenario | WAF / bot coverage |
|---|---|---|---|
| [01](docs/scenarios/01-sql-injection.en.md) | A05 Injection | SQL injection in product search | Blocks typical payloads |
| [02](docs/scenarios/02-dom-xss.en.md) | A05 Injection | DOM-based XSS in the search term | No |
| [03](docs/scenarios/03-order-idor.en.md) | A01 Broken Access Control | Reading another customer's order (IDOR) | No (bulk: partly) |
| [04](docs/scenarios/04-ssrf.en.md) | A01 Broken Access Control | SSRF in "import image from URL" | Partly |
| [05](docs/scenarios/05-security-misconfiguration.en.md) | A02 Security Misconfiguration | Exposed debug endpoint | Partly |
| [06](docs/scenarios/06-discount-code-guessing.en.md) | A06 Insecure Design | Discount-code guessing | Partly |
| [07](docs/scenarios/07-price-manipulation.en.md) | A06 Insecure Design | Price manipulation at checkout | No |
| [08](docs/scenarios/08-credential-stuffing.en.md) | A07 Authentication Failures | Credential stuffing | Partly |
| [09](docs/scenarios/09-reset-token.en.md) | A07 Authentication Failures | Guessable password-reset token | No |
| [10](docs/scenarios/10-security-logging-alerting.en.md) | A09 Security Logging & Alerting Failures | Attacks that nobody notices (no exploit script of its own, see 06 and 08) | Partly |

The coverage column is a reasoned estimate only; no WAF is connected to this
demo, so each rating should be confirmed against the WAF you actually use.

## Postman

The exploits are also available as a Postman collection, mirroring the
`scenarios/` scripts, in [`postman/`](postman/):

- `lampenladen-exploits.postman_collection.json` — one folder per scenario
- `lampenladen-local.postman_environment.json` — variables, including the demo
  logins
- `discount-codes.json` — Collection Runner data for scenario 06 (regenerate
  with `python3 postman/make-discount-data.py`)
- `credential-list.json` — Collection Runner data for scenario 08, a fake
  "leaked" list (regenerate with `python3 postman/make-credential-list.py`)

Import both JSON files into Postman, select the **Lampenladen (local)**
environment, and set `baseUrl` to your running shop (default
`http://127.0.0.1:8080`). Most requests run on their own; two expect the
Collection Runner with a data file:

- **Scenario 06 (discount-code guessing)** — run the "Probe a discount code"
  request with `postman/discount-codes.json`, which supplies the `{{discountCode}}`
  values `LAMP-0000` … `LAMP-9999`.
- **Scenario 08 (credential stuffing)** — run the "Login attempt" request with
  `postman/credential-list.json`, a deterministic fake "leaked" list whose rows
  supply the `{{stuffEmail}}`/`{{stuffPassword}}` values. Four rows are the demo
  customers' real passwords, so those accounts are taken over. Replace the file
  with your own list (same columns) to test credentials you are authorised to.

From the command line, [newman](https://github.com/postmanlabs/newman) runs the
same collection:

```
newman run postman/lampenladen-exploits.postman_collection.json \
  -e postman/lampenladen-local.postman_environment.json \
  -d postman/discount-codes.json      # scenario 06; use -d postman/credential-list.json for scenario 08
```

Use these only for authorized testing against your own demo instance, never
against systems you do not own.

## License

[MIT](LICENSE). Vue is included under its own
[MIT license](app/lampenladen_app/static/vendor/vue-LICENSE.txt).
