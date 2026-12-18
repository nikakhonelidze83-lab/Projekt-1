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

# Harte Grenzen. Instagram erlaubt zwar bis zu 100 API-Beiträge am Tag, aber
# Massen-Posting schadet der Reichweite. Diese Werte lassen sich über die
# config.json nicht überschreiten.
MAX_BEITRAEGE_PRO_TAG = 5
MIN_STUNDEN_ABSTAND = 1
MAX_BEITRAEGE_PRO_LAUF = 5
MAX_VERSPAETUNG_STUNDEN = 48


@dataclass
class Konto:
    name: str
    aktiv: bool = False
    beitraege_pro_tag: int = 2
    min_stunden_abstand: float = 3
    ki_generiert: bool = False
    token_variable: str = ""
    user_id_variable: str = ""

    @property
    def token(self) -> str:
        return os.environ.get(self.token_variable, "")

    @property
    def user_id(self) -> str:
        return os.environ.get(self.user_id_variable, "")


@dataclass
class Einstellungen:
    zeitzone: str = "Europe/Berlin"
    api_version: str = "v27.0"
    medien_basis_url: str = ""
    max_beitraege_pro_lauf: int = 2
    max_verspaetung_stunden: float = 12
    konten: dict[str, Konto] = field(default_factory=dict)
    warnungen: list[str] = field(default_factory=list)

    def begrenzen(self) -> "Einstellungen":
        def clamp(obj, name: str, lo: float, hi: float, wo: str = "") -> None:
            wert = getattr(obj, name)
            neu = max(lo, min(hi, wert))
            if neu != wert:
                self.warnungen.append(f"{wo}{name}={wert} ist nicht erlaubt, nutze {neu}.")
            setattr(obj, name, neu)

        clamp(self, "max_beitraege_pro_lauf", 1, MAX_BEITRAEGE_PRO_LAUF)
        clamp(self, "max_verspaetung_stunden", 1, MAX_VERSPAETUNG_STUNDEN)
        for k in self.konten.values():
            clamp(k, "beitraege_pro_tag", 1, MAX_BEITRAEGE_PRO_TAG, f"{k.name}: ")
            clamp(k, "min_stunden_abstand", MIN_STUNDEN_ABSTAND, 24, f"{k.name}: ")
        return self


def _konto(name: str, daten: dict, warnungen: list[str]) -> Konto:
    bekannte = {f for f in Konto.__dataclass_fields__ if f != "name"}
    for k in sorted(set(daten) - bekannte - {"_hinweis"}):
        warnungen.append(f"{name}: unbekannte Einstellung '{k}' wird ignoriert.")
    k = Konto(name=name, **{x: v for x, v in daten.items() if x in bekannte})
    gross = name.upper()
    k.token_variable = k.token_variable or f"IG_{gross}_TOKEN"
    k.user_id_variable = k.user_id_variable or f"IG_{gross}_USER_ID"
    return k


def lade_einstellungen(pfad: Path | None = None) -> Einstellungen:
    pfad = pfad or ORDNER / "config.json"
    daten: dict = json.loads(pfad.read_text(encoding="utf-8")) if pfad.exists() else {}
    warnungen: list[str] = []
    bekannte = {f for f in Einstellungen.__dataclass_fields__ if f not in ("warnungen", "konten")}
    for k in sorted(set(daten) - bekannte - {"_hinweis", "konten"}):
        warnungen.append(f"Unbekannte Einstellung '{k}' wird ignoriert.")
    konten = {n: _konto(n, d or {}, warnungen) for n, d in (daten.get("konten") or {}).items()}
    e = Einstellungen(konten=konten, warnungen=warnungen,
                      **{k: v for k, v in daten.items() if k in bekannte})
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
