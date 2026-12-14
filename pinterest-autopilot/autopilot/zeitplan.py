"""Pins über Wochen verteilt einplanen und den Zeitplan speichern.

Regeln:
- höchstens `pins_pro_tag` Pins pro Tag, zu festen Uhrzeiten (+/- etwas Zufall)
- pro Produkt höchstens ein Pin pro Tag und mindestens
  `tage_zwischen_pins_desselben_produkts` Tage Abstand zwischen seinen Pins
- Produkte werden reihum eingeplant: erst Variante 1 aller Produkte,
  dann Variante 2 usw.
- Erneutes Planen ergänzt nur neue Produkte/Varianten, bestehende Einträge
  bleiben unverändert.
"""

from __future__ import annotations

import hashlib
import json
from dataclasses import asdict, dataclass, field
from datetime import date, datetime, time, timedelta
from pathlib import Path
from zoneinfo import ZoneInfo

from .config import Einstellungen
from .varianten import PinVariante

GEPLANT = "geplant"
GEPOSTET = "gepostet"
FEHLER = "fehler"


@dataclass
class Eintrag:
    id: str
    produkt_id: str
    variante: int
    titel: str
    beschreibung: str
    link: str
    alt_text: str
    bildquelle: str
    stil: int
    geplant_fuer: str  # ISO-Zeit mit Zeitzone
    bild_datei: str | None = None
    status: str = GEPLANT
    pin_id: str | None = None
    gepostet_am: str | None = None
    fehler: str | None = None
    versuche: int = 0

    @property
    def zeitpunkt(self) -> datetime:
        return datetime.fromisoformat(self.geplant_fuer)


@dataclass
class Zeitplan:
    eintraege: list[Eintrag] = field(default_factory=list)

    @classmethod
    def laden(cls, pfad: Path) -> "Zeitplan":
        if not pfad.exists():
            return cls()
        roh = json.loads(pfad.read_text(encoding="utf-8"))
        return cls([Eintrag(**e) for e in roh.get("eintraege", [])])

    def speichern(self, pfad: Path) -> None:
        pfad.parent.mkdir(parents=True, exist_ok=True)
        self.eintraege.sort(key=lambda e: e.geplant_fuer)
        daten = {"eintraege": [asdict(e) for e in self.eintraege]}
        tmp = pfad.with_suffix(".tmp")
        tmp.write_text(json.dumps(daten, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
        tmp.replace(pfad)

    def faellig(self, jetzt: datetime) -> list[Eintrag]:
        return sorted(
            (e for e in self.eintraege if e.status == GEPLANT and e.zeitpunkt <= jetzt),
            key=lambda e: e.geplant_fuer,
        )


def eintrag_id(produkt_id: str, variante: int) -> str:
    return f"{produkt_id}--v{variante + 1}"


def _jitter(schluessel: str, max_minuten: int) -> int:
    """Gleichbleibende 'Zufalls'-Verschiebung, damit Pins nicht auf die Minute
    genau gleich kommen, der Plan aber reproduzierbar bleibt."""
    if max_minuten <= 0:
        return 0
    h = int(hashlib.sha256(schluessel.encode()).hexdigest(), 16)
    return h % (2 * max_minuten + 1) - max_minuten


def _reihum(varianten_pro_produkt: list[list[PinVariante]]) -> list[PinVariante]:
    reihe: list[PinVariante] = []
    runde = 0
    while True:
        neu = [vs[runde] for vs in varianten_pro_produkt if runde < len(vs)]
        if not neu:
            return reihe
        reihe.extend(neu)
        runde += 1


def planen(
    zeitplan: Zeitplan,
    varianten_pro_produkt: list[list[PinVariante]],
    e: Einstellungen,
    heute: date | None = None,
) -> list[Eintrag]:
    """Plant alle noch nicht vorhandenen Varianten ein. Gibt die neuen Einträge zurück."""
    tz = ZoneInfo(e.zeitzone)
    heute = heute or datetime.now(tz).date()
    start = date.fromisoformat(e.startdatum) if e.startdatum else heute + timedelta(days=1)
    start = max(start, heute + timedelta(days=1))
    abstand = e.tage_zwischen_pins_desselben_produkts
    uhrzeiten = [time.fromisoformat(u) for u in e.uhrzeiten[: e.pins_pro_tag]]

    vorhandene_ids = {x.id for x in zeitplan.eintraege}
    belegung: dict[date, int] = {}
    produkte_am_tag: dict[date, set[str]] = {}
    letzter_tag: dict[str, date] = {}
    for x in zeitplan.eintraege:
        if x.status == FEHLER:
            continue
        d = x.zeitpunkt.astimezone(tz).date()
        belegung[d] = belegung.get(d, 0) + 1
        produkte_am_tag.setdefault(d, set()).add(x.produkt_id)
        if x.produkt_id not in letzter_tag or d > letzter_tag[x.produkt_id]:
            letzter_tag[x.produkt_id] = d

    warteschlange = [
        v for v in _reihum(varianten_pro_produkt) if eintrag_id(v.produkt_id, v.variante) not in vorhandene_ids
    ]
    neue: list[Eintrag] = []
    tag = start
    sicherheit = 0
    while warteschlange:
        sicherheit += 1
        if sicherheit > 3650:  # 10 Jahre: dann stimmt etwas nicht
            raise RuntimeError("Zeitplan konnte nicht erstellt werden.")
        frei = e.pins_pro_tag - belegung.get(tag, 0)
        heute_produkte = produkte_am_tag.setdefault(tag, set())
        for v in list(warteschlange):
            if frei <= 0:
                break
            letzter = letzter_tag.get(v.produkt_id)
            if v.produkt_id in heute_produkte or (letzter and (tag - letzter).days < abstand):
                continue
            slot = belegung.get(tag, 0)
            uhr = uhrzeiten[slot % len(uhrzeiten)]
            eid = eintrag_id(v.produkt_id, v.variante)
            zeitpunkt = datetime.combine(tag, uhr, tzinfo=tz) + timedelta(
                minutes=_jitter(eid, e.zufalls_minuten)
            )
            neue.append(
                Eintrag(
                    id=eid,
                    produkt_id=v.produkt_id,
                    variante=v.variante,
                    titel=v.titel,
                    beschreibung=v.beschreibung,
                    link=v.link,
                    alt_text=v.alt_text,
                    bildquelle=v.bildquelle,
                    stil=v.stil,
                    geplant_fuer=zeitpunkt.isoformat(timespec="minutes"),
                )
            )
            belegung[tag] = slot + 1
            heute_produkte.add(v.produkt_id)
            letzter_tag[v.produkt_id] = tag
            warteschlange.remove(v)
            frei -= 1
        tag += timedelta(days=1)

    zeitplan.eintraege.extend(neue)
    return neue
