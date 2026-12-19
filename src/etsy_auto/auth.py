"""Etsy-Login per OAuth 2.0 mit PKCE und automatisches Erneuern des Tokens."""

from __future__ import annotations

import base64
import hashlib
import json
import os
import secrets
import time
import webbrowser
from http.server import BaseHTTPRequestHandler, HTTPServer
from pathlib import Path
from urllib.parse import parse_qs, urlencode, urlparse

import requests

from .config import Config

AUTH_URL = "https://www.etsy.com/oauth/connect"
TOKEN_URL = "https://api.etsy.com/v3/public/oauth/token"
# Ein Login für alle Werkzeuge im Repo:
#   listings_r/listings_w  Upload (etsy-auto) und Bundle-Entwürfe (etsy_bundles --anlegen)
#   shops_r                Shop finden
#   transactions_r         Verkäufe lesen (etsy_bundles, etsy_auswertung)
SCOPES = "listings_r listings_w shops_r transactions_r"


def make_pkce_pair() -> tuple[str, str]:
    verifier = base64.urlsafe_b64encode(secrets.token_bytes(32)).rstrip(b"=").decode()
    challenge = base64.urlsafe_b64encode(hashlib.sha256(verifier.encode()).digest()).rstrip(b"=").decode()
    return verifier, challenge


def build_auth_url(cfg: Config, state: str, challenge: str) -> str:
    params = {
        "response_type": "code",
        "client_id": cfg.api_keystring,
        "redirect_uri": cfg.redirect_uri,
        "scope": SCOPES,
        "state": state,
        "code_challenge": challenge,
        "code_challenge_method": "S256",
    }
    return f"{AUTH_URL}?{urlencode(params)}"


class TokenStore:
    """Speichert Tokens lokal in state/tokens.json (steht in .gitignore)."""

    def __init__(self, path: Path):
        self.path = path

    def load(self) -> dict | None:
        if not self.path.exists():
            return None
        return json.loads(self.path.read_text(encoding="utf-8"))

    def save(self, token: dict) -> None:
        self.path.parent.mkdir(parents=True, exist_ok=True)
        token = dict(token)
        if not token.get("refresh_token"):
            # Schickt Etsy beim Erneuern keinen neuen Refresh-Token, den alten behalten.
            token["refresh_token"] = (self.load() or {}).get("refresh_token")
        token["expires_at"] = int(time.time()) + int(token.get("expires_in", 3600)) - 60
        self.path.write_text(json.dumps(token, indent=2), encoding="utf-8")


def _wait_for_code(redirect_uri: str, expected_state: str) -> str:
    parsed = urlparse(redirect_uri)
    result: dict = {}

    class Handler(BaseHTTPRequestHandler):
        def do_GET(self):  # noqa: N802
            query = parse_qs(urlparse(self.path).query)
            result.update({k: v[0] for k, v in query.items()})
            self.send_response(200)
            self.send_header("Content-Type", "text/html; charset=utf-8")
            self.end_headers()
            self.wfile.write("Login fertig. Du kannst dieses Fenster schließen.".encode())

        def log_message(self, *args):
            pass

    server = HTTPServer((parsed.hostname or "localhost", parsed.port or 80), Handler)
    while "code" not in result and "error" not in result:
        server.handle_request()
    server.server_close()

    if "error" in result:
        raise SystemExit(f"Etsy hat den Login abgelehnt: {result.get('error_description', result['error'])}")
    if result.get("state") != expected_state:
        raise SystemExit("Sicherheitsprüfung fehlgeschlagen (state stimmt nicht). Bitte erneut einloggen.")
    return result["code"]


def _exchange_code(cfg: Config, code: str, verifier: str) -> dict:
    resp = requests.post(
        TOKEN_URL,
        data={
            "grant_type": "authorization_code",
            "client_id": cfg.api_keystring,
            "redirect_uri": cfg.redirect_uri,
            "code": code,
            "code_verifier": verifier,
        },
        timeout=30,
    )
    resp.raise_for_status()
    token = resp.json()
    TokenStore(cfg.state_dir / "tokens.json").save(token)
    return token


def login(cfg: Config) -> dict:
    verifier, challenge = make_pkce_pair()
    state = secrets.token_urlsafe(16)
    url = build_auth_url(cfg, state, challenge)
    print("Öffne diesen Link im Browser und erlaube den Zugriff:\n", url)
    webbrowser.open(url)
    code = _wait_for_code(cfg.redirect_uri, state)
    return _exchange_code(cfg, code, verifier)


