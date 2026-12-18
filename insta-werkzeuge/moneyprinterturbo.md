# MoneyPrinterTurbo: Reels aus Bela-Clips

[MoneyPrinterTurbo](https://github.com/harry0703/MoneyPrinterTurbo) (MIT-Lizenz) macht aus deinen Clips oder einem Thema ein fertiges Hochkant-Video mit Sprecherstimme, Untertiteln und Musik. Eine Grafikkarte brauchst du nicht, 8 GB RAM reichen.

## Installation (Windows, ca. 10 Minuten)

1. Lade die Desktop-App herunter: [MoneyPrinterTurbo-Desktop-windows-x64.zip](https://github.com/harry0703/MoneyPrinterTurbo/releases/latest/download/MoneyPrinterTurbo-Desktop-windows-x64.zip)
2. Entpacke den **ganzen** Ordner und starte `MoneyPrinterTurbo.exe`.
3. Beim ersten Start fragt die App nach einem KI-Schlüssel für die Texte. Kostenlos geht das mit **Google Gemini**: [aistudio.google.com/app/apikey](https://aistudio.google.com/app/apikey) → *API-Schlüssel erstellen* → in der App bei Gemini einfügen.
4. Für Stockvideos (nur nötig, wenn du keine eigenen Clips nimmst): kostenloser Schlüssel von [pexels.com/api](https://www.pexels.com/api/).

## Pfotenliebe: Reel aus eigenen Clips

1. Nimm 5 bis 10 kurze Clips von Bela auf, am besten hochkant, je 2 bis 5 Sekunden.
2. In der App: **Videoquelle → Lokal** und die Clips hochladen.
3. **Seitenverhältnis 9:16**, Länge 15 bis 30 Sekunden.
4. Thema eintragen, zum Beispiel „Bela entdeckt zum ersten Mal Schnee“, Sprache **Deutsch**.
5. Stimme: **Edge TTS** ist kostenlos (z. B. `de-DE-KatjaNeural`). Oder „keine Stimme“ und nur Musik, das wirkt bei Hundevideos oft natürlicher.
6. Untertitel an, Schrift groß, Position unten Mitte.
7. Erzeugen. Das fertige Video landet im Ordner `storage/tasks/…`.

## Weiter zum Posten

Lege das Video in `insta-autopilot/medien/pfotenliebe/` und trage es in `beitraege.csv` ein. Den Rest macht der [Insta-Autopilot](../insta-autopilot/README.md). Die eingebaute „Ein-Klick-Veröffentlichung“ von MoneyPrinterTurbo brauchst du nicht.

## Obst Geschichten

Hier kannst du die in Google Flow erzeugten Clips als lokale Quelle nehmen. MoneyPrinterTurbo setzt sie zusammen, spricht den Erzähltext und macht die Untertiteln. So wird aus 5 Clips eine Folge.
