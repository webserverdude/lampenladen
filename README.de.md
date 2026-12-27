# lampenladen

*[English version](README.md)*

> **WARNUNG: absichtlich verwundbar. Niemals produktiv einsetzen.**
> Dieser fiktive Lampenladen enthält bewusst eingebaute Sicherheitslücken. Nur in
> einer isolierten Demo-VM betreiben, niemals im Internet, und niemals echte
> Daten eingeben.

Ein Demo-Shop mit Schwachstellen aus den OWASP Top 10:2025. Er zeigt Angriffe,
wie WAF und Bot-Schutz sie abschwächen können und wo sie an Grenzen stoßen.

**Stand:** Container, Netzwerkisolation und Zugriffskontrolle funktionieren. Der
Shop und die Angriffsszenarien folgen.

## Voraussetzungen

- Ubuntu 26.04 mit **Rootless**-Docker, Compose und Buildx. `slirp4netns` muss
  Netzwerktreiber *und* Porttreiber sein, sonst sieht das Gateway die echten
  Client-Adressen nicht. In
  `~/.config/systemd/user/docker.service.d/override.conf`:

  ```
  [Service]
  Environment="DOCKERD_ROOTLESS_ROOTLESSKIT_NET=slirp4netns"
  Environment="DOCKERD_ROOTLESS_ROOTLESSKIT_PORT_DRIVER=slirp4netns"
  ```
- Python 3 auf der VM für das Steuerskript (keine weiteren Pakete)

## Bedienung

```
cp .env.example .env    # optional, Standard ist 127.0.0.1:8080
./lampenladen up
./lampenladen test      # nutzt eigene Container, eine laufende Demo bleibt unberührt
./lampenladen down
```

## Netzwerkeinstellungen (`.env`)

- `LISTEN_ADDR`: `127.0.0.1` (Standard) oder die private RFC1918-Adresse der VM,
  die eine WAF als Origin-Server verwendet. Alles andere wird abgelehnt.
- `LISTEN_PORT`: 1024 oder höher.
- `ACL_ENABLED`, `ACL_ALLOW`: optionale Zugriffsliste, standardmäßig aus. Sie
  prüft die echte Verbindungsadresse, niemals einen Header. Die VM selbst ist
  immer zugelassen. Hinter einer WAF deren Adresse eintragen.
- `TRUSTED_WAF_ADDRS`: `X-Forwarded-For` zählt nur bei Verbindungen von diesen
  Adressen. Ohne diese Angabe wirken alle Besucher hinter einer WAF wie ein
  einziger Client.

Der Shop spricht unverschlüsseltes HTTP; TLS endet an der WAF.

## Architektur

- **gateway** (nginx): der einzige veröffentlichte Port. Setzt die Zugriffsliste durch.
- **app** (Flask): nur in internen Netzen. Erreicht weder die VM noch das lokale
  Netz, Cloud-Metadaten-Adressen oder das Internet.
- **mock-internal**: das einzige Ziel, das SSRF erreichen kann. Enthält nur erfundene Daten.

## Mitarbeit

Nach dem Klonen `git config core.hooksPath .githooks` ausführen. Der Hook sucht
nach Geheimnissen und lokalen Adressen und verlangt eine
GitHub-Noreply-Adresse als Autor.

## Lizenz

[MIT](LICENSE)
