# Newsletter-Funnel: Gratis-Vorlage gegen E-Mail

So funktioniert der Ablauf:

1. Jemand landet auf deiner **Anmeldeseite** (Link aus Instagram-Bio, Pinterest-Pin usw.).
2. Er trägt seine E-Mail ein und bekommt eine **Bestätigungs-Mail** (Double-Opt-in, Pflicht in Deutschland).
3. Nach dem Klick auf den Bestätigungslink landet er auf der **Danke-Seite mit Download**.
4. Danach schickt Brevo automatisch eine **Mail-Serie mit 5 E-Mails** über 9 Tage: Vorlage, Tipps, Bestseller, Rabattcode, Erinnerung.

```
newsletter-funnel/
├── seite/                 Anmeldeseite (statisches HTML, kein Server nötig)
│   ├── config.js          ← HIER trägst du deine Links und Texte ein
│   ├── index.html         Anmeldeseite mit Brevo-Formular
│   ├── bestaetigt.html    Danke-Seite mit Download (nach Bestätigung)
│   ├── impressum.html     Vorlage, bitte ausfüllen
│   └── datenschutz.html   Vorlage, bitte ausfüllen
├── mails/                 Die 5 Willkommens-Mails + einstellungen.json
├── skripte/
│   └── mails_zu_brevo.py  Lädt die Mails als Vorlagen zu Brevo hoch
└── .env.beispiel          Vorlage für deinen API-Schlüssel (echte .env nie hochladen)
```

---

## Warum Brevo?

| | **Brevo (gewählt)** | MailerLite |
|---|---|---|
| Firmensitz / Server | Frankreich, EU | Litauen, EU |
| Kontakte gratis | 100.000 | nur 250 |
| Mails gratis | 300 pro Tag | 2.500 pro Monat |
| Automatisierung gratis | ja, bis 2.000 Kontakte | ja, max. 3 |
| Double-Opt-in | ja | ja |

Brevo ist ein EU-Anbieter, also einfacher für die DSGVO. Der Gratis-Tarif reicht lange, und Automatisierungen sind dabei. MailerLite hat im Juni 2026 den Gratis-Tarif auf 250 Abonnenten gesenkt, das ist schnell voll.

Grenzen bei Brevo gratis: 300 Mails pro Tag, das Logo „Sent with Brevo“ in jeder Mail, und **keine eigenen Landingpages**. Deshalb liegt die Anmeldeseite hier im Repo. Wenn du über 2.000 Leute in der Mail-Serie hast, lohnt sich der Starter-Tarif.

Quellen: [Brevo Gratis-Tarif](https://help.brevo.com/hc/en-us/articles/208580669), [MailerLite Gratis-Tarif 2026](https://www.mailerlite.com/help/free-plan-update-faq) (Stand Dezember 2026).

---

## Einrichtung Schritt für Schritt (ca. 1–2 Stunden)

### Schritt 1: Brevo-Konto anlegen
1. Auf [brevo.com](https://www.brevo.com) kostenlos registrieren (Tarif „Free“).
2. **Absender bestätigen:** *Einstellungen → Absender, Domains & dedizierte IPs → Absender hinzufügen.*
   - Am besten eine Adresse mit **eigener Domain** (z. B. `hallo@deinshop.de`) und die Domain dort authentifizieren. Mit `@gmail.com` als Absender landen Mails oft im Spam.
3. **Auftragsverarbeitung (AVV):** Brevo stellt sie in den Einstellungen unter Datenschutz/Rechtliches bereit. Einmal ansehen und speichern, das brauchst du für die DSGVO.

### Schritt 2: Liste anlegen
*Kontakte → Listen → Liste erstellen*, Name z. B. **„Newsletter Gratis-Vorlage“**.

### Schritt 3: Anmeldeformular mit Double-Opt-in
*Kontakte → Formulare → Anmeldeformular erstellen.*

1. **Felder:** E-Mail (Pflicht), Vorname (freiwillig). Mehr nicht, jedes Feld kostet Anmeldungen.
   - Hinweis: Das Vornamen-Feld heißt in Brevo meist `FIRSTNAME`. Falls es bei dir `VORNAME` heißt, ersetze in den Mails `contact.FIRSTNAME` durch `contact.VORNAME`.
2. **Einwilligungstext** (unter dem Feld) z. B.:
   > Ich möchte die Gratis-Vorlage und den Newsletter mit Tipps, neuen Produkten und Angeboten erhalten. Abmeldung jederzeit möglich. Hinweise in der Datenschutzerklärung.
3. **Bestätigung:** „Double-Opt-in-Bestätigung“ wählen, die deutsche Standard-Vorlage von Brevo passt.
   - **Weiterleitung nach Bestätigung:** `https://DEINE-SEITE/bestaetigt.html`
   - **Liste:** „Newsletter Gratis-Vorlage“
4. **Erfolgsmeldung** (erscheint direkt im Formular): „Fast geschafft! Schau in dein Postfach und bestätige deine Anmeldung.“
5. Gestaltung: weißer Hintergrund, Knopffarbe `#b5651d`, dann passt es zur Seite.
6. Speichern → **Teilen → Link kopieren** (sieht aus wie `https://xxxx.sibforms.com/serve/...`).
7. Den Link in `seite/config.js` bei `brevoFormularLink` eintragen.

### Schritt 4: Seite anpassen und online stellen
1. In `seite/config.js` alles ausfüllen: Markenname, Texte, Shop-Link, Download-Link der Vorlage.
   - Den Download-Link bekommst du z. B. über Google Drive: Datei → Teilen → „Jeder mit dem Link“ → Link kopieren.
2. Ein Vorschaubild der Vorlage als `seite/vorschau.png` speichern (z. B. ein Mockup, ca. 1200 × 900 px).
3. `impressum.html` und `datenschutz.html` ausfüllen (alles in [eckigen Klammern]). Die Datenschutzerklärung am besten mit einem Generator wie [datenschutz-generator.de](https://datenschutz-generator.de) erstellen und den Newsletter-Teil übernehmen.
4. Online stellen, am einfachsten kostenlos mit **Netlify Drop**: [app.netlify.com/drop](https://app.netlify.com/drop) öffnen und den Ordner `seite` hineinziehen. Fertig, du bekommst eine Adresse.
   - Alternative: GitHub Pages (bei privaten Repos nur mit GitHub-Bezahltarif) oder Cloudflare Pages.
5. Die fertige Adresse in Brevo bei der Weiterleitung (Schritt 3.3) eintragen, falls noch nicht geschehen.

### Schritt 5: Mail-Serie hochladen und Automatisierung bauen

**a) Texte anpassen**
- In `mails/einstellungen.json` deine Daten eintragen (Shop, Bestseller, Rabattcode, Impressumszeile).
- In `mails/02-tipps-und-geschichte.html` 2–3 Sätze über dich schreiben (Stelle ist markiert).

**b) Vorschau ansehen** (im Ordner `newsletter-funnel`):
```bash
python3 skripte/mails_zu_brevo.py --vorschau
```
Die fertigen Mails liegen dann in `vorschau/` und lassen sich im Browser öffnen.

**c) Hochladen**
1. In Brevo: *Einstellungen → SMTP & API → API-Schlüssel erstellen.*
2. `.env.beispiel` kopieren und in `.env` umbenennen, Schlüssel und Absender-Adresse eintragen.
   **Die `.env` niemals auf GitHub hochladen** (sie steht schon in `.gitignore`).
3. Ausführen:
   ```bash
   python3 skripte/mails_zu_brevo.py --hochladen
   ```
   Die 5 Vorlagen heißen in Brevo dann „Funnel – 01-willkommen“ usw. Bei Änderungen einfach nochmal ausführen, vorhandene Vorlagen werden aktualisiert.

**d) Automatisierung in Brevo**
*Automatisierungen → Automatisierung erstellen → „Willkommensnachricht“ oder leer starten.*

