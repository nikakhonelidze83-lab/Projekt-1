"""Nur-lesender Zugriff auf die Etsy Open API v3, über den gemeinsamen Login des Repos.

Dieses Modul ruft absichtlich NUR Daten ab. Es gibt keine Funktion, die Inserate,
Preise oder Bestellungen verändert: der Wochenbericht nutzt vom gemeinsamen Client
ausschließlich `get` und `alle_seiten` (beide HTTP GET).

Anmelden: einmal `etsy-auto login` im Hauptordner. Zugangsdaten stehen in der .env im
Hauptordner, der Token in state/tokens.json und wird automatisch erneuert.
"""

from __future__ import annotations

import sys
import time
from pathlib import Path

ORDNER = Path(__file__).resolve().parent

try:
    from etsy_auto import auth
    from etsy_auto.etsy_api import EtsyError as EtsyFehler
except ImportError:  # Repo nicht mit `pip install -e .` installiert: src/ direkt nutzen
    sys.path.insert(0, str(ORDNER.parent / "src"))
    from etsy_auto import auth
    from etsy_auto.etsy_api import EtsyError as EtsyFehler

__all__ = ["EtsyFehler", "EtsyLeser"]


class EtsyLeser:
    """Kleiner Etsy-Zugang, der nur lesen kann."""

    def __init__(self) -> None:
        self._cfg, self._client = auth.verbinden()

    def get(self, pfad: str, parameter: dict | None = None) -> dict:
        return self._client.get(pfad, parameter)

    def alle_seiten(self, pfad: str, parameter: dict | None = None, max_eintraege: int = 5000) -> list:
        return self._client.alle_seiten(pfad, parameter, max_eintraege)

    def shop_id(self) -> int:
        if self._cfg.shop_id:
            return int(self._cfg.shop_id)
        ich = self.get("/users/me")
        if not ich.get("shop_id"):
            raise EtsyFehler("Zu diesem Etsy-Konto wurde kein Shop gefunden.")
        return int(ich["shop_id"])

    def lade_daten(self, tage: int = 90) -> dict:
        """Holt aktive Inserate und Bestellungen der letzten `tage` Tage."""
        shop = self.shop_id()
        seit = int(time.time()) - tage * 86400
        inserate = self.alle_seiten(f"/shops/{shop}/listings", {"state": "active"})
        bestellungen = self.alle_seiten(f"/shops/{shop}/receipts", {"min_created": seit})
        return {"shop_id": shop, "inserate": inserate, "bestellungen": bestellungen}
