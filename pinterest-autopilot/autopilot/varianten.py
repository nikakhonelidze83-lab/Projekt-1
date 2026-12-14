"""Mehrere unterschiedliche Pin-Texte pro Produkt erzeugen.

Jede Variante hat einen anderen Titel-Aufhänger, eine andere Beschreibung
und (wenn vorhanden) ein anderes Bild. So entstehen echte, verschiedene Pins
statt identischer Kopien, was Pinterest als Spam werten würde.
"""

from __future__ import annotations

import re
from dataclasses import dataclass
from urllib.parse import parse_qsl, urlencode, urlsplit, urlunsplit

from .produkte import Produkt

# Pinterest-Grenzen (API v5)
MAX_TITEL = 100
MAX_BESCHREIBUNG = 800
MAX_ALT = 500

TITEL_VORLAGEN = {
    "de": [
        "{titel}",
        "{titel} – sofort zum Download",
        "{kw}: {titel}",
        "Spar dir Zeit mit: {titel}",
        "Neu im Shop: {titel}",
        "Perfekt für {kw}: {titel}",
    ],
    "en": [
        "{titel}",
        "{titel} – Instant Download",
        "{kw}: {titel}",
        "Save time with: {titel}",
        "New in the shop: {titel}",
        "Perfect for {kw}: {titel}",
    ],
}

AUFRUFE = {
    "de": [
        "Jetzt im Etsy-Shop ansehen.",
        "Sofort herunterladen und direkt loslegen.",
        "Merk dir den Pin für später.",
        "Mehr Details findest du im Shop.",
        "Klick auf den Pin und hol es dir.",
        "Ideal zum Ausdrucken oder digital nutzen.",
    ],
    "en": [
        "See it in the Etsy shop.",
        "Download instantly and get started.",
        "Save this pin for later.",
        "Find all the details in the shop.",
        "Tap the pin to get yours.",
        "Print it or use it digitally.",
    ],
}

KW_EINLEITUNG = {"de": "Passend zu: ", "en": "Great for: "}
ALT_VORLAGE = {"de": "Produktbild: {titel}", "en": "Product image: {titel}"}


@dataclass
class PinVariante:
    produkt_id: str
    variante: int
    titel: str
    beschreibung: str
    link: str
    alt_text: str
    bildquelle: str
    stil: int


def _kuerzen(text: str, maximum: int) -> str:
    text = re.sub(r"\s+", " ", text).strip()
    if len(text) <= maximum:
        return text
    schnitt = text[: maximum - 1]
    if " " in schnitt[maximum // 2 :]:
        schnitt = schnitt.rsplit(" ", 1)[0]
    return schnitt.rstrip(" ,.;:–-") + "…"


def _saetze(text: str) -> list[str]:
    return [s.strip() for s in re.split(r"(?<=[.!?])\s+", text) if s.strip()]


def link_mit_utm(link: str, variante: int, aktiv: bool) -> str:
    if not aktiv:
        return link
    teile = urlsplit(link)
    query = dict(parse_qsl(teile.query, keep_blank_values=True))
    query.setdefault("utm_source", "pinterest")
    query.setdefault("utm_medium", "social")
    query.setdefault("utm_campaign", "autopilot")
    query.setdefault("utm_content", f"v{variante + 1}")
    return urlunsplit(teile._replace(query=urlencode(query)))


def erzeuge_varianten(
    produkt: Produkt, anzahl: int, sprache: str = "de", utm: bool = True
) -> list[PinVariante]:
    vorlagen = TITEL_VORLAGEN[sprache]
    aufrufe = AUFRUFE[sprache]
    kws = produkt.keywords or [produkt.titel.split()[0]]
    saetze = _saetze(produkt.beschreibung) or [produkt.titel + "."]

    varianten: list[PinVariante] = []
    benutzte_titel: set[str] = set()
    i = 0
    while len(varianten) < anzahl and i < len(vorlagen) * 2:
        v = len(varianten)
        vorlage = vorlagen[i % len(vorlagen)]
        # Keyword wählen, das nicht schon im Produkttitel steht
        kw_kandidaten = kws[v % len(kws) :] + kws[: v % len(kws)]
        kw = next((k for k in kw_kandidaten if k.lower() not in produkt.titel.lower()), kw_kandidaten[0])
        kw = kw[:1].upper() + kw[1:]
        titel = _kuerzen(vorlage.format(titel=produkt.titel, kw=kw), MAX_TITEL)
        i += 1
        if titel.lower() in benutzte_titel:
            continue
        benutzte_titel.add(titel.lower())

        # Beschreibung: rotierender Ausschnitt aus der Produktbeschreibung,
        # Keywords in natürlichem Satz, unterschiedlicher Aufruf.
        start = v % len(saetze)
        teil = " ".join((saetze[start:] + saetze[:start])[:3])
        kw_reihe = kws[v % len(kws) :] + kws[: v % len(kws)]
        kw_satz = KW_EINLEITUNG[sprache] + ", ".join(kw_reihe[:6]) + "." if produkt.keywords else ""
        beschreibung = " ".join(x for x in (teil, kw_satz, aufrufe[v % len(aufrufe)]) if x)

        varianten.append(
            PinVariante(
                produkt_id=produkt.id,
                variante=v,
                titel=titel,
                beschreibung=_kuerzen(beschreibung, MAX_BESCHREIBUNG),
                link=link_mit_utm(produkt.link, v, utm),
                alt_text=_kuerzen(ALT_VORLAGE[sprache].format(titel=produkt.titel), MAX_ALT),
                bildquelle=produkt.bilder[v % len(produkt.bilder)],
                stil=v,
            )
        )
    return varianten
