# Im Inneren des Containers app

*[English version](app-container.en.md)*

Diese Seite zeigt, wie der Container `app` eine Anfrage verarbeitet. Das
[Netzwerkdiagramm im README](../README.de.md#architektur) zeigt die Umgebung:
Anfragen kommen vom `gateway` über das Netz `front`, und der Bildimport im
Admin-Bereich geht über das Netz `back` an `mock-internal`.

```mermaid
flowchart LR
    client(["Client<br/>(Browser, führt die SPA aus)"])
    gateway["<b>Container: gateway</b><br/>nginx, setzt die ACL durch"]
    mock["<b>Container: mock-internal</b><br/>erfundene Daten, SSRF-Ziel"]

    subgraph appbox["<b>Container: app</b>"]
        gunicorn["<b>gunicorn</b><br/>lauscht auf 0.0.0.0:8000<br/>2 Worker mit je 4 Threads"]

        subgraph flaskapp["Flask-App aus create_app()"]
            before["<b>before_request</b><br/>ermittelt die Client-Adresse,<br/>lädt den Sitzungsbenutzer für /api/*<br/>(außer /api/health)"]

            subgraph routes["Routen"]
                subgraph blueprints["Blueprints"]
                    auth["<b>auth</b>: /api<br/>Anmeldung, Konto,<br/>Passwort zurücksetzen"]
                    catalog["<b>catalog</b>: /api<br/>Produkte, Suche, Bilder"]
                    orders["<b>orders</b>: /api<br/>Warenkorb, Kasse, Bestellverlauf"]
                    admin["<b>admin</b>: /api/admin<br/>Import von Produktbildern"]
                    debug["<b>debug</b>: /api<br/>Diagnose (/api/debug)"]
                end
                health["<b>GET /api/health</b><br/>Zustandsprüfung"]
                index["<b>GET /</b><br/>liefert die SPA-Seite"]
                static["<b>GET /static/...</b><br/>statische Route von Flask"]
            end

            after["<b>after_request</b><br/>CSP und Sicherheits-Header,<br/>no-store (außer Produktbilder),<br/>Zugriffsprotokoll (außer /api/health)"]
        end

        db[("<b>SQLite</b><br/>/data/shop.db<br/>auf dem Volume shop-data")]
        assets["<b>Statische Dateien</b><br/>index.html<br/>store.js, views.js, app.js<br/>Vue 3, style.css<br/>i18n/en.json, i18n/de.json<br/>openapi.json"]
    end

    client <-->|"HTTP, direkt<br/>oder über die WAF"| gateway
    gateway -->|"Anfrage<br/>Netz front (isoliert)"| gunicorn
    gunicorn --> before
    before --> routes
    before -->|"Sitzung nachschlagen"| db
    blueprints -->|"lesen und schreiben"| db
    index --> assets
    static --> assets
    routes --> after
    after -->|"Antwort"| gateway
    admin -->|"ruft die Bild-URL ab<br/>Netz back (isoliert)"| mock

    classDef container fill:#dbeafe,stroke:#1d4ed8,stroke-width:3px,color:#111827
    classDef part fill:#ffffff,stroke:#64748b,color:#111827
    classDef group fill:#f1f5f9,stroke:#64748b,color:#111827
    class gateway,mock,appbox container
    class gunicorn,before,after,auth,catalog,orders,admin,debug,health,index,static,db,assets part
    class flaskapp,routes,blueprints group
    linkStyle default stroke:#64748b,stroke-width:2px
```

## Ablauf einer Anfrage

1. **Gateway:** nginx prüft die ACL, falls aktiviert, und leitet die Anfrage an
   `app:8000` weiter. Es setzt `X-Gateway-Peer` auf die echte Adresse der
   Verbindung und überschreibt dabei einen vom Client gesendeten Wert.
2. **gunicorn:** 2 Worker-Prozesse mit je 4 Threads, also bis zu 8 Anfragen
   gleichzeitig. Jeder Worker erzeugt mit `create_app()` seine eigene Flask-App.
   Die Adresse `0.0.0.0:8000` gilt nur innerhalb des Containers; der Port ist
   nicht veröffentlicht.
3. **`before_request`:** siehe unten.
4. **Route:** Ein Blueprint, die Index-Route, die Zustandsprüfung oder die
   statische Route von Flask erzeugt die Antwort. Fehler werden zu JSON in der
   Form `{"error": "<code>"}`.
5. **`after_request`:** siehe unten. Der Schritt läuft auch bei Fehlerantworten.
6. **Aufräumen:** Die Datenbankverbindung wird geschlossen, falls die Anfrage
   eine geöffnet hat.

Der Inhalt einer Anfrage ist auf 64 KiB begrenzt (`MAX_CONTENT_LENGTH`).

## Vor und nach jeder Anfrage

Beide Schritte stehen in `app/lampenladen_app/__init__.py`.

**`before_request`**
- Ermittelt die Client-Adresse. Das ist die Adresse aus `X-Gateway-Peer`.
  `X-Forwarded-For` zählt nur, wenn diese Adresse in `TRUSTED_WAF_ADDRS`
  eingetragen ist.
- Sucht für `/api/*`, außer `/api/health`, den Benutzer zum Cookie `session`.
  In der Datenbank steht nur ein SHA-256-Hash des Sitzungstokens. Dieser Schritt
  weist niemanden ab: Routen, die eine Anmeldung oder Admin-Rechte verlangen,
  prüfen das selbst.

**`after_request`**
- Setzt `Content-Security-Policy`, `X-Content-Type-Options: nosniff` und
  `Referrer-Policy: same-origin`.
- Setzt `Cache-Control: no-store`, außer für `/api/images/*`.
- Schreibt eine Zeile mit der ermittelten Client-Adresse, der verbindenden
  Adresse, dem unveränderten Header `X-Forwarded-For`, Methode, Pfad und Status
  ins Zugriffsprotokoll, außer für `/api/health`.

## Blueprints und Routen

| Blueprint | Präfix | Liefert |
|---|---|---|
| `auth` | `/api` | `/register`, `/login`, `/logout`, `/me`, `/me/password`, `/password-reset/request`, `/password-reset/confirm` |
| `catalog` | `/api` | `/products` (Liste und Suche), `/products/<id>`, `/images/<id>` |
| `orders` | `/api` | `/cart/quote`, `/orders` (Kasse und Bestellverlauf), `/orders/<id>` |
| `admin` | `/api/admin` | `/products/<id>/image`: Bild per URL importieren oder entfernen. Nur für Admins. |
| `debug` | `/api` | `/debug`: Diagnose |

Jeder Blueprint ist ein gleichnamiges Modul in `app/lampenladen_app/`. Zwei
weitere Routen stehen direkt in `create_app()`: `GET /` liefert die SPA-Seite,
und `GET /api/health` beantwortet die Zustandsprüfung des Containers.

Der Bildimport ist die einzige Route, die selbst eine ausgehende Anfrage stellt.
Die App ruft die URL ab und speichert die Antwort in der Datenbank. Der Browser
lädt sie danach von `/api/images/<id>`.

## Datenbank

Alle Daten liegen in einer SQLite-Datei, `/data/shop.db`, auf dem Docker-Volume
`shop-data`: Benutzer, Sitzungen, Produkte, Bilder, Rabattcodes, Bestellungen,
Passwort-Resets und der simulierte E-Mail-Ausgang. Durch das Volume bleiben die
Daten erhalten, wenn der Container ersetzt wird; das übrige Dateisystem des
Containers ist schreibgeschützt, abgesehen von Bereichen im Arbeitsspeicher wie
`/tmp`.

Vor dem Start von gunicorn legt `python -m lampenladen_app.manage init` die
Datenbank mit den Startdaten an, falls sie leer ist. `./lampenladen reset`
stellt die Startdaten wieder her. Jede Anfrage, die die Datenbank braucht, öffnet
eine eigene Verbindung.

## Frontend

Die SPA kommt ohne Build-Schritt aus. `GET /` liefert `index.html`, alles Weitere
lädt der Browser von `/static/`:

- `vendor/`: Vue 3, lokal ausgeliefert
- `store.js`: gemeinsamer Zustand, API-Aufrufe, Übersetzungen und Formatierung
- `views.js`: die Seiten des Shops
- `app.js`: Routing, Seitenrahmen und Start
- `i18n/en.json` und `i18n/de.json`: die Übersetzungen
- `style.css` und `favicon.svg`

Das Routing der Seiten nutzt den Teil der URL hinter `#`, den der Browser nicht
an den Server sendet. Die
[OpenAPI-Spezifikation](../app/lampenladen_app/static/openapi.json) liegt im
selben Ordner und ist unter `/static/openapi.json` abrufbar, die SPA verwendet
sie aber nicht.
