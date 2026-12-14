"""Auswertung der Etsy-Daten: Produkte, Tags/Suchbegriffe, Preise, Empfehlungen.

Reine Rechenlogik ohne Netzwerkzugriff, damit sie mit Beispieldaten getestet
werden kann.
"""

from __future__ import annotations

import csv
import json
import statistics
from collections import defaultdict
from dataclasses import dataclass, field
from datetime import date, datetime, timedelta, timezone
from pathlib import Path

STORNIERT = {"canceled", "cancelled", "fully refunded"}
PREISSTUFEN = [(0, 3), (3, 5), (5, 10), (10, 20), (20, 50), (50, None)]
ETSY_MAX_TAGS = 13


# ---------------------------------------------------------------- Datenmodell
@dataclass
class Inserat:
    id: int
    titel: str
    tags: list[str]
    preis: float
    waehrung: str
    aufrufe: int
    favoriten: int
    url: str = ""
    erstellt: datetime | None = None


@dataclass
class Verkauf:
    inserat_id: int
    titel: str
    menge: int
    preis: float  # Stückpreis
    zeit: datetime
    bestell_id: int

    @property
    def umsatz(self) -> float:
        return self.menge * self.preis


@dataclass
class ProduktZeile:
    inserat_id: int
    titel: str
    preis: float | None
    stueck_woche: int = 0
    umsatz_woche: float = 0.0
    stueck_vorwoche: int = 0
    stueck_90: int = 0
    umsatz_90: float = 0.0
    aufrufe: int = 0
    aufrufe_woche: int | None = None
    favoriten: int = 0
    tags: list[str] = field(default_factory=list)
    alter_tage: int | None = None
    aktiv: bool = True

    @property
    def conversion_woche(self) -> float | None:
        if not self.aufrufe_woche:
            return None
        return self.stueck_woche / self.aufrufe_woche

    @property
    def conversion_gesamt(self) -> float | None:
        if not self.aufrufe:
            return None
        return self.stueck_90 / self.aufrufe


def geld(wert: float, waehrung: str = "EUR") -> str:
    """1234.5 -> '1.234,50 €'"""
    text = f"{wert:,.2f}".replace(",", "X").replace(".", ",").replace("X", ".")
    return f"{text} {'€' if waehrung == 'EUR' else waehrung}"


# ---------------------------------------------------------------- Einlesen
def _geld(wert: dict | None) -> float:
    if not wert:
        return 0.0
    return wert.get("amount", 0) / (wert.get("divisor") or 100)


def _zeit(sekunden: int | None) -> datetime | None:
    if not sekunden:
        return None
    return datetime.fromtimestamp(int(sekunden), tz=timezone.utc)


def inserate_aus_api(rohdaten: list[dict]) -> list[Inserat]:
    ergebnis = []
    for r in rohdaten:
        preis = r.get("price") or {}
        ergebnis.append(
            Inserat(
                id=int(r["listing_id"]),
                titel=r.get("title", "").strip(),
                tags=[t.strip().lower() for t in r.get("tags", []) if t.strip()],
                preis=_geld(preis),
                waehrung=preis.get("currency_code", "EUR"),
                aufrufe=int(r.get("views") or 0),
                favoriten=int(r.get("num_favorers") or 0),
                url=r.get("url", ""),
                erstellt=_zeit(r.get("original_creation_timestamp") or r.get("created_timestamp")),
            )
        )
    return ergebnis


def verkaeufe_aus_api(bestellungen: list[dict]) -> list[Verkauf]:
    ergebnis = []
    for b in bestellungen:
        if str(b.get("status", "")).lower() in STORNIERT:
            continue
        for t in b.get("transactions", []):
            zeit = _zeit(t.get("paid_timestamp") or t.get("created_timestamp") or b.get("created_timestamp"))
            if zeit is None or not t.get("listing_id"):
                continue
            ergebnis.append(
                Verkauf(
                    inserat_id=int(t["listing_id"]),
                    titel=t.get("title", "").strip(),
                    menge=int(t.get("quantity") or 1),
                    preis=_geld(t.get("price")),
                    zeit=zeit,
                    bestell_id=int(b.get("receipt_id") or 0),
                )
            )
    return ergebnis


def lade_suchbegriffe(pfad: Path) -> list[tuple[str, int]]:
    """Optionale CSV mit Suchbegriffen aus Etsy-Statistiken: Spalten Begriff;Besuche."""
    if not pfad.exists():
        return []
    text = pfad.read_text(encoding="utf-8-sig")
    trenner = ";" if text.count(";") >= text.count(",") else ","
    zeilen = []
    for zeile in csv.reader(text.splitlines(), delimiter=trenner):
        if len(zeile) < 2:
            continue
        begriff, besuche = zeile[0].strip(), zeile[1].strip().replace(".", "")
        if not besuche.isdigit():
            continue  # Kopfzeile o. Ä.
        zeilen.append((begriff.lower(), int(besuche)))
    return sorted(zeilen, key=lambda z: -z[1])


