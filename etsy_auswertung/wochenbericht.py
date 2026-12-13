"""Wöchentlicher Etsy-Verkaufsbericht.

Aufruf:
    python wochenbericht.py              # echte Daten über die Etsy-API (nur lesend)
    python wochenbericht.py --beispiel   # mit Beispieldaten ausprobieren, ohne Etsy-Zugang
"""

from __future__ import annotations

import argparse
import csv
import json
import sys
from datetime import date, datetime, timezone
from pathlib import Path

ORDNER = Path(__file__).resolve().parent
sys.path.insert(0, str(ORDNER))

from auswertung import (  # noqa: E402
    aufrufe_vor_einer_woche,
    inserate_aus_api,
    lade_suchbegriffe,
    speichere_aufrufe,
    verkaeufe_aus_api,
    werte_aus,
)
from bericht import als_csv_zeilen, als_markdown  # noqa: E402


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Erstellt den wöchentlichen Etsy-Verkaufsbericht.")
    parser.add_argument("--beispiel", action="store_true", help="Beispieldaten statt echter Etsy-Daten verwenden")
    parser.add_argument("--ausgabe", default=str(ORDNER / "berichte"), help="Ordner für die Berichte")
    parser.add_argument("--suchbegriffe", default=str(ORDNER / "suchbegriffe.csv"),
                        help="optionale CSV mit Suchbegriffen aus den Etsy-Statistiken")
    parser.add_argument("--datum", help="Stichtag JJJJ-MM-TT (Standard: heute)")
    args = parser.parse_args(argv)

    ausgabe = Path(args.ausgabe)
    verlauf = ausgabe / "verlauf"

    if args.beispiel:
        roh = json.loads((ORDNER / "beispieldaten" / "shop.json").read_text(encoding="utf-8"))
        heute = date.fromisoformat(args.datum or roh["stichtag"])
        suchbegriffe = lade_suchbegriffe(ORDNER / "beispieldaten" / "suchbegriffe.csv")
    else:
        from etsy_lesen import EtsyFehler, EtsyLeser, lade_env

        lade_env()
        heute = date.fromisoformat(args.datum) if args.datum else datetime.now(timezone.utc).date()
        try:
            roh = EtsyLeser().lade_daten(tage=90)
        except EtsyFehler as fehler:
            print(f"Fehler: {fehler}", file=sys.stderr)
            return 1
        suchbegriffe = lade_suchbegriffe(Path(args.suchbegriffe))

    inserate = inserate_aus_api(roh["inserate"])
    verkaeufe = verkaeufe_aus_api(roh["bestellungen"])
    vorher, vorher_datum = aufrufe_vor_einer_woche(verlauf, heute)

    bericht = werte_aus(inserate, verkaeufe, heute, vorher, vorher_datum, suchbegriffe)

    ausgabe.mkdir(parents=True, exist_ok=True)
    name = f"etsy-bericht-{heute.isoformat()}" + ("-beispiel" if args.beispiel else "")
    md_datei = ausgabe / f"{name}.md"
    md_datei.write_text(als_markdown(bericht), encoding="utf-8")
    with (ausgabe / f"{name}-produkte.csv").open("w", newline="", encoding="utf-8-sig") as f:
        csv.writer(f, delimiter=";").writerows(als_csv_zeilen(bericht))
    if not args.beispiel:
        speichere_aufrufe(verlauf, inserate, heute)

    print(f"Bericht gespeichert: {md_datei}")
    print()
    print("Was du diese Woche tun solltest:")
    for n, tipp in enumerate(bericht.empfehlungen, 1):
        print(f"  {n}. {tipp}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
