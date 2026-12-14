"""Kommandozeile: python -m etsy_bundles <befehl> [optionen]

Befehle:
  bundles   Bundle-Vorschlaege aus deinen Bestsellern
  aktionen  Saisonale Rabattaktionen fuer die naechsten Monate planen
  alles     Beides auf einmal

Datenquelle (eine waehlen):
  --demo         Beispieldaten aus beispieldaten/verkaeufe.csv
  --csv PFAD     Etsy-Export "Verkaufte Artikel" (CSV)
  (ohne Option)  Live-Daten ueber die Etsy-API (nur lesen)

Standardmaessig wird NICHTS in deinem Shop geaendert. Nur mit --anlegen werden
Bundles als Etsy-ENTWURF angelegt (nicht veroeffentlicht).
"""

from __future__ import annotations

import argparse
import json
import sys
from datetime import date
from pathlib import Path

from . import analyse, saison
from .api import EtsyClient, EtsyFehler

DEMO_CSV = Path(__file__).parent / "beispieldaten" / "verkaeufe.csv"
AUSGABE = Path(__file__).parent / "ausgabe"


def _daten_laden(args):
    """Gibt (verkaeufe, listing_tags, client) zurueck."""
    if args.demo:
        return analyse.verkaeufe_aus_csv(DEMO_CSV), None, None
    if args.csv:
        return analyse.verkaeufe_aus_csv(args.csv), None, None
    client = EtsyClient.aus_umgebung()
    verkaeufe = analyse.verkaeufe_aus_api(client.transaktionen())
    aktive = client.aktive_listings()
    tags = {str(l["listing_id"]): tuple(t.lower() for t in l.get("tags", [])) for l in aktive}
    preise = {str(l["listing_id"]): analyse._geld(l.get("price")) for l in aktive}
    titel = {str(l["listing_id"]): l.get("title", "") for l in aktive}
    # Nur Produkte, die noch aktiv sind, mit aktuellem Preis und Titel
    aktuell = []
    for v in verkaeufe:
        if v.listing_id in preise:
            v.preis, v.titel = preise[v.listing_id] or v.preis, titel[v.listing_id] or v.titel
            aktuell.append(v)
    return aktuell, tags, client


def _speichern(ordner: Path, name: str, inhalt: str) -> Path:
    ordner.mkdir(parents=True, exist_ok=True)
    pfad = ordner / name
    pfad.write_text(inhalt, encoding="utf-8")
    return pfad


def bundles(args, verkaeufe, tags, client) -> None:
    vorschlaege = analyse.schlage_bundles_vor(verkaeufe, top_n=args.top, groesse=args.groesse,
                                              rabatt_prozent=args.rabatt, max_bundles=args.anzahl,
                                              listing_tags=tags)
    if not vorschlaege:
        print("Keine Bundles möglich: es braucht mindestens 2 verkaufte Produkte mit Preis.")
        return
    print(f"\n{len(vorschlaege)} Bundle-Vorschläge:\n")
    for i, b in enumerate(vorschlaege, 1):
        print(f"{i}. {b.name}  ({b.rabatt_prozent} % Rabatt)")
        print(f"   Warum: {b.grund}")
        for p in b.produkte:
            print(f"   • {p.titel}  ({p.preis:.2f} €, {p.stueck}× verkauft)")
        print(f"   Preis: {b.bundle_preis:.2f} € statt {b.einzelpreis_summe:.2f} € (spart {b.ersparnis:.2f} €)")
        print(f"   Titel: {b.titel}\n")
    pfad = _speichern(Path(args.ausgabe), "bundles.json",
                      json.dumps([b.als_dict() for b in vorschlaege], ensure_ascii=False, indent=2))
    print(f"Gespeichert: {pfad}")

    if not args.anlegen:
        print("Nur Vorschläge, im Shop wurde nichts geändert. Mit --anlegen werden sie als Entwurf angelegt.")
        return
    if client is None:
        print("--anlegen geht nur mit Live-Daten aus der Etsy-API (ohne --demo/--csv).")
        return
    if not args.taxonomy_id:
        print("Für --anlegen bitte --taxonomy-id angeben (Kategorie-ID, z. B. aus einem deiner Listings).")
        return
    if not args.ja:
        antwort = input(f"{len(vorschlaege)} Bundles als ENTWURF in deinem Etsy-Shop anlegen? [ja/nein] ")
        if antwort.strip().lower() not in ("ja", "j", "yes", "y"):
            print("Abgebrochen, nichts angelegt.")
            return
    for b in vorschlaege:
        ergebnis = client.entwurf_anlegen(analyse.entwurf_daten(b, args.taxonomy_id))
        print(f"Entwurf angelegt: {ergebnis.get('listing_id')}  {b.titel[:60]}")
    print("Fertig. Bitte in jedem Entwurf noch Bilder und die ZIP-Datei mit allen Produkten hochladen, "
          "dann selbst veröffentlichen.")


