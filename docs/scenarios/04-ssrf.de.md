# Szenario 04 — A01 Broken Access Control: SSRF in „Bild per URL importieren“

*[English version](04-ssrf.en.md)*

| | |
|---|---|
| OWASP | A01:2025 Broken Access Control (Server-Side Request Forgery) |
| Exploit | `scenarios/04_ssrf.sh` |
| Einstiegspunkt | `POST /api/admin/products/<id>/image` (Feld `url`) |

## Für DevSecOps

### Technische Beschreibung
Die Admin-Funktion „Produktbild per URL importieren“ ruft die angegebene URL ab
und speichert die Antwort als Produktbild. Sie schränkt das Ziel nicht ein: keine
Allow-Liste von Hosts, keine Block-Liste interner Adressen und keine Prüfung, ob
das Ergebnis wirklich ein Bild ist. Der Server fragt also jede erreichbare
Adresse ab, und die Antwort — was auch immer es ist — wird über
`/api/images/<id>` zurückgeliefert. Das ist Server-Side Request Forgery (SSRF):
Der Angreifer nutzt den Server als Proxy in Bereiche, die er selbst nicht
erreicht.

In dieser Demo ist das Servernetz abgeschottet (siehe Sicherheitsregeln des
Projekts), das einzige intern Erreichbare ist der Mock-Inventardienst. Zeigt man
den Importer auf `http://mock-internal/`, kommen dessen (erfundene)
Zugangsdaten zurück, lesbar über die Produktbild-URL. In einem echten Netz
erreichte dieselbe Lücke interne Admin-Oberflächen, Datenbanken,
Cloud-Metadaten-Endpunkte (etwa `http://169.254.169.254/`) und andere Dienste
hinter der Firewall.

Weiterleitungen werden verfolgt; eine erlaubt wirkende URL, die auf eine interne
Adresse weiterleitet, funktionierte also ebenfalls — ein Grund, warum reine
Host-Prüfungen schwer korrekt umzusetzen sind.

### Stelle im Code
- `app/lampenladen_app/admin.py`, `fetch_image()` — öffnet die angegebene URL
  ohne Zielprüfung und gibt Body und gemeldeten Content-Type zurück.
- `app/lampenladen_app/catalog.py`, Route `/api/images/<id>` — liefert die
  gespeicherten Bytes zurück, worüber der Angreifer die SSRF-Antwort liest.

### Exploit
```
scenarios/04_ssrf.sh
```

Das Skript meldet sich als Admin an, importiert
`http://mock-internal/internal/metadata` als Produktbild, ruft dann diese
Bild-URL ab und gibt die erfundenen Geheimnisse des internen Dienstes aus.
Anschließend zeigt es, dass dieselbe Funktion gegen Cloud-Metadaten, eine
Internetadresse und den Host scheitert, weil das Containernetz sie blockt.

Eine einzige Anfrage als angemeldeter Admin:

```
curl -b cookies.txt -X POST http://127.0.0.1:8080/api/admin/products/3/image \
  -H 'Content-Type: application/json' --data '{"url":"http://mock-internal/"}'
```

### Wie es behoben würde
Diese Demo lässt die Schwachstelle bewusst bestehen, der Code wird also nicht
geändert. Die Behebung hat mehrere Schichten, entscheidend ist die Anwendung:

- Den Host auflösen und die aufgelöste IP gegen eine Sperrliste aus privaten,
  Loopback-, Link-local- und Metadaten-Bereichen prüfen, dann genau diese IP
  verbinden; nicht erneut auflösen (sonst DNS-Rebinding). Eine strikte
  Allow-Liste von Lieferanten-Hosts ist besser als eine Sperrliste.
- Weiterleitungen nicht folgen oder die Prüfungen auf jeden Redirect-Schritt
  erneut anwenden.
- Verlangen, dass die Antwort ein Bild ist (Content-Type und Magic Bytes), und
  die Größe begrenzen; nie einen beliebig abgerufenen Body an Nutzer ausliefern.
- Die Anfrage über einen Egress-Proxy schicken, der nur erlaubte Hosts
  erreicht, als zusätzliche Schicht.

Die Netzwerk-Kontrollen dieser Demo — die App vom Host, dem LAN, den Metadaten
und dem Internet abzuschotten — sind der Grund, warum der Schaden hier auf einen
Mock-Dienst begrenzt ist statt auf das ganze Netz. Sie sind eine Abschwächung,
keine Behebung: Die Anwendung muss das Ziel dennoch prüfen.

## Für CISOs

### Geschäftliche Auswirkung
Eine Funktion, die nur ein Bild von einem Lieferanten kopieren soll, lässt sich
in einen Weg ins interne Netz verwandeln. Der Server ruft Adressen im Auftrag
des Angreifers ab und gibt zurück, was er findet; so kann ein Angreifer interne
Systeme — Admin-Werkzeuge, Datenbanken, Cloud-Metadaten mit Zugangsschlüsseln —
erkunden und auslesen, die sonst unerreichbar sind. SSRF ist ein häufiger erster
Schritt großer Cloud-Angriffe. Hier bleibt der Schaden durch strikte
Netzwerkisolation auf einen Mock-Dienst begrenzt, was zeigt, warum diese
Isolation wichtig ist.

### Erforderliche Maßnahmen
- Das Ziel jeder serverseitigen Anfrage prüfen und einschränken; eine
  Allow-Liste bekannter Lieferanten bevorzugen.
- Egress-Filterung, damit Anwendungsserver nur das Nötige erreichen.
- Keine direkte Route von Anwendungsservern zu Cloud-Metadaten-Endpunkten.
- Protokollierung und Alarmierung bei ausgehenden Anfragen an interne oder
  ungewöhnliche Adressen.

### Abdeckung durch WAF / Bot-Schutz — Schätzung: **teils**
Die Ziel-URL steht im Request-Body, eine WAF kann sie also prüfen und
offensichtliche SSRF-Payloads blocken: wörtliche Metadaten-IPs
(`169.254.169.254`), `localhost` und private Adressbereiche. Das stoppt die
einfachen Fälle. Nicht gestoppt werden Anfragen an intern über Namen adressierte
Dienste (wie in dieser Demo), URLs, die nach der Prüfung auf eine interne
Adresse weiterleiten, sowie Kodierungen und DNS-Tricks, die das echte Ziel
verbergen. Eine WAF ist ein nützlicher Filter vor dieser Lücke, ersetzt aber
nicht die Zielprüfung in der Anwendung.

> **Noch nicht verifiziert.** An diese Demo ist keine WAF angeschlossen. Die
> Bewertung ist eine begründete Schätzung und sollte an der tatsächlich
> eingesetzten WAF bestätigt werden.
