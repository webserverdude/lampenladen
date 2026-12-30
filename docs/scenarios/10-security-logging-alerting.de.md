# Szenario 10 — A09 Security Logging & Alerting Failures: Angriffe, die niemand bemerkt

*[English version](10-security-logging-alerting.en.md)*

| | |
|---|---|
| OWASP | A09:2025 Security Logging & Alerting Failures |
| Exploit | kein eigener; `scenarios/06_discount_guessing.sh` und `scenarios/08_credential_stuffing.sh` sind der Nachweis |
| Einstiegspunkt | die gesamte App; am deutlichsten bei `POST /api/cart/quote` und `POST /api/login` |

Dieses Szenario dokumentiert eine Lücke, keine neue Schwachstelle.
[Szenario 06](06-discount-code-guessing.de.md) und
[Szenario 08](08-credential-stuffing.de.md) zeigen bereits Angriffe, die
ungedrosselt durchlaufen. Hier geht es darum, warum sie niemandem auffallen
würden.

## Für DevSecOps

### Technische Beschreibung
Die App hat eine gute Grundlage: Für jede Anfrage außer der Zustandsprüfung des
Containers schreibt sie einen Eintrag nach stdout, mit der ermittelten
Client-Adresse, der verbindenden Adresse, dem unveränderten Header
`X-Forwarded-For`, der Methode, dem Pfad und dem Status. **Aber nichts wertet
diese Einträge aus, und niemand erfährt davon.** Es fehlen:

- **Kein Zählen fehlgeschlagener Logins und keine Sperre.** Jeder Fehlversuch ist
  ein einzelner Eintrag mit Status 401. Welches Konto probiert wurde, steht nicht
  darin.
- **Kein Alarm beim Zugriff auf `/api/debug`.** Das Auslesen der Geheimnisse in
  [Szenario 05](05-security-misconfiguration.de.md) sieht aus wie jede andere
  erfolgreiche Anfrage.
- **Kein Alarm bei einem blockierten SSRF-Versuch.** Stoppt das Container-Netz
  den Bildimport aus [Szenario 04](04-ssrf.de.md), zeigt das Protokoll nur den
  Status 502, nicht die angefragte URL.
- **Kein Schweregrad.** Ein Brute-Force-Versuch und ein Seitenaufruf sehen gleich
  aus.
- **Keine zentrale oder manipulationssichere Ablage.** Das Protokoll existiert nur
  als Ausgabe des Containers. Seine Größe ist begrenzt, alte Zeilen werden also
  überschrieben, und es geht verloren, wenn der Container entfernt wird.
- **Kein Alarmweg.** Die einzigen Nachrichten, die die App senden kann, sind die
  simulierten Mails zum Zurücksetzen des Passworts im Postausgang.

### Stelle im Code
- `app/lampenladen_app/__init__.py`, Funktion `finish` — die Zeile des
  Zugriffsprotokolls. Mehr Protokollierung hat die App nicht.
- `app/lampenladen_app/database.py`, `SCHEMA` — es gibt keine Tabelle für Audit-
  oder Sicherheitsereignisse.
- `app/lampenladen_app/auth.py`, `request_reset` — die einzige Stelle, die in die
  Tabelle `outbox` schreibt, und nur für Mails zum Zurücksetzen des Passworts.
- `app/lampenladen_app/auth.py`, `login` — ein fehlgeschlagener Login liefert
  `login_failed` und hält sonst nichts fest.

### Exploit
Es gibt kein eigenes Skript. Einen der vorhandenen Angriffe ausführen:

```
scenarios/06_discount_guessing.sh
scenarios/08_credential_stuffing.sh
```

Beide laufen bis zum Ende durch, ohne Sperre, ohne Alarm und ohne dass sich der
Shop anders verhält. Danach prüfen, ob jemand benachrichtigt wurde:

```
./lampenladen outbox
```

Es erscheint kein Sicherheitshinweis. Der Postausgang ist leer, außer jemand hat
ein Zurücksetzen des Passworts angefordert; dann zeigt er diese gewöhnliche Mail.
Spuren des Angriffs stehen nur im Zugriffsprotokoll, wo jemand gezielt danach
suchen müsste:

```
docker compose logs app
```

