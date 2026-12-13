"""Einmalige Etsy-Anmeldung: holt einen Refresh-Token mit NUR Leserechten.

Aufruf:  python anmelden.py
Dann öffnet sich der Browser, du bestätigst bei Etsy, und der Token wird lokal
in .etsy_token.json gespeichert (wird nicht hochgeladen).

Voraussetzung: In deiner Etsy-App ist als Callback-URL eingetragen:
    http://localhost:3003/callback   (oder der Wert von ETSY_REDIRECT_URI)
"""

from __future__ import annotations

import base64
import hashlib
import http.server
import json
import os
import secrets
import sys
import urllib.parse
import urllib.request
import webbrowser
from pathlib import Path

ORDNER = Path(__file__).resolve().parent
sys.path.insert(0, str(ORDNER))

from etsy_lesen import TOKEN_DATEI, TOKEN_URL, EtsyFehler, api_key as hole_api_key, lade_env  # noqa: E402

SCOPES = "transactions_r listings_r shops_r"  # nur lesen


def main() -> int:
    lade_env()
    try:
        api_key = hole_api_key()
    except EtsyFehler as fehler:
        print(fehler, file=sys.stderr)
        return 1

    redirect = os.environ.get("ETSY_REDIRECT_URI", "").strip() or "http://localhost:3003/callback"
    teile = urllib.parse.urlparse(redirect)
    if teile.hostname not in ("localhost", "127.0.0.1"):
        print("ETSY_REDIRECT_URI muss auf localhost zeigen, z. B. http://localhost:3003/callback", file=sys.stderr)
        return 1

    verifier = secrets.token_urlsafe(64)
    challenge = base64.urlsafe_b64encode(hashlib.sha256(verifier.encode()).digest()).rstrip(b"=").decode()
    state = secrets.token_urlsafe(16)
    url = "https://www.etsy.com/oauth/connect?" + urllib.parse.urlencode({
        "response_type": "code", "client_id": api_key, "redirect_uri": redirect, "scope": SCOPES,
        "state": state, "code_challenge": challenge, "code_challenge_method": "S256",
    })

    ergebnis: dict = {}

    class Handler(http.server.BaseHTTPRequestHandler):
        def do_GET(self):  # noqa: N802
            query = urllib.parse.parse_qs(urllib.parse.urlparse(self.path).query)
            ergebnis["code"] = query.get("code", [""])[0]
            ergebnis["state"] = query.get("state", [""])[0]
            self.send_response(200)
            self.send_header("Content-Type", "text/html; charset=utf-8")
            self.end_headers()
            self.wfile.write("Fertig! Du kannst dieses Fenster schließen.".encode())

        def log_message(self, *args):
            pass

    print("Öffne im Browser (falls es nicht automatisch passiert):")
    print(url)
    webbrowser.open(url)
    with http.server.HTTPServer((teile.hostname, teile.port or 80), Handler) as server:
        server.handle_request()

    if not ergebnis.get("code") or ergebnis.get("state") != state:
        print("Anmeldung abgebrochen oder ungültig.", file=sys.stderr)
        return 1

    daten = urllib.parse.urlencode({
        "grant_type": "authorization_code", "client_id": api_key, "redirect_uri": redirect,
        "code": ergebnis["code"], "code_verifier": verifier,
    }).encode()
    anfrage = urllib.request.Request(TOKEN_URL, data=daten, method="POST",
                                     headers={"Content-Type": "application/x-www-form-urlencoded"})
    with urllib.request.urlopen(anfrage, timeout=30) as antwort:
        token = json.load(antwort)

    TOKEN_DATEI.write_text(json.dumps({"refresh_token": token["refresh_token"]}), encoding="utf-8")
    os.chmod(TOKEN_DATEI, 0o600)
    print(f"Angemeldet. Token gespeichert in {TOKEN_DATEI.name} (gilt 90 Tage).")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