| Schritt | Einstellung |
|---|---|
| Auslöser | Kontakt wird zur Liste „Newsletter Gratis-Vorlage“ hinzugefügt |
| 1 | E-Mail senden: **Funnel – 01-willkommen** |
| 2 | Warten: 2 Tage |
| 3 | E-Mail senden: **Funnel – 02-tipps-und-geschichte** |
| 4 | Warten: 2 Tage |
| 5 | E-Mail senden: **Funnel – 03-bestseller** |
| 6 | Warten: 3 Tage |
| 7 | E-Mail senden: **Funnel – 04-rabatt** |
| 8 | Warten: 2 Tage |
| 9 | E-Mail senden: **Funnel – 05-rabatt-erinnerung** |

Aktivieren. Weil der Kontakt erst nach dem Bestätigungsklick in die Liste kommt, startet die Serie erst nach dem Double-Opt-in.

### Schritt 6: Rabattcode bei Etsy anlegen
*Etsy Shop-Manager → Marketing → Rabatte und Coupons → Coupon erstellen.*
Code genau so wie in `einstellungen.json` (z. B. `NEWSLETTER15`), Prozent passend. Ohne diesen Schritt funktioniert Mail 4 nicht.

### Schritt 7: Testen
1. Mit einer eigenen zweiten E-Mail-Adresse anmelden.
2. Prüfen: Bestätigungs-Mail kommt → Link führt zu `bestaetigt.html` → Download geht → Willkommens-Mail kommt.
3. In Brevo unter *Kontakte* prüfen, ob die Adresse in der Liste ist.

---

## Rechtliches (Deutschland), kurze Checkliste

Keine Rechtsberatung, aber das sollte erfüllt sein:

- [x] **Double-Opt-in** (über Brevo, Bestätigung wird mit Zeit und IP gespeichert)
- [x] **Transparenz:** Auf der Seite steht klar, dass es zur Vorlage einen Newsletter mit Angeboten gibt
- [x] **Abmeldelink** in jeder Mail (`{{ unsubscribe }}` im Fußbereich)
- [x] **Impressum** im Fuß jeder Mail und auf der Seite
- [ ] Impressum und Datenschutzerklärung **ausgefüllt** und online
- [ ] **AVV** mit Brevo abgeschlossen
- [ ] **Keine Etsy-Käufer importieren:** E-Mail-Adressen aus Etsy-Bestellungen dürfen nicht einfach in den Newsletter

## Wo du den Link bewirbst

- **Instagram:** Link in der Bio, Story mit Link-Sticker, Beitrag „Kommentiere VORLAGE“
- **Pinterest:** Eigene Pins für die Gratis-Vorlage, die auf die Anmeldeseite führen
- **In deinen Produkten:** eine Danke-Seite im PDF mit Hinweis auf die Gratis-Vorlage (vorher Etsys aktuelle Regeln prüfen)

## Kosten

Alles kostenlos: Brevo Free, Netlify Free. Erst ab mehr als 2.000 Leuten in der Automatisierung oder mehr als 300 Mails am Tag brauchst du einen Brevo-Bezahltarif.
