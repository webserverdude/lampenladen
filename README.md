# lampenladen

*[Deutsche Version](README.de.md)*

> **WARNING: intentionally vulnerable. Never use in production.**
> This fictitious lamp shop contains deliberate security weaknesses. Run it only
> in an isolated demo VM, never on the internet, and never enter real data.

A demo shop with weaknesses from the OWASP Top 10:2025. It shows attacks, how a
WAF and bot protection can mitigate them, and where they cannot.

**Status:** the shop works, and vulnerability scenarios are being added one at a
time. Each scenario is always vulnerable by design; the fix is described in its
documentation, not implemented. See `docs/scenarios/`.

## Requirements

- Ubuntu 26.04 with **rootless** Docker, Compose and Buildx. `slirp4netns` must
  be the network driver *and* the port driver, otherwise the gateway cannot see
  real client addresses. In
  `~/.config/systemd/user/docker.service.d/override.conf`:

  ```
  [Service]
  Environment="DOCKERD_ROOTLESS_ROOTLESSKIT_NET=slirp4netns"
  Environment="DOCKERD_ROOTLESS_ROOTLESSKIT_PORT_DRIVER=slirp4netns"
  ```
- Python 3 on the VM, for the control script (no extra packages)

## Usage

```
cp .env.example .env    # optional, the defaults listen on 127.0.0.1:8080
./lampenladen up
./lampenladen test      # runs separate stacks, does not touch a running demo
./lampenladen outbox    # shows simulated mails, such as password reset links
./lampenladen reset     # restores the seed data and logs everyone out
./lampenladen down      # stops the shop, keeps the data
```

To open the shop from another computer while it listens on loopback, use an SSH
tunnel: `ssh -L 8080:127.0.0.1:8080 <user>@<vm>`, then http://127.0.0.1:8080/.

## Demo accounts

All people and data are fictitious. The passwords are public and deliberately weak.

- `admin@lampenladen.example` / `demo-admin-not-real` (admin area)
- `anna@example.com` / `sonnenschein1`
- `ben@example.com` / `fussball2024`

`WELCOME-DEMO` gives a 10% discount. Payment is simulated; the shop never asks
for card details.

## Network settings (`.env`)

- `LISTEN_ADDR`: `127.0.0.1` (default) or the private RFC1918 address of the VM,
  which a WAF uses as its origin server. Anything else is rejected.
- `LISTEN_PORT`: 1024 or higher.
- `ACL_ENABLED`, `ACL_ALLOW`: optional access control list, off by default. It
  checks the real connection address, never a header. The VM itself is always
  allowed. Behind a WAF, list the address of the WAF.
- `TRUSTED_WAF_ADDRS`: `X-Forwarded-For` counts only for connections from these
  addresses. Without it, all visitors behind a WAF look like one client.

The shop speaks plain HTTP; the WAF terminates TLS.

## Architecture

- **gateway** (nginx): the only published port. Enforces the ACL.
- **app** (Flask, Vue 3, SQLite): on internal networks only. Cannot reach the VM, the local
  network, cloud metadata addresses or the internet.
- **mock-internal**: supplier images and the only target SSRF can reach. Holds
  fake data.

## Contributing

Run `git config core.hooksPath .githooks` after cloning. The hook scans for
secrets and local addresses and requires a GitHub noreply author address.

## License

[MIT](LICENSE). Vue is included under its own
[MIT license](app/lampenladen_app/static/vendor/vue-LICENSE.txt).
