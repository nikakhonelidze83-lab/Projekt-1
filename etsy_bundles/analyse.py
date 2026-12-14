"""Bestseller finden und daraus Bundle-Vorschlaege bauen."""

from __future__ import annotations

import csv
import itertools
import math
import re
from collections import Counter, defaultdict
from dataclasses import dataclass, field
from pathlib import Path


@dataclass
class Verkauf:
    listing_id: str
    titel: str
    menge: int
    preis: float          # Einzelpreis pro Stueck
    bestell_id: str
    tags: tuple[str, ...] = ()


@dataclass
class Produkt:
    listing_id: str
    titel: str
    preis: float
    stueck: int = 0
    umsatz: float = 0.0
    bestellungen: int = 0
    tags: tuple[str, ...] = ()


@dataclass
class Bundle:
    name: str
    grund: str
    produkte: list[Produkt]
    einzelpreis_summe: float
    bundle_preis: float
    rabatt_prozent: int
    titel: str
    beschreibung: str
    tags: list[str] = field(default_factory=list)

    @property
    def ersparnis(self) -> float:
        return round(self.einzelpreis_summe - self.bundle_preis, 2)

    def als_dict(self) -> dict:
        return {
            "name": self.name,
            "grund": self.grund,
            "listing_ids": [p.listing_id for p in self.produkte],
            "produkte": [p.titel for p in self.produkte],
            "einzelpreis_summe": self.einzelpreis_summe,
            "bundle_preis": self.bundle_preis,
            "ersparnis": self.ersparnis,
            "rabatt_prozent": self.rabatt_prozent,
            "titel": self.titel,
            "beschreibung": self.beschreibung,
            "tags": self.tags,
        }


# --- Daten einlesen ------------------------------------------------------

def _geld(wert) -> float:
    """Etsy-Geldobjekt {amount, divisor} oder Text wie '4,99' / '€4.99' -> float."""
    if isinstance(wert, dict):
        return wert.get("amount", 0) / (wert.get("divisor") or 100)
    text = re.sub(r"[^\d,.\-]", "", str(wert or "0"))
    if "," in text and "." in text:
        text = text.replace(".", "").replace(",", ".") if text.rfind(",") > text.rfind(".") else text.replace(",", "")
    else:
        text = text.replace(",", ".")
    return float(text or 0)


def verkaeufe_aus_api(transaktionen: list[dict]) -> list[Verkauf]:
    return [
        Verkauf(
            listing_id=str(t.get("listing_id")),
            titel=t.get("title") or f"Listing {t.get('listing_id')}",
            menge=int(t.get("quantity") or 1),
            preis=_geld(t.get("price")),
            bestell_id=str(t.get("receipt_id")),
        )
        for t in transaktionen
        if t.get("listing_id")
    ]


# Spaltennamen, wie sie im Etsy-Export "Verkaufte Artikel" (EtsySoldOrderItems.csv)
# vorkommen, auf Englisch und Deutsch. Fehlende Spalten werden toleriert.
_SPALTEN = {
    "listing_id": ["Listing ID", "Listing-ID", "listing_id", "Angebots-ID"],
    "titel": ["Item Name", "Artikelname", "Titel", "title"],
    "menge": ["Quantity", "Anzahl", "Menge", "quantity"],
    "preis": ["Price", "Preis", "Artikelpreis", "price"],
    "bestell_id": ["Order ID", "Bestellnummer", "Bestell-ID", "receipt_id"],
    "tags": ["Tags", "tags"],
}


def _spalte(zeile: dict, name: str, standard=""):
    for kandidat in _SPALTEN[name]:
        if kandidat in zeile and zeile[kandidat] not in (None, ""):
            return zeile[kandidat]
    return standard


