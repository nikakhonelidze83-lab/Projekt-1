# Insta-Autopilot

Veröffentlicht geplante Reels, Bilder, Karussells und Storys für **Pfotenliebe** und **Obst Geschichten** automatisch zur geplanten Zeit. Er nutzt die **offizielle Instagram-API** (Instagram-Login, `graph.instagram.com`), ohne Bots, ohne Browser-Tricks und ohne dein Passwort.

Er ist nach dem Vorbild des Pinterest-Autopiloten gebaut: Du pflegst einen Plan, GitHub Actions postet jede Stunde, was fällig ist.

**So läuft es ab:**

1. Du lädst Video oder Bild in `medien/pfotenliebe/` oder `medien/obst/` hoch.
2. Du trägst den Beitrag in `beitraege.csv` ein (Konto, Datum, Uhrzeit, Typ, Datei, Text, Hashtags).
3. `pruefen` zeigt dir Fehler vorher an, etwa ein PNG statt JPG, einen zu langen Text oder eine fehlende Datei.
4. GitHub Actions postet jede Stunde, was fällig ist, und merkt sich in `daten/status.json`, was schon draußen ist.

## Schutz eingebaut

| Regel | Standard | Grenze |
|---|---|---|
| Beiträge pro Konto und Tag | 2 | höchstens 5 |
| Abstand zwischen zwei Beiträgen eines Kontos | 4 Std. | mindestens 1 Std. |
| Beiträge pro Lauf | 2 | höchstens 5 |
| Verspätete Beiträge nachholen | bis 12 Std. | höchstens 48 Std. |

- Beide Konten stehen am Anfang auf **aus** (`"aktiv": false`). Schalte ein Konto erst ein, wenn Metricool oder vidIQ dafür nichts mehr einplant, sonst erscheinen Beiträge doppelt.
- Was länger als 12 Stunden überfällig ist, wird nicht nachgeholt, sondern als „verpasst“ markiert. So kommen nach einer Pause keine Weihnachtsposts im Januar.
- Kein Beitrag erscheint zweimal. Wenn du nur den Text änderst, bleibt es derselbe Beitrag.
- Bei **Obst Geschichten** setzt der Autopilot automatisch das **KI-Label** von Instagram (`"ki_generiert": true`). Instagram verlangt diese Kennzeichnung für realistische KI-Inhalte.

---

## Einrichtung (einmalig, ca. 30 Minuten)

### 1. Beide Konten auf „Professionell“ umstellen

In der Instagram-App: Einstellungen → Kontotyp und Tools → **Zu professionellem Konto wechseln** (Creator oder Unternehmen). Das ist kostenlos. Eine Facebook-Seite brauchst du nicht.

### 2. Meta-App anlegen

