"""Befehle des Insta-Autopiloten.

    python -m instapilot pruefen        Plan auf Fehler prüfen (Formate, Längen, Dateien)
    python -m instapilot vorschau       Die nächsten geplanten Beiträge anzeigen
    python -m instapilot posten         Fällige Beiträge über die Instagram-API veröffentlichen
    python -m instapilot konto          Zugang beider Konten und Tageskontingent prüfen
    python -m instapilot token-erneuern Langzeit-Tokens um 60 Tage verlängern
"""

from __future__ import annotations

import argparse
import os
import sys
import urllib.parse
from datetime import datetime
from pathlib import Path
from zoneinfo import ZoneInfo

from . import instagram_api as api
from .config import ORDNER, Einstellungen, lade_einstellungen, lade_env_datei
from .plan import FEHLER, GEPOSTET, MAX_VERSUCHE, VERPASST, Beitrag, PlanFehler, Status, auswahl, lese_plan

MEDIEN = ORDNER / "medien"


def _einstellungen(args) -> Einstellungen:
    e = lade_einstellungen(Path(args.config) if args.config else None)
    for w in e.warnungen:
        print(f"Hinweis: {w}")
    return e


def _pfade(args) -> tuple[Path, Path]:
    return (
        Path(args.plan) if args.plan else ORDNER / "beitraege.csv",
        Path(args.status) if args.status else ORDNER / "daten" / "status.json",
    )


def medien_url(eintrag: str, e: Einstellungen) -> str:
    """Eine https-Adresse bleibt, wie sie ist. Ein Dateiname wird zu einer Adresse
    im Ordner medien/ (über medien_basis_url aus config.json)."""
    if eintrag.startswith(("https://", "http://")):
        return eintrag
    basis = e.medien_basis_url.rstrip("/")
    if not basis:
        raise PlanFehler(f"'{eintrag}' ist keine Adresse und medien_basis_url ist leer (config.json)")
    pfad = urllib.parse.quote(eintrag.lstrip("/").replace("\\", "/"))
    return f"{basis}/{pfad}"


def _lokale_dateien_fehlen(b: Beitrag) -> list[str]:
    alle = b.medien + ([b.cover] if b.cover else [])
    return [m for m in alle if not m.startswith(("http://", "https://")) and not (MEDIEN / m).exists()]


def _plan(args, e: Einstellungen) -> tuple[list[Beitrag], list[str]] | None:
    plan_pfad, _ = _pfade(args)
    try:
        return lese_plan(plan_pfad, e)
    except PlanFehler as f:
        print(f"Fehler: {f}")
        return None


def cmd_pruefen(args) -> int:
    e = _einstellungen(args)
    ergebnis = _plan(args, e)
    if ergebnis is None:
        return 1
    beitraege, fehler = ergebnis
    for b in beitraege:
        for m in _lokale_dateien_fehlen(b):
            fehler.append(f"Zeile {b.zeile}: Datei medien/{m} fehlt (erst hochladen, dann einplanen)")
    for f in fehler:
        print(f"  !!  {f}")
    pro_konto: dict[str, int] = {}
    for b in beitraege:
        pro_konto[b.konto] = pro_konto.get(b.konto, 0) + 1
    print(f"{len(beitraege)} gültige Beiträge "
          f"({', '.join(f'{k}: {n}' for k, n in sorted(pro_konto.items())) or 'keine'}), {len(fehler)} Probleme.")
    for name, k in e.konten.items():
        if not k.aktiv:
            print(f"Hinweis: {name} ist noch nicht aktiv (config.json, \"aktiv\": true), es wird nichts gepostet.")
    return 1 if fehler else 0