# ---------------------------------------------------------------- Verlauf der Aufrufe
def speichere_aufrufe(ordner: Path, inserate: list[Inserat], heute: date) -> None:
    ordner.mkdir(parents=True, exist_ok=True)
    daten = {str(i.id): i.aufrufe for i in inserate}
    (ordner / f"aufrufe-{heute.isoformat()}.json").write_text(json.dumps(daten), encoding="utf-8")


def aufrufe_vor_einer_woche(ordner: Path, heute: date) -> tuple[dict[int, int], date | None]:
    """Sucht den Stand der Aufrufe, der 5 bis 10 Tage alt ist (am nächsten an 7 Tagen)."""
    if not ordner.exists():
        return {}, None
    kandidaten = []
    for datei in ordner.glob("aufrufe-*.json"):
        try:
            tag = date.fromisoformat(datei.stem.removeprefix("aufrufe-"))
        except ValueError:
            continue
        alter = (heute - tag).days
        if 5 <= alter <= 10:
            kandidaten.append((abs(alter - 7), tag, datei))
    if not kandidaten:
        return {}, None
    _, tag, datei = min(kandidaten)
    roh = json.loads(datei.read_text(encoding="utf-8"))
    return {int(k): int(v) for k, v in roh.items()}, tag


# ---------------------------------------------------------------- Auswertung
@dataclass
class Bericht:
    heute: date
    waehrung: str
    woche: dict
    vorwoche: dict
    produkte: list[ProduktZeile]
    tags: list[dict]
    titelwoerter: list[dict]
    preisstufen: list[dict]
    suchbegriffe: list[tuple[str, int]]
    empfehlungen: list[str]
    aufrufe_vergleich_von: date | None


def _kennzahlen(verkaeufe: list[Verkauf]) -> dict:
    return {
        "umsatz": round(sum(v.umsatz for v in verkaeufe), 2),
        "bestellungen": len({v.bestell_id for v in verkaeufe}),
        "stueck": sum(v.menge for v in verkaeufe),
    }


def _preisstufe(preis: float) -> str:
    for unten, oben in PREISSTUFEN:
        if oben is None and preis >= unten:
            return f"ab {unten} €"
        if oben is not None and unten <= preis < oben:
            return f"{unten}–{oben} €"
    return "unbekannt"


def _gruppen_statistik(gruppen: dict[str, list[ProduktZeile]], mindestens: int = 1) -> list[dict]:
    zeilen = []
    for name, liste in gruppen.items():
        if len(liste) < mindestens:
            continue
        stueck = sum(p.stueck_90 for p in liste)
        umsatz = sum(p.umsatz_90 for p in liste)
        aufrufe = sum(p.aufrufe for p in liste)
        zeilen.append(
            {
                "name": name,
                "inserate": len(liste),
                "stueck_90": stueck,
                "umsatz_90": round(umsatz, 2),
                "umsatz_pro_inserat": round(umsatz / len(liste), 2),
                "aufrufe_pro_inserat": round(aufrufe / len(liste)),
                "verkauft_anteil": round(sum(1 for p in liste if p.stueck_90) / len(liste), 2),
            }
        )
    return sorted(zeilen, key=lambda z: (-z["umsatz_pro_inserat"], -z["stueck_90"], z["name"]))


FUELLWOERTER = {
    "und", "mit", "für", "der", "die", "das", "den", "ein", "eine", "in", "zum", "zur", "von",
    "the", "and", "for", "with", "a", "of", "to", "in", "on", "digital", "download", "pdf",
    "&", "-", "|", "/", "+",
}


def _titelwoerter(titel: str) -> set[str]:
    woerter = set()
    for wort in titel.lower().replace(",", " ").replace("|", " ").replace("-", " ").split():
        wort = wort.strip(".:;!?()[]\"'")
        if len(wort) >= 3 and wort not in FUELLWOERTER and not wort.isdigit():
            woerter.add(wort)
    return woerter


