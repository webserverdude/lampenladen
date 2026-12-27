# Szenario 03 — A01 Broken Access Control: fremde Bestellung lesen

*[English version](03-order-idor.en.md)*

| | |
|---|---|
| OWASP | A01:2025 Broken Access Control (IDOR) |
| Exploit | `scenarios/03_order_idor.sh` |
| Einstiegspunkt | `GET /api/orders/<id>` |

## Für DevSecOps

### Technische Beschreibung
Der Endpunkt für die Bestelldetails verlangt eine Anmeldung, sucht die
Bestellung dann aber nur über ihre id, ohne zu prüfen, wem sie gehört. Jeder
angemeldete Kunde kann so jede Bestellung lesen, indem er die id in der URL
ändert. Das ist eine Insecure Direct Object Reference (IDOR), eine Form von
Broken Access Control. Die Bestell-ids sind fortlaufend (1001, 1002, …), eine
Konto kann also den gesamten Bereich durchgehen und jede Bestellung abgreifen:
Jede zeigt Namen, Lieferadresse und Artikel des Kunden.

Die Bestell*liste* (`GET /api/orders`) ist korrekt auf den angemeldeten Nutzer
beschränkt; nur der Detailendpunkt ist kaputt. Dieser Gegensatz ist Absicht —
Zugriffskontrolle muss bei jedem Objektzugriff durchgesetzt werden, nicht nur
bei der offensichtlichen Liste.

### Stelle im Code
- `app/lampenladen_app/orders.py`, `get_order()` — die Abfrage lautet
  `SELECT * FROM orders WHERE id = ?`; es fehlt das `AND user_id = ?`, das der
  Listenendpunkt und das korrekte Design verwenden.

### Exploit
```
scenarios/03_order_idor.sh
```

Das Skript meldet sich als `ben@example.com`, ein gewöhnlicher Kunde, an und
fragt dann mit seiner eigenen Sitzung die Bestellungen 1001 bis 1005 ab und gibt
Namen und Adresse jedes Kunden aus. Alle fünf kommen zurück, auch die
Bestellungen von Anna, Clara und David.

Eine einzige Anfrage genügt:

```
# als angemeldeter Nutzer, mit dem Sitzungs-Cookie, fremde Bestellung abfragen
curl -b cookies.txt http://127.0.0.1:8080/api/orders/1001
```

### Wie es behoben würde
Diese Demo lässt die Schwachstelle bewusst bestehen, der Code wird also nicht
geändert. Die Behebung besteht darin, bei jedem Objektzugriff die Eigentümer-
schaft zu prüfen: die Bestellung über id und aktuellen Nutzer laden
(`WHERE id = ? AND user_id = ?`) oder sie laden und vor der Rückgabe
`order.user_id == current_user.id` prüfen, sonst 404 oder 403 antworten.
Dieselbe Prüfung gehört an jede Objekt-Route (Bestelldetail, Rechnungen,
Downloads), am besten über einen gemeinsamen Helfer, damit sie nicht vergessen
wird. Nicht fortlaufende, nicht erratbare ids (etwa UUIDs) erschweren das
Durchprobieren, ersetzen die Eigentümerprüfung aber nicht: Schutz bietet die
Autorisierungsentscheidung, nicht die Form der id.

## Für CISOs

### Geschäftliche Auswirkung
Jeder registrierte Kunde — und das kann durch Registrierung jeder werden — kann
jede fremde Bestellung lesen, indem er einfach eine Zahl in der Adresse ändert.
Das legt Namen, Postadressen und Kaufhistorie der gesamten Kundschaft offen. Das
ist eine meldepflichtige Verletzung personenbezogener Daten, und weil die ids
fortlaufend sind, kann ein Konto in Sekunden alles herunterladen. Die Daten
ermöglichen zudem überzeugenden Folgebetrug und Phishing gegen diese Kunden.

### Erforderliche Maßnahmen
- Eine Autorisierungsprüfung bei jeder Anfrage, die einen bestimmten Datensatz
  zurückgibt, nicht nur bei Listen und Menüs; im Code-Review geprüft und getestet.
- Automatisierte Tests, dass ein Nutzer die Objekte eines anderen nicht lesen kann.
- Protokollierung und Alarmierung, wenn ein Konto viele Datensätze
  nacheinander abruft.
- Datenminimierung, damit eine offengelegte Bestellung so wenig wie möglich zeigt.

### Abdeckung durch WAF / Bot-Schutz — Schätzung: **nein** (Massen-Scraping: teils)
Jede Anfrage hier ist ein gültiger, authentifizierter Aufruf einer echten
Bestellung; nichts daran wirkt für eine WAF bösartig, die nicht wissen kann, dass
dieser Nutzer diese Bestellung nicht sehen darf. Die WAF blockt den Kern der
Schwachstelle also nicht. Bot-Schutz und Rate-Limiting können das *massenhafte*
Durchprobieren verlangsamen oder melden — eine Sitzung, die schnell Hunderte
Bestellungen abruft — und machen aus einem Komplett-Dump einen langsameren,
auffälligeren Angriff. Gegen das gezielte Lesen einer bekannten Bestellung hilft
das nicht, und es ersetzt die Autorisierungsprüfung nicht, die in der Anwendung
behoben werden muss.

> **Noch nicht verifiziert.** An diese Demo ist keine WAF angeschlossen. Die
> Bewertung ist eine begründete Schätzung und sollte an der tatsächlich
> eingesetzten WAF bestätigt werden.