def cmd_vorschau(args) -> int:
    e = _einstellungen(args)
    ergebnis = _plan(args, e)
    if ergebnis is None:
        return 1
    beitraege, fehler = ergebnis
    _, status_pfad = _pfade(args)
    status = Status.laden(status_pfad)
    tz = ZoneInfo(e.zeitzone)
    jetzt = datetime.now(tz)
    kommend = [b for b in beitraege if not status.erledigt(b) and b.zeitpunkt >= jetzt][: args.anzahl]
    if not kommend:
        print("Keine kommenden Beiträge im Plan.")
    for b in kommend:
        erste_zeile = (b.caption.splitlines() or [""])[0][:60]
        print(f"  {b.zeitpunkt:%a %d.%m. %H:%M}  {b.konto:<12} {b.typ:<9} {erste_zeile}")
    gepostet = sum(1 for x in status.eintraege.values() if x.status == GEPOSTET)
    verpasst = sum(1 for x in status.eintraege.values() if x.status == VERPASST)
    probleme = [x for x in status.eintraege.values() if x.status == FEHLER]
    print(f"Bisher gepostet: {gepostet}, verpasst: {verpasst}, Fehler: {len(probleme)}, Planfehler: {len(fehler)}")
    for x in probleme:
        print(f"  FEHLER {x.konto} {x.geplant_fuer}: {x.fehler}")
    return 0


def cmd_posten(args) -> int:
    e = _einstellungen(args)
    ergebnis = _plan(args, e)
    if ergebnis is None:
        return 1
    beitraege, planfehler = ergebnis
    for f in planfehler:
        print(f"  Planfehler, wird übersprungen: {f}")
    _, status_pfad = _pfade(args)
    status = Status.laden(status_pfad)
    tz = ZoneInfo(e.zeitzone)
    jetzt = datetime.now(tz)

    posten, zu_spaet, hinweise = auswahl(beitraege, status, e, jetzt, args.konto)
    for h in dict.fromkeys(hinweise):
        print(f"Hinweis: {h}")
    if not args.trockenlauf:
        for b in zu_spaet:
            x = status.eintrag(b)
            x.status = VERPASST
            x.fehler = f"mehr als {e.max_verspaetung_stunden:g} Std. überfällig, nicht nachgeholt"
            print(f"  verpasst: {b.id} (war für {b.zeitpunkt:%d.%m. %H:%M} geplant)")
        status.speichern(status_pfad)
    if not posten:
        print("Nichts fällig.")
        return 0
    print(f"Poste jetzt {len(posten)}{' (Trockenlauf)' if args.trockenlauf else ''}.")

    fehler = 0
    clients: dict[str, api.InstagramClient] = {}
    for b in posten:
        konto = e.konten[b.konto]
        ki = konto.ki_generiert if b.ki_generiert is None else b.ki_generiert
        try:
            urls = [medien_url(m, e) for m in b.medien]
            cover = medien_url(b.cover, e) if b.cover else ""
        except PlanFehler as f:
            print(f"  Fehler bei {b.id}: {f}")
            fehler += 1
            continue
        if args.trockenlauf:
            print(f"  würde posten: {b.konto} {b.typ} {b.zeitpunkt:%d.%m. %H:%M}{' [KI-Label]' if ki else ''}")
            for u in urls:
                print(f"      {u}")
            continue
        x = status.eintrag(b)
        try:
            if b.konto not in clients:
                clients[b.konto] = api.InstagramClient(konto.token, konto.user_id, e.api_version)
            media_id = clients[b.konto].beitrag(b, urls, cover, ki)
            x.status = GEPOSTET
            x.media_id = media_id
            x.gepostet_am = datetime.now(tz).isoformat(timespec="seconds")
            x.fehler = None
            print(f"  gepostet: {b.id} (Media {media_id})")
        except api.Ratenlimit as f:
            print(f"  Instagram bremst gerade ({f}). Rest folgt beim nächsten Lauf.")
            break
        except Exception as f:  # noqa: BLE001 – ein Fehler soll die anderen Beiträge nicht stoppen
            fehler += 1
            x.versuche += 1
            x.fehler = str(f)[:300]
            if x.versuche >= MAX_VERSUCHE:
                x.status = FEHLER
            print(f"  Fehler bei {b.id} (Versuch {x.versuche}): {x.fehler}")
        finally:
            status.speichern(status_pfad)
    return 1 if fehler else 0


