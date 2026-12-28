# Szenario 06 — A06 Insecure Design: Raten von Rabattcodes

*[English version](06-discount-code-guessing.en.md)*

| | |
|---|---|
| OWASP | A06:2025 Insecure Design |
| Exploit | `scenarios/06_discount_guessing.sh` |
| Einstiegspunkt | `POST /api/cart/quote` (Feld `discount_code`) |

## Für DevSecOps

### Technische Beschreibung
Der Warenkorb-Endpunkt prüft einen Rabattcode und meldet das Ergebnis: Ein
gültiger Code kommt mit angewandtem Rabatt zurück, ein unbekannter als
`discount_invalid`. Damit ist der Endpunkt ein verlässliches Ja/Nein-Orakel für
Codes. Drei Dinge machen daraus einen Missbrauch: Er braucht **keine
Authentifizierung**, hat **kein Rate-Limit und keine Sperre** und die Codes
folgen einem kurzen, **ratbaren Muster** (`LAMP-####`). Ein Angreifer kann so
den gesamten Coderaum automatisch durchlaufen und jeden funktionierenden Code
behalten.

Das ist ein Designfehler, kein einzelner Programmierfehler: Jede Code-Stelle
verhält sich „korrekt“, aber die Funktion wurde ohne die Kontrollen entworfen,
die eine öffentliche, belohnende Prüfung braucht. Der Schlüsselraum ist winzig
(10000 vierstellige Codes), das Orakel ist kostenlos abzufragen, und nichts
erhöht die Kosten des Ratens.

### Stelle im Code
- `app/lampenladen_app/orders.py`, Route `quote` — öffentlich, ohne
  Authentifizierung und ohne Rate-Limit.
- `app/lampenladen_app/pricing.py`, `find_discount()` — gibt bei gültigem Code
  den Rabatt zurück und wirft sonst `discount_invalid`; das ist das Signal, das
  der Angreifer liest.
- `app/lampenladen_app/seed.py`, `DISCOUNT_CODES` — Codes mit geringer Entropie
  in einem offensichtlichen Muster.

### Exploit
```
scenarios/06_discount_guessing.sh
```

Das Skript probiert alle 10000 `LAMP-####`-Codes unauthentifiziert gegen den
Quote-Endpunkt und gibt die funktionierenden aus — darunter die 30%- und
50%-Codes, die ihm nie ausgehändigt wurden. Eine einzelne Probe ist nur:

```
curl -s http://127.0.0.1:8080/api/cart/quote \
  -H 'Content-Type: application/json' \
  --data '{"items":[{"product_id":1,"quantity":1}],"discount_code":"LAMP-4096"}'
```

Ein gültiger Code liefert den Rabatt, ein ungültiger `discount_invalid`.

### Wie es behoben würde
Diese Demo lässt die Schwachstelle bewusst bestehen, der Code wird also nicht
geändert. Ein sicheres Design kombinierte mehrere Punkte:

- **Codes mit hoher Entropie.** Lange, zufällige Codes ausgeben (etwa 16+
  zufällige Zeichen), damit der Raum nicht durchzählbar ist. Das allein
  verhindert das Raten.
- **Einmal-Codes mit Bindung.** Jeden Code an ein Konto, eine Kampagne oder eine
  einmalige Nutzung binden, damit ein geleakter oder erratener Code begrenzten
  Wert hat und nachverfolgbar ist.
- **Rate-Limit und Sperre** bei der Code-Prüfung, pro Konto und pro Quelle,
  damit Massenversuche verlangsamt und markiert werden. Hinter einer WAF muss
  dies auf die echte Client-Adresse abstellen, nicht auf einen fälschbaren
  Header.
- **Kein kostenloses Orakel.** Codes nur in einem Schritt prüfen, der ohnehin
  eine Sitzung braucht (idealerweise erst an der Kasse), und eine einheitliche
  Antwort liefern, die nicht verrät, welcher Teil fehlschlug.
- **Monitoring** der Fehlerraten bei der Prüfung, um Enumeration früh zu
  erkennen.

Weil es ein Designproblem ist, behebt kein einzelner Schalter es; Erzeugung,
Ausgabe und Prüfung der Codes müssen gemeinsam geändert werden.

### Zusätzlicher Hinweis
Dieselben fehlenden Kontrollen — unauthentifizierter Endpunkt, keine Drosselung
— ermöglichen Szenario 08 (Credential Stuffing) am Login-Endpunkt. Rate-Limit
und Automationsabwehr sind übergreifende Designthemen, keine Nachgedanken je
Endpunkt.

## Für CISOs

### Geschäftliche Auswirkung
Rabattcodes sind Geld. Weil der Shop bestätigt, ob ein geratener Code gültig
ist, und nie begrenzt, wie schnell geraten wird, kann ein Angreifer jede Aktion
automatisch entdecken — auch hochwertige Codes, die für eine bestimmte Kampagne
oder Kundin gedacht waren. Die Folge sind Margenverluste durch unbeabsichtigte
Rabatte, Codes, die an Wiederverkaufs- und Gutscheinseiten gelangen, und
verzerrte Kampagnenkennzahlen. Es braucht keinen Insider-Zugang und keine
gestohlenen Zugangsdaten; der Shop liefert die Antwort selbst.

### Erforderliche Maßnahmen
- Lange, zufällige Einmal-Codes, an Kampagne oder Kundin gebunden.
- Rate-Limit, Sperre und Bot-Erkennung bei der Code-Prüfung.
- Prüfung nur in authentifiziertem Kontext, mit einheitlichen Antworten.
- Monitoring und Alarmierung bei Spitzen fehlgeschlagener oder ungewöhnlicher
  Code-Versuche.

### Abdeckung durch WAF / Bot-Schutz — Schätzung: **teils**
Dies ist genau die volumetrische Automation, für die Rate-Limit und
Bot-Management gebaut sind: Ein schneller Durchlauf durch 10000 Codes aus einer
Quelle sollte gedrosselt oder geblockt werden, und gute Bot-Erkennung erkennt
das Skriptmuster. Eine WAF erhöht hier also spürbar die Kosten. Sie behebt aber
nicht das Design: Ein langsamer, über viele Adressen verteilter Angriff bleibt
unter den Limits, und ein einziger Glückstreffer bei einem ratbaren Code braucht
gar kein Volumen. Bot-Schutz ist eine starke zusätzliche Schicht auf einem
sauberen Code-Design, nicht der Ersatz dafür.

> **Noch nicht verifiziert.** An diese Demo ist keine WAF angeschlossen. Die
> Bewertung ist eine begründete Schätzung und sollte an der tatsächlich
> eingesetzten WAF bestätigt werden.
