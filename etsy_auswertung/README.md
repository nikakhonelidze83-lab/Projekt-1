# Etsy-Wochenbericht

Ein Skript, das einmal pro Woche deine Etsy-Zahlen abholt und dir einen verständlichen Bericht schreibt:

- **Wie lief die Woche?** Umsatz, Bestellungen und verkaufte Stück im Vergleich zur Vorwoche.
- **Welche Produkte laufen?** Verkäufe, Aufrufe, Favoriten und Conversion je Produkt.
- **Welche Suchbegriffe funktionieren?** Welche Tags und Titelwörter zu Verkäufen führen (und welche nicht).
- **Welche Preise funktionieren?** Umsatz je Inserat nach Preisstufe.
- **Was solltest du tun?** Bis zu 8 konkrete Empfehlungen, z. B. „Dieses Inserat wird oft angesehen, aber nicht gekauft: erstes Bild verbessern“.

**Das Skript kann nur lesen.** Es ändert nichts an deinen Inseraten, Preisen oder Bestellungen. Es fragt bei Etsy nur Leserechte an (`transactions_r listings_r shops_r`), und ein Test stellt sicher, dass der Code nur Daten abruft.

## Ausprobieren ohne Etsy-Zugang

Du brauchst nur Python 3.10 oder neuer, keine weiteren Pakete.

```bash
cd etsy_auswertung
python wochenbericht.py --beispiel
```

Der Bericht landet in `etsy_auswertung/berichte/` als Markdown-Datei (zum Lesen) und als CSV-Datei (zum Öffnen in Excel). Die Beispieldaten sind erfunden.

## Einrichtung mit deinem Shop (einmalig, ca. 10 Minuten)

1. **Etsy-App anlegen:** Auf <https://www.etsy.com/developers/your-apps> eine App erstellen (falls du noch keine hast). Dort findest du den **Keystring** und das **Shared Secret**. Trage als Callback-URL ein: `http://localhost:3003/callback`.
2. **Zugangsdaten eintragen:** Kopiere `.env.beispiel` nach `.env` und trage Keystring und Shared Secret ein. Die `.env` wird nie hochgeladen. Hast du schon eine `.env` im Hauptordner für die Etsy-Automatisierung (`ETSY_KEYSTRING`, `ETSY_SHARED_SECRET`), wird diese automatisch mitbenutzt.
3. **Anmelden:**
   ```bash
   python anmelden.py
   ```
   Der Browser öffnet sich, du bestätigst bei Etsy, fertig. Der Zugang gilt 90 Tage und verlängert sich bei jedem Bericht automatisch, solange Etsy einen neuen Token mitschickt. Läuft er doch einmal ab, sagt dir das Skript Bescheid und du startest `anmelden.py` erneut.
4. **Bericht erstellen:**
   ```bash
   python wochenbericht.py
   ```

## Jede Woche automatisch

Am einfachsten lässt du den Bericht jeden Montag früh von deinem Computer erstellen.

**Mac/Linux** (`crontab -e`, dann diese Zeile einfügen, Pfad anpassen):

```
0 7 * * 1 cd /PFAD/ZU/Projekt-1/etsy_auswertung && python3 wochenbericht.py
```

**Windows:** Aufgabenplanung öffnen → „Einfache Aufgabe erstellen“ → wöchentlich, Montag 7:00 → Programm `python`, Argumente `wochenbericht.py`, „Starten in“: der Ordner `etsy_auswertung`.

Wichtig: Das Skript merkt sich jede Woche, wie oft jedes Inserat aufgerufen wurde (Ordner `berichte/verlauf/`). Ab dem **zweiten** Bericht siehst du deshalb die echten Aufrufe und die Conversion **dieser Woche**. Im ersten Bericht ist die Conversion nur grob geschätzt.

## Echte Suchbegriffe ergänzen (optional)

Etsy gibt die Suchbegriffe, mit denen Kunden dich finden, **nicht** über die API heraus. Du siehst sie nur in deinem Shop-Manager unter *Statistiken*. Wenn du sie mitauswerten willst:

1. Lege im Ordner `etsy_auswertung` eine Datei `suchbegriffe.csv` an.
2. Schreib die Begriffe aus den Etsy-Statistiken hinein, eine Zeile pro Begriff:
   ```
   Suchbegriff;Besuche
   budget planer deutsch;212
   haushaltsbuch;140
   ```
3. Beim nächsten Bericht siehst du, welche dieser Begriffe noch in keinem deiner Tags stehen.

## So liest du die Empfehlungen

| Empfehlung | Bedeutung |
|---|---|
| *Wird oft angesehen, aber nicht gekauft* | Leute finden das Inserat, aber es überzeugt nicht. Meist liegt es am ersten Bild, am Preis oder an den ersten Zeilen der Beschreibung. |
| *Wird kaum gefunden* | Das Inserat ist älter als 30 Tage und hat fast keine Aufrufe. Titel und Tags passen nicht zu dem, was Leute suchen. |
| *Weniger als 13 Tags* | Etsy erlaubt 13 Tags. Jeder leere Platz ist eine Suchanfrage, bei der du nicht auftauchst. |
| *Preisstufe* | In welcher Preisspanne deine Inserate im Schnitt am meisten Umsatz bringen. Ein Hinweis, keine Garantie: teste Änderungen immer ein paar Wochen. |

## Für Entwickler

```bash
cd etsy_auswertung
python -m unittest discover -s tests
```

| Datei | Aufgabe |
|---|---|
| `wochenbericht.py` | Startpunkt: Daten holen, auswerten, Bericht speichern |
| `etsy_lesen.py` | Nur-lesender Etsy-API-Client (Token-Erneuerung, Seiten abrufen) |
| `anmelden.py` | Einmalige OAuth-Anmeldung (PKCE) mit Leserechten |
| `auswertung.py` | Berechnungen und Empfehlungsregeln, ohne Netzwerk |
| `bericht.py` | Markdown- und CSV-Ausgabe |

Genutzte Etsy-Endpunkte (Open API v3): `GET /users/me`, `GET /shops/{shop_id}/listings?state=active`, `GET /shops/{shop_id}/receipts`.
