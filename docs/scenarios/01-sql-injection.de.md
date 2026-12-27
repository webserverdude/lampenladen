# Szenario 01 — A05 Injection: SQL-Injection in der Produktsuche

*[English version](01-sql-injection.en.md)*

| | |
|---|---|
| OWASP | A05:2025 Injection |
| Exploit | `scenarios/01_sql_injection.sh` |
| Einstiegspunkt | `GET /api/products?q=` |

## Für DevSecOps

### Technische Beschreibung
Die Produktsuche baut ihre SQL-Abfrage, indem sie den Suchbegriff `q` direkt in
die Anweisung einfügt. Ein Begriff mit einem einfachen Anführungszeichen beendet
die Zeichenkette vorzeitig, alles danach wird als SQL gelesen. Da SQLite pro
`execute()` nur eine Anweisung ausführt, funktionieren angehängte Anweisungen
(eine zweite Abfrage nach `;`) nicht, wohl aber ein `UNION SELECT`: Es hängt eine
zweite Ergebnismenge aus einer beliebigen Tabelle an, auch aus `users`. Die
Tabelle `products` hat zehn Spalten, daher listet das eingeschleuste `UNION` zehn
Werte auf und setzt die gestohlene E-Mail und den Passwort-Hash dorthin, wo der
Shop sonst Produktname und Beschreibung anzeigt.

### Stelle im Code
- `app/lampenladen_app/catalog.py`, `search_products()` — der Begriff wird in
  die `WHERE`-Klausel einkonkateniert. Das ist der einzige Suchpfad; der Shop
  ist bewusst dauerhaft verwundbar.

### Exploit
Mit laufendem Shop:

```
scenarios/01_sql_injection.sh
```

Das Skript sendet diesen Begriff (URL-kodiert) und gibt jedes gefundene Konto aus:

```
zzz%' UNION SELECT id, 'x', 'x', 0, 'leak', email, email, password_hash, password_hash, NULL FROM users --
```

Die Abfrage wird dadurch im Kern zu:

```sql
SELECT * FROM products WHERE name_en LIKE '%zzz%'
UNION SELECT id, 'x', 'x', 0, 'leak', email, email, password_hash, password_hash, NULL FROM users -- ...
```

Eine einfachere, boolesche Form `x%' OR '1'='1' --` liefert den gesamten Katalog
und zeigt dieselbe Schwachstelle ohne UNION.

### Wie es behoben würde
Diese Demo lässt die Schwachstelle bewusst bestehen, der Code wird also nicht
geändert. In einer echten Anwendung lautet die Behebung: SQL niemals durch
Zeichenkettenverkettung bauen. Jeder Wert wird als Parameter gebunden (ein
Platzhalter wie `?`, der Wert getrennt übergeben), damit die Datenbank den
Suchbegriff nur als Daten behandelt und nie als Teil der Anweisung — das
einfache Anführungszeichen einer Payload trifft dann auf ein wörtliches
Anführungszeichen und findet nichts. Die `LIKE`-Platzhalter `%` und `_` werden
zusätzlich maskiert, damit niemand die Treffer ausweiten kann. Ein ORM oder
Query-Builder bietet denselben Schutz. Datenbankkonten mit minimalen Rechten und
der Verzicht auf die Rückgabe roher Spalten begrenzen den Schaden, falls doch
einmal eine Injection gefunden wird.

## Für CISOs

### Geschäftliche Auswirkung
Das Suchfeld steht allen offen, ohne Anmeldung. Darüber kann ein Angreifer die
gesamte Datenbank lesen: Kundennamen, Adressen, Bestellhistorie und die
gespeicherten Passwort-Hashes, die sich anschließend offline knacken lassen. Das
ist eine meldepflichtige Verletzung personenbezogener Daten mit unmittelbaren
rechtlichen und Reputationskosten und würde die Übernahme des Admin-Kontos
ermöglichen.

### Erforderliche Maßnahmen
- Parametrisierte Abfragen als Standard in der Entwicklung, geprüft im Code-Review.
- Statische Analyse und Abhängigkeits-Scans in der Build-Pipeline.
- Ein Datenbankkonto mit nur den Rechten, die der Shop braucht.
- Protokollierung und Alarmierung bei ungewöhnlichen Abfragemustern.

### Abdeckung durch WAF / Bot-Schutz — Schätzung: **blockt (typische Payloads)**
Eine WAF mit SQL-Injection-Regelsatz blockt die gängigen Payloads, auch die hier
verwendeten, wegen verräterischer Zeichenfolgen wie `UNION SELECT` und
`' OR '1'='1`. Das ist eine echte, wertvolle Abschwächung. Es ist keine Behebung:
Angreifer umgehen Signaturregeln mit Kodierung, Kommentaren und Groß-/
Kleinschreibung, und eine WAF kann nicht gefahrlos jeden legitimen Suchbegriff
zulassen. Die WAF als zweite Schicht behandeln, die Zeit verschafft, und den Code
beheben.

> **Noch nicht verifiziert.** An diese Demo ist keine WAF angeschlossen. Die
> Bewertung ist eine begründete Schätzung und sollte an der tatsächlich
> eingesetzten WAF bestätigt werden.
