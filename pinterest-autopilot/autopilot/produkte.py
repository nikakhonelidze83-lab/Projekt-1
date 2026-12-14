"""Produktliste aus einer CSV-Datei lesen."""

from __future__ import annotations

import csv
import re
from dataclasses import dataclass, field
from pathlib import Path


@dataclass
class Produkt:
    id: str
    titel: str
    link: str
    bilder: list[str]
    beschreibung: str = ""
    keywords: list[str] = field(default_factory=list)


class ProduktFehler(ValueError):
    pass


def _slug(text: str) -> str:
    s = re.sub(r"[^a-z0-9]+", "-", text.lower()).strip("-")
    return s[:40] or "produkt"


def lese_produkte(pfad: Path) -> list[Produkt]:
    """Erwartete Spalten: id (optional), titel, link, bilder, beschreibung, keywords.

    - bilder: eine oder mehrere Bild-URLs oder Dateipfade, getrennt mit |
    - keywords: Suchbegriffe, getrennt mit Komma
    """
    if not pfad.exists():
        raise ProduktFehler(f"Produktdatei nicht gefunden: {pfad}")
    produkte: list[Produkt] = []
    gesehen: set[str] = set()
    with pfad.open(encoding="utf-8-sig", newline="") as f:
        leser = csv.DictReader(f)
        spalten = {s.strip().lower() for s in (leser.fieldnames or [])}
        fehlend = {"titel", "link", "bilder"} - spalten
        if fehlend:
            raise ProduktFehler(f"In {pfad.name} fehlen die Spalten: {', '.join(sorted(fehlend))}")
        for nr, roh in enumerate(leser, start=2):
            z = {(k or "").strip().lower(): (v or "").strip() for k, v in roh.items()}
            if not z.get("titel"):
                continue  # leere Zeile
            if not z.get("link", "").startswith(("http://", "https://")):
                raise ProduktFehler(f"Zeile {nr}: 'link' muss mit https:// beginnen.")
            bilder = [b.strip() for b in z.get("bilder", "").split("|") if b.strip()]
            if not bilder:
                raise ProduktFehler(f"Zeile {nr}: mindestens ein Bild angeben.")
            pid = z.get("id") or _slug(z["titel"])
            if pid in gesehen:
                raise ProduktFehler(f"Zeile {nr}: id '{pid}' kommt doppelt vor.")
            gesehen.add(pid)
            produkte.append(
                Produkt(
                    id=pid,
                    titel=z["titel"],
                    link=z["link"],
                    bilder=bilder,
                    beschreibung=z.get("beschreibung", ""),
                    keywords=[k.strip() for k in z.get("keywords", "").split(",") if k.strip()],
                )
            )
    return produkte
