"""Schlanker Client für die offizielle Instagram-API mit Instagram-Login
(graph.instagram.com), nur Standardbibliothek.

Ablauf beim Veröffentlichen (laut Meta-Doku "Content Publishing"):
1. POST /<IG_ID>/media           Container anlegen, Meta lädt die Datei von der URL
2. GET  /<CONTAINER>?fields=status_code   warten, bis FINISHED
3. POST /<IG_ID>/media_publish   Container veröffentlichen

Die Dateien müssen über eine öffentliche https-Adresse erreichbar sein.
"""

from __future__ import annotations

import json
import os
import time
import urllib.error
import urllib.parse
import urllib.request
from typing import Callable

from .plan import Beitrag, ist_video

STANDARD_HOST = "https://graph.instagram.com"


class ApiFehler(RuntimeError):
    def __init__(self, status: int, nachricht: str):
        super().__init__(f"Instagram-API {status}: {nachricht}")
        self.status = status


class Ratenlimit(ApiFehler):
    pass


def _anfrage(methode: str, url: str, kopf: dict, daten: dict | None = None, timeout: int = 120) -> dict:
    koerper = urllib.parse.urlencode(daten).encode() if daten is not None else None
    if koerper is not None:
        kopf = {**kopf, "Content-Type": "application/x-www-form-urlencoded"}
    req = urllib.request.Request(url, data=koerper, method=methode, headers=kopf)
    try:
        with urllib.request.urlopen(req, timeout=timeout) as r:
            inhalt = r.read()
            return json.loads(inhalt) if inhalt else {}
    except urllib.error.HTTPError as e:
        text = e.read().decode("utf-8", "replace")
        try:
            fehler = json.loads(text).get("error", {})
            nachricht = fehler.get("error_user_msg") or fehler.get("message") or text
            code = fehler.get("code")
        except (json.JSONDecodeError, AttributeError):
            nachricht, code = text, None
        # 4/17/32/613: Aufruf-Limits, 9: Veröffentlichungs-Limit erreicht
        if e.code == 429 or code in (4, 9, 17, 32, 613):
            raise Ratenlimit(e.code, nachricht[:300]) from None
        raise ApiFehler(e.code, nachricht[:500]) from None


def _maskieren(wert: str) -> None:
    """In GitHub Actions den Wert in Logs ausblenden."""
    if os.environ.get("GITHUB_ACTIONS") == "true" and wert:
        print(f"::add-mask::{wert}")


def token_erneuern(token: str, host: str = STANDARD_HOST) -> tuple[str, int | None]:
    """Verlängert einen Langzeit-Token um 60 Tage. Er muss mindestens 24 Stunden alt
    und noch gültig sein. Gibt (neuer_token, gueltig_in_sekunden) zurück."""
    q = urllib.parse.urlencode({"grant_type": "ig_refresh_token", "access_token": token})
    antwort = _anfrage("GET", f"{host}/refresh_access_token?{q}", {})
    neu = antwort["access_token"]
    _maskieren(neu)
    return neu, antwort.get("expires_in")


class InstagramClient:
    def __init__(self, token: str, user_id: str, api_version: str = "v27.0", host: str = STANDARD_HOST,
                 schlafen: Callable[[float], None] = time.sleep):
        if not token:
            raise ApiFehler(0, "Kein Token. Siehe README, Schritt 'Token erzeugen'.")
        _maskieren(token)
        self.token = token
        self.user_id = user_id or "me"
        self.basis = f"{host.rstrip('/')}/{api_version}"
        self.schlafen = schlafen

    def _kopf(self) -> dict:
        return {"Authorization": f"Bearer {self.token}"}

    def _get(self, pfad: str, felder: str) -> dict:
        q = urllib.parse.urlencode({"fields": felder})
        return _anfrage("GET", f"{self.basis}/{pfad}?{q}", self._kopf())

    def _post(self, pfad: str, daten: dict) -> dict:
        return _anfrage("POST", f"{self.basis}/{pfad}", self._kopf(), daten)

    # --- Lesen -------------------------------------------------------------
    def profil(self) -> dict:
        return self._get("me", "user_id,username,account_type")

    def limit(self) -> dict:
        antwort = self._get(f"{self.user_id}/content_publishing_limit", "quota_usage,config")
        daten = antwort.get("data") or [{}]
        return daten[0]

    # --- Veröffentlichen ---------------------------------------------------
    def container(self, daten: dict) -> str:
        return str(self._post(f"{self.user_id}/media", daten)["id"])

    def warten(self, container_id: str, versuche: int = 10, pause: float = 30) -> None:
        """Wartet, bis Meta die Datei verarbeitet hat (Videos brauchen etwas)."""
        for _ in range(versuche):
            antwort = self._get(container_id, "status_code,status")
            code = antwort.get("status_code")
            if code in ("FINISHED", "PUBLISHED"):
                return
            if code in ("ERROR", "EXPIRED"):
                raise ApiFehler(0, f"Meta konnte die Datei nicht verarbeiten ({code}): {antwort.get('status', '')}")
            self.schlafen(pause)
        raise ApiFehler(0, "Meta braucht zu lange für die Verarbeitung. Nächster Lauf versucht es erneut.")

    def veroeffentlichen(self, container_id: str) -> str:
        return str(self._post(f"{self.user_id}/media_publish", {"creation_id": container_id})["id"])

    def beitrag(self, b: Beitrag, urls: list[str], cover_url: str = "", ki_generiert: bool = False) -> str:
        """Veröffentlicht einen Beitrag. Gibt die Instagram-Media-ID zurück."""
        oben: dict = {}
        if b.typ != "story" and b.text:
            oben["caption"] = b.text
        if ki_generiert:
            oben["is_ai_generated"] = "true"

        if b.typ == "karussell":
            kinder = []
            for url in urls:
                kind = {"is_carousel_item": "true"}
                if ist_video(url):
                    kind.update(media_type="VIDEO", video_url=url)
                else:
                    kind["image_url"] = url
                cid = self.container(kind)
                if ist_video(url):
                    self.warten(cid)
                kinder.append(cid)
            daten = {"media_type": "CAROUSEL", "children": ",".join(kinder), **oben}
        elif b.typ == "reel":
            daten = {"media_type": "REELS", "video_url": urls[0], "share_to_feed": "true", **oben}
            if cover_url:
                daten["cover_url"] = cover_url
        elif b.typ == "story":
            daten = {"media_type": "STORIES", **oben}
            daten["video_url" if ist_video(urls[0]) else "image_url"] = urls[0]
        else:  # bild
            daten = {"image_url": urls[0], **oben}
            if b.alt_text:
                daten["alt_text"] = b.alt_text

        cid = self.container(daten)
        self.warten(cid, pause=30 if b.typ in ("reel", "story", "karussell") else 5)
        return self.veroeffentlichen(cid)
