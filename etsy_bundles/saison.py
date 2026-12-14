"""Saisonale Rabattaktionen planen (Kalender, Produktauswahl, Erinnerungen).

Die Etsy Open API v3 bietet keine Endpunkte zum Anlegen von Sales oder
Gutscheinen. Das Skript plant deshalb die Aktionen und erzeugt eine
Checkliste plus Kalenderdatei (.ics) mit Erinnerungen. Angelegt wird der Sale
dann in wenigen Klicks im Shop Manager unter Marketing > Sales und Rabatte.
"""

from __future__ import annotations

import csv
import io
import re
from dataclasses import dataclass, field
from datetime import date, datetime, timedelta, timezone

from .analyse import Produkt

MAX_SALE_TAGE = 30  # Etsy-Sales duerfen hoechstens 30 Tage laufen


def ostersonntag(jahr: int) -> date:
    """Gauss'sche Osterformel (gregorianisch)."""
    a, b, c = jahr % 19, jahr // 100, jahr % 100
    d, e = b // 4, b % 4
    f = (b + 8) // 25
    g = (b - f + 1) // 3
    h = (19 * a + b - d - g + 15) % 30
    i, k = c // 4, c % 4
    l = (32 + 2 * e + 2 * i - h - k) % 7
    m = (a + 11 * h + 22 * l) // 451
    monat = (h + l - 7 * m + 114) // 31
    tag = (h + l - 7 * m + 114) % 31 + 1
    return date(jahr, monat, tag)


def _nter_wochentag(jahr: int, monat: int, wochentag: int, n: int) -> date:
    d = date(jahr, monat, 1)
    d += timedelta(days=(wochentag - d.weekday()) % 7)
    return d + timedelta(weeks=n - 1)


@dataclass
class Anlass:
    name: str
    start: date
    ende: date
    rabatt: int
    stichwoerter: tuple[str, ...]
    tipp: str


@dataclass
class Aktion:
    anlass: Anlass
    produkte: list[Produkt] = field(default_factory=list)
    ganzer_shop: bool = False

    @property
    def tage(self) -> int:
        return (self.anlass.ende - self.anlass.start).days + 1


def anlaesse(jahr: int) -> list[Anlass]:
    ostern = ostersonntag(jahr)
    muttertag = _nter_wochentag(jahr, 5, 6, 2)          # 2. Sonntag im Mai (DE + USA)
    thanksgiving = _nter_wochentag(jahr, 11, 3, 4)      # 4. Donnerstag im November
    black_friday = thanksgiving + timedelta(days=1)
    return [
        Anlass("Neujahr & Planer-Saison", date(jahr, 1, 1), date(jahr, 1, 14), 20,
               ("planner", "planer", "kalender", "calendar", "goal", "ziele", "habit", "budget", "2027", "journal"),
               "Im Januar suchen viele nach Planern und Budget-Vorlagen."),
        Anlass("Valentinstag", date(jahr, 1, 31), date(jahr, 2, 14), 15,
               ("valentin", "valentine", "love", "liebe", "couple", "paar", "heart", "herz"),
               "Last-Minute-Käufer lieben digitale Produkte, weil sie sofort da sind."),
        Anlass("Ostern", ostern - timedelta(days=14), ostern + timedelta(days=1), 15,
               ("ostern", "easter", "hase", "bunny", "egg", "frühling", "spring"),
               "Kinder-Aktivitäten und Deko zum Ausdrucken laufen gut."),
        Anlass("Muttertag", muttertag - timedelta(days=14), muttertag, 15,
               ("mutter", "mama", "mom", "mother"),
               "Digitale Geschenke und Gutschein-Vorlagen hervorheben."),
        Anlass("Schulstart", date(jahr, 8, 1), date(jahr, 8, 31), 20,
               ("school", "schule", "teacher", "lehrer", "classroom", "student", "stundenplan", "lernen", "kids"),
               "In DE und USA beginnt das Schuljahr im August/September."),
        Anlass("Halloween", date(jahr, 10, 10), date(jahr, 10, 31), 15,
               ("halloween", "spooky", "gruselig", "pumpkin", "kürbis"),
               "Party-Printables und Kinderspiele."),
        Anlass("Black Friday bis Cyber Monday", black_friday, black_friday + timedelta(days=3), 30,
               (), "Ganzer Shop im Sale: an diesem Wochenende vergleichen Käufer Rabatte."),
        Anlass("Weihnachten", date(jahr, 12, 1), date(jahr, 12, 24), 20,
               ("christmas", "weihnacht", "xmas", "advent", "santa", "gift", "geschenk", "winter"),
               "Digitale Produkte sind perfekte Last-Minute-Geschenke bis Heiligabend."),
        Anlass("Neujahrs-Vorverkauf", date(jahr, 12, 26), date(jahr, 12, 31), 20,
               ("planner", "planer", "kalender", "calendar", "goal", "ziele", "budget", "journal"),
               "Die Planer-Saison beginnt schon zwischen den Jahren."),
    ]


def _passt(produkt: Produkt, stichwoerter: tuple[str, ...]) -> bool:
    """Wortanfang-Vergleich: 'weihnacht' passt zu 'Weihnachts...', 'kalender' nicht zu 'Adventskalender'."""
    woerter = re.findall(r"[a-zäöüß0-9]+", (produkt.titel + " " + " ".join(produkt.tags)).lower())
    return any(w.startswith(s) for w in woerter for s in stichwoerter)


