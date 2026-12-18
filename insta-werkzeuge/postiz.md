# Postiz: Kalender für beide Konten

[Postiz](https://github.com/gitroomhq/postiz-app) (AGPL-3.0) ist ein Planer mit Kalender, Vorschau und KI-Textvorschlägen. Er postet über die offizielle Instagram-Schnittstelle.

**Ehrliche Einordnung:** Der [Insta-Autopilot](../insta-autopilot/README.md) erledigt das automatische Posten schon kostenlos. Postiz lohnt sich, wenn du lieber in einem Kalender planst als in einer Tabelle. Nutze pro Konto nur einen der beiden, sonst gibt es Doppelposts.

## Was Postiz braucht

- Einen Rechner, der **immer an** ist, denn Postiz muss zur geplanten Zeit laufen. Der Docker-Aufbau von Postiz (Datenbank, Redis, Temporal) braucht etwa **4 GB RAM**.
- Für die Instagram-Anmeldung verlangt Meta in der Regel eine **https-Adresse**. Auf einem Server bekommst du die mit einer eigenen (Sub-)Domain, zum Beispiel über Caddy.
- Eine Meta-App. Du kannst dieselbe nehmen wie für den Insta-Autopiloten.

## Möglichkeiten (Preise Stand Dezember 2026)

| Weg | Kosten | Aufwand |
|---|---|---|
| Hetzner-Server CPX22 (2 Kerne, 4 GB) für Postiz **und** n8n | ca. 16,50 € im Monat (Helsinki) bzw. 19,50 € (Nürnberg), zzgl. MwSt. | mittel, ich schreibe dir die Befehle |
| Neuer PC mit Docker Desktop | kostenlos | Postiz postet nur, solange der PC läuft, und die Instagram-Anmeldung braucht einen https-Tunnel |
| Postiz Cloud ([postiz.com](https://postiz.com)) | Abo | gering, nichts zu installieren |

## Ein Server für beides (Hetzner)

1. Bei [hetzner.com/cloud](https://www.hetzner.com/cloud) einen Server **CPX22** mit dem Abbild **Docker CE** (unter *Apps*) anlegen.
2. Eine Subdomain auf die Server-IP zeigen lassen, zum Beispiel `planer.deinedomain.de` und `n8n.deinedomain.de`.
3. Auf dem Server die offizielle Compose-Datei holen:
   ```
   git clone https://github.com/gitroomhq/postiz-docker-compose && cd postiz-docker-compose
   ```
4. In `docker-compose.yaml` ändern:
   - `MAIN_URL`, `FRONTEND_URL`: `https://planer.deinedomain.de`
   - `NEXT_PUBLIC_BACKEND_URL`: `https://planer.deinedomain.de/api`
   - `JWT_SECRET`: eine lange Zufallszeichenkette
   - Datenbank-Passwort (`postiz-password`) an beiden Stellen durch ein eigenes ersetzen
   - Für Instagram ohne Facebook-Seite: `INSTAGRAM_APP_ID` und `INSTAGRAM_APP_SECRET` aus deiner Meta-App ergänzen
   - Nach dem Anlegen deines Kontos `DISABLE_REGISTRATION: 'true'` setzen, damit sich niemand sonst registriert
5. `docker compose up -d` und davor einen Caddy-Proxy für https (Anleitung: [docs.postiz.com](https://docs.postiz.com)).
6. In der Meta-App bei *Weiterleitungs-URIs* `https://planer.deinedomain.de/integrations/social/instagram-standalone` eintragen.
7. In Postiz: **Kanal hinzufügen → Instagram (Standalone)**, einmal mit Pfotenliebe und einmal mit Obst Geschichten anmelden.

n8n läuft auf demselben Server zusätzlich mit dem Befehl aus [n8n.md](n8n.md), erreichbar unter `https://n8n.deinedomain.de`. Dann muss in der Google-Weiterleitungs-URI statt `localhost:5678` deine n8n-Adresse stehen, und n8n braucht `-e WEBHOOK_URL=https://n8n.deinedomain.de/`.

> Die genauen Namen der Umgebungsvariablen ändert Postiz gelegentlich. Wenn etwas nicht passt, gilt die aktuelle Anleitung auf docs.postiz.com.
