# Etsy-Bundles und Rabattaktionen

Dieses Werkzeug schaut sich an, was in deinem Etsy-Shop am besten läuft, und macht daraus:

1. **Bundle-Vorschläge**: Spar-Sets aus deinen Bestsellern, mit Preis, Titel, Beschreibung und Tags.
2. **Einen Rabatt-Kalender**: saisonale Aktionen (Weihnachten, Neujahr, Valentinstag, Ostern, Muttertag,
   Schulstart, Halloween, Black Friday) mit den passenden Produkten, als Checkliste und als Kalenderdatei
   mit Erinnerung.

**Sicher:** Standardmäßig wird in deinem Shop **nichts geändert**. Es werden nur Dateien mit Vorschlägen
erzeugt. Erst mit dem Schalter `--anlegen` werden Bundles als **Entwurf** angelegt, nie direkt veröffentlicht.

Du brauchst nur Python 3.10 oder neuer, keine Zusatzpakete.

## Schnellstart (ohne Etsy-Zugang)

Im Hauptordner des Repos:

```bash
python -m etsy_bundles alles --demo
```

Das nutzt Beispieldaten und schreibt die Ergebnisse nach `etsy_bundles/ausgabe/`:

| Datei | Inhalt |
|---|---|
| `bundles.json` | Bundle-Vorschläge mit Preis, Titel, Beschreibung, Tags |
| `rabatt-kalender.md` | Checkliste: welche Aktion wann, mit welchen Produkten |
| `rabatt-kalender.csv` | Dasselbe als Tabelle (Excel, Google Sheets) |
| `rabatt-kalender.ics` | Kalenderdatei mit Erinnerung 3 Tage vor jeder Aktion |

## Mit deinen echten Verkäufen

### Weg A: CSV-Export (am einfachsten, kein API-Zugang nötig)

1. Etsy Shop Manager > Einstellungen > Optionen > Daten herunterladen.
2. Bei „Bestellte Artikel“ den Zeitraum wählen (z. B. letztes Jahr) und herunterladen.
3. Ausführen:

```bash
python -m etsy_bundles alles --csv ~/Downloads/EtsySoldOrderItems2026.csv
```

### Weg B: Direkt über die Etsy-API

1. Kopiere `etsy_bundles/.env.beispiel` nach `etsy_bundles/.env` und trage deine Werte ein.
   Die Werte kommen aus dem Etsy-Entwicklerportal und dem Login-Ablauf der Etsy-Basis im Repo.
   Nötige Berechtigungen (Scopes): `transactions_r`, `listings_r`, für `--anlegen` zusätzlich `listings_w`.
2. Ausführen:

```bash
python -m etsy_bundles alles
```

Die `.env`-Datei steht in `.gitignore` und wird nie hochgeladen. Schreib Zugangsdaten nie in den Code.

## Optionen

| Option | Bedeutung | Standard |
|---|---|---|
| `--rabatt 20` | Rabatt für Bundles in Prozent | 25 |
| `--groesse 4` | Produkte pro Bundle | 3 |
| `--anzahl 3` | Wie viele Bundles höchstens | 5 |
| `--top 20` | Wie viele Bestseller berücksichtigt werden | 15 |
| `--ab 2027-01-01` | Startdatum für den Rabatt-Kalender | heute |
| `--monate 6` | Wie weit der Kalender reicht | 12 |
| `--ausgabe ordner` | Wohin die Dateien gespeichert werden | `etsy_bundles/ausgabe` |

## Bundles als Entwurf anlegen (Schalter)

```bash
python -m etsy_bundles bundles --anlegen --taxonomy-id 1234
```

- Funktioniert nur mit Weg B (API).
- `--taxonomy-id` ist die Etsy-Kategorie. Am einfachsten nimmst du die ID eines deiner bestehenden Listings.
- Vor dem Anlegen kommt eine Rückfrage (überspringen mit `--ja`).
- Angelegt wird nur ein **Entwurf** vom Typ „digitaler Download“. Danach im Shop Manager noch Bilder und eine
  ZIP-Datei mit allen enthaltenen Produkten hochladen und selbst veröffentlichen.

## Warum werden Rabatte nicht automatisch angelegt?

Die offizielle Etsy-API (Open API v3) hat keine Funktion zum Anlegen von Sales oder Gutscheinen.
Das Werkzeug plant deshalb alles vor, und du legst jede Aktion in einer Minute selbst an:
Shop Manager > Marketing > Sales und Rabatte > Neue Aktion > Sale durchführen.
Sales lassen sich dort auch Wochen im Voraus einplanen, und ein Sale darf höchstens 30 Tage dauern
(das Werkzeug hält sich daran).

## Wie die Bundles ausgewählt werden

1. **Oft zusammen gekauft:** Produkte, die mindestens zweimal in derselben Bestellung lagen, plus ein
   thematisch passendes drittes Produkt.
2. **Themen-Bundles:** Bestseller mit gemeinsamen Wörtern im Titel oder in den Tags (z. B. „planner“).
3. **Bestseller-Paket:** deine umsatzstärksten Produkte zusammen.

Der Bundle-Preis ist die Summe der Einzelpreise minus Rabatt, abgerundet auf einen Preis mit 9 am Ende
(z. B. 14,19 €).

## Tests

```bash
python -m unittest discover -s etsy_bundles/tests -t .
```
