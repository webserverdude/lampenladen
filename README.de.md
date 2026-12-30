# lampenladen

*[English version](README.md)*

> **WARNUNG: absichtlich verwundbar. Niemals produktiv einsetzen.**
> Dieser fiktive Lampenladen enthält bewusst eingebaute Sicherheitslücken. Nur in
> einer isolierten Demo-VM betreiben, niemals im Internet, und niemals echte
> Daten eingeben.

Ein Demo-Shop mit Schwachstellen aus den OWASP Top 10:2025. Er zeigt Angriffe,
wie WAF und Bot-Schutz sie abschwächen können und wo sie an Grenzen stoßen.

**Stand:** Der Shop funktioniert, und alle zehn Szenarien aus den OWASP Top
10:2025 sind vorhanden — siehe [Szenarien](#szenarien). Jedes ist bewusst
dauerhaft verwundbar; die Behebung wird in seiner Dokumentation beschrieben,
nicht umgesetzt.

- [Architektur](#architektur)
- [Voraussetzungen](#voraussetzungen)
- [Rootless-Docker einrichten](#rootless-docker-einrichten)
- [Netzwerkeinstellungen (`.env`)](#netzwerkeinstellungen-env)
- [Bedienung](#bedienung)
- [Demo-Konten](#demo-konten)
- [API-Spezifikation (OpenAPI)](#api-spezifikation-openapi)
- [Szenarien](#szenarien)
- [Postman](#postman)
- [Lizenz](#lizenz)

## Architektur

- **gateway** (nginx): der einzige veröffentlichte Port. Setzt die Zugriffsliste durch.
- **app** (Flask, Vue 3, SQLite): nur in internen Netzen. Erreicht weder die VM noch das lokale
  Netz, Cloud-Metadaten-Adressen oder das Internet.
- **mock-internal**: Lieferantenbilder und das einzige Ziel, das SSRF erreichen
  kann. Enthält nur erfundene Daten.

```mermaid
flowchart LR
    client(["Client"])
    waf(["WAF, in der ACL eingetragen<br/>(optional, nicht enthalten)<br/>beendet TLS"])
    listed(["Client, der in<br/>der ACL steht"])
    unlisted(["Client, der nicht<br/>in der ACL steht"])

    subgraph vm["VM mit Rootless-Docker"]
        entry{{"LISTEN_ADDR:LISTEN_PORT<br/>127.0.0.1 oder private IP<br/><b>ACL-Prüfung</b> (falls aktiviert)<br/>der echten Verbindungsadresse"}}
        gateway["<b>Container: gateway</b><br/>nginx, setzt die ACL durch"]
        app["<b>Container: app</b><br/>Flask, Vue 3, SQLite"]
        mock["<b>Container: mock-internal</b><br/>erfundene Daten, SSRF-Ziel"]
    end

    outside["VM-Host, lokales Netz,<br/>Cloud-Metadaten, Internet"]

    client -->|HTTPS| waf
    waf -->|"erlaubt"| entry
    listed -->|"erlaubt"| entry
    unlisted -.-x|"durch ACL blockiert (403)"| entry
    entry -->|"nur Erlaubte<br/>(Netz edge)"| gateway
    gateway -->|"Netz front<br/>(isoliert)"| app
    app -->|"Netz back<br/>(isoliert)"| mock
    gateway -.-x|"kein gemeinsames Netz"| mock
    app -.-x|blockiert| outside
    mock -.-x|blockiert| outside

    classDef container fill:#dbeafe,stroke:#1d4ed8,stroke-width:3px,color:#111827
    class gateway,app,mock container
    style waf stroke-dasharray: 5 5
    linkStyle 3,7,8,9 stroke:#dc2626,stroke-width:2px,color:#dc2626
```

Wie der Container app intern arbeitet, steht unter [Im Inneren des Containers app](docs/app-container.de.md).

## Voraussetzungen

- Eine dedizierte **Ubuntu-26.04-VM**, fern vom öffentlichen Internet. Der Shop
  ist absichtlich verwundbar, also niemals über ein vertrauenswürdiges Netz
  hinaus erreichbar machen.
- Empfohlene VM-Größe: 4 vCPUs, 4 GB Arbeitsspeicher und 25 GB Festplatte, siehe [Anforderungen an die VM](docs/vm-requirements.de.md).
- Ein normaler Benutzer mit `sudo`-Rechten, direkt angemeldet (Konsole oder SSH,
  nicht über `su`).
- `git` zum Klonen dieses Repositorys: `sudo apt-get install git`
- **Python 3** (unter Ubuntu bereits vorhanden) für das Steuerskript `./lampenladen`.

Alles Weitere installiert `setup-host.sh` aus den Ubuntu-Paketquellen: Docker mit
Compose und Buildx, die Pakete für den Rootless-Betrieb und `gitleaks` für die
Suche nach Geheimnissen.

## Rootless-Docker einrichten

```
git clone https://github.com/webserverdude/lampenladen.git
cd lampenladen
./setup-host.sh
./setup-host.sh --check  # meldet, was fehlt, und ändert nichts
```

Das Skript kann gefahrlos erneut ausgeführt werden: Es überspringt erledigte Schritte.

Zur Installation von Hand siehe [Manuelle Einrichtung](docs/manual-setup.de.md).

## Netzwerkeinstellungen (`.env`)

Der Shop muss wissen, auf welcher Adresse er lauscht. Sobald eine ACL oder eine
WAF davor aktiv ist, muss er auch wissen, welche Adressen zugelassen oder
vertrauenswürdig sind, damit die Zugriffskontrolle und die Client-Adressen im
Protokoll stimmen.

- `LISTEN_ADDR`: `127.0.0.1` (Standard) oder die private RFC1918-Adresse der VM,
  die eine WAF als Origin-Server verwendet. Alles andere wird abgelehnt.
- `LISTEN_PORT`: 1024 oder höher.
- `ACL_ENABLED`, `ACL_ALLOW`: optionale Zugriffsliste, standardmäßig aus. Sie
  prüft die echte Verbindungsadresse, niemals einen Header. Die VM selbst ist
  immer zugelassen. Hinter einer WAF deren Adresse eintragen.
- `TRUSTED_WAF_ADDRS`: `X-Forwarded-For` zählt nur bei Verbindungen von diesen
  Adressen. Ohne diese Angabe wirken alle Besucher hinter einer WAF wie ein
  einziger Client.

Das Zugriffsprotokoll des Containers `app` zeigt die ermittelte Client-Adresse
(`client=`), die Adresse, die sich verbunden hat (`peer=`), und den ungeprüften
Header `X-Forwarded-For` (`xff=`, oder `-`, wenn er fehlt).

Um den Shop ohne SSH-Tunnel im lokalen Netz anzubieten, in `.env` setzen:

```
LISTEN_ADDR=<die private IP der VM>      # z. B. ihre 10.x- / 172.16-31.x- / 192.168.x-Adresse
ACL_ENABLED=true                         # ohne WAF davor die ACL anlassen
ACL_ALLOW=198.51.100.0/24                # zugelassene Hosts; die VM ist immer erlaubt
```

Dann `./lampenladen up` und `http://<die private IP der VM>:8080/` von einem
zugelassenen Host öffnen. Ist `LISTEN_ADDR` nicht Loopback und die ACL aus,
zeigt der Start eine deutliche Warnung.

Der Shop spricht unverschlüsseltes HTTP; TLS endet an der WAF.

## Bedienung

```
cp .env.example .env     # optional, Standard ist 127.0.0.1:8080
./lampenladen up
./lampenladen test       # nutzt eigene Container, eine laufende Demo bleibt unberührt
./lampenladen outbox     # zeigt simulierte Mails, etwa Links zum Zurücksetzen des Passworts
./lampenladen reset      # stellt die Ausgangsdaten wieder her und meldet alle ab
./lampenladen down       # stoppt den Shop, die Daten bleiben erhalten
```

Um einen auf Loopback lauschenden Shop von einem anderen Rechner zu öffnen,
einen SSH-Tunnel verwenden: `ssh -L 8080:127.0.0.1:8080 <user>@<vm>`, dann
http://127.0.0.1:8080/. Um ihn stattdessen direkt im Netz anzubieten,
`LISTEN_ADDR` in `.env` auf die private IP der VM setzen — siehe
[Netzwerkeinstellungen](#netzwerkeinstellungen-env).

### Protokollierung

Diese Befehle im Ordner des Repositorys ausführen, als der Benutzer, der den Shop
betreibt:

```
docker compose logs app                # Anfragen aus Sicht der App
docker compose logs -f -t app          # live mitlesen, mit Zeitstempeln
docker compose logs -f -t gateway      # Anfragen, wie sie am Gateway ankommen
docker compose logs -t app > app.log   # vor dem Stoppen des Shops sichern
```

- **app:** ermittelte Client-Adresse, verbindende Adresse (`peer`),
  unveränderter Header `X-Forwarded-For`, Methode, Pfad ohne Query-String und
  Status.
- **gateway:** verbindende Adresse, `X-Forwarded-For`, die vollständige
  Anfragezeile samt Query-String und Status.

Keines der beiden Protokolle enthält den Inhalt (Body) der Anfragen. Ein Eintrag
der App hinter einer WAF sieht so aus:

```
client=203.0.113.9 peer=192.0.2.20 xff='203.0.113.9' GET '/api/products' 200
```

Jeder Container behält höchstens zwei Protokolldateien von je 5 MB. Die
Protokolle gehen verloren, wenn der Container entfernt wird: durch
`./lampenladen down` und auch durch jedes `./lampenladen up`, denn es legt die
Container neu an. Eine gesicherte `app.log` enthält IP-Adressen und gehört daher
nicht in einen Commit.

## Demo-Konten

Alle Personen und Daten sind erfunden. Die Passwörter sind öffentlich und
absichtlich schwach.

- `admin@lampenladen.example` / `demo-admin-not-real` (Verwaltung)
- `anna@example.com` / `sonnenschein1`
- `ben@example.com` / `fussball2024`

`WELCOME-DEMO` gibt 10 % Rabatt. Die Zahlung ist simuliert; der Shop fragt nie
nach Kartendaten.

## API-Spezifikation (OpenAPI)

Die API ist in OpenAPI 3.0.3 beschrieben, in
[`app/lampenladen_app/static/openapi.json`](app/lampenladen_app/static/openapi.json).

Ein laufender Shop liefert die Datei auch unter
`http://<IP-Adresse>:<Port>/static/openapi.json` aus (Standard-Port: 8080).

Sie
lässt sich in eine WAF importieren, die OpenAPI unterstützt. Sie umfasst nur Pfade
unter `/api/`; die WAF darf das Frontend (`/` und `/static/`) also nicht als
unbekannt blocken.

Die Spezifikation beschreibt die beabsichtigte API, nicht die Schwachstellen. Zwei
Dinge fehlen mit Absicht:

- `GET /api/debug` ([Szenario 05](docs/scenarios/05-security-misconfiguration.de.md)),
  das dadurch ein undokumentierter „Shadow“-Endpunkt ist.
- `price_cents` in den Warenkorbpositionen einer Anfrage
  ([Szenario 07](docs/scenarios/07-price-manipulation.de.md)). Anfragen erlauben
  keine zusätzlichen Felder.

Der Shop selbst setzt die Spezifikation nicht durch. Bei direktem Zugriff
funktionieren daher weiterhin alle Exploits.

## Szenarien

Jedes Szenario liefert nur das verwundbare Verhalten, dauerhaft aktiv, mit einem
reproduzierbaren Exploit in `scenarios/` und zweisprachiger Dokumentation in
`docs/scenarios/`: technische Details und die Code-Stelle für DevSecOps, die
geschäftliche Auswirkung für CISOs und eine ehrliche Schätzung der Abdeckung
durch WAF / Bot-Schutz. Einen Exploit gegen eine laufende Demo starten, etwa
`scenarios/01_sql_injection.sh` (jedes Skript nimmt optional eine Basis-URL und
zielt nur auf diesen Shop).

| # | OWASP Top 10:2025 | Szenario | WAF-/Bot-Abdeckung |
|---|---|---|---|
| [01](docs/scenarios/01-sql-injection.de.md) | A05 Injection | SQL-Injection in der Produktsuche | Blockt typische Payloads |
| [02](docs/scenarios/02-dom-xss.de.md) | A05 Injection | DOM-basiertes XSS im Suchbegriff | Nein |
| [03](docs/scenarios/03-order-idor.de.md) | A01 Broken Access Control | Fremde Bestellung lesen (IDOR) | Nein (Masse: teils) |
| [04](docs/scenarios/04-ssrf.de.md) | A01 Broken Access Control | SSRF in „Bild per URL importieren“ | Teils |
| [05](docs/scenarios/05-security-misconfiguration.de.md) | A02 Security Misconfiguration | Offengelegter Debug-Endpunkt | Teils |
| [06](docs/scenarios/06-discount-code-guessing.de.md) | A06 Insecure Design | Raten von Rabattcodes | Teils |
| [07](docs/scenarios/07-price-manipulation.de.md) | A06 Insecure Design | Preismanipulation an der Kasse | Nein |
| [08](docs/scenarios/08-credential-stuffing.de.md) | A07 Authentication Failures | Credential Stuffing | Teils |
| [09](docs/scenarios/09-reset-token.de.md) | A07 Authentication Failures | Ratbarer Passwort-Reset-Token | Nein |
| [10](docs/scenarios/10-security-logging-alerting.de.md) | A09 Security Logging & Alerting Failures | Angriffe, die niemand bemerkt (kein eigenes Exploit-Skript, siehe 06 und 08) | Teils |

Die Abdeckungsspalte ist nur eine begründete Schätzung; an diese Demo ist keine
WAF angeschlossen, daher sollte jede Bewertung an der tatsächlich eingesetzten
WAF bestätigt werden.

## Postman

Die Exploits gibt es auch als Postman-Collection, die die `scenarios/`-Skripte
spiegelt, in [`postman/`](postman/):

- `lampenladen-exploits.postman_collection.json` — ein Ordner je Szenario
- `lampenladen-local.postman_environment.json` — Variablen, einschließlich der
  Demo-Logins
- `discount-codes.json` — Collection-Runner-Daten für Szenario 06 (neu erzeugen
  mit `python3 postman/make-discount-data.py`)
- `credential-list.json` — Collection-Runner-Daten für Szenario 08, eine
  erfundene „geleakte“ Liste (neu erzeugen mit `python3 postman/make-credential-list.py`)

Beide JSON-Dateien in Postman importieren, die Umgebung **Lampenladen (local)**
auswählen und `baseUrl` auf den laufenden Shop setzen (Standard
`http://127.0.0.1:8080`). Die meisten Requests laufen eigenständig; zwei
erwarten den Collection Runner mit einer Datendatei:

- **Szenario 06 (Raten von Rabattcodes)** — den Request „Probe a discount code“
  mit `postman/discount-codes.json` ausführen, das die `{{discountCode}}`-Werte
  `LAMP-0000` … `LAMP-9999` liefert.
- **Szenario 08 (Credential Stuffing)** — den Request „Login attempt“ mit
  `postman/credential-list.json` ausführen, einer deterministischen, erfundenen
  „geleakten“ Liste, deren Zeilen die `{{stuffEmail}}`/`{{stuffPassword}}`-Werte
  liefern. Vier Zeilen sind die echten Passwörter der Demo-Kunden, deren Konten
  dadurch übernommen werden. Die Datei durch eine eigene Liste (gleiche Spalten)
  ersetzen, um Zugangsdaten zu testen, zu deren Prüfung man berechtigt ist.

Auf der Kommandozeile führt [newman](https://github.com/postmanlabs/newman) die
gleiche Collection aus:

```
newman run postman/lampenladen-exploits.postman_collection.json \
  -e postman/lampenladen-local.postman_environment.json \
  -d postman/discount-codes.json      # Szenario 06; für Szenario 08: -d postman/credential-list.json
```

Nur für autorisierte Tests gegen die eigene Demo-Instanz verwenden, niemals
gegen Systeme, die einem nicht gehören.

## Lizenz

[MIT](LICENSE). Vue ist unter eigener
[MIT-Lizenz](app/lampenladen_app/static/vendor/vue-LICENSE.txt) enthalten.
