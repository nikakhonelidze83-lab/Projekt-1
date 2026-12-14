# Einrichtung: Brevo, Pinterest und Wochenbericht

Alles läuft über GitHub. Du brauchst **kein Python** auf deinem Rechner.
Zugangsdaten trägst du immer als **Secret** ein, nie in eine Datei und nie in den Chat:
GitHub → dieses Repository → **Settings → Secrets and variables → Actions → New repository secret**.

Ein Workflow startest du so: Reiter **Actions** → links den Namen anklicken → **Run workflow**.

---

## 0. Einmal vorab: Repository privat stellen und GitHub-Schlüssel anlegen

1. **Privat stellen:** Settings → General → ganz unten *Danger Zone* → **Change visibility → Private**.
   Der Wochenbericht enthält deine Umsätze und läuft deshalb nur in einem privaten Repository.
2. **GitHub-Schlüssel** (damit die Automatik ihre Zugänge selbst erneuern kann):
   [Neuen Token anlegen](https://github.com/settings/personal-access-tokens/new) →
   *Repository access: Only select repositories* → dieses Repository →
   *Permissions → Secrets: Read and write* → **Generate token**.
   Den Token als Secret **`GH_SECRETS_TOKEN`** speichern.

---

## 1. Brevo (Newsletter), ca. 30 Minuten

1. Auf [brevo.com](https://www.brevo.com) kostenlos registrieren.
2. **Absender bestätigen:** Einstellungen → *Absender, Domains & dedizierte IPs* → Absender hinzufügen.
3. **API-Schlüssel:** Einstellungen → *SMTP & API* → *API-Schlüssel erstellen*.
4. In GitHub zwei Secrets anlegen:
   - `BREVO_API_KEY` = der Schlüssel (beginnt mit `xkeysib-`)
   - `ABSENDER_EMAIL` = die bestätigte Absender-Adresse
5. Texte in `newsletter-funnel/mails/einstellungen.json` anpassen (Shop, Rabattcode, Impressum).
6. Actions → **Brevo – Willkommens-Mails hochladen** → Run workflow.
   Das legt nur die 5 Vorlagen in Brevo an. **Es wird keine Mail verschickt.**
7. Liste, Anmeldeformular, Anmeldeseite und Automatisierung: siehe `newsletter-funnel/README.md`, Schritte 2 bis 7.
   Die Automatisierung schaltest du selbst in Brevo ein, erst dann gehen Mails raus.

---

## 2. Pinterest, ca. 20 Minuten (plus Wartezeit auf Freigabe)

1. Pinterest-Konto auf **Unternehmenskonto** umstellen (Einstellungen → Kontoverwaltung, kostenlos).
2. [developers.pinterest.com/apps](https://developers.pinterest.com/apps/) → **App erstellen**.
   Redirect URI genau: `http://localhost:8085/`
3. **Standard access** beantragen (im App-Dashboard). Vorher sind Pins nur im Test-Modus und nicht öffentlich.
4. Secrets anlegen: `PINTEREST_APP_ID` und `PINTEREST_APP_SECRET`.
5. Diesen Link öffnen (vorher `DEINE_APP_ID` ersetzen) und den Zugriff erlauben:
   ```
   https://www.pinterest.com/oauth/?client_id=DEINE_APP_ID&redirect_uri=http%3A%2F%2Flocalhost%3A8085%2F&response_type=code&scope=boards%3Aread%2Cpins%3Aread%2Cpins%3Awrite&state=autopilot
   ```
   Danach lädt eine leere Seite, das ist normal. In der Adresszeile steht `...?code=ABC123&state=...`.
   Kopiere den Teil hinter `code=` bis zum `&`. Er gilt nur ein paar Minuten.
6. Actions → **Pinterest – Konto verbinden** → Run workflow → Code einfügen.
   Im Protokoll stehen danach deine Pinnwände mit ID.
7. Die ID der gewünschten Pinnwand als Secret `PINTEREST_BOARD_ID` speichern.
8. Produkte eintragen und Pins planen: siehe `pinterest-autopilot/README.md`.
9. **Erst wenn du die Pin-Bilder angesehen hast:** Settings → Secrets and variables → Actions →
   Reiter *Variables* → `PINTEREST_AUTOPILOT_AKTIV` = `true`. Das ist der An/Aus-Schalter.

---

## 3. Etsy-Wochenbericht, jeden Montag automatisch

Läuft jeden **Montag um 7 Uhr** (im Sommer 8 Uhr, deutsche Zeit). Er liest nur, er ändert nichts im Shop.

1. Repository muss privat sein (Schritt 0).
2. Secrets anlegen: `ETSY_KEYSTRING`, `ETSY_SHARED_SECRET`, `ETSY_REFRESH_TOKEN`
   (Keystring und Shared Secret aus deiner Etsy-App; den Refresh-Token zeigt dir die Etsy-Einrichtung, Rechte mindestens `transactions_r listings_r shops_r`).
3. Zum Testen: Actions → **Etsy – Wochenbericht** → Run workflow.

Der Bericht kommt als **Issue** (Reiter *Issues*), GitHub schickt dir dazu eine Mail.
Alle Berichte liegen zusätzlich im Zweig `berichte`. Ab dem zweiten Montag stimmen die Aufrufe pro Woche.
Den Etsy-Zugang erneuert die Automatik selbst, solange `GH_SECRETS_TOKEN` gesetzt ist.

---

## Übersicht aller Secrets

| Secret | Wofür |
|---|---|
| `GH_SECRETS_TOKEN` | Automatik erneuert Pinterest- und Etsy-Zugang selbst |
| `BREVO_API_KEY`, `ABSENDER_EMAIL` | Mails zu Brevo hochladen |
| `PINTEREST_APP_ID`, `PINTEREST_APP_SECRET` | Pinterest-App |
| `PINTEREST_REFRESH_TOKEN` | wird von „Pinterest – Konto verbinden“ selbst angelegt |
| `PINTEREST_BOARD_ID` | Pinnwand für die Pins |
| `ETSY_KEYSTRING`, `ETSY_SHARED_SECRET`, `ETSY_REFRESH_TOKEN` | Wochenbericht |
