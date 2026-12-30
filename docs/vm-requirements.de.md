# Anforderungen an die VM

*[English version](vm-requirements.en.md)*

| | Minimum | Empfohlen |
|---|---|---|
| Zweck | Shop und Szenarien ausführen | Zusätzlich bequem bauen und die komplette Testsuite ausführen |
| vCPUs | 2 | 4 |
| Arbeitsspeicher | 2 GB | 4 GB |
| Festplatte | 15 GB | 25 GB |

Die Größen gelten für die gesamte VM einschließlich Ubuntu Server. Sie enthalten
eine Reserve gegenüber den unten genannten Messwerten. **Das Minimum wurde nicht
auf einer VM genau dieser Größe getestet.**

## So wurde gemessen

Gemessen wurde im Dezember 2026 auf einer VM mit 4 vCPUs, 9 GB Arbeitsspeicher,
einer 2 GB großen Auslagerungsdatei und einer 30-GB-Festplatte unter
Ubuntu 26.04.1.

- **Belegter Arbeitsspeicher** ist der gesamte Arbeitsspeicher der VM abzüglich
  des verfügbaren, viermal pro Sekunde ausgelesen. Die Auslagerungsdatei wurde
  nicht benutzt.
- **CPU** ist die durchschnittliche Auslastung aller 4 vCPUs.
- **Arbeitsspeicher je Container** stammt aus den Zählern des Kernels für jeden
  Container, ohne Dateicache, der freigegeben werden kann.
- Die Angriffsskripte liefen auf derselben VM, ihre Last ist also enthalten.
  Ebenso etwa 0,2 GB Arbeitsspeicher für ein Entwicklungswerkzeug, das nicht zum
  Shop gehört.
- Szenario 06 wurde zweimal gemessen, alles andere einmal.
- Die Basis-Images lagen bereits auf der VM. Ihr Herunterladen und Entpacken
  sowie der Lauf von `setup-host.sh` wurden nicht gemessen.

## Arbeitsspeicher und CPU

| Phase | Spitze belegter Arbeitsspeicher | CPU im Mittel | Dauer |
|---|---|---|---|
| Keine Container | 0,7 GB | 2 % | – |
| Shop im Leerlauf | 0,8 GB | 2 % | – |
| Szenario 06 | 0,9 GB | 52 bis 61 % | 18 bis 40 Sekunden |
| Szenario 08, Skript mit 10 Anmeldungen | 0,9 GB | 24 % | 1 Sekunde |
| Szenario 08, vollständige Postman-Liste mit 384 Anmeldungen, 8 parallel | 1,1 GB | 99 % | 16 Sekunden |
| Bauen der Images ohne Cache | 0,9 GB | 28 % | 5 Sekunden |
| Komplette Testsuite, bis zu 4 Testdateien parallel | 1,6 GB | 67 % | 58 Sekunden |

Mit 2 vCPUs dauern die Szenarien 06 und 08 voraussichtlich länger.

## Arbeitsspeicher je Container

`compose.yaml` setzt für jeden Container eine Obergrenze für den Arbeitsspeicher.
Zusammen dürfen sie bis zu 1 GB belegen.

| Container | Obergrenze | Leerlauf | Höchster Messwert |
|---|---|---|---|
| `gateway` | 256 MB | 11 MB | 19 MB (Szenario 06) |
| `app` | 512 MB | 77 MB | 319 MB (Szenario 08, vollständige Liste) |
| `mock-internal` | 256 MB | 32 MB | 32 MB |

Der Container `app` braucht bei Anmeldungen am meisten Arbeitsspeicher, weil jede
Passwortprüfung etwa 32 MB belegt.

## Festplatte

| Bestandteil | Größe |
|---|---|
| Ubuntu und installierte Pakete | etwa 3,4 GB |
| Auslagerungsdatei | 2 GB |
| Docker-Images | 0,3 GB |
| Docker-Build-Cache | 0,1 GB |
| Datenbank-Volume | unter 0,1 MB |
| Dieses Repository samt Verlauf | etwa 4 MB |
| **Insgesamt belegt auf dem Root-Dateisystem** | **6,1 GB** |

Die Summe enthält auch Dateien im Home-Verzeichnis des Benutzers, die nicht zum
Shop gehören. Eine separate, 2 GB große Partition für `/boot` kommt hinzu.
