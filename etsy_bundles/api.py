"""Minimaler Etsy-Open-API-v3-Client (nur Python-Standardbibliothek).

Zugangsdaten kommen ausschliesslich aus Umgebungsvariablen (oder einer
.env-Datei, die nie ins Repo gehoert):

    ETSY_KEYSTRING      App-Keystring aus dem Etsy-Entwicklerportal
    ETSY_SHARED_SECRET  Shared Secret der App
    ETSY_ACCESS_TOKEN   OAuth-Token (Scopes: transactions_r, listings_r,
                        fuer --anlegen zusaetzlich listings_w)
    ETSY_SHOP_ID        Numerische Shop-ID

Der x-api-key-Header ist laut Etsy "keystring:shared_secret".
"""

from __future__ import annotations

import json
import os
import time
import urllib.error
import urllib.parse
import urllib.request
from pathlib import Path

BASIS_URL = "https://api.etsy.com/v3/application"


class EtsyFehler(RuntimeError):
    pass


def lade_env_datei(pfad: str | Path = ".env") -> None:
    """Liest KEY=WERT-Zeilen aus einer .env-Datei, ohne vorhandene Werte zu ueberschreiben."""
    pfad = Path(pfad)
    if not pfad.exists():
        return
    for zeile in pfad.read_text(encoding="utf-8").splitlines():
        zeile = zeile.strip()
        if not zeile or zeile.startswith("#") or "=" not in zeile:
            continue
        schluessel, wert = zeile.split("=", 1)
        os.environ.setdefault(schluessel.strip(), wert.strip().strip('"').strip("'"))


class EtsyClient:
    def __init__(self, keystring: str, shared_secret: str, access_token: str, shop_id: str):
        fehlend = [n for n, w in [("ETSY_KEYSTRING", keystring), ("ETSY_SHARED_SECRET", shared_secret),
                                  ("ETSY_ACCESS_TOKEN", access_token), ("ETSY_SHOP_ID", shop_id)] if not w]
        if fehlend:
            raise EtsyFehler("Es fehlen Zugangsdaten: " + ", ".join(fehlend)
                             + ". Bitte als Umgebungsvariablen oder in .env setzen.")
        self.api_key = f"{keystring}:{shared_secret}"
        self.token = access_token
        self.shop_id = shop_id

    @classmethod
    def aus_umgebung(cls) -> "EtsyClient":
        lade_env_datei(Path(__file__).parent / ".env")
        lade_env_datei(".env")
        return cls(
            os.environ.get("ETSY_KEYSTRING", ""),
            os.environ.get("ETSY_SHARED_SECRET", ""),
            os.environ.get("ETSY_ACCESS_TOKEN", ""),
            os.environ.get("ETSY_SHOP_ID", ""),
        )

    def _anfrage(self, methode: str, pfad: str, params: dict | None = None,
                 daten: dict | None = None) -> dict:
        url = BASIS_URL + pfad
        if params:
            url += "?" + urllib.parse.urlencode(params, doseq=True)
        body = urllib.parse.urlencode(daten, doseq=True).encode() if daten else None
        anfrage = urllib.request.Request(url, data=body, method=methode)
        anfrage.add_header("x-api-key", self.api_key)
        anfrage.add_header("Authorization", f"Bearer {self.token}")
        if body is not None:
            anfrage.add_header("Content-Type", "application/x-www-form-urlencoded")
        for versuch in range(4):
            try:
                with urllib.request.urlopen(anfrage, timeout=30) as antwort:
                    return json.loads(antwort.read().decode() or "{}")
            except urllib.error.HTTPError as fehler:
                if fehler.code == 429 and versuch < 3:
                    time.sleep(2 ** versuch)
                    continue
                text = fehler.read().decode(errors="replace")[:500]
                raise EtsyFehler(f"Etsy-API {methode} {pfad} -> HTTP {fehler.code}: {text}") from None
        raise EtsyFehler("Etsy-API: zu viele Anfragen (429)")

    def _alle_seiten(self, pfad: str, params: dict | None = None, max_eintraege: int = 5000):
        params = dict(params or {})
        params["limit"] = 100
        offset = 0
        while offset < max_eintraege:
            params["offset"] = offset
            seite = self._anfrage("GET", pfad, params)
            ergebnisse = seite.get("results", [])
            yield from ergebnisse
            if len(ergebnisse) < 100:
                break
            offset += 100

    # --- Lesen -----------------------------------------------------------
    def transaktionen(self, max_eintraege: int = 5000) -> list[dict]:
        """Verkaufte Positionen (getShopReceiptTransactionsByShop, Scope transactions_r)."""
        return list(self._alle_seiten(f"/shops/{self.shop_id}/transactions", max_eintraege=max_eintraege))

    def aktive_listings(self) -> list[dict]:
        """Aktive Listings des Shops (getListingsByShop)."""
        return list(self._alle_seiten(f"/shops/{self.shop_id}/listings", {"state": "active"}))

    # --- Schreiben (nur mit Schalter) ------------------------------------
    def entwurf_anlegen(self, daten: dict) -> dict:
        """Legt ein Listing als ENTWURF an (createDraftListing). Es wird nichts veroeffentlicht."""
        return self._anfrage("POST", f"/shops/{self.shop_id}/listings", daten=daten)
