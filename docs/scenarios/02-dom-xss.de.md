# Szenario 02 — A05 Injection: DOM-basiertes XSS in der Produktsuche

*[English version](02-dom-xss.en.md)*

| | |
|---|---|
| OWASP | A05:2025 Injection (Cross-Site Scripting) |
| Exploit | `scenarios/02_dom_xss.sh` (baut die Angriffs-URL) |
| Einstiegspunkt | `GET /#/?q=` — das URL-**Fragment**, nur im Browser |

## Für DevSecOps

### Technische Beschreibung
Die Überschrift der Suchergebnisse wird im Browser gebaut, indem der Suchbegriff
in ein Vue-Komponenten-Template eingefügt wird, das Vue zur Laufzeit
kompiliert. Der Begriff wird dadurch als Vue-Ausdruck ausgewertet, nicht als
Text angezeigt. Das ist Client-Side Template Injection (CSTI), eine DOM-basierte
Cross-Site-Scripting-Schwachstelle.

Ein Begriff wie `{{$emit.constructor("…Code…")()}}` läuft im Browser des
Besuchers: `$emit` ist eine Methode jeder Komponenteninstanz, also ist
`$emit.constructor` der JavaScript-`Function`-Konstruktor, der die Zeichenkette
in ausführbaren Code verwandelt. Die Content-Security-Policy erlaubt
`'unsafe-eval'`, weil Vues Laufzeit-Compiler es braucht — und genau das lässt den
eingeschleusten Ausdruck laufen. Payloads mit Inline-Handler wie
`<img onerror=…>` würden dagegen von der Policy blockiert; deshalb ist der
Vue-spezifische Weg der, der hier funktioniert.

Der Suchbegriff stammt aus dem URL-**Fragment** (alles nach `#`), das die
Single-Page-App aus `location.hash` liest. Browser senden das Fragment nie an den
Server, die Payload bleibt also vollständig im Browser.

### Stelle im Code
- `app/lampenladen_app/static/views.js`, Komponente `SearchHeading` — der Begriff
  wird in ein Komponenten-`template` konkateniert, das Vue kompiliert und über
  `<component :is>` rendert.
- `app/lampenladen_app/static/store.js`, `readRoute()` — der Begriff wird aus
  `location.hash`, dem Fragment, gelesen.

### Exploit
```
scenarios/02_dom_xss.sh
```

Das Skript gibt eine fertige URL aus, deren Fragment einen harmlosen, sichtbaren
Marker trägt (es setzt den Tab-Titel auf `XSS scenario-02` und zeigt ein rotes
Banner). Die URL im Browser öffnen — bei Loopback-Betrieb durch den SSH-Tunnel —
und das Banner erscheint. Anschließend zeigt das Skript, dass ein Browser beim
Öffnen dieser URL dem Server nur `GET /` sendet: Die Payload verlässt den Browser
nie.

Weil die Payload im Fragment steht, lässt sie sich nicht mit `curl`
reproduzieren, und nichts davon erreicht die Server-Logs.

Hinweis: Gibt man eine aktive Payload ins Suchfeld ein, sendet die App sie auch
an `/api/products?q=`, wo Szenario 01s SQL-Injection auf die Anführungszeichen
reagiert und HTTP 500 zurückgibt, sodass die Produktliste nicht lädt. Das ist
eine zweite, unabhängige Schwachstelle, die gleichzeitig auslöst; das
XSS-Banner erscheint trotzdem, weil die Überschrift im Browser aus dem Fragment
gerendert wird, unabhängig von der API.

### Wie es behoben würde
Diese Demo lässt die Schwachstelle bewusst bestehen, der Code wird also nicht
geändert. In einer echten Anwendung lautet die Behebung: niemals Templates aus
Benutzereingaben kompilieren oder bauen. Der Suchbegriff sollte über normale
Vue-Interpolation (`{{ query }}`) oder per `textContent` als Text gerendert
werden, damit das Framework ihn maskiert und er nur als Zeichen auf der Seite
erscheint, nie als Code. `Vue.compile`, `v-html` und jede `innerHTML`-Zuweisung
dürfen nie benutzergesteuerte Daten erhalten. Entfernt man den
Laufzeit-Compiler (ein Build-Schritt, der Templates vorkompiliert), kann die
Content-Security-Policy auf `'unsafe-eval'` verzichten, was diese Angriffsklasse
als zweite Schicht schließt.

## Für CISOs

### Geschäftliche Auswirkung
Ein Angreifer baut einen Link zum Shop, der versteckten Code im Teil der Adresse
nach dem `#` trägt. Wer darauf klickt, führt diesen Code im eigenen Browser aus,
im Kontext des Shops: Der Angreifer kann die Sitzung des Opfers lesen, in seinem
Namen handeln, Eingaben abgreifen oder auf der echten Seite ein gefälschtes
Login-Formular zeigen, um Passwörter zu erbeuten. Per E-Mail oder Nachricht
verteilt, trifft das Kunden und Mitarbeitende direkt und braucht dafür keine
Schwachstelle auf dem Server.

### Erforderliche Maßnahmen
- Ein sicher genutztes Frontend-Framework: Benutzereingaben nie als Markup oder
  Template rendern; standardmäßig maskieren. Im Code-Review durchgesetzt.
- Eine starke Content-Security-Policy und ein Build, der `'unsafe-eval'`
  überflüssig macht.
- Awareness-Schulung, damit Links mit ungewöhnlichen Fragmenten misstrauisch
  machen.
- Hinweise an Kunden, den Shop über Lesezeichen statt über Links zu erreichen.

### Abdeckung durch WAF / Bot-Schutz — Schätzung: **nein**
Eine WAF sitzt zwischen Browser und Server und prüft Anfragen. Die Payload steht
hier im URL-Fragment, das der Browser nie überträgt; die WAF erhält es also nie
und kann es weder prüfen noch protokollieren oder blockieren. Bot-Schutz hilft
ebenfalls nicht: Ein echter Mensch, der auf einen Link klickt, ist kein Bot.
Diese Schwachstelle muss im Frontend behoben werden; Netzwerk-Kontrollen können
sie nicht abschwächen.

> **Noch nicht verifiziert.** An diese Demo ist keine WAF angeschlossen. Die
> Bewertung ist eine begründete Schätzung und sollte an der tatsächlich
> eingesetzten WAF bestätigt werden — wobei es eine Eigenschaft von HTTP ist und
> nicht einer bestimmten WAF, dass das Fragment den Server nie erreicht.
