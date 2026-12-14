"""Befehle des Pinterest-Autopiloten.

    python -m autopilot planen        Pins für alle Produkte erzeugen und einplanen
    python -m autopilot bilder        Pin-Bilder (1000×1500) für geplante Pins erzeugen
    python -m autopilot vorschau      Die nächsten geplanten Pins anzeigen
    python -m autopilot posten        Fällige Pins über die Pinterest-API veröffentlichen
    python -m autopilot boards        Eigene Pinnwände mit ID anzeigen
    python -m autopilot login-link    Link zum Verbinden des Pinterest-Kontos
    python -m autopilot login-code    Code aus dem Login gegen Tokens tauschen
"""

from __future__ import annotations

import argparse
import os
import sys
from datetime import datetime
from pathlib import Path
from zoneinfo import ZoneInfo

from . import pinterest_api as api
from .config import ORDNER, Einstellungen, lade_einstellungen, lade_env_datei
from .produkte import ProduktFehler, lese_produkte
from .varianten import erzeuge_varianten
from .zeitplan import FEHLER, GEPLANT, GEPOSTET, Eintrag, Zeitplan, planen

MAX_VERSUCHE = 3


def _pfade(args) -> tuple[Path, Path, Path]:
    return (
        Path(args.produkte) if args.produkte else ORDNER / "produkte.csv",
        Path(args.zeitplan) if args.zeitplan else ORDNER / "daten" / "zeitplan.json",
        ORDNER / "pins",
    )


def _einstellungen(args) -> Einstellungen:
    e = lade_einstellungen(Path(args.config) if args.config else None)
    for w in e.warnungen:
        print(f"Hinweis: {w}")
    return e


def bild_fuer(eintrag: Eintrag, e: Einstellungen, pins_ordner: Path, neu: bool = False) -> Path:
    from .bilder import erzeuge_pin_bild, lade_bild, speichere_pin_bild

    ziel = pins_ordner / f"{eintrag.id}.jpg"
    if ziel.exists() and not neu:
        return ziel
    produktbild = lade_bild(eintrag.bildquelle)
    pin = erzeuge_pin_bild(produktbild, eintrag.titel, eintrag.stil, e.sprache, e.schrift)
    return speichere_pin_bild(pin, ziel)


def cmd_planen(args) -> int:
    e = _einstellungen(args)
    produkte_pfad, plan_pfad, _ = _pfade(args)
    try:
        produkte = lese_produkte(produkte_pfad)
    except ProduktFehler as f:
        print(f"Fehler: {f}")
        return 1
    plan = Zeitplan.laden(plan_pfad)
    varianten = [erzeuge_varianten(p, e.varianten_pro_produkt, e.sprache, e.utm_parameter) for p in produkte]
    neue = planen(plan, varianten, e)
    plan.speichern(plan_pfad)
    print(f"{len(produkte)} Produkte, {len(neue)} neue Pins eingeplant.")
    if neue:
        print(f"Zeitraum: {neue[0].geplant_fuer[:10]} bis {max(n.geplant_fuer for n in neue)[:10]}")
    return 0


def cmd_bilder(args) -> int:
    e = _einstellungen(args)
    _, plan_pfad, pins_ordner = _pfade(args)
    plan = Zeitplan.laden(plan_pfad)
    fehler = 0
    for x in plan.eintraege:
        if x.status != GEPLANT:
            continue
        try:
            pfad = bild_fuer(x, e, pins_ordner, neu=args.neu)
            x.bild_datei = str(pfad.relative_to(ORDNER))
            print(f"  ok  {pfad.name}")
        except Exception as f:  # noqa: BLE001 – Bild-Fehler sollen den Rest nicht stoppen
            fehler += 1
            print(f"  !!  {x.id}: {f}")
    plan.speichern(plan_pfad)
    return 1 if fehler else 0