def verkaeufe_aus_csv(pfad: str | Path) -> list[Verkauf]:
    text = Path(pfad).read_text(encoding="utf-8-sig")
    trenner = ";" if text.splitlines()[0].count(";") > text.splitlines()[0].count(",") else ","
    verkaeufe = []
    for i, zeile in enumerate(csv.DictReader(text.splitlines(), delimiter=trenner)):
        titel = _spalte(zeile, "titel")
        if not titel:
            continue
        tags = tuple(t.strip().lower() for t in str(_spalte(zeile, "tags")).split(",") if t.strip())
        verkaeufe.append(Verkauf(
            listing_id=str(_spalte(zeile, "listing_id") or titel),
            titel=titel,
            menge=int(float(_spalte(zeile, "menge", 1) or 1)),
            preis=_geld(_spalte(zeile, "preis", 0)),
            bestell_id=str(_spalte(zeile, "bestell_id") or f"zeile-{i}"),
            tags=tags,
        ))
    return verkaeufe


# --- Auswertung ----------------------------------------------------------

def bestseller(verkaeufe: list[Verkauf], listing_tags: dict[str, tuple[str, ...]] | None = None) -> list[Produkt]:
    produkte: dict[str, Produkt] = {}
    bestellungen: dict[str, set] = defaultdict(set)
    for v in verkaeufe:
        p = produkte.setdefault(v.listing_id, Produkt(v.listing_id, v.titel, v.preis, tags=v.tags))
        p.stueck += v.menge
        p.umsatz += v.menge * v.preis
        p.preis = v.preis or p.preis  # juengster bekannter Preis
        bestellungen[v.listing_id].add(v.bestell_id)
    for lid, p in produkte.items():
        p.bestellungen = len(bestellungen[lid])
        p.umsatz = round(p.umsatz, 2)
        if listing_tags and lid in listing_tags:
            p.tags = listing_tags[lid]
    return sorted(produkte.values(), key=lambda p: (p.umsatz, p.stueck), reverse=True)


def zusammen_gekauft(verkaeufe: list[Verkauf]) -> Counter:
    """Zaehlt, wie oft zwei Listings in derselben Bestellung lagen."""
    pro_bestellung: dict[str, set] = defaultdict(set)
    for v in verkaeufe:
        pro_bestellung[v.bestell_id].add(v.listing_id)
    paare: Counter = Counter()
    for ids in pro_bestellung.values():
        for a, b in itertools.combinations(sorted(ids), 2):
            paare[(a, b)] += 1
    return paare


_STOPPWOERTER = set("""
a an and the for of with to in on by your my set bundle pack digital download printable
pdf png svg jpg instant editable template vorlage und der die das fuer für mit zum zur ein eine
von im am als oder bundle paket sofort download druckbar datei 2024 2025 2026 2027
""".split())


def themen_woerter(produkt: Produkt) -> set[str]:
    woerter = {w for w in re.findall(r"[a-zäöüß]{4,}", produkt.titel.lower()) if w not in _STOPPWOERTER}
    return woerter | {t for t in produkt.tags if t not in _STOPPWOERTER}


# --- Bundles bauen -------------------------------------------------------

def bundle_preis(summe: float, rabatt_prozent: int) -> float:
    """Rabatt anwenden und auf einen ,x9-Preis abrunden (z. B. 13,49 -> 12,99 bleibt darunter)."""
    roh = summe * (1 - rabatt_prozent / 100)
    preis = math.floor(roh * 10) / 10 - 0.01
    return round(max(preis, 0.19), 2)


def _titel(produkte: list[Produkt], thema: str | None) -> str:
    kopf = f"{thema.capitalize()} Bundle" if thema else "Bestseller Bundle"
    teile = " + ".join(p.titel.split("|")[0].split(",")[0].strip() for p in produkte)
    return f"{kopf}: {len(produkte)} Produkte im Spar-Set | {teile}"[:140]


def _beschreibung(produkte: list[Produkt], summe: float, preis: float) -> str:
    zeilen = [
        f"Spar-Set mit {len(produkte)} beliebten Produkten aus meinem Shop.",
        f"Einzeln kosten sie zusammen {summe:.2f} €, im Bundle nur {preis:.2f} €.",
        "",
        "Enthalten:",
        *[f"• {p.titel}" for p in produkte],
        "",
        "Digitaler Download: Du bekommst alle Dateien direkt nach dem Kauf. Es wird nichts verschickt.",
    ]
    return "\n".join(zeilen)


