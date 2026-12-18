# ComfyUI + Wan 2.2 + comfyui-mcp: Obst-Figuren selbst erzeugen

Für den neuen PC mit NVIDIA-Grafikkarte. Damit erzeugst du Bilder und Videos lokal ohne Credits, und Claude kann ComfyUI direkt steuern.

## Was die Karte können muss

| Modell | Wofür | Grafikspeicher |
|---|---|---|
| **Wan 2.2 TI2V 5B** | Text oder Bild → Video, 720p | läuft laut ComfyUI auf **8 GB** |
| Wan 2.2 I2V/T2V 14B (fp8) | bessere Qualität | ab ca. 16 GB, besser 24 GB |

Für den Anfang reicht das 5B-Modell. Für Obst Geschichten ist **Bild → Video** am besten: erst die Figur als Bild, dann animieren. So bleibt die Figur in jeder Folge gleich.

## 1. ComfyUI installieren

1. Aktuellen NVIDIA-Treiber installieren.
2. [ComfyUI Desktop](https://www.comfy.org/download) herunterladen und installieren (Windows, NVIDIA auswählen).
3. Starten. Oben links **Workflow → Vorlagen durchsuchen → Video → „Wan 2.2 5B“**. ComfyUI bietet die fehlenden Modelldateien direkt zum Herunterladen an (ca. 15 GB):
   - `wan2.2_ti2v_5B_fp16.safetensors` → `models/diffusion_models/`
   - `umt5_xxl_fp8_e4m3fn_scaled.safetensors` → `models/text_encoders/`
   - `wan2.2_vae.safetensors` → `models/vae/`
   (Quelle: [docs.comfy.org – Wan2.2](https://docs.comfy.org/tutorials/video/wan/wan2_2))
4. Testlauf: Prompt eintragen, **Run**. Ein Clip von 5 Sekunden dauert je nach Karte einige Minuten.

**Tipps für Instagram:** Auflösung **704×1280** (hochkant), 121 Bilder bei 24 fps ≈ 5 Sekunden. Für Figuren einen festen Beschreibungsblock wiederverwenden, z. B. „eine fröhliche Cartoon-Banane mit großen Augen, roter Schleife, Pixar-Stil“.

## 2. comfyui-mcp: Claude steuert ComfyUI

[comfyui-mcp](https://github.com/artokun/comfyui-mcp) verbindet Claude mit deinem ComfyUI. Claude kann dann Workflows bauen, Modelle laden und Bilder oder Videos erzeugen.

1. [Node.js](https://nodejs.org) (LTS) installieren.
2. ComfyUI läuft.
3. In Claude Code (Datei `~/.claude/settings.json`) eintragen:
   ```json
   {
     "mcpServers": {
       "comfyui": { "command": "npx", "args": ["-y", "comfyui-mcp"] }
     }
   }
   ```
   Für die Claude-Desktop-App: `npx -y comfyui-mcp@latest --tunnel` starten und die angezeigte Adresse als *Benutzerdefinierten Connector* eintragen (Anleitung im Projekt).
4. Optional in ComfyUI über den Manager `comfyui-agent-panel` installieren, dann hast du den Assistenten auch direkt in ComfyUI.

Danach kannst du zum Beispiel sagen: „Erzeuge die Banane aus Folge 12 als Bild und animiere sie 5 Sekunden lang, hochkant.“

## 3. Weiter zum Posten

Fertige Clips in `insta-autopilot/medien/obst/` legen, in `beitraege.csv` eintragen, fertig. Mehrere Clips zu einer Folge setzt [MoneyPrinterTurbo](moneyprinterturbo.md) mit Erzählstimme und Untertiteln zusammen.

## Bis der PC da ist

Google Flow (50 Credits pro Tag + 200 im Monat mit Google AI Plus) bleibt die Quelle für Obst Geschichten. Wenn es schnell gehen muss, gibt es ComfyUI auch auf gemieteten Grafikkarten, z. B. RunPod (RTX 4090 ab ca. 0,34 $ pro Stunde). comfyui-mcp hat dafür eine fertige Vorlage.