def cmd_vorschau(args) -> int:
    e = _einstellungen(args)
    _, plan_pfad, _ = _pfade(args)
    plan = Zeitplan.laden(plan_pfad)
    tz = ZoneInfo(e.zeitzone)
    zaehler = {s: 0 for s in (GEPLANT, GEPOSTET, FEHLER)}
    for x in plan.eintraege:
        zaehler[x.status] = zaehler.get(x.status, 0) + 1
    print(f"Geplant: {zaehler[GEPLANT]}  Gepostet: {zaehler[GEPOSTET]}  Fehler: {zaehler[FEHLER]}")
    kommend = [x for x in plan.eintraege if x.status == GEPLANT][: args.anzahl]
    for x in kommend:
        zeit = x.zeitpunkt.astimezone(tz).strftime("%a %d.%m. %H:%M")
        print(f"  {zeit}  {x.titel[:70]}")
    for x in plan.eintraege:
        if x.status == FEHLER:
            print(f"  FEHLER {x.id}: {x.fehler}")
    return 0


def cmd_posten(args) -> int:
    e = _einstellungen(args)
    _, plan_pfad, pins_ordner = _pfade(args)
    plan = Zeitplan.laden(plan_pfad)
    tz = ZoneInfo(e.zeitzone)
    jetzt = datetime.now(tz)
    heute = jetzt.date()

    heute_gepostet = sum(
        1
        for x in plan.eintraege
        if x.status == GEPOSTET and x.gepostet_am and datetime.fromisoformat(x.gepostet_am).astimezone(tz).date() == heute
    )
    rest_heute = max(0, e.pins_pro_tag - heute_gepostet)
    limit = min(args.max or e.max_pins_pro_lauf, e.max_pins_pro_lauf, rest_heute)
    faellig = plan.faellig(jetzt)
    if not faellig:
        print("Nichts fällig.")
        return 0
    if limit == 0:
        print(f"Tageslimit erreicht ({e.pins_pro_tag} Pins). {len(faellig)} Pins warten auf morgen.")
        return 0
    auswahl = faellig[:limit]
    print(f"{len(faellig)} fällig, poste jetzt {len(auswahl)}{' (Trockenlauf)' if args.trockenlauf else ''}.")

    if args.trockenlauf:
        for x in auswahl:
            print(f"  würde posten: {x.titel}  ->  {x.link}")
        return 0

    if not e.board_id:
        print("Fehler: Keine board_id. In config.json eintragen oder PINTEREST_BOARD_ID setzen "
              "(IDs zeigt 'python -m autopilot boards').")
        return 1
    try:
        client = api.PinterestClient(api.token_aus_umgebung())
    except api.ApiFehler as f:
        print(f"Fehler: {f}")
        return 1

    fehler = 0
    for x in auswahl:
        try:
            bild_datei = None
            try:
                bild_datei = bild_fuer(x, e, pins_ordner)
                x.bild_datei = str(bild_datei.relative_to(ORDNER))
            except Exception as f:  # noqa: BLE001
                if not x.bildquelle.startswith("http"):
                    raise
                print(f"  Hinweis: Pin-Bild für {x.id} nicht erzeugt ({f}), nutze Originalbild.")
            antwort = client.pin_erstellen(
                e.board_id, x.titel, x.beschreibung, x.link, x.alt_text,
                bild_datei=bild_datei, bild_url=None if bild_datei else x.bildquelle,
            )
            x.status = GEPOSTET
            x.pin_id = str(antwort.get("id", ""))
            x.gepostet_am = datetime.now(tz).isoformat(timespec="seconds")
            x.fehler = None
            print(f"  gepostet: {x.titel}  (Pin {x.pin_id})")
        except api.Ratenlimit as f:
            print(f"  Pinterest bremst gerade ({f}). Rest folgt beim nächsten Lauf.")
            break
        except Exception as f:  # noqa: BLE001
            fehler += 1
            x.versuche += 1
            x.fehler = str(f)[:300]
            if x.versuche >= MAX_VERSUCHE:
                x.status = FEHLER
            print(f"  Fehler bei {x.id} (Versuch {x.versuche}): {x.fehler}")
        finally:
            plan.speichern(plan_pfad)
    return 1 if fehler else 0


