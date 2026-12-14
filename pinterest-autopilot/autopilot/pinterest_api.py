"""Schlanker Client für die offizielle Pinterest-API v5 (nur Standardbibliothek).

Zugangsdaten kommen ausschließlich aus Umgebungsvariablen:
- PINTEREST_ACCESS_TOKEN                    fertiger Zugangstoken (30 Tage gültig), oder
- PINTEREST_REFRESH_TOKEN + PINTEREST_APP_ID + PINTEREST_APP_SECRET
                                            daraus wird bei jedem Lauf ein frischer Token geholt
- PINTEREST_API_BASE (optional)             z. B. https://api-sandbox.pinterest.com/v5
"""

from __future__ import annotations

import base64
import json
import os
import urllib.error
import urllib.parse
import urllib.request
from dataclasses import dataclass
from pathlib import Path

STANDARD_BASIS = "https://api.pinterest.com/v5"
OAUTH_URL = "https://www.pinterest.com/oauth/"
SCOPES = "boards:read,pins:read,pins:write"


class ApiFehler(RuntimeError):
    def __init__(self, status: int, nachricht: str):
        super().__init__(f"Pinterest-API {status}: {nachricht}")
        self.status = status


class Ratenlimit(ApiFehler):
    pass


@dataclass
class TokenAntwort:
    access_token: str
    refresh_token: str | None
    expires_in: int | None


def api_basis() -> str:
    return os.environ.get("PINTEREST_API_BASE", STANDARD_BASIS).rstrip("/")


def _anfrage(methode: str, url: str, kopf: dict, koerper: bytes | None = None, timeout: int = 60):
    req = urllib.request.Request(url, data=koerper, method=methode, headers=kopf)
    try:
        with urllib.request.urlopen(req, timeout=timeout) as r:
            inhalt = r.read()
            return json.loads(inhalt) if inhalt else {}
    except urllib.error.HTTPError as e:
        text = e.read().decode("utf-8", "replace")
        try:
            nachricht = json.loads(text).get("message", text)
        except (json.JSONDecodeError, AttributeError):
            nachricht = text
        if e.code == 429:
            raise Ratenlimit(e.code, nachricht) from None
        raise ApiFehler(e.code, nachricht[:500]) from None


def _basic(app_id: str, app_secret: str) -> str:
    return "Basic " + base64.b64encode(f"{app_id}:{app_secret}".encode()).decode()


def _token_anfrage(daten: dict, app_id: str, app_secret: str) -> TokenAntwort:
    antwort = _anfrage(
        "POST",
        f"{api_basis()}/oauth/token",
        {
            "Authorization": _basic(app_id, app_secret),
            "Content-Type": "application/x-www-form-urlencoded",
        },
        urllib.parse.urlencode(daten).encode(),
    )
    return TokenAntwort(
        access_token=antwort["access_token"],
        refresh_token=antwort.get("refresh_token"),
        expires_in=antwort.get("expires_in"),
    )


def login_link(app_id: str, redirect_uri: str, state: str = "autopilot") -> str:
    q = urllib.parse.urlencode(
        {
            "client_id": app_id,
            "redirect_uri": redirect_uri,
            "response_type": "code",
            "scope": SCOPES,
            "state": state,
        }
    )
    return f"{OAUTH_URL}?{q}"


def code_einloesen(code: str, app_id: str, app_secret: str, redirect_uri: str) -> TokenAntwort:
    return _token_anfrage(
        {"grant_type": "authorization_code", "code": code, "redirect_uri": redirect_uri},
        app_id,
        app_secret,
    )


def token_erneuern(refresh_token: str, app_id: str, app_secret: str) -> TokenAntwort:
    return _token_anfrage(
        {"grant_type": "refresh_token", "refresh_token": refresh_token}, app_id, app_secret
    )


def _maskieren(wert: str) -> None:
    """In GitHub Actions den Wert in Logs ausblenden."""
    if os.environ.get("GITHUB_ACTIONS") == "true" and wert:
        print(f"::add-mask::{wert}")


def token_aus_umgebung() -> str:
    """Liefert einen gültigen Zugangstoken oder wirft einen verständlichen Fehler.

    Gibt Pinterest beim Erneuern einen neuen Refresh-Token zurück, wird er in die
    Datei aus PINTEREST_NEUER_REFRESH_TOKEN_DATEI geschrieben (falls gesetzt),
    damit er gespeichert werden kann. Er wird nie ausgegeben.
    """
    refresh = os.environ.get("PINTEREST_REFRESH_TOKEN")
    app_id = os.environ.get("PINTEREST_APP_ID")
    app_secret = os.environ.get("PINTEREST_APP_SECRET")
    if refresh and app_id and app_secret:
        t = token_erneuern(refresh, app_id, app_secret)
        _maskieren(t.access_token)
        if t.refresh_token and t.refresh_token != refresh:
            _maskieren(t.refresh_token)
            ziel = os.environ.get("PINTEREST_NEUER_REFRESH_TOKEN_DATEI")
            if ziel:
                Path(ziel).write_text(t.refresh_token, encoding="utf-8")
        return t.access_token
    token = os.environ.get("PINTEREST_ACCESS_TOKEN")
    if token:
        return token
    raise ApiFehler(
        0,
        "Kein Zugang eingerichtet. Setze PINTEREST_ACCESS_TOKEN oder "
        "PINTEREST_REFRESH_TOKEN + PINTEREST_APP_ID + PINTEREST_APP_SECRET (siehe README).",
    )


class PinterestClient:
    def __init__(self, token: str, basis: str | None = None):
        self.token = token
        self.basis = (basis or api_basis()).rstrip("/")

    def _kopf(self) -> dict:
        return {"Authorization": f"Bearer {self.token}", "Content-Type": "application/json"}

    def boards(self) -> list[dict]:
        ergebnis: list[dict] = []
        bookmark = None
        while True:
            q = {"page_size": 100}
            if bookmark:
                q["bookmark"] = bookmark
            antwort = _anfrage("GET", f"{self.basis}/boards?{urllib.parse.urlencode(q)}", self._kopf())
            ergebnis.extend(antwort.get("items", []))
            bookmark = antwort.get("bookmark")
            if not bookmark:
                return ergebnis

    def pin_erstellen(
        self,
        board_id: str,
        titel: str,
        beschreibung: str,
        link: str,
        alt_text: str,
        bild_datei: Path | None = None,
        bild_url: str | None = None,
    ) -> dict:
        if bild_datei:
            media = {
                "source_type": "image_base64",
                "content_type": "image/jpeg",
                "data": base64.b64encode(Path(bild_datei).read_bytes()).decode(),
            }
        elif bild_url:
            media = {"source_type": "image_url", "url": bild_url}
        else:
            raise ValueError("Pin braucht ein Bild (Datei oder URL).")
        koerper = {
            "board_id": board_id,
            "title": titel,
            "description": beschreibung,
            "link": link,
            "alt_text": alt_text,
            "media_source": media,
        }
        return _anfrage("POST", f"{self.basis}/pins", self._kopf(), json.dumps(koerper).encode())
