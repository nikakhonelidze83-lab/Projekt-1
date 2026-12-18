# Etsy-Einkommen auf Autopilot

Werkzeuge für einen Etsy-Shop mit digitalen Download-Produkten. Jedes hat einen eigenen Ordner und ein eigenes README:

| Ordner | Was es macht |
|---|---|
| `src/etsy_auto/` (dieses README) | Produkte aus Vorlagen erzeugen und auf Etsy hochladen. Enthält auch den **gemeinsamen Etsy-Login** |
| `etsy_bundles/` | Bundle-Vorschläge aus Bestsellern und saisonaler Rabatt-Kalender |
| `etsy_auswertung/` | Wochenbericht mit Empfehlungen, nur lesend |
| `newsletter-funnel/` | Gratis-Vorlage gegen E-Mail mit Brevo (Double-Opt-in, 5 Willkommensmails) |
| `pinterest-autopilot/` | Pins aus Etsy-Produkten erzeugen und verteilt posten (GitHub Actions) |
| `insta-autopilot/` | Reels, Bilder, Karussells und Storys für Pfotenliebe und Obst Geschichten zur geplanten Zeit posten (offizielle Instagram-API, GitHub Actions) |
| `insta-werkzeuge/` | Anleitungen: MoneyPrinterTurbo, n8n (Kooperations-Mails), Postiz, ComfyUI + Wan 2.2 |

**Ein Login für alles:** Alle Etsy-Werkzeuge nutzen dieselbe `.env` im Hauptordner und denselben Login
(`etsy-auto login`, gespeichert in `state/tokens.json`, erneuert sich automatisch). Du richtest Etsy also nur
einmal ein, wie unten beschrieben.

# Etsy-Automatisierung

Dieses Tool erzeugt digitale Produkte aus Vorlagen und lädt sie automatisch in deinen Etsy-Shop hoch:
Titel, Beschreibung, Tags, Titelbild und Download-Datei. Du entscheidest, ob die Inserate als
**Entwurf** landen (du prüfst und schaltest selbst live) oder sofort **live** gehen.

## Was es kann

| Befehl | Was passiert |
|---|---|
| `etsy-auto generate` | Erzeugt aus jeder Vorlage in `vorlagen/` mehrere Varianten (PDF + Titelbild + Texte) |
| `etsy-auto check` | Prüft alle Produkte auf Etsy-Regeln (Titellänge, max. 13 Tags, Dateien vorhanden …) |
| `etsy-auto publish --probelauf` | Zeigt nur an, was hochgeladen würde. Kostet nichts |
| `etsy-auto publish` | Lädt neue Produkte hoch, im Modus aus `config.yaml` (Standard: Entwurf) |
| `etsy-auto publish --live` | Lädt hoch und schaltet sofort live (0,20 $ pro Inserat) |
| `etsy-auto login` / `shop` / `kategorien planner` | Einloggen, Shop-ID anzeigen, Etsy-Kategorie suchen |

Sicherheitsnetze: ein **Tageslimit** (`daily_limit`), jedes Produkt wird nur **einmal** hochgeladen
(`state/published.json`), und fehlerhafte Produkte werden übersprungen statt halb hochgeladen.

## Einrichtung (einmalig, ca. 15 Minuten)

1. **Python 3.10+ installieren** und im Projektordner ausführen:
   ```
   pip install -e .
   ```
2. **Etsy-App anlegen** auf https://www.etsy.com/developers/your-apps
   - Als Callback-URL genau `http://localhost:3003/callback` eintragen
   - Keystring und Shared Secret kopieren
3. **`.env` anlegen:** `.env.example` nach `.env` kopieren und Keystring und Shared Secret eintragen.
   Die `.env` wird nie hochgeladen (steht in `.gitignore`).
4. **Einloggen:** `etsy-auto login` → Browser öffnet sich → Zugriff erlauben.
5. **Shop-ID eintragen:** `etsy-auto shop` ausführen und die angezeigte ID in `config.yaml` bei `shop_id` eintragen.
6. **Kategorie wählen:** `etsy-auto kategorien planner` und die passende Nummer als `taxonomy_id`
   in `config.yaml` (gilt für alle) oder in der Vorlage eintragen.

## Täglicher Ablauf

```
etsy-auto generate          # neue Varianten erzeugen
etsy-auto check             # alles ok?
etsy-auto publish --probelauf
etsy-auto publish           # als Entwurf hochladen
```

Sobald dir die Entwürfe gefallen, stell in `config.yaml` `mode: active` ein. Dann geht alles direkt live.

## Eigene Produkte

**Neue Varianten:** In `vorlagen/wochenplaner.yaml` weitere Farben unter `variants` ergänzen
oder eine neue Vorlage-Datei anlegen.

**Fertige Produkte von dir** (z. B. aus Canva): einen Ordner `products/<name>/` anlegen mit deiner PDF,
deinen Bildern und einer `product.yaml`:

```yaml
title: Mein Produkt | Sofort-Download
description: |
  Beschreibung …
price: 4.50
tags: [tag eins, tag zwei]
files: [produkt.pdf]
images: [bild1.jpg, bild2.jpg]
```

## Wichtig zu wissen

- Etsy verlangt, dass du KI-erstellte Inhalte kennzeichnest. Qualität geht vor Menge: viele schwache
  Inserate schaden dem Ranking deines ganzen Shops.
- Die Beispielvorlage ist bewusst schlicht. Echte Verkäufe kommen mit eigenen, schönen Designs.
- Tests laufen mit `pip install -e .[dev]` und `pytest tests etsy_bundles/tests etsy_auswertung/tests`
  (Pinterest: `cd pinterest-autopilot && pytest tests`).
