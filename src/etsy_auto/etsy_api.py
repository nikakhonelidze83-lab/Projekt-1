"""Schlanker Client für die Etsy Open API v3."""

from __future__ import annotations

import time
from pathlib import Path

import requests

BASE_URL = "https://api.etsy.com/v3/application"


class EtsyError(RuntimeError):
    pass


class EtsyClient:
    def __init__(self, api_key_header: str, access_token: str, session: requests.Session | None = None):
        self.session = session or requests.Session()
        self.session.headers.update({"x-api-key": api_key_header, "Authorization": f"Bearer {access_token}"})

    def _request(self, method: str, path: str, **kwargs) -> dict:
        for attempt in range(3):
            resp = self.session.request(method, f"{BASE_URL}{path}", timeout=60, **kwargs)
            if resp.status_code == 429 and attempt < 2:
                time.sleep(int(resp.headers.get("Retry-After", 2)))
                continue
            if resp.status_code >= 400:
                raise EtsyError(f"{method} {path} fehlgeschlagen ({resp.status_code}): {resp.text[:500]}")
            return resp.json() if resp.content else {}
        raise EtsyError(f"{method} {path}: zu viele Anfragen")

    # --- Lesen ------------------------------------------------------------
    def get(self, path: str, params: dict | None = None) -> dict:
        return self._request("GET", path, params=params)

    def alle_seiten(self, path: str, params: dict | None = None, max_eintraege: int = 5000) -> list[dict]:
        """Holt eine Liste seitenweise (je 100) bis zum Ende oder bis max_eintraege."""
        ergebnisse: list[dict] = []
        offset = 0
        while len(ergebnisse) < max_eintraege:
            seite = self.get(path, {**(params or {}), "limit": 100, "offset": offset})
            treffer = seite.get("results", [])
            ergebnisse.extend(treffer)
            if len(treffer) < 100:
                break
            offset += 100
        return ergebnisse[:max_eintraege]

    def get_me(self) -> dict:
        return self.get("/users/me")

    def get_listings(self, shop_id: int, state: str = "active") -> list[dict]:
        return self.alle_seiten(f"/shops/{shop_id}/listings", {"state": state})

    def get_transactions(self, shop_id: int, max_eintraege: int = 5000) -> list[dict]:
        return self.alle_seiten(f"/shops/{shop_id}/transactions", max_eintraege=max_eintraege)

    def get_receipts(self, shop_id: int, min_created: int | None = None) -> list[dict]:
        params = {"min_created": min_created} if min_created else None
        return self.alle_seiten(f"/shops/{shop_id}/receipts", params)

    def get_shops_for_user(self, user_id: int) -> dict:
        return self._request("GET", f"/users/{user_id}/shops")

    def get_seller_taxonomy(self) -> dict:
        return self._request("GET", "/seller-taxonomy/nodes")

    # --- Schreiben ----------------------------------------------------------
    def create_draft_listing(self, shop_id: int, listing: dict) -> dict:
        data = dict(listing)
        for key in ("tags", "materials", "styles"):
            if isinstance(data.get(key), list):
                data[key] = ",".join(data[key])
        data.setdefault("type", "download")
        return self._request("POST", f"/shops/{shop_id}/listings", data=data)

    def upload_image(self, shop_id: int, listing_id: int, image_path: Path, rank: int = 1) -> dict:
        with open(image_path, "rb") as fh:
            return self._request(
                "POST",
                f"/shops/{shop_id}/listings/{listing_id}/images",
                files={"image": (image_path.name, fh)},
                data={"rank": rank},
            )

    def upload_file(self, shop_id: int, listing_id: int, file_path: Path, rank: int = 1) -> dict:
        with open(file_path, "rb") as fh:
            return self._request(
                "POST",
                f"/shops/{shop_id}/listings/{listing_id}/files",
                files={"file": (file_path.name, fh)},
                data={"name": file_path.name, "rank": rank},
            )

    def activate_listing(self, shop_id: int, listing_id: int) -> dict:
        return self._request("PATCH", f"/shops/{shop_id}/listings/{listing_id}", data={"state": "active"})
