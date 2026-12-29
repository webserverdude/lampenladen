# Szenario 05 — A02 Security Misconfiguration: offengelegter Debug-Endpunkt

*[English version](05-security-misconfiguration.en.md)*

| | |
|---|---|
| OWASP | A02:2025 Security Misconfiguration |
| Exploit | `scenarios/05_security_misconfiguration.sh` |
| Einstiegspunkt | `GET /api/debug` |

## Für DevSecOps

### Technische Beschreibung
`GET /api/debug` ist ein interner Diagnose-Endpunkt. In der Entwicklung ist er
nützlich — er zeigt die laufenden Versionen, die Konfiguration und den Zustand
der Datenbank — aber er wurde in der öffentlichen API registriert und nie durch
eine Authentifizierung oder eine Umgebungsprüfung abgesichert. Jeder, der den
Shop erreicht, kann ihn ohne Anmeldung aufrufen und erhält:

- alle Umgebungsvariablen, einschließlich Geheimnissen wie dem Payment-API-Key
  und einem internen Signaturgeheimnis, sowie die konfigurierten
  WAF-/Origin-Adressen;
- die Versionen von Python, Flask und SQLite, mit denen ein Angreifer bekannte
  Schwachstellen für genau diese Releases nachschlagen kann (Fingerprinting);
- die vollständige Flask-Konfiguration;
- den Datenbankpfad und eine Zeilenzahl je Tabelle, was das Datenmodell und die
  Anzahl von Nutzern und Bestellungen offenlegt.

Das ist eine Sicherheitsfehlkonfiguration: eine Debug-Funktion, die ausgeliefert
und in einem laufenden Deployment erreichbar gelassen wurde. Zur selben Klasse
gehören ein im Debug-Modus laufendes Framework, aktive Standard- oder
Beispielkonten, Verzeichnislisten und ausführliche Fehlerseiten mit Stacktraces.

### Stelle im Code
- `app/lampenladen_app/debug.py` — die Route `/api/debug`, ohne
  Authentifizierungs-Decorator registriert.
- `app/lampenladen_app/__init__.py` — registriert das `debug`-Blueprint
  bedingungslos, in jeder Umgebung.
- `compose.yaml` — der App-Dienst trägt die (erfundenen) Geheimnisse in seiner
  Umgebung, die der Endpunkt dann ausgibt.

### Exploit
```
scenarios/05_security_misconfiguration.sh
```

Das Skript stellt eine einzige unauthentifizierte Anfrage und gibt die
geleakten Geheimnisse, Versionen, Konfiguration und Tabellen-Zählungen aus. Der
reine Aufruf ist einfach:

```
curl http://127.0.0.1:8080/api/debug
```

### Wie es behoben würde
Diese Demo lässt die Schwachstelle bewusst bestehen, der Code wird also nicht
geändert. In einem echten System ist die Behebung:

- Diagnose-Endpunkte gar nicht in die Produktion ausliefern; sie nur bei einem
  ausdrücklichen, standardmäßig deaktivierten Debug-Schalter registrieren und
  nie auf der öffentlichen API.
- Wird ein betrieblicher Health- oder Metrik-Endpunkt wirklich benötigt, ihn
  authentifizieren, auf ein internes Netz oder eine Admin-Rolle beschränken und
  nur das Nötige zurückgeben — nie Geheimnisse, die volle Konfiguration oder
  Daten.
- Geheimnisse aus einfachen Umgebungs-Dumps heraushalten; einen Secrets-Manager
  nutzen und nie die gesamte Umgebung in eine Antwort serialisieren.
- In Produktion generische Fehlerseiten liefern; Stacktraces nur serverseitig
  protokollieren.
- Konfiguration wie Code behandeln: prüfen, Images auf Debug-Einstellungen
  scannen und den Build abbrechen, wenn ein Debug-Endpunkt oder -Modus aktiv ist.

### Zusätzlicher Hinweis
Weil Geheimnisse in der Prozessumgebung liegen, gibt dieser eine Endpunkt auch
den anderswo im System genutzten Payment-API-Key preis. Ein solcher Leak steht
selten für sich: Die offengelegten Versionen und Daten-Zählungen fließen direkt
in die nächste Angriffsstufe.

## Für CISOs

### Geschäftliche Auswirkung
Eine für Entwickler gedachte Diagnoseseite ist für jeden im Internet erreichbar
und gibt die Geheimnisse der Anwendung, die genauen Softwareversionen und eine
Karte der Daten heraus. Mit dem Payment-Key kann ein Angreifer womöglich
gegenüber dem Zahlungsdienstleister handeln; mit den Versionsnummern kann er
bekannte Exploits gezielt einsetzen; mit den Daten-Zählungen und dem Modell kann
er Diebstahl oder Betrug planen. Es ist kein Angriffs-Können nötig — die
Informationen werden auf Anfrage geliefert. Offengelegte Debug- und
Admin-Oberflächen sind eine wiederkehrende Ursache echter Sicherheitsvorfälle.

### Erforderliche Maßnahmen
- Ein Härtungsstandard, der Debug- und Diagnose-Endpunkte in der Produktion
  verbietet, durchgesetzt in der Build-Pipeline.
- Geheimnisse in einem verwalteten Vault statt in einfachen Umgebungsvariablen,
  und nie von der Anwendung zurückgegeben.
- Konfigurationsprüfung und automatisiertes Scannen als Teil der Releases.
- Netzsegmentierung, damit interne Werkzeuge von außen nicht erreichbar sind.

### Abdeckung durch WAF / Bot-Schutz — Schätzung: **teils**
Eine WAF kann Anfragen an den bekannten Pfad `/api/debug` blocken, sobald ihn
jemand identifiziert — ein nützliches Virtual Patching, bis der Endpunkt
entfernt ist. Sie behebt nicht die zugrunde liegende Fehlkonfiguration und kennt
andere Debug- oder Admin-Pfade, anders benannte Diagnose-Endpunkte oder ein im
Debug-Modus laufendes Framework nicht. Das Blocken einer URL ist ein Notbehelf,
keine Lösung; der Endpunkt darf gar nicht erst offen sein.

**Mit der OpenAPI-Spezifikation:** `GET /api/debug` fehlt absichtlich in der
[OpenAPI-Spezifikation](../../app/lampenladen_app/static/openapi.json). Eine WAF, die
die Spezifikation durchsetzt und undokumentierte Endpunkte blockt, stoppt diese
Anfrage möglicherweise, ohne dass jemand den Pfad vorher identifizieren muss. Das
kann diese Schätzung ändern; getestet ist es nicht.

> **Noch nicht verifiziert.** An diese Demo ist keine WAF angeschlossen. Die
> Bewertung ist eine begründete Schätzung und sollte an der tatsächlich
> eingesetzten WAF bestätigt werden.