1. Öffne [developers.facebook.com/apps](https://developers.facebook.com/apps) und melde dich mit deinem Facebook-Konto an. Beim ersten Mal registrierst du dich als Entwicklerin, das ist kostenlos.
2. Klicke auf **App erstellen**. Wähle als Anwendungsfall **Nachrichten und Inhalte auf Instagram verwalten** (englisch: *Manage messaging & content on Instagram*). Als Name passt zum Beispiel „Nika Insta-Autopilot“.
3. Öffne in der App **API-Einrichtung mit Instagram-Login**.

Für deine eigenen Konten musst du die App **nicht** von Meta prüfen lassen. Sie bleibt im Entwicklungsmodus, und das reicht für Konten, die du selbst hinzufügst.

### 3. Token für jedes Konto erzeugen

1. Unter **Zugriffstokens generieren** klickst du auf **Konto hinzufügen** und meldest dich mit **Pfotenliebe** an. Erlaube den Zugriff auf Inhalte und Veröffentlichen.
2. Neben dem Konto stehen jetzt eine **ID** und ein Knopf **Token generieren**. Kopiere beides.
3. Wiederhole das mit **Obst Geschichten**.

Der Token ist 60 Tage gültig und wird automatisch verlängert (Schritt 6).

### 4. Videos öffentlich erreichbar machen (GitHub Pages)

Instagram holt sich jede Datei selbst von einer öffentlichen Adresse. Am einfachsten geht das mit GitHub Pages, denn dieses Repository ist ohnehin öffentlich:

Repository → **Settings** → **Pages** → bei *Source* **Deploy from a branch**, Branch **main**, Ordner **/ (root)** → **Save**.

Danach ist zum Beispiel `medien/obst/folge-12.mp4` unter `https://nikakhonelidze83-lab.github.io/Projekt-1/insta-autopilot/medien/obst/folge-12.mp4` erreichbar. Diese Adresse steht schon in `config.json` (`medien_basis_url`).

> Alles in `medien/` ist öffentlich sichtbar. Lade dort nur hoch, was ohnehin gepostet wird.
> Über die GitHub-Webseite kannst du Dateien bis 25 MB hochladen. Ein Reel von 30 Sekunden in 1080p ist meist kleiner. Sonst hilft „Exportieren in 720p“ in CapCut.

Du kannst in der Spalte `medien` statt eines Dateinamens auch eine eigene https-Adresse eintragen, etwa von Cloudinary oder Dropbox.

### 5. Secrets in GitHub eintragen

Repository → **Settings** → **Secrets and variables** → **Actions**:

| Art | Name | Wert |
|---|---|---|
| Secret | `IG_PFOTENLIEBE_TOKEN` | Token von Pfotenliebe |
| Secret | `IG_PFOTENLIEBE_USER_ID` | ID von Pfotenliebe |
| Secret | `IG_OBST_TOKEN` | Token von Obst Geschichten |
| Secret | `IG_OBST_USER_ID` | ID von Obst Geschichten |
| Variable | `INSTA_AUTOPILOT_AKTIV` | `true` |

### 6. Tokens automatisch verlängern

Der Lauf **Insta-Tokens verlängern** erneuert die Tokens am 1. und 15. jedes Monats. Damit er sie speichern kann, braucht er einen eigenen Schlüssel:

1. [github.com/settings/personal-access-tokens/new](https://github.com/settings/personal-access-tokens/new) → *Fine-grained token*, nur für das Repository **Projekt-1**, Berechtigung **Secrets: Read and write**.
2. Diesen Schlüssel als Secret `GH_SECRETS_TOKEN` eintragen.

Ohne diesen Schlüssel erzeugst du die Tokens alle 50 Tage neu (Schritt 3) und trägst sie wieder ein.

### 7. Testen und einschalten

1. Repository → **Actions** → **Insta-Autopilot** → **Run workflow**, mit Haken bei *Trockenlauf*. Dann siehst du, was gepostet würde, ohne dass etwas passiert.
2. Stelle in `config.json` das Konto auf `"aktiv": true`. Ab dann postet der Autopilot jede Stunde, was fällig ist.

---

## Der Plan: `beitraege.csv`

Kopiere `beitraege.beispiel.csv` zu `beitraege.csv`. Du kannst die Datei mit Excel, LibreOffice oder Google Sheets bearbeiten (als CSV in UTF-8 speichern; Semikolon oder Komma gehen beide).

| Spalte | Inhalt |
|---|---|
| `konto` | `pfotenliebe` oder `obst` |
| `datum` | z. B. `2026-12-24` |
| `uhrzeit` | z. B. `18:30` (deutsche Zeit) |
| `typ` | `reel`, `bild`, `karussell` oder `story` |
| `medien` | Datei in `medien/`, z. B. `obst/folge-12.mp4`. Beim Karussell mehrere mit `\|` trennen (2 bis 20) |
| `caption` | Text des Beitrags. `\n` macht einen Zeilenumbruch |
| `hashtags` | z. B. `#chihuahua #hundeliebe` (zusammen mit dem Text höchstens 2200 Zeichen und 30 Hashtags) |
| `cover` | optional: Titelbild fürs Reel (JPG) |
| `alt_text` | optional: Bildbeschreibung für Bilder |
| `ki_generiert` | optional: `ja` oder `nein`, überschreibt die Einstellung des Kontos |

**Formate:** Bilder nur als **JPG** (Instagram nimmt über die API kein PNG). Videos als **MP4** oder MOV, für Reels im Hochformat 9:16. Storys haben über die API keinen Text.

## Befehle (lokal)

Du brauchst Python 3.10 oder neuer. Weitere Pakete sind nicht nötig.

```bash
cd insta-autopilot
cp .env.beispiel .env          # unter Windows: copy .env.beispiel .env  – dann Tokens eintragen
python -m instapilot pruefen   # Plan auf Fehler prüfen
python -m instapilot vorschau  # die nächsten Beiträge anzeigen
python -m instapilot konto     # Zugang und Tageskontingent beider Konten prüfen
python -m instapilot posten --trockenlauf
python -m instapilot posten    # fällige Beiträge jetzt posten
```

## Wenn etwas schiefgeht

| Meldung | Lösung |
|---|---|
| `Meta konnte die Datei nicht verarbeiten (ERROR)` | Ist die Datei unter der Adresse erreichbar? Ist GitHub Pages an (Schritt 4)? Ist das Video 9:16, unter 15 Minuten und als MP4 gespeichert? |
| `Instagram-API 190` | Der Token ist abgelaufen. Erzeuge ihn neu (Schritt 3) und trage ihn wieder ein |
| `Instagram bremst gerade` | Das Limit ist erreicht. Der Rest kommt beim nächsten Lauf |
| Ein Beitrag steht auf `fehler` | Nach 3 Fehlversuchen gibt der Autopilot auf. Den Grund zeigt `python -m instapilot vorschau` |
