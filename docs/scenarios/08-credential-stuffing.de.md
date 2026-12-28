# Szenario 08 — A07 Authentication Failures: Credential Stuffing

*[English version](08-credential-stuffing.en.md)*

| | |
|---|---|
| OWASP | A07:2025 Authentication Failures |
| Exploit | `scenarios/08_credential_stuffing.sh` |
| Einstiegspunkt | `POST /api/login` |

## Für DevSecOps

### Technische Beschreibung
Der Login-Endpunkt nimmt E-Mail und Passwort an und gibt bei Erfolg eine Sitzung
zurück. Er hat **kein Rate-Limit, keine Kontosperre, keine Zusatzprüfung und
keine Bot-Abwehr**. Ein Angreifer mit einer anderswo geleakten Zugangsdatenliste
kann die ganze Liste in beliebigem Tempo gegen diesen Shop durchspielen. Überall
dort, wo eine Kundin ein Passwort wiederverwendet hat, wird das passende Konto
übernommen; der Angreifer erhält eine gültige Sitzung und vollen Zugriff —
Bestellhistorie, gespeicherte Adresse, Profil.

Das ist das klassische Credential-Stuffing-Muster: Der Shop selbst wurde nie
kompromittiert, und jede einzelne Anfrage ist ein normaler Login-Versuch, aber
nichts begrenzt die Zahl der Versuche oder bemerkt, dass eine Quelle tausende
Konten durchprobiert.

Eines macht der Login **gut**: Er liefert dieselbe `login_failed`-Antwort, ob die
E-Mail unbekannt oder das Passwort falsch ist, und vergleicht bei unbekannten
Nutzern gegen einen Dummy-Hash, damit auch das Timing passt. Das verhindert
Konto-Enumeration — der Angreifer kann über diesen Endpunkt nicht erfahren,
welche E-Mails registriert sind. Es fehlen allein die Anti-Automatisierungs-
Kontrollen.

### Stelle im Code
- `app/lampenladen_app/auth.py`, Route `login` — keine Drosselung, Sperre oder
  Bot-Abwehr um die Passwortprüfung.
- `app/lampenladen_app/auth.py`, `DUMMY_HASH` und die einheitliche
  `login_failed`-Antwort — die bewusst eingebaute Maßnahme gegen Enumeration.

### Exploit
```
scenarios/08_credential_stuffing.sh
```

Das Skript spielt eine fiktive „geleakte“ Zugangsdatenliste durch. Bei jedem
Treffer nutzt es das zurückgegebene Sitzungs-Cookie, um `/api/me` aufzurufen,
und gibt das übernommene Konto aus. Ein einzelner Versuch ist nur:

```
curl -s http://127.0.0.1:8080/api/login \
  -H 'Content-Type: application/json' \
  --data '{"email":"anna@example.com","password":"sonnenschein1"}'
```

Ein falscher Versuch liefert `login_failed`, ein korrekter die Nutzerin und
setzt ein Sitzungs-Cookie.

### Wie es behoben würde
Diese Demo lässt die Schwachstelle bewusst bestehen, der Code wird also nicht
geändert. Starke Authentifizierung schichtet mehrere Kontrollen:

- **Rate-Limit und Sperre** am Login, pro Konto und pro Quelladresse, mit
  exponentiellem Back-off. Hinter einer WAF muss dies auf die echte
  Client-Adresse abstellen (dieses Projekt ermittelt sie bereits und vertraut
  nie einem rohen `X-Forwarded-For`), nicht auf einen fälschbaren Header.
- **Bot-Abwehr**: eine Challenge (CAPTCHA oder Proof-of-Work), die bei
  riskanten Mustern auslöst, etwa vielen Fehlversuchen oder vielen Konten aus
  einer Quelle.
- **Mehr-Faktor-Authentifizierung**, die ein gestohlenes Passwort allein nutzlos
  macht — die wirksamste Einzelmaßnahme gegen Stuffing.
- **Prüfung auf geleakte Passwörter** bei Registrierung und Login, damit
  wiederverwendete Leak-Passwörter abgelehnt werden.
- **Erkennung und Reaktion**: Fehlversuchs- und Erfolg-nach-vielen-Fehlversuchen-
  Raten überwachen und Nutzer bei Logins von neuen Geräten benachrichtigen.

Das Anti-Enumerations-Verhalten (einheitliche Antworten, Dummy-Hash-Vergleich)
dabei beibehalten.

### Zusätzlicher Hinweis
Szenario 06 (Raten von Rabattcodes) ist dasselbe Muster fehlender Kontrollen an
einem anderen Endpunkt: unauthentifiziert, ungedrosselt, automatisierbar.
Anti-Automatisierung ist ein übergreifendes Designthema, kein Nachgedanke je
Endpunkt.

## Für CISOs

### Geschäftliche Auswirkung
Kunden verwenden Passwörter mehrfach, also kann eine bei irgendeiner fremden
Seite geleakte Liste gegen diesen Shop probiert werden. Weil nichts die
Login-Versuche begrenzt, kann ein Angreifer Millionen Kombinationen testen und
jedes Konto übernehmen, dessen Inhaber ein Passwort wiederverwendet hat. Ein
übernommenes Konto legt persönliche Daten und Bestellhistorie offen, ermöglicht
betrügerische Bestellungen und Guthabendiebstahl und beschädigt das Vertrauen,
obwohl der Shop selbst nie „gehackt“ wurde. Credential Stuffing ist heute einer
der häufigsten Angriffe auf Verbraucherseiten.

### Erforderliche Maßnahmen
- Rate-Limit, Sperre und Bot-Erkennung bei der Authentifizierung.
- Mehr-Faktor-Authentifizierung, besonders für Admin- und hochwertige Konten.
- Abgleich gegen bekannte geleakte Passwörter.
- Monitoring und Nutzerbenachrichtigung bei verdächtigen Logins.

### Abdeckung durch WAF / Bot-Schutz — Schätzung: **teils**
Dies ist ein Hauptanwendungsfall für Bot-Management, und ein gutes WAF-/Bot-
Produkt senkt das Risiko spürbar: Es kann Logins drosseln, Automation
fingerprinten und verdächtige Quellen herausfordern und macht aus einem
schnellen Massen-Replay einen langsamen, teuren. Es ist aber keine vollständige
Behebung. Ein geduldiger, langsamer, über viele Privat-IPs und realistische
Clients verteilter Angriff bleibt unter den Schwellen, und am Edge hilft nichts
mehr, sobald ein korrektes Passwort probiert wird — nur
Mehr-Faktor-Authentifizierung schlägt eine gültige gestohlene Zugangsdatei. Bot-
Schutz ist eine starke Schicht vor MFA und Leak-Passwort-Prüfung, kein Ersatz
dafür.

> **Noch nicht verifiziert.** An diese Demo ist keine WAF angeschlossen. Die
> Bewertung ist eine begründete Schätzung und sollte an der tatsächlich
> eingesetzten WAF bestätigt werden.