def start_link_login(cfg: Config) -> str:
    """Login ohne lokalen Server, Schritt 1: Link erzeugen.

    Für Rechner, auf denen kein Browser läuft (z. B. in der Cloud). Nach dem Erlauben
    zeigt der Browser eine Fehlerseite unter localhost. Die Adresse dieser Seite wird
    mit `finish_link_login` eingelöst.
    """
    verifier, challenge = make_pkce_pair()
    state = secrets.token_urlsafe(16)
    pending = cfg.state_dir / "pending_login.json"
    pending.parent.mkdir(parents=True, exist_ok=True)
    pending.write_text(json.dumps({"verifier": verifier, "state": state}), encoding="utf-8")
    return build_auth_url(cfg, state, challenge)


def finish_link_login(cfg: Config, redirected_url: str) -> dict:
    """Login ohne lokalen Server, Schritt 2: die Adresse aus dem Browser einlösen."""
    pending = cfg.state_dir / "pending_login.json"
    if not pending.exists():
        raise SystemExit("Kein offener Login. Starte zuerst `etsy-auto login --link`.")
    saved = json.loads(pending.read_text(encoding="utf-8"))
    query = {k: v[0] for k, v in parse_qs(urlparse(redirected_url.strip()).query).items()}
    if "error" in query:
        raise SystemExit(f"Etsy hat den Login abgelehnt: {query.get('error_description', query['error'])}")
    if "code" not in query:
        raise SystemExit("In der Adresse fehlt `code=`. Bitte die ganze Adresse aus dem Browser kopieren.")
    if query.get("state") != saved["state"]:
        raise SystemExit("Sicherheitsprüfung fehlgeschlagen (state stimmt nicht). Bitte erneut einloggen.")
    token = _exchange_code(cfg, query["code"], saved["verifier"])
    pending.unlink()
    return token


def refresh(cfg: Config, refresh_token: str) -> dict:
    resp = requests.post(
        TOKEN_URL,
        data={"grant_type": "refresh_token", "client_id": cfg.api_keystring, "refresh_token": refresh_token},
        timeout=30,
    )
    resp.raise_for_status()
    token = resp.json()
    TokenStore(cfg.state_dir / "tokens.json").save(token)
    return token


def get_access_token(cfg: Config) -> str:
    store = TokenStore(cfg.state_dir / "tokens.json")
    token = store.load()
    if not token and os.getenv("ETSY_REFRESH_TOKEN", "").strip():
        # Ohne Browser (z. B. GitHub Actions): Refresh-Token aus der Umgebung nehmen.
        # Der erneuerte Token landet danach in state/tokens.json.
        token = {"refresh_token": os.environ["ETSY_REFRESH_TOKEN"].strip(), "expires_at": 0}
    if not token:
        raise SystemExit("Noch nicht eingeloggt. Führe zuerst `etsy-auto login` aus.")
    if token.get("expires_at", 0) <= time.time():
        try:
            token = refresh(cfg, token["refresh_token"])
        except requests.HTTPError:
            raise SystemExit(
                "Der Etsy-Login ist abgelaufen (gilt 90 Tage). Bitte erneut `etsy-auto login` ausführen."
            ) from None
    return token["access_token"]


def user_id_from_token(access_token: str) -> int:
    # Etsy-Access-Tokens beginnen mit der numerischen User-ID, gefolgt von einem Punkt.
    return int(access_token.split(".", 1)[0])


def verbinden(cfg: Config | None = None):
    """Gemeinsamer Einstieg für alle Etsy-Werkzeuge im Repo.

    Lädt .env und config.yaml aus dem Hauptordner, nutzt den Login aus `etsy-auto login`
    (erneuert ihn bei Bedarf) und gibt (Config, EtsyClient) zurück.
    """
    from .config import load_config
    from .etsy_api import EtsyClient

    cfg = cfg or load_config()
    return cfg, EtsyClient(cfg.api_key_header, get_access_token(cfg))


def shop_id(cfg: Config, client) -> int:
    """Shop-ID aus config.yaml/ETSY_SHOP_ID, sonst direkt bei Etsy nachfragen."""
    if cfg.shop_id:
        return int(cfg.shop_id)
    ich = client.get_me()
    if not ich.get("shop_id"):
        raise SystemExit("Zu diesem Etsy-Konto wurde kein Shop gefunden.")
    return int(ich["shop_id"])