def cmd_konto(args) -> int:
    e = _einstellungen(args)
    if not e.konten:
        print("Keine Konten in config.json.")
        return 1
    fehler = 0
    for name, k in e.konten.items():
        if not k.token:
            print(f"  {name}: kein Token ({k.token_variable} fehlt)")
            fehler += 1
            continue
        try:
            c = api.InstagramClient(k.token, k.user_id, e.api_version)
            p = c.profil()
            if not k.user_id:
                print(f"  {name}: Tipp: {k.user_id_variable}={p.get('user_id')} eintragen")
                c.user_id = str(p.get("user_id", "me"))
            lim = c.limit()
            genutzt = lim.get("quota_usage", "?")
            gesamt = (lim.get("config") or {}).get("quota_total", "?")
            print(f"  {name}: @{p.get('username')} ({p.get('account_type', '?')}), "
                  f"heute {genutzt} von {gesamt} API-Beiträgen genutzt, {'aktiv' if k.aktiv else 'nicht aktiv'}")
        except api.ApiFehler as f:
            print(f"  {name}: {f}")
            fehler += 1
    return 1 if fehler else 0


def cmd_token_erneuern(args) -> int:
    e = _einstellungen(args)
    ziel_ordner = os.environ.get("INSTA_NEUE_TOKENS_ORDNER")
    env = ORDNER / ".env"
    fehler = 0
    for name, k in e.konten.items():
        if not k.token:
            continue
        try:
            neu, sekunden = api.token_erneuern(k.token)
        except api.ApiFehler as f:
            print(f"  {name}: {f}")
            fehler += 1
            continue
        tage = f"{int(sekunden) // 86400} Tage" if sekunden else "60 Tage"
        if ziel_ordner:  # GitHub Actions: Datei, die der nächste Schritt als Secret speichert
            Path(ziel_ordner, k.token_variable).write_text(neu, encoding="utf-8")
        elif env.exists():
            zeilen = [z for z in env.read_text(encoding="utf-8").splitlines()
                      if not z.startswith(f"{k.token_variable}=")]
            zeilen.append(f"{k.token_variable}={neu}")
            env.write_text("\n".join(zeilen) + "\n", encoding="utf-8")
        print(f"  {name}: Token verlängert, gültig für {tage}.")
    return 1 if fehler else 0


def main(argv: list[str] | None = None) -> int:
    lade_env_datei()
    p = argparse.ArgumentParser(prog="instapilot", description="Insta-Autopilot für Pfotenliebe und Obst Geschichten")
    p.add_argument("--config", help="Pfad zur config.json")
    p.add_argument("--plan", help="Pfad zur beitraege.csv")
    p.add_argument("--status", help="Pfad zur status.json")
    sub = p.add_subparsers(dest="befehl", required=True)
    sub.add_parser("pruefen", help="Plan prüfen").set_defaults(f=cmd_pruefen)
    v = sub.add_parser("vorschau", help="kommende Beiträge anzeigen")
    v.add_argument("--anzahl", type=int, default=15)
    v.set_defaults(f=cmd_vorschau)
    po = sub.add_parser("posten", help="fällige Beiträge veröffentlichen")
    po.add_argument("--trockenlauf", action="store_true", help="nur anzeigen, nichts senden")
    po.add_argument("--konto", help="nur dieses Konto")
    po.set_defaults(f=cmd_posten)
    sub.add_parser("konto", help="Zugang prüfen").set_defaults(f=cmd_konto)
    sub.add_parser("token-erneuern", help="Tokens verlängern").set_defaults(f=cmd_token_erneuern)
    args = p.parse_args(argv)
    return args.f(args)


if __name__ == "__main__":
    sys.exit(main())