def plane_aktionen(produkte: list[Produkt], ab: date, monate: int = 12, max_produkte: int = 10) -> list[Aktion]:
    """Alle Anlaesse in den naechsten `monate` Monaten mit passenden Produkten."""
    bis = ab + timedelta(days=int(monate * 30.5))
    aktionen = []
    for jahr in (ab.year, ab.year + 1):
        for anlass in anlaesse(jahr):
            if anlass.ende < ab or anlass.start > bis:
                continue
            if anlass.start < ab:  # schon laufend: ab heute planen
                anlass.start = ab
            if (anlass.ende - anlass.start).days + 1 > MAX_SALE_TAGE:
                anlass.ende = anlass.start + timedelta(days=MAX_SALE_TAGE - 1)
            if not anlass.stichwoerter:
                aktionen.append(Aktion(anlass, produkte[:max_produkte], ganzer_shop=True))
                continue
            treffer = [p for p in produkte if _passt(p, anlass.stichwoerter)]
            if treffer:
                aktionen.append(Aktion(anlass, treffer[:max_produkte]))
            else:
                aktionen.append(Aktion(anlass, [], ganzer_shop=False))
    return sorted(aktionen, key=lambda a: a.anlass.start)


# --- Ausgaben ------------------------------------------------------------

def als_markdown(aktionen: list[Aktion]) -> str:
    zeilen = ["# Rabatt-Kalender", "",
              "Etsy erlaubt das Anlegen von Sales nicht über die API. So legst du jede Aktion an:",
              "Shop Manager > Marketing > Sales und Rabatte > Neue Aktion > Sale durchführen,",
              "dann Rabatt, Zeitraum und Listings wie unten eintragen. Sales lassen sich im Voraus planen.", ""]
    for a in aktionen:
        an = a.anlass
        zeilen.append(f"## {an.name}: {an.start:%d.%m.%Y} bis {an.ende:%d.%m.%Y} ({a.tage} Tage), {an.rabatt} % Rabatt")
        zeilen.append(f"_{an.tipp}_")
        zeilen.append("")
        if a.ganzer_shop:
            zeilen.append("- [ ] Sale für **alle Listings** anlegen")
        elif a.produkte:
            zeilen.append("- [ ] Sale nur für diese Listings anlegen:")
            zeilen += [f"  - {p.titel} (ID {p.listing_id}, jetzt {p.preis:.2f} €, "
                       f"im Sale {p.preis * (1 - an.rabatt / 100):.2f} €)" for p in a.produkte]
        else:
            zeilen.append("- [ ] Kein passendes Produkt gefunden. Idee: ein Produkt zu diesem Anlass erstellen "
                          "oder die Aktion überspringen.")
        zeilen += ["- [ ] Passende Pinterest-Pins und Instagram-Story 3 Tage vorher einplanen", ""]
    return "\n".join(zeilen)


def als_csv(aktionen: list[Aktion]) -> str:
    puffer = io.StringIO()
    w = csv.writer(puffer, delimiter=";")
    w.writerow(["Anlass", "Start", "Ende", "Rabatt %", "Ganzer Shop", "Listing-IDs", "Produkte"])
    for a in aktionen:
        w.writerow([a.anlass.name, a.anlass.start.isoformat(), a.anlass.ende.isoformat(), a.anlass.rabatt,
                    "ja" if a.ganzer_shop else "nein",
                    " ".join(p.listing_id for p in a.produkte), " | ".join(p.titel for p in a.produkte)])
    return puffer.getvalue()


def _ics_text(text: str) -> str:
    return text.replace("\\", "\\\\").replace(";", "\\;").replace(",", "\\,").replace("\n", "\\n")


def als_ics(aktionen: list[Aktion], erinnerung_tage: int = 3) -> str:
    """Kalenderdatei: ein Ganztagestermin pro Aktion, Erinnerung ein paar Tage vorher."""
    stempel = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ")
    zeilen = ["BEGIN:VCALENDAR", "VERSION:2.0", "PRODID:-//etsy_bundles//Rabattkalender//DE", "CALSCALE:GREGORIAN"]
    for i, a in enumerate(aktionen):
        an = a.anlass
        if a.ganzer_shop:
            was = "alle Listings"
        elif a.produkte:
            was = ", ".join(p.titel for p in a.produkte)
        else:
            was = "noch kein passendes Produkt"
        beschreibung = (f"{an.rabatt} % Rabatt. Im Shop Manager unter Marketing > Sales und Rabatte anlegen. "
                        f"Listings: {was}")
        zeilen += [
            "BEGIN:VEVENT",
            f"UID:etsy-sale-{an.start:%Y%m%d}-{i}@etsy-bundles",
            f"DTSTAMP:{stempel}",
            f"DTSTART;VALUE=DATE:{an.start:%Y%m%d}",
            f"DTEND;VALUE=DATE:{an.ende + timedelta(days=1):%Y%m%d}",
            f"SUMMARY:{_ics_text('Etsy-Sale: ' + an.name + f' ({an.rabatt} %)')}",
            f"DESCRIPTION:{_ics_text(beschreibung)}",
            "BEGIN:VALARM",
            "ACTION:DISPLAY",
            f"DESCRIPTION:{_ics_text('Etsy-Sale anlegen: ' + an.name)}",
            f"TRIGGER:-P{erinnerung_tage}D",
            "END:VALARM",
            "END:VEVENT",
        ]
    zeilen.append("END:VCALENDAR")
    return "\r\n".join(zeilen) + "\r\n"
