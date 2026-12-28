# Szenario 09 — A07 Authentication Failures: ratbarer Passwort-Reset-Token

*[English version](09-reset-token.en.md)*

| | |
|---|---|
| OWASP | A07:2025 Authentication Failures |
| Exploit | `scenarios/09_reset_token.sh` |
| Einstiegspunkt | `POST /api/password-reset/request` und `POST /api/password-reset/confirm` |

## Für DevSecOps

### Technische Beschreibung
Ein Passwort-Reset ist nur so stark wie sein Token. Hier ist der Token nicht
zufällig: Er ist `md5(email + ":" + aktuelle_unix_sekunde)`. Beide Eingaben
kennt, wer den Reset startet — der Angreifer hat die E-Mail des Opfers gewählt
und kennt die Zeit, weil er die Anfrage gerade gesendet hat. Er kann den Token
also für jede Sekunde in einem kleinen Fenster um seine Anfrage neu berechnen,
jeden am Confirm-Endpunkt ausprobieren und ein neues Passwort setzen. Der
Angreifer muss die Reset-Mail nie sehen; das „Geheimnis“ ist vollständig
vorhersagbar.

Zwei Dinge verschärfen es: Der Confirm-Endpunkt begrenzt die Zahl der Versuche
nicht, und ein kurzes Zeitfenster liefert ohnehin nur eine Handvoll Kandidaten.
Das Ergebnis ist zuverlässige Kontoübernahme aus nichts als der E-Mail-Adresse
des Opfers.

Alles andere um den Token herum ist solide und sollte bleiben: Der Token wird
gehasht gespeichert, läuft nach 30 Minuten ab, der Request-Endpunkt antwortet
für bekannte und unbekannte E-Mails gleich (keine Enumeration), und der
Reset-Link enthält keinen aus der Anfrage übernommenen Host. Nichts davon hilft,
wenn der Token selbst berechenbar ist.

### Stelle im Code
- `app/lampenladen_app/auth.py`, `request_reset()` — bildet den Token aus
  E-Mail und aktueller Sekunde statt mit `secrets.token_urlsafe`.
- `app/lampenladen_app/auth.py`, `confirm_reset()` — akzeptiert jeden passenden
  Token ohne Versuchslimit.

### Exploit
```
scenarios/09_reset_token.sh
```

Das Skript löst einen Reset für `clara@example.org` aus, berechnet
`md5(email:sekunde)` für einige Sekunden um die Anfrage neu, sendet jeden an den
Confirm-Endpunkt, bis einer akzeptiert wird, und meldet sich dann als Clara mit
dem vom Angreifer gewählten Passwort an. Die beiden rohen Anfragen sind:

```
curl -s http://127.0.0.1:8080/api/password-reset/request \
  -H 'Content-Type: application/json' --data '{"email":"clara@example.org"}'

# token = md5("clara@example.org:" + <Unix-Sekunde der Anfrage>)
curl -s http://127.0.0.1:8080/api/password-reset/confirm \
  -H 'Content-Type: application/json' \
  --data '{"token":"<berechnet>","password":"attacker-chosen-9"}'
```

### Wie es behoben würde
Diese Demo lässt die Schwachstelle bewusst bestehen, der Code wird also nicht
geändert. Ein sicherer Reset-Token ist:

- **Kryptografisch zufällig und lang.** Mit einem CSPRNG erzeugen
  (`secrets.token_urlsafe(32)`, wie es die Session-Tokens hier bereits tun),
  damit er aus keinem bekannten Wert ableitbar ist. Diese eine Änderung schließt
  die Lücke.
- **Einmalig und kurzlebig**, ungültig nach Nutzung oder bei Ausgabe eines
  neuen (hier bereits so).
- **Gehasht gespeichert**, damit ein Datenbankzugriff keine nutzbaren Tokens
  preisgibt (hier bereits so).
- **Rate-limitiert beim Confirm**, pro Konto und pro Quelle, damit selbst ein
  schwacher Token nicht durchprobiert werden kann — zusätzliche Schicht.

Nie einen Sicherheitstoken aus vorhersagbaren Eingaben wie Zeit, Nutzer-ID,
E-Mail oder einer Sequenz ableiten und nie einen nicht-kryptografischen Hash wie
MD5 dafür verwenden.

### Zusätzlicher Hinweis
Wie Szenario 08 ist dies ein Authentifizierungsfehler, und die Behebung nutzt
eine Kontrolle wieder, die die App anderswo schon anwendet — den CSPRNG für
Session-Tokens. Die Schwäche ist kein fehlendes Wissen, sondern dessen
inkonsistente Anwendung.

## Für CISOs

### Geschäftliche Auswirkung
Jeder kann jedes Konto übernehmen, wenn er nur die E-Mail-Adresse kennt. Der
Passwort-Reset ist dafür gedacht, von Ausgesperrten erreichbar zu sein, also von
Natur aus exponiert; ist sein Token vorhersagbar, wird er zum öffentlichen
Übernahme-Knopf. Folgen sind Kontoübernahme in großem Stil, Offenlegung
persönlicher Daten und der Bestellhistorie, betrügerische Bestellungen und — bei
einem Admin-Konto — Kontrolle über den Shop. Weil der Shop den Token selbst
ausstellt, gibt es keinen „Einbruch“ zu erkennen; die Konten wechseln einfach
den Besitzer.

### Erforderliche Maßnahmen
- Kryptografisch zufällige, einmalige, ablaufende Reset-Tokens.
- Rate-Limit und Monitoring bei Reset-Anfrage und -Bestätigung.
- Benachrichtigung der Nutzer, wenn ein Reset angefragt oder abgeschlossen wird.
- Mehr-Faktor-Authentifizierung, um die Wirkung eines Einfaktor-Resets zu
  dämpfen.

### Abdeckung durch WAF / Bot-Schutz — Schätzung: **nein**
Eine WAF kann das nicht retten. Jede Anfrage ist ein wohlgeformter, legitimer
Reset-Aufruf, und der Gewinner-Token ist eine gültige 32-stellige Hex-Zeichen­
kette, nicht von einer korrekten zu unterscheiden — die WAF kann nicht wissen,
dass er vorhergesagt statt gemailt wurde. Weil ein Treffer nur eine Handvoll
Versuche in wenigen Sekunden braucht, löst selbst enges Rate-Limiting womöglich
nicht aus, und die Bot-Erkennung sieht gewöhnlichen Verkehr. Dies ist ein
Token-Designfehler und muss in der Anwendung behoben werden; keine
Edge-Kontrolle ersetzt einen unvorhersagbaren Token.

> **Noch nicht verifiziert.** An diese Demo ist keine WAF angeschlossen. Die
> Bewertung ist eine begründete Schätzung und sollte an der tatsächlich
> eingesetzten WAF bestätigt werden.