def aktionen(args, verkaeufe, tags, client) -> None:
    produkte = analyse.bestseller(verkaeufe, tags)
    ab = date.fromisoformat(args.ab) if args.ab else date.today()
    plan = saison.plane_aktionen(produkte, ab, monate=args.monate)
    print(f"\n{len(plan)} Rabattaktionen ab {ab:%d.%m.%Y}:\n")
    for a in plan:
        was = "ganzer Shop" if a.ganzer_shop else (f"{len(a.produkte)} Produkt{'' if len(a.produkte) == 1 else 'e'}" if a.produkte else "kein Produkt passend")
        print(f"  {a.anlass.start:%d.%m.}–{a.anlass.ende:%d.%m.%Y}  {a.anlass.rabatt:>2} %  {a.anlass.name}  ({was})")
    ordner = Path(args.ausgabe)
    for name, inhalt in [("rabatt-kalender.md", saison.als_markdown(plan)),
                         ("rabatt-kalender.csv", saison.als_csv(plan)),
                         ("rabatt-kalender.ics", saison.als_ics(plan))]:
        print(f"Gespeichert: {_speichern(ordner, name, inhalt)}")
    print("Die .ics-Datei in Google/Apple-Kalender importieren: du wirst 3 Tage vor jeder Aktion erinnert.")


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(prog="python -m etsy_bundles", description=__doc__,
                                     formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("befehl", choices=["bundles", "aktionen", "alles"])
    quelle = parser.add_mutually_exclusive_group()
    quelle.add_argument("--demo", action="store_true", help="Beispieldaten verwenden")
    quelle.add_argument("--csv", help="Etsy-CSV-Export mit verkauften Artikeln")
    parser.add_argument("--ausgabe", default=str(AUSGABE), help="Ordner für Ergebnisse (Standard: etsy_bundles/ausgabe)")
    parser.add_argument("--rabatt", type=int, default=25, help="Bundle-Rabatt in Prozent (Standard 25)")
    parser.add_argument("--groesse", type=int, default=3, help="Produkte pro Bundle (Standard 3)")
    parser.add_argument("--anzahl", type=int, default=5, help="Maximale Anzahl Bundles (Standard 5)")
    parser.add_argument("--top", type=int, default=15, help="Wie viele Bestseller berücksichtigt werden")
    parser.add_argument("--ab", help="Startdatum für den Rabattplan (JJJJ-MM-TT), Standard heute")
    parser.add_argument("--monate", type=int, default=12, help="Planungszeitraum in Monaten (Standard 12)")
    parser.add_argument("--anlegen", action="store_true", help="Bundles als Etsy-Entwurf anlegen (Schalter)")
    parser.add_argument("--taxonomy-id", type=int, help="Etsy-Kategorie-ID für neue Entwürfe")
    parser.add_argument("--ja", action="store_true", help="Rückfrage bei --anlegen überspringen")
    args = parser.parse_args(argv)

    try:
        verkaeufe, tags, client = _daten_laden(args)
    except (EtsyFehler, OSError) as fehler:
        print(f"Fehler: {fehler}", file=sys.stderr)
        return 1
    if not verkaeufe:
        print("Keine Verkäufe gefunden.")
        return 0
    try:
        if args.befehl in ("bundles", "alles"):
            bundles(args, verkaeufe, tags, client)
        if args.befehl in ("aktionen", "alles"):
            aktionen(args, verkaeufe, tags, client)
    except EtsyFehler as fehler:
        print(f"Fehler: {fehler}", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