def _tags(produkte: list[Produkt], thema: str | None) -> list[str]:
    kandidaten = ([f"{thema} bundle"] if thema else []) + ["bundle", "spar set"]
    for p in produkte:
        kandidaten += list(p.tags) + sorted(themen_woerter(p))
    tags: list[str] = []
    for t in kandidaten:
        t = t.strip().lower()[:20]
        if t and t not in tags:
            tags.append(t)
    return tags[:13]  # Etsy erlaubt maximal 13 Tags


def _baue(name, grund, produkte, rabatt, thema=None) -> Bundle:
    summe = round(sum(p.preis for p in produkte), 2)
    preis = bundle_preis(summe, rabatt)
    return Bundle(name, grund, produkte, summe, preis, rabatt,
                  _titel(produkte, thema), _beschreibung(produkte, summe, preis), _tags(produkte, thema))


def schlage_bundles_vor(verkaeufe: list[Verkauf], top_n: int = 15, groesse: int = 3,
                        rabatt_prozent: int = 25, max_bundles: int = 5,
                        listing_tags: dict[str, tuple[str, ...]] | None = None) -> list[Bundle]:
    produkte = bestseller(verkaeufe, listing_tags)
    top = [p for p in produkte[:top_n] if p.preis > 0]
    nach_id = {p.listing_id: p for p in top}
    bundles: list[Bundle] = []
    gesehen: set[frozenset] = set()

    def neu(ids) -> bool:
        key = frozenset(ids)
        if key in gesehen or len(key) < 2:
            return False
        gesehen.add(key)
        return True

    # 1) Oft zusammen gekauft: Paar plus der naechstbeste Partner
    for (a, b), anzahl in zusammen_gekauft(verkaeufe).most_common():
        if anzahl < 2 or a not in nach_id or b not in nach_id:
            continue
        auswahl = [nach_id[a], nach_id[b]]
        gemeinsam = themen_woerter(auswahl[0]) | themen_woerter(auswahl[1])
        for p in top:  # nur thematisch passende Produkte dazunehmen
            if len(auswahl) >= groesse:
                break
            if p not in auswahl and themen_woerter(p) & gemeinsam:
                auswahl.append(p)
        if neu(p.listing_id for p in auswahl):
            bundles.append(_baue("Oft zusammen gekauft", f"{anzahl} Kunden haben {auswahl[0].titel!r} und "
                                 f"{auswahl[1].titel!r} in einer Bestellung gekauft.", auswahl, rabatt_prozent))

    # 2) Gleiches Thema (gemeinsame Woerter/Tags)
    themen: dict[str, list[Produkt]] = defaultdict(list)
    for p in top:
        for w in themen_woerter(p):
            themen[w].append(p)
    for wort, liste in sorted(themen.items(), key=lambda kv: (-sum(p.umsatz for p in kv[1]), kv[0])):
        if len(liste) < 2:
            continue
        auswahl = liste[:groesse]
        if neu(p.listing_id for p in auswahl):
            bundles.append(_baue(f"Themen-Bundle „{wort}“",
                                 f"{len(liste)} Bestseller passen zum Thema „{wort}“.",
                                 auswahl, rabatt_prozent, thema=wort))

    # 3) Fallback: die besten Bestseller zusammen
    if len(top) >= 2 and neu(p.listing_id for p in top[:groesse]):
        bundles.append(_baue("Bestseller-Paket", "Deine umsatzstärksten Produkte im Set.",
                             top[:groesse], rabatt_prozent))

    return bundles[:max_bundles]


def entwurf_daten(bundle: Bundle, taxonomy_id: int, menge: int = 999) -> dict:
    """Request-Body fuer createDraftListing (digitales Produkt, Status bleibt Entwurf)."""
    return {
        "quantity": menge,
        "title": bundle.titel,
        "description": bundle.beschreibung,
        "price": f"{bundle.bundle_preis:.2f}",
        "who_made": "i_did",
        "when_made": "made_to_order",
        "taxonomy_id": taxonomy_id,
        "type": "download",
        "tags": ",".join(bundle.tags),
    }
