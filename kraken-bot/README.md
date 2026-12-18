# Kraken Spielgeld-Bot

Übt Krypto-Handel mit **1000 € Spielgeld**. Es wird nie echtes Geld bewegt, und der Bot braucht keinen Kraken-Login:
er liest nur die öffentlichen Kurse.

**Strategie:** Für BTC und ETH (je 500 €) hält er den Coin, solange der letzte Tagesschluss über dem
100-Tage-Durchschnitt liegt, sonst bleibt er in Euro. Pro Kauf oder Verkauf rechnet er 0,4 % Gebühr.

**Automatik:** Die GitHub Action `Kraken-Spielgeld-Bot` läuft jeden Tag um 7:43 Uhr (deutsche Zeit, Winter).
Sie speichert den Stand in `kraken-bot/state.json` und schreibt eine Zeile pro Tag in `kraken-bot/bericht.md`.
Dort siehst du auch den Vergleich mit „einfach kaufen und halten“.

Von Hand starten: GitHub → Actions → Kraken-Spielgeld-Bot → Run workflow.
Lokal: `python3 kraken-bot/bot.py kraken-bot/state.json kraken-bot/state.json`
