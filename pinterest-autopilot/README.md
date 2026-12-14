# Pinterest-Autopilot

Macht aus jedem Etsy-Produkt mehrere unterschiedliche Pinterest-Pins und verteilt sie über Wochen. Veröffentlicht wird über die **offizielle Pinterest-API v5**, ohne Bots und ohne Browser-Tricks.

**So läuft es ab:**

1. Du trägst deine Produkte in `produkte.csv` ein (Titel, Etsy-Link, Bilder, Beschreibung, Suchbegriffe).
2. `planen` erzeugt pro Produkt bis zu 6 Varianten. Jede hat einen anderen Titel, eine andere Beschreibung, ein anderes Bild und eine andere Farbe. Daraus wird ein Zeitplan in `daten/zeitplan.json`.
3. `bilder` erzeugt die Pin-Grafiken im Pinterest-Format 1000×1500. Die siehst du dir vorher an.
4. `posten` veröffentlicht nur die Pins, die gerade fällig sind. Das läuft automatisch über GitHub Actions, oder du startest es von Hand.

## Schutz vor Spam (fest eingebaut)

Pinterest straft Konten ab, die zu viel auf einmal posten. Deshalb gelten Grenzen, die sich auch über die Einstellungen nicht aushebeln lassen:

| Regel | Standard | Grenze |
|---|---|---|
| Pins pro Tag | 3 | höchstens 10 |
| Abstand zwischen zwei Pins desselben Produkts | 7 Tage | mindestens 3 Tage |
| Varianten pro Produkt | 4 | höchstens 6 |
| Pins pro automatischem Lauf | 3 | höchstens 10 |

Zusätzlich gilt: Pro Tag kommt jedes Produkt höchstens einmal dran. Die Uhrzeiten werden um ein paar Minuten verschoben, damit nicht alles auf die Minute genau erscheint. Es gibt keine identischen Kopien. Wenn die Automatik mal ein paar Tage aus war, werden verpasste Pins nicht alle auf einmal nachgeholt, das Tageslimit gilt weiter.

Der Autopilot postet nur Links zu deinen eigenen Produkten, keine Affiliate-Links.

---

## Einrichtung (einmalig, ca. 20 Minuten)

### 1. Pinterest-App anlegen

