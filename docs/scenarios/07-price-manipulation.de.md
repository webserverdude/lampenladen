# Szenario 07 — A06 Insecure Design: Preismanipulation an der Kasse

*[English version](07-price-manipulation.en.md)*

| | |
|---|---|
| OWASP | A06:2025 Insecure Design |
| Exploit | `scenarios/07_price_manipulation.sh` |
| Einstiegspunkt | `POST /api/orders` und `POST /api/cart/quote` (Feld `price_cents` je Position) |

## Für DevSecOps

### Technische Beschreibung
Beim Berechnen des Warenkorbs kann jede Position einen Wert `price_cents`
tragen. Sendet der Client einen, vertraut der Server ihm, statt den
Katalogpreis nachzuschlagen; er prüft nur, dass das Produkt existiert. Eine
angemeldete Kundin kann also jeden beliebigen Preis senden — einen Cent für eine
219-€-Leuchte — und die Bestellung wird mit diesem Preis berechnet, akzeptiert
und gespeichert. Die simulierte Zahlung bestätigt, und die Bestellung erscheint
in der Historie als ganz normale, bezahlte Order.

Das ist ein Designfehler: Der Preis ist eine serverseitige Tatsache, aber das
Design lässt den Client ihn behaupten. Die Anfrage ist im Übrigen völlig gültig
— richtiges Produkt, sinnvolle Menge, wohlgeformtes JSON — nichts weiter unten
hat einen Grund, sie abzulehnen. Nur die Anwendung weiß, wie hoch der Preis sein
sollte, und hier glaubte sie dem Client.

### Stelle im Code
- `app/lampenladen_app/pricing.py`, `price_cart()` — verwendet den
  `price_cents` des Clients, wenn vorhanden, statt `product["price_cents"]`.
- `app/lampenladen_app/orders.py`, Route `create_order` — speichert die
  Bestellung mit dem, was `price_cart` zurückgibt.

### Exploit
```
scenarios/07_price_manipulation.sh
```

Das Skript meldet sich als gewöhnliche Kundin an, zeigt den echten Katalogpreis
der 219-€-Stehleuchte und bestellt dann mit `price_cents: 1` — berechnet werden
ein Cent plus Pauschalversand. Die reine Bestellanfrage ist:

```
curl -b cookies.txt -X POST http://127.0.0.1:8080/api/orders \
  -H 'Content-Type: application/json' \
  --data '{"items":[{"product_id":3,"quantity":1,"price_cents":1}],
           "name":"Ben","address":"Weg 2","payment":"demo_ok"}'
```

### Wie es behoben würde
Diese Demo lässt die Schwachstelle bewusst bestehen, der Code wird also nicht
geändert. Die Behebung ist eine Designregel:

- **Preise nur aus serverseitigen Daten.** Jeden Stückpreis über die Produkt-ID
  aus dem Katalog nachschlagen und jeden vom Client gelieferten Preis,
  Zwischensumme, Rabattbetrag oder Gesamtbetrag ignorieren. Der Client sendet
  Produkt-IDs und Mengen und sonst nichts, was Geld beeinflusst.
- Den Warenkorb im Moment der Zahlung erneut bepreisen und genau diesen Betrag
  einziehen, damit der Preis zwischen Anzeige und Abbuchung nicht driften kann.
- Gegen die echte Zahlung prüfen: Der eingezogene Betrag muss dem serverseitig
  berechneten entsprechen, serverseitig abgeglichen.
- Jeden Geldwert, der die Vertrauensgrenze überschreitet, als unsichere Eingabe
  behandeln.

Weil der Preis serverseitig maßgeblich ist, gibt es bei korrektem Design schlicht
kein Feld, an dem der Client manipulieren könnte.

### Zusätzlicher Hinweis
Szenario 06 (Raten von Rabattcodes) ist die andere Hälfte des Geld-Handlings an
der Kasse: Dort rät der Client ein Servergeheimnis, hier überschreibt er einen
Serverwert. Beides läuft auf dieselbe Designfrage hinaus — worüber lässt der
Server den Client entscheiden?

## Für CISOs

### Geschäftliche Auswirkung
Eine Kundin kann bestimmen, was sie zahlt. Indem sie ihren eigenen Preis sendet,
kann jeder mit einem Konto jedes Produkt für einen Spottpreis kaufen, und der
Shop verbucht die Bestellung als regulär bezahlt. In der Masse ist das direkter
Umsatzverlust und Ware, die zu einem Bruchteil ihres Werts das Haus verlässt —
mit Bestellungen, die in Auswertungen völlig normal aussehen. Preis- und
Parametermanipulation dieser Art ist eine bekannte Ursache echter Verluste im
Online-Handel.

### Erforderliche Maßnahmen
- Serverseitig maßgebliche Preise: nie Preise, Summen oder Rabattbeträge vom
  Client annehmen.
- Neubepreisung und Abgleich bei der Zahlung; den serverseitig berechneten
  Betrag einziehen.
- Backoffice-Prüfungen, die Bestellungen weit unter Katalogwert markieren.
- Sicherheitsreview jedes geldbewegenden Endpunkts als Design-Gate.

### Abdeckung durch WAF / Bot-Schutz — Schätzung: **nein**
Eine WAF kann das nicht erkennen. Die Anfrage ist in allem, was eine WAF sieht,
gültig — ein echtes Produkt, eine normale Menge, wohlgeformtes JSON, eine
authentifizierte Sitzung. Ob ein Cent der richtige Preis für diese Leuchte ist,
ist Geschäftslogik, die nur in der Anwendung lebt; ein Netzfilter hat keinen
Katalog zum Vergleich. Weder Rate-Limit noch Bot-Erkennung hilft, denn eine
einzige, ganz normal aussehende Anfrage richtet den Schaden an. Diese Lücke muss
im Design der Anwendung behoben werden; es gibt keine Edge-Kontrolle, die
serverseitig maßgebliche Preise ersetzt.

**Mit der OpenAPI-Spezifikation:** Die Begründung oben geht von einer WAF aus, die
den API-Vertrag nicht kennt. Die
[OpenAPI-Spezifikation](../../app/lampenladen_app/static/openapi.json) definiert in
Anfragen kein `price_cents` und erlaubt keine zusätzlichen Felder. Eine WAF, die
sie durchsetzt, weist diesen Exploit möglicherweise ab, auch wenn sie den
richtigen Preis weiterhin nicht kennt. Das kann diese Schätzung ändern; getestet
ist es nicht.

> **Noch nicht verifiziert.** An diese Demo ist keine WAF angeschlossen. Die
> Bewertung ist eine begründete Schätzung und sollte an der tatsächlich
> eingesetzten WAF bestätigt werden.
