"""Einstellungen laden und auf sichere Grenzen begrenzen.

Zugangsdaten stehen NIE in der config.json, sondern nur in Umgebungsvariablen
(lokal in einer .env-Datei, auf GitHub als Repository-Secrets).
"""

from __future__ import annotations

import json
import os
from dataclasses import dataclass, field
from pathlib import Path

ORDNER = Path(__file__).resolve().parent.parent

# Harte Grenzen gegen Spam. Pinterest bestraft Massen-Posting, deshalb lassen
# sich diese Werte über die config.json nicht überschreiten.
MAX_PINS_PRO_TAG = 10
MIN_TAGE_ZWISCHEN_PINS = 3
MAX_VARIANTEN = 6
MAX_PINS_PRO_LAUF = 10


@dataclass
class Einstellungen:
    sprache: str = "de"
    board_id: str = ""
    startdatum: str | None = None  # "JJJJ-MM-TT", leer = morgen
    pins_pro_tag: int = 3
    uhrzeiten: list[str] = field(default_factory=lambda: ["10:00", "15:00", "20:00"])
    zeitzone: str = "Europe/Berlin"
    varianten_pro_produkt: int = 4
    tage_zwischen_pins_desselben_produkts: int = 7
    max_pins_pro_lauf: int = 5
    utm_parameter: bool = True
    zufalls_minuten: int = 20
    schrift: str | None = None
    warnungen: list[str] = field(default_factory=list)

    def begrenzen(self) -> "Einstellungen":
        def clamp(name: str, lo: int, hi: int) -> None:
            wert = int(getattr(self, name))
            neu = max(lo, min(hi, wert))
            if neu != wert:
                self.warnungen.append(f"{name}={wert} ist nicht erlaubt, nutze {neu}.")
            setattr(self, name, neu)

        clamp("pins_pro_tag", 1, MAX_PINS_PRO_TAG)
        clamp("tage_zwischen_pins_desselben_produkts", MIN_TAGE_ZWISCHEN_PINS, 60)
        clamp("varianten_pro_produkt", 1, MAX_VARIANTEN)
        clamp("max_pins_pro_lauf", 1, MAX_PINS_PRO_LAUF)
        clamp("zufalls_minuten", 0, 45)
        if self.sprache not in ("de", "en"):
            self.warnungen.append(f"Sprache '{self.sprache}' unbekannt, nutze 'de'.")
            self.sprache = "de"
        if not self.uhrzeiten:
            self.uhrzeiten = ["10:00", "15:00", "20:00"]
        # Mehr Pins pro Tag als Uhrzeiten geht nicht.
        if self.pins_pro_tag > len(self.uhrzeiten):
            self.warnungen.append(
                f"Nur {len(self.uhrzeiten)} Uhrzeiten angegeben, also höchstens so viele Pins pro Tag."
            )
            self.pins_pro_tag = len(self.uhrzeiten)
        return self


def lade_einstellungen(pfad: Path | None = None) -> Einstellungen:
    pfad = pfad or ORDNER / "config.json"
    daten: dict = {}
    if pfad.exists():
        daten = json.loads(pfad.read_text(encoding="utf-8"))
    bekannte = {f for f in Einstellungen.__dataclass_fields__ if f != "warnungen"}
    unbekannt = set(daten) - bekannte - {"_hinweis"}
    e = Einstellungen(**{k: v for k, v in daten.items() if k in bekannte})
    for k in sorted(unbekannt):
        e.warnungen.append(f"Unbekannte Einstellung '{k}' wird ignoriert.")
    # Board-ID darf auch aus der Umgebung kommen (z. B. GitHub-Secret).
    e.board_id = os.environ.get("PINTEREST_BOARD_ID", e.board_id or "")
    return e.begrenzen()


def lade_env_datei(pfad: Path | None = None) -> None:
    """Liest eine einfache .env-Datei (SCHLUESSEL=wert) in die Umgebung.
    Bereits gesetzte Variablen werden nicht überschrieben."""
    pfad = pfad or ORDNER / ".env"
    if not pfad.exists():
        return
    for zeile in pfad.read_text(encoding="utf-8").splitlines():
        zeile = zeile.strip()
        if not zeile or zeile.startswith("#") or "=" not in zeile:
            continue
        k, v = zeile.split("=", 1)
        os.environ.setdefault(k.strip(), v.strip().strip('"').strip("'"))
