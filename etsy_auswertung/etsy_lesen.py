"""Nur-lesender Zugriff auf die offizielle Etsy Open API v3.

Dieses Modul kann absichtlich NUR Daten abrufen (HTTP GET). Es gibt keine
Funktion, die Inserate, Preise oder Bestellungen verändert. Die einzige
POST-Anfrage ist der Token-Tausch beim Etsy-Login-Server (OAuth), der nichts
in deinem Shop ändert.

Zugangsdaten kommen ausschließlich aus Umgebungsvariablen bzw. einer lokalen
.env-Datei, nie aus dem Code.
"""

from __future__ import annotations

import json
import os
import time
import urllib.error
import urllib.parse
import urllib.request
from pathlib import Path

API_BASIS = "https://api.etsy.com/v3/application"
TOKEN_URL = "https://api.etsy.com/v3/public/oauth/token"
ORDNER = Path(__file__).resolve().parent
TOKEN_DATEI = ORDNER / ".etsy_token.json"  # steht in .gitignore


class EtsyFehler(RuntimeError):
    pass


def lade_env() -> None:
    """Liest etsy_auswertung/.env und die .env im Hauptordner (SCHLUESSEL=wert)."""
    for pfad in (ORDNER / ".env", ORDNER.parent / ".env"):
        if pfad.exists():
            _lies_env_datei(pfad)


def _lies_env_datei(pfad: Path) -> None:
    for zeile in pfad.read_text(encoding="utf-8").splitlines():
        zeile = zeile.strip()
        if not zeile or zeile.startswith("#") or "=" not in zeile:
            continue
        schluessel, wert = zeile.split("=", 1)
        os.environ.setdefault(schluessel.strip(), wert.strip().strip('"').strip("'"))


def api_key() -> str:
    """Keystring der Etsy-App (ETSY_KEYSTRING, wie im restlichen Projekt; ETSY_API_KEY geht auch)."""
    if os.environ.get("ETSY_API_KEY", "").strip() and not os.environ.get("ETSY_KEYSTRING", "").strip():
        return os.environ["ETSY_API_KEY"].strip()
    return _pflicht("ETSY_KEYSTRING")


def _pflicht(name: str) -> str:
    wert = os.environ.get(name, "").strip()
    if not wert:
        raise EtsyFehler(
            f"Die Einstellung {name} fehlt. Trage sie in etsy_auswertung/.env ein "
            "(Vorlage: .env.beispiel) oder setze sie als Umgebungsvariable."
        )
    return wert


class EtsyLeser:
    """Kleiner Etsy-Client, der nur lesen kann."""

    def __init__(self) -> None:
        self.api_key = api_key()
        self.shared_secret = _pflicht("ETSY_SHARED_SECRET")
        self._access_token: str | None = None
        self._ablauf = 0.0

    # ---------- Anmeldung ----------
    def _refresh_token(self) -> str:
        if TOKEN_DATEI.exists():
            try:
                gespeichert = json.loads(TOKEN_DATEI.read_text(encoding="utf-8"))
                if gespeichert.get("refresh_token"):
                    return gespeichert["refresh_token"]
            except (OSError, json.JSONDecodeError):
                pass
        return _pflicht("ETSY_REFRESH_TOKEN")

    def _hole_access_token(self) -> str:
        if self._access_token and time.time() < self._ablauf - 60:
            return self._access_token
        daten = urllib.parse.urlencode(
            {
                "grant_type": "refresh_token",
                "client_id": self.api_key,
                "refresh_token": self._refresh_token(),
            }
        ).encode()
        anfrage = urllib.request.Request(
            TOKEN_URL,
            data=daten,
            method="POST",
            headers={"Content-Type": "application/x-www-form-urlencoded"},
        )
        try:
            with urllib.request.urlopen(anfrage, timeout=30) as antwort:
                token = json.load(antwort)
        except urllib.error.HTTPError as fehler:
            raise EtsyFehler(
                "Etsy hat die Anmeldung abgelehnt. Der Refresh-Token ist vermutlich "
                "abgelaufen (gilt 90 Tage). Hol dir einen neuen, siehe README. "
                f"Antwort von Etsy: {fehler.code} {fehler.read().decode(errors='ignore')[:200]}"
            ) from None
        self._access_token = token["access_token"]
        self._ablauf = time.time() + int(token.get("expires_in", 3600))
        # Etsy kann einen neuen Refresh-Token mitschicken: lokal merken.
        if token.get("refresh_token"):
            try:
                TOKEN_DATEI.write_text(
                    json.dumps({"refresh_token": token["refresh_token"]}), encoding="utf-8"
                )
                os.chmod(TOKEN_DATEI, 0o600)
            except OSError:
                pass
        return self._access_token

    # ---------- Lesen ----------
    def get(self, pfad: str, parameter: dict | None = None) -> dict:
        url = API_BASIS + pfad
        if parameter:
            url += "?" + urllib.parse.urlencode(parameter)
        for versuch in range(4):
            anfrage = urllib.request.Request(
                url,
                method="GET",
                headers={
                    "x-api-key": f"{self.api_key}:{self.shared_secret}",
                    "Authorization": f"Bearer {self._hole_access_token()}",
                    "Accept": "application/json",
                },
            )
            try:
                with urllib.request.urlopen(anfrage, timeout=30) as antwort:
                    return json.load(antwort)
            except urllib.error.HTTPError as fehler:
                if fehler.code == 429 and versuch < 3:  # zu viele Anfragen: kurz warten
                    time.sleep(2 ** versuch)
                    continue
                raise EtsyFehler(
                    f"Etsy-Anfrage {pfad} fehlgeschlagen: {fehler.code} "
                    f"{fehler.read().decode(errors='ignore')[:200]}"
                ) from None
        raise EtsyFehler(f"Etsy-Anfrage {pfad} fehlgeschlagen (zu viele Anfragen).")

    def alle_seiten(self, pfad: str, parameter: dict | None = None, max_eintraege: int = 5000) -> list:
        ergebnisse: list = []
        offset = 0
        while len(ergebnisse) < max_eintraege:
            seite = self.get(pfad, {**(parameter or {}), "limit": 100, "offset": offset})
            treffer = seite.get("results", [])
            ergebnisse.extend(treffer)
            if len(treffer) < 100:
                break
            offset += 100
        return ergebnisse

    def shop_id(self) -> int:
        eigene = os.environ.get("ETSY_SHOP_ID", "").strip()
        if eigene:
            return int(eigene)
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