def cmd_boards(args) -> int:
    try:
        client = api.PinterestClient(api.token_aus_umgebung())
        boards = client.boards()
    except api.ApiFehler as f:
        print(f"Fehler: {f}")
        return 1
    if not boards:
        print("Keine Pinnwände gefunden. Lege zuerst eine auf Pinterest an.")
    for b in boards:
        print(f"  {b.get('id')}  {b.get('name')}  ({b.get('privacy', '')})")
    return 0


def _app_daten() -> tuple[str, str, str] | None:
    app_id = os.environ.get("PINTEREST_APP_ID")
    secret = os.environ.get("PINTEREST_APP_SECRET")
    redirect = os.environ.get("PINTEREST_REDIRECT_URI", "http://localhost:8085/")
    if not app_id or not secret:
        print("Fehler: PINTEREST_APP_ID und PINTEREST_APP_SECRET in der .env-Datei eintragen.")
        return None
    return app_id, secret, redirect


def cmd_login_link(args) -> int:
    daten = _app_daten()
    if not daten:
        return 1
    app_id, _, redirect = daten
    print("Öffne diesen Link, erlaube den Zugriff und kopiere danach aus der Adresszeile")
    print("den Wert hinter 'code=' (bis zum '&'):\n")
    print(api.login_link(app_id, redirect))
    return 0


def cmd_login_code(args) -> int:
    daten = _app_daten()
    if not daten:
        return 1
    app_id, secret, redirect = daten
    try:
        t = api.code_einloesen(args.code.strip(), app_id, secret, redirect)
    except api.ApiFehler as f:
        print(f"Fehler: {f}")
        return 1
    env = ORDNER / ".env"
    zeilen = [z for z in (env.read_text(encoding="utf-8").splitlines() if env.exists() else [])
              if not z.startswith(("PINTEREST_ACCESS_TOKEN=", "PINTEREST_REFRESH_TOKEN="))]
    zeilen.append(f"PINTEREST_ACCESS_TOKEN={t.access_token}")
    if t.refresh_token:
        zeilen.append(f"PINTEREST_REFRESH_TOKEN={t.refresh_token}")
    env.write_text("\n".join(zeilen) + "\n", encoding="utf-8")
    print("Fertig. Tokens wurden in pinterest-autopilot/.env gespeichert (wird nicht hochgeladen).")
    print("Für GitHub: den Wert von PINTEREST_REFRESH_TOKEN als Secret eintragen (siehe README).")
    return 0


def main(argv: list[str] | None = None) -> int:
    lade_env_datei()
    p = argparse.ArgumentParser(prog="autopilot", description="Pinterest-Autopilot für Etsy-Produkte")
    p.add_argument("--config", help="Pfad zur config.json")
    p.add_argument("--produkte", help="Pfad zur Produkt-CSV")
    p.add_argument("--zeitplan", help="Pfad zur zeitplan.json")
    sub = p.add_subparsers(dest="befehl", required=True)

    sub.add_parser("planen", help="Pins erzeugen und einplanen").set_defaults(f=cmd_planen)
    b = sub.add_parser("bilder", help="Pin-Bilder erzeugen")
    b.add_argument("--neu", action="store_true", help="vorhandene Bilder neu erzeugen")
    b.set_defaults(f=cmd_bilder)
    v = sub.add_parser("vorschau", help="kommende Pins anzeigen")
    v.add_argument("--anzahl", type=int, default=15)
    v.set_defaults(f=cmd_vorschau)
    po = sub.add_parser("posten", help="fällige Pins veröffentlichen")
    po.add_argument("--trockenlauf", action="store_true", help="nur anzeigen, nichts senden")
    po.add_argument("--max", type=int, help="höchstens so viele Pins in diesem Lauf")
    po.set_defaults(f=cmd_posten)
    sub.add_parser("boards", help="Pinnwände anzeigen").set_defaults(f=cmd_boards)
    sub.add_parser("login-link", help="Login-Link erzeugen").set_defaults(f=cmd_login_link)
    lc = sub.add_parser("login-code", help="Login-Code einlösen")
    lc.add_argument("code")
    lc.set_defaults(f=cmd_login_code)

    args = p.parse_args(argv)
    return args.f(args)


if __name__ == "__main__":
    sys.exit(main())