def werte_aus(
    inserate: list[Inserat],
    verkaeufe: list[Verkauf],
    heute: date,
    aufrufe_vorher: dict[int, int] | None = None,
    aufrufe_vorher_datum: date | None = None,
    suchbegriffe: list[tuple[str, int]] | None = None,
) -> Bericht:
    ende = datetime.combine(heute, datetime.min.time(), tzinfo=timezone.utc)
    start_woche = ende - timedelta(days=7)
    start_vorwoche = ende - timedelta(days=14)
    start_90 = ende - timedelta(days=90)

    woche = [v for v in verkaeufe if start_woche <= v.zeit < ende]
    vorwoche = [v for v in verkaeufe if start_vorwoche <= v.zeit < start_woche]
    letzte_90 = [v for v in verkaeufe if start_90 <= v.zeit < ende]

    waehrung = inserate[0].waehrung if inserate else "EUR"
    produkte: dict[int, ProduktZeile] = {}
    for i in inserate:
        alter = (ende - i.erstellt).days if i.erstellt else None
        vorher = (aufrufe_vorher or {}).get(i.id)
        produkte[i.id] = ProduktZeile(
            inserat_id=i.id,
            titel=i.titel,
            preis=i.preis,
            aufrufe=i.aufrufe,
            aufrufe_woche=(max(i.aufrufe - vorher, 0) if vorher is not None else None),
            favoriten=i.favoriten,
            tags=i.tags,
            alter_tage=alter,
        )
    for v in letzte_90:
        zeile = produkte.get(v.inserat_id)
        if zeile is None:  # verkauft, aber nicht mehr aktiv
            zeile = produkte[v.inserat_id] = ProduktZeile(
                inserat_id=v.inserat_id, titel=v.titel, preis=None, aktiv=False
            )
        zeile.stueck_90 += v.menge
        zeile.umsatz_90 += v.umsatz
        if v.zeit >= start_woche:
            zeile.stueck_woche += v.menge
            zeile.umsatz_woche += v.umsatz
        elif v.zeit >= start_vorwoche:
            zeile.stueck_vorwoche += v.menge

    liste = sorted(produkte.values(), key=lambda p: (-p.umsatz_woche, -p.umsatz_90, p.titel))
    aktive = [p for p in liste if p.aktiv]

    tag_gruppen: dict[str, list[ProduktZeile]] = defaultdict(list)
    wort_gruppen: dict[str, list[ProduktZeile]] = defaultdict(list)
    preis_gruppen: dict[str, list[ProduktZeile]] = defaultdict(list)
    for p in aktive:
        for t in set(p.tags):
            tag_gruppen[t].append(p)
        for w in _titelwoerter(p.titel):
            wort_gruppen[w].append(p)
        if p.preis is not None:
            preis_gruppen[_preisstufe(p.preis)].append(p)

    tags = sorted(_gruppen_statistik(tag_gruppen), key=lambda z: (-z["umsatz_90"], -z["umsatz_pro_inserat"], z["name"]))
    titelwoerter = _gruppen_statistik(wort_gruppen, mindestens=2)
    reihenfolge = {_preisstufe(u): n for n, (u, _) in enumerate(PREISSTUFEN)}
    preisstufen = sorted(_gruppen_statistik(preis_gruppen), key=lambda z: reihenfolge.get(z["name"], 99))

    bericht = Bericht(
        heute=heute,
        waehrung=waehrung,
        woche=_kennzahlen(woche),
        vorwoche=_kennzahlen(vorwoche),
        produkte=liste,
        tags=tags,
        titelwoerter=titelwoerter,
        preisstufen=preisstufen,
        suchbegriffe=suchbegriffe or [],
        empfehlungen=[],
        aufrufe_vergleich_von=aufrufe_vorher_datum,
    )
    bericht.empfehlungen = empfehlungen(bericht)
    return bericht


# ---------------------------------------------------------------- Empfehlungen
def _kurz(titel: str, laenge: int = 45) -> str:
    return titel if len(titel) <= laenge else titel[: laenge - 1].rstrip() + "…"