1. Du brauchst ein **Pinterest-Unternehmenskonto** (kostenlos umstellbar unter Einstellungen → Kontoverwaltung).
2. Öffne [developers.pinterest.com/apps](https://developers.pinterest.com/apps/) und klicke auf **App erstellen**. Als Zweck kannst du etwa „Eigene Produkt-Pins planen" angeben.
3. Bei **Redirect URIs** trägst du genau `http://localhost:8085/` ein.
4. Notiere dir **App-ID** und **App-Secret** (App secret key).

> **Wichtig:** Eine neue App bekommt zuerst nur *Trial access*. Damit funktioniert nur die Sandbox: Pins werden dort testweise angelegt, sind aber **nicht öffentlich**. Für echte Pins beantragst du im App-Dashboard **Standard access**. Bis die Freigabe da ist, kannst du mit `PINTEREST_API_BASE=https://api-sandbox.pinterest.com/v5` testen.

### 2. Programm lokal einrichten

Du brauchst Python 3.10 oder neuer.

```bash
cd pinterest-autopilot
pip install -r requirements.txt
cp .env.beispiel .env          # unter Windows: copy .env.beispiel .env
```

Öffne `.env` und trage `PINTEREST_APP_ID` und `PINTEREST_APP_SECRET` ein. Die Datei `.env` bleibt auf deinem Rechner und wird nie hochgeladen.

### 3. Pinterest-Konto verbinden

```bash
python -m autopilot login-link
```

Öffne den angezeigten Link und erlaube den Zugriff. Danach landet dein Browser auf einer Seite, die nicht lädt. Das ist normal. In der Adresszeile steht dann etwas wie `http://localhost:8085/?code=ABC123&state=autopilot`. Kopiere den Teil hinter `code=` bis zum `&`:

```bash
python -m autopilot login-code ABC123
```

Die Tokens landen automatisch in deiner `.env`.

### 4. Pinnwand auswählen

```bash
python -m autopilot boards
```

Kopiere die ID der Pinnwand, auf der die Pins landen sollen. Trage sie in `config.json` bei `board_id` ein, oder in der `.env` als `PINTEREST_BOARD_ID`.

### 5. Produkte eintragen

Kopiere `produkte.beispiel.csv` zu `produkte.csv` und trage deine Produkte ein (zum Beispiel mit Excel, LibreOffice oder Google Sheets, gespeichert als CSV in UTF-8):

| Spalte | Inhalt |
|---|---|
| `id` | kurzer eindeutiger Name, z. B. `wochenplaner` (optional) |
| `titel` | Produkttitel |
| `link` | Link zum Etsy-Inserat (`https://www.etsy.com/listing/...`) |
| `bilder` | eine oder mehrere Bild-URLs oder Dateipfade, getrennt mit `\|`. Am besten echte Mockups deines Produkts |
| `beschreibung` | 2 bis 4 Sätze zum Produkt |
| `keywords` | Suchbegriffe, getrennt mit Komma, z. B. `wochenplaner, planer zum ausdrucken` |

Tipp: Gib mehrere Bilder pro Produkt an, dann nutzt jede Variante ein anderes Bild.

### 6. Planen, ansehen, testen

```bash
python -m autopilot planen       # Zeitplan erstellen
python -m autopilot bilder       # Pin-Bilder nach pins/ schreiben – bitte ansehen!
python -m autopilot vorschau     # die nächsten Termine anzeigen
python -m autopilot posten --trockenlauf   # zeigt, was jetzt gepostet würde
python -m autopilot posten       # postet fällige Pins wirklich
```

Kommen neue Produkte dazu, trägst du sie in `produkte.csv` ein und rufst `planen` erneut auf. Es werden nur die neuen Pins ergänzt, bestehende Termine bleiben gleich.

---

## Automatisch posten mit GitHub Actions

Damit dein Rechner nicht laufen muss, prüft GitHub alle zwei Stunden (7 bis 21 Uhr UTC), ob Pins fällig sind.

1. Lade nach `planen` (und gern `bilder`) die Dateien hoch: `produkte.csv`, `daten/zeitplan.json` und die Bilder in `pins/`.
2. Im Repository auf GitHub: **Settings → Secrets and variables → Actions → New repository secret**. Lege diese Secrets an (Werte aus deiner `.env`):
   - `PINTEREST_APP_ID`
   - `PINTEREST_APP_SECRET`
   - `PINTEREST_REFRESH_TOKEN`
   - `PINTEREST_BOARD_ID` (falls nicht in `config.json`)
3. Im Reiter **Variables** legst du `PINTEREST_AUTOPILOT_AKTIV` mit dem Wert `true` an. Das ist der An/Aus-Schalter. Steht er nicht auf `true`, passiert nichts.
4. Unter **Actions → Pinterest-Autopilot → Run workflow** kannst du einen Trockenlauf starten und im Log sehen, was passieren würde.

Nach jedem Lauf schreibt die Automatik den aktualisierten `daten/zeitplan.json` zurück ins Repository. So siehst du jederzeit, was gepostet wurde (`status: gepostet` mit `pin_id`).

### Anmeldung erneuern

Pinterest-Zugangstokens gelten 30 Tage. Die Automatik holt sich bei jedem Lauf mit dem Refresh-Token einen frischen. Der Refresh-Token selbst läuft nach **60 Tagen** ab, und Pinterest gibt dabei neue aus. Dafür gibt es zwei Wege:

- **Bequem:** Lege einen [fein abgestimmten GitHub-Token](https://github.com/settings/personal-access-tokens/new) an. Er braucht nur Zugriff auf dieses Repository und die Berechtigung *Secrets: Read and write*. Speichere ihn als Secret `GH_SECRETS_TOKEN`. Dann aktualisiert die Automatik den Refresh-Token selbst.
- **Von Hand:** Wiederhole etwa alle 50 Tage Schritt 3 (`login-link` und `login-code`) und trage den neuen `PINTEREST_REFRESH_TOKEN` als Secret ein. Die Automatik warnt im Log, wenn das nötig wird.

---

## Einstellungen (`config.json`)

| Einstellung | Bedeutung |
|---|---|
| `sprache` | `de` oder `en` (Texte auf den Pins und in den Beschreibungen) |
| `board_id` | Pinnwand-ID |
| `startdatum` | frühester Tag für neue Pins (`"2027-01-05"`), leer = ab morgen |
| `pins_pro_tag`, `uhrzeiten`, `zeitzone` | wie viele Pins pro Tag, zu welchen Uhrzeiten |
| `varianten_pro_produkt` | wie viele verschiedene Pins pro Produkt |
| `tage_zwischen_pins_desselben_produkts` | Mindestabstand pro Produkt |
| `max_pins_pro_lauf` | Obergrenze pro Automatik-Lauf |
| `utm_parameter` | hängt `utm_source=pinterest` usw. an die Links, damit du in Etsy-Statistiken siehst, was von Pinterest kommt |
| `zufalls_minuten` | wie stark die Uhrzeiten zufällig verschoben werden |

## Häufige Fehler

- **„Kein Zugang eingerichtet"**: Die Tokens fehlen in `.env` bzw. in den GitHub-Secrets.
- **401 / Authentication failed**: Token abgelaufen, also Schritt 3 wiederholen.
- **403 bei `posten`**: Die App hat nur *Trial access*. Entweder Sandbox nutzen oder Standard access beantragen.
- **429**: Pinterest bremst. Der Rest wird beim nächsten Lauf gepostet.
- Ein Pin, der dreimal fehlschlägt, bekommt `status: fehler`. `vorschau` zeigt den Grund.

## Für Entwickler

```bash
pip install pytest
python -m pytest
```

Schriften: DM Serif Display und Nunito (SIL Open Font License, siehe `schriften/`).
