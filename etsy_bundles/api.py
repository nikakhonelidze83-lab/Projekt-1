"""Etsy-Zugang fuer die Bundles, ueber den gemeinsamen Login des Repos.

Es gibt im ganzen Repo nur noch EINEN Etsy-Login: `etsy-auto login` im Hauptordner.
Zugangsdaten stehen in der .env im Hauptordner (ETSY_KEYSTRING, ETSY_SHARED_SECRET,
optional ETSY_SHOP_ID), der Token in state/tokens.json. Er wird automatisch erneuert.
"""

from __future__ import annotations

import sys
from pathlib import Path

try:
    from etsy_auto import auth
    from etsy_auto.etsy_api import EtsyError as EtsyFehler
except ImportError:  # Repo nicht mit `pip install -e .` installiert: src/ direkt nutzen
    sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
    from etsy_auto import auth
    from etsy_auto.etsy_api import EtsyError as EtsyFehler

__all__ = ["EtsyClient", "EtsyFehler"]


class EtsyClient:
    """Duenne Huelle um den gemeinsamen Client mit den drei Aufrufen, die die Bundles brauchen."""

    def __init__(self, etsy, shop_id: int):
        self._etsy = etsy
        self.shop_id = shop_id

    @classmethod
    def aus_umgebung(cls) -> "EtsyClient":
        cfg, etsy = auth.verbinden()
        return cls(etsy, auth.shop_id(cfg, etsy))

    # --- Lesen -----------------------------------------------------------
    def transaktionen(self, max_eintraege: int = 5000) -> list[dict]:
        """Verkaufte Positionen (getShopReceiptTransactionsByShop)."""
        return self._etsy.get_transactions(self.shop_id, max_eintraege=max_eintraege)

    def aktive_listings(self) -> list[dict]:
        """Aktive Listings des Shops (getListingsByShop)."""
        return self._etsy.get_listings(self.shop_id, "active")

    # --- Schreiben (nur mit Schalter --anlegen) --------------------------
    def entwurf_anlegen(self, daten: dict) -> dict:
        """Legt ein Listing als ENTWURF an (createDraftListing). Es wird nichts veroeffentlicht."""
        return self._etsy.create_draft_listing(self.shop_id, daten)
