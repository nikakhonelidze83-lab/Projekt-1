# Insta-Werkzeuge für Pfotenliebe und Obst Geschichten

Fünf Open-Source-Werkzeuge, die Nika am 18.12.2026 ausgewählt hat. Keins davon verstößt gegen die Instagram-Regeln: keine Like- oder Follow-Bots, kein Scraping, Posten nur über die offizielle Schnittstelle.

| Werkzeug | Wofür | Läuft wo | Stand |
|---|---|---|---|
| [Insta-Autopilot](../insta-autopilot/README.md) | Beiträge beider Konten automatisch zur geplanten Zeit posten | GitHub Actions, kostenlos und immer an | **fertig gebaut**, wartet auf deine Meta-Zugänge |
| [MoneyPrinterTurbo](moneyprinterturbo.md) | Aus Bela-Clips oder einem Thema ein fertiges Reel mit Untertiteln und Musik machen | dein jetziger Laptop (keine Grafikkarte nötig) | Anleitung fertig, sofort nutzbar |
| [n8n](n8n.md) | Kooperations-Mails aus Gmail sortieren, in eine Tabelle schreiben, Antwortentwürfe anlegen | neuer PC oder Server | Anleitung fertig |
| [Postiz](postiz.md) | Kalender für beide Konten mit Vorschau | Server mit ca. 4 GB RAM | Anleitung fertig, braucht eine Entscheidung zum Hosting |
| [ComfyUI + Wan 2.2 + comfyui-mcp](comfyui.md) | Obst-Figuren und Videos kostenlos selbst erzeugen, Claude steuert mit | neuer PC mit NVIDIA-Karte | Anleitung fertig, wartet auf den PC |

## Wie die Teile zusammenspielen

```
ComfyUI / Google Flow (Obst)  ──┐
Bela-Clips + MoneyPrinterTurbo ─┼─► medien/ + beitraege.csv ─► Insta-Autopilot ─► Instagram
                                │
Gmail ─► n8n ─► Tabelle „Kooperationen“ + Antwortentwürfe
```

Postiz ist eine Alternative zum Insta-Autopiloten mit Kalender-Oberfläche. Nutze pro Konto **nur einen** Weg zum Posten (Autopilot, Postiz, Metricool oder vidIQ), sonst erscheinen Beiträge doppelt.