Unter paralleler Last wie in Szenario 06 können mehrere Einträge in derselben
Zeile landen. Werkzeuge, die das Protokoll zeilenweise auswerten, würden falsch
zählen. Was jedes Protokoll enthält und wie lange es erhalten bleibt, steht unter
[Protokollierung](../../README.de.md#protokollierung).

### Wie es behoben würde
Diese Demo lässt die Lücke bewusst bestehen, der Code wird also nicht geändert.
Ein echter Shop würde ergänzen:

- **Strukturierte Sicherheitsereignisse**, getrennt vom Zugriffsprotokoll:
  fehlgeschlagene und erfolgreiche Logins, Passwort-Resets, abgelehnte
  Rabattcodes, Admin-Aktionen und gescheiterte Bildimporte. Jedes Ereignis hat
  einen Schweregrad, das Konto und die ermittelte Client-Adresse, aber niemals
  Passwörter oder Token.
- **Schwellenwerte und Alarme** für wiederholte Fehler bei der Anmeldung, jeden
  Zugriff auf den Debug-Endpunkt und blockierte SSRF-Versuche.
- **Zentrale Protokollablage mit Integritätsschutz**: Protokolle verlassen den
  Container sofort und landen in einem System, in dem ein Angreifer in der App sie
  weder ändern noch löschen kann, mit festgelegter Aufbewahrungsfrist.
- **Benachrichtigung einer Person** bei den wichtigen Schwellenwerten, mit einem
  Plan für die Reaktion. Ein Alarm, den niemand erhält, verbessert nichts.

Werte, die ein Client bestimmt, müssen vor dem Protokollieren kodiert werden,
damit niemand Einträge fälschen kann. Das Zugriffsprotokoll macht das bereits für
den Pfad und den Header `X-Forwarded-For`.

### Zusätzlicher Hinweis
Protokollierung und Alarmierung schließen keine der anderen Schwachstellen. Sie
entscheiden, wie lange ein Angriff unbemerkt bleibt und ob er sich hinterher
nachvollziehen lässt.

## Für CISOs

### Geschäftliche Auswirkung
Jeder Angriff auf diesen Shop läuft ab, ohne dass jemand alarmiert wird.
Zehntausend durchprobierte Rabattcodes oder eine durchgespielte Liste gestohlener
Passwörter lösen keinen Alarm aus; das Unternehmen erführe davon durch Kunden,
durch die Buchhaltung oder aus der Presse. Je länger ein Angreifer unbemerkt
bleibt, desto mehr Daten und Geld gehen verloren und desto teurer wird der
Vorfall. Ohne verlässliche Protokolle lässt sich hinterher auch kaum sagen, was
passiert ist und wer betroffen ist.

Wo diese Vorgaben gelten, ist das auch ein Compliance-Thema. PCI DSS verlangt,
Zugriffe auf Systeme mit Kartendaten zu protokollieren und zu überwachen. NIS2
verlangt eine Frühwarnung innerhalb von 24 Stunden, nachdem ein erheblicher
Vorfall bekannt wurde, und wer seine Vorfälle nicht bemerkt, kann sie auch nicht
bewältigen.

### Erforderliche Maßnahmen
- Protokollierung sicherheitsrelevanter Ereignisse, nicht nur der Webanfragen.
- Alarme mit klaren Schwellenwerten und einer benannten Person oder einem Team,
  das sie erhält.
- Zentrale, manipulationssichere Protokollablage mit festgelegter
  Aufbewahrungsfrist.
- Ein erprobter Plan für die Reaktion auf Vorfälle, einschließlich der
  Meldefristen.

### Abdeckung durch WAF / Bot-Schutz — Schätzung: **teils**
Ein WAF- oder Bot-Produkt kann Muster erkennen und melden, die diese App
ignoriert: viele fehlgeschlagene Logins, massenhaftes Raten von Codes oder
Anfragen an einen Debug-Pfad. Es führt außerdem ein eigenes Protokoll außerhalb
der App. Bei volumetrischen Angriffen kann das einen großen Teil der
Alarmierungslücke schließen. Es sieht aber nur den Datenverkehr. Einen
Audit-Trail der Vorgänge in der App, etwa welcher Admin was geändert hat, kann es
nicht erzeugen, und es ersetzt keine fehlenden Kontrollen wie
Mehr-Faktor-Authentifizierung. Einzelne, unauffällige Anfragen, etwa das Lesen
einer fremden Bestellung in [Szenario 03](03-order-idor.de.md), fallen auch dort
kaum auf. Und seine Alarme helfen nur, wenn jemand sie erhält und bearbeitet.

> **Noch nicht verifiziert.** An diese Demo ist keine WAF angeschlossen. Die
> Bewertung ist eine begründete Schätzung und sollte an der tatsächlich
> eingesetzten WAF bestätigt werden.