def empfehlungen(b: Bericht, maximal: int = 8) -> list[str]:
    tipps: list[str] = []
    aktive = [p for p in b.produkte if p.aktiv]
    w = b.waehrung

    # 1. Wochentrend
    u, uv = b.woche["umsatz"], b.vorwoche["umsatz"]
    if uv > 0 and u < uv * 0.8:
        tipps.append(
            f"Der Umsatz ist gegenüber der Vorwoche um {round((1 - u / uv) * 100)} % gefallen. "
            "Prüfe, ob ein Bestseller weniger verkauft wurde (Tabelle unten), und teile ihn diese Woche neu auf Pinterest/Instagram."
        )
    elif uv > 0 and u > uv * 1.2:
        tipps.append(
            f"Der Umsatz ist gegenüber der Vorwoche um {round((u / uv - 1) * 100)} % gestiegen. "
            "Schau, welches Produkt das getragen hat, und mach davon eine Variante."
        )

    # 2. Bestseller ausbauen
    bestseller = [p for p in aktive if p.stueck_90 > 0]
    bestseller.sort(key=lambda p: -p.umsatz_90)
    if bestseller:
        top = bestseller[0]
        tipps.append(
            f"Dein stärkstes Produkt der letzten 90 Tage ist „{_kurz(top.titel)}“ "
            f"({top.stueck_90} verkauft, {geld(top.umsatz_90, w)}). Mach mehr davon: eine zweite Farbe/Sprache, "
            "eine Erweiterung oder ein Bundle mit einem passenden Produkt."
        )

    # 3. Viele Aufrufe, keine Verkäufe -> Inserat überzeugt nicht
    aufrufe_werte = [p.aufrufe for p in aktive if p.aufrufe]
    median_aufrufe = statistics.median(aufrufe_werte) if aufrufe_werte else 0
    schwache_seite = [
        p for p in aktive if p.stueck_90 == 0 and p.aufrufe >= max(100, median_aufrufe * 1.5)
    ]
    schwache_seite.sort(key=lambda p: -p.aufrufe)
    for p in schwache_seite[:2]:
        extra = ""
        if p.favoriten >= 5:
            extra = f" Es hat {p.favoriten} Favoriten, das Interesse ist also da: ein kleiner Rabatt kann den Ausschlag geben."
        tipps.append(
            f"„{_kurz(p.titel)}“ wird oft angesehen ({p.aufrufe} Aufrufe), aber nicht gekauft. "
            "Verbessere das erste Bild (Ergebnis zeigen, nicht nur Vorschau), die ersten Zeilen der Beschreibung und prüfe den Preis." + extra
        )

    # 4. Kaum Aufrufe -> wird nicht gefunden
    unsichtbar = [
        p for p in aktive
        if p.stueck_90 == 0 and (p.alter_tage or 0) >= 30 and p.aufrufe < max(30, median_aufrufe * 0.3)
    ]
    starke_tags = [t["name"] for t in b.tags if t["stueck_90"] > 0][:10]
    if unsichtbar:
        namen = ", ".join(f"„{_kurz(p.titel, 30)}“" for p in unsichtbar[:3])
        mehr = f" und {len(unsichtbar) - 3} weitere" if len(unsichtbar) > 3 else ""
        tag_tipp = (
            f" Tags, die bei dir verkaufen: {', '.join(starke_tags[:5])}." if starke_tags else ""
        )
        tipps.append(
            f"{len(unsichtbar)} Inserate werden kaum gefunden ({namen}{mehr}). "
            "Schreib den Titel so, dass der wichtigste Suchbegriff vorne steht, und tausche schwache Tags aus." + tag_tipp
        )

    # 5. Ungenutzte Tag-Plätze
    zu_wenig_tags = [p for p in aktive if len(p.tags) < ETSY_MAX_TAGS]
    if zu_wenig_tags:
        tipps.append(
            f"{len(zu_wenig_tags)} Inserate nutzen weniger als {ETSY_MAX_TAGS} Tags. "
            "Jeder freie Platz ist eine verschenkte Suchanfrage: fülle alle 13 mit Begriffen aus mehreren Wörtern."
        )

    # 6. Preise
    mit_verkauf = [s for s in b.preisstufen if s["stueck_90"] > 0]
    if mit_verkauf and len(b.preisstufen) > 1:
        beste = max(mit_verkauf, key=lambda s: s["umsatz_pro_inserat"])
        tipps.append(
            f"Am meisten Umsatz pro Inserat bringt die Preisstufe {beste['name']} "
            f"({geld(beste['umsatz_pro_inserat'], w)} je Inserat in 90 Tagen). Neue Produkte zuerst in dieser Spanne testen."
        )
        null_stufen = [s["name"] for s in b.preisstufen if s["stueck_90"] == 0 and s["inserate"] >= 2]
        if null_stufen:
            tipps.append(
                f"In der Preisstufe {', '.join(null_stufen)} gab es in 90 Tagen keinen Verkauf. "
                "Teste dort für 2 Wochen einen niedrigeren Preis oder ein Bundle."
            )

    # 7. Suchbegriffe aus Etsy-Statistiken
    if b.suchbegriffe:
        alle_tags = {t for p in aktive for t in p.tags}
        fehlend = [s for s, _ in b.suchbegriffe[:15] if s not in alle_tags]
        if fehlend:
            tipps.append(
                "Diese Suchbegriffe bringen dir Besucher, stehen aber in keinem Tag: "
                + ", ".join(fehlend[:5])
                + ". Nimm sie als Tags (und in den Titel) der passenden Inserate auf."
            )

    if not tipps:
        tipps.append("Noch zu wenig Daten für Empfehlungen. Nächste Woche wird der Bericht aussagekräftiger.")
    return tipps[:maximal]
