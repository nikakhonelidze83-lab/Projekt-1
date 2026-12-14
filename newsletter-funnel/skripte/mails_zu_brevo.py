#!/usr/bin/env python3
"""Baut die Willkommens-Mails und lädt sie als Vorlagen zu Brevo hoch.

Nutzung (im Ordner newsletter-funnel):

    python3 skripte/mails_zu_brevo.py --vorschau     # nur HTML-Dateien in vorschau/ bauen
    python3 skripte/mails_zu_brevo.py --hochladen    # Vorlagen in Brevo anlegen/aktualisieren

Der API-Schlüssel kommt aus der Umgebungsvariable BREVO_API_KEY oder aus der
Datei .env (siehe .env.beispiel). Er steht nie im Code.
Braucht nur Python 3.8+, keine Zusatzpakete.
"""
from __future__ import annotations

import argparse
import html
import json
import os
import re
import sys
import urllib.error
import urllib.request
from pathlib import Path

ORDNER = Path(__file__).resolve().parent.parent
MAIL_ORDNER = ORDNER / "mails"
VORSCHAU_ORDNER = ORDNER / "vorschau"
API = "https://api.brevo.com/v3"
NAMENS_PRAEFIX = "Funnel – "

LAYOUT = """<!DOCTYPE html>
<html lang="de"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>{betreff}</title>
<style>
  body {{ margin:0; background:#faf7f2; font-family:Arial,Helvetica,sans-serif; color:#2b2622; }}
  .huelle {{ max-width:560px; margin:0 auto; padding:24px 16px; }}
  .karte {{ background:#fff; border:1px solid #e8e1d7; border-radius:12px; padding:28px 24px; font-size:16px; line-height:1.6; }}
  a {{ color:#b5651d; }}
  a.knopf {{ display:inline-block; background:#b5651d; color:#fff !important; text-decoration:none; padding:12px 24px; border-radius:999px; font-weight:bold; }}
  .fuss {{ font-size:12px; color:#6f665e; text-align:center; padding:16px 8px; line-height:1.5; }}
  .fuss a {{ color:#6f665e; }}
  .unsichtbar {{ display:none; max-height:0; overflow:hidden; }}
</style></head>
<body>
<div class="unsichtbar">{vorschautext}</div>
<div class="huelle">
  <div class="karte">
{inhalt}
  </div>
  <div class="fuss">
    {marke} · <a href="[[IMPRESSUM_LINK]]">Impressum</a><br>
    [[IMPRESSUM_ZEILE]]<br>
    Du bekommst diese E-Mail, weil du dich für meine Gratis-Vorlage angemeldet hast.<br>
    <a href="{{{{ unsubscribe }}}}">Vom Newsletter abmelden</a>
  </div>
</div>
</body></html>
"""


def lade_env() -> None:
    env_datei = ORDNER / ".env"
    if not env_datei.exists():
        return
    for zeile in env_datei.read_text(encoding="utf-8").splitlines():
        zeile = zeile.strip()
        if not zeile or zeile.startswith("#") or "=" not in zeile:
            continue
        schluessel, wert = zeile.split("=", 1)
        os.environ.setdefault(schluessel.strip(), wert.strip().strip('"').strip("'"))


def ersetze(text: str, werte: dict) -> str:
    def tausch(m: re.Match) -> str:
        name = m.group(1)
        if name not in werte:
            raise SystemExit(f"Platzhalter [[{name}]] fehlt in mails/einstellungen.json")
        return str(werte[name])

    return re.sub(r"\[\[([A-Z0-9_]+)\]\]", tausch, text)


def lies_mail(pfad: Path) -> dict:
    roh = pfad.read_text(encoding="utf-8")
    m = re.match(r"\s*<!--(.*?)-->(.*)", roh, re.S)
    if not m:
        raise SystemExit(f"{pfad.name}: Kopfbereich <!-- betreff: ... --> fehlt")
    kopf = {}
    for zeile in m.group(1).strip().splitlines():
        if ":" in zeile:
            k, v = zeile.split(":", 1)
            kopf[k.strip()] = v.strip()
    for feld in ("betreff", "vorschautext", "tag"):
        if feld not in kopf:
            raise SystemExit(f"{pfad.name}: '{feld}:' fehlt im Kopfbereich")
    return {"datei": pfad.name, **kopf, "inhalt": m.group(2).strip()}


def baue_mails() -> list[dict]:
    werte = json.loads((MAIL_ORDNER / "einstellungen.json").read_text(encoding="utf-8"))
    mails = []
    for pfad in sorted(MAIL_ORDNER.glob("[0-9][0-9]-*.html")):
        mail = lies_mail(pfad)
        betreff = ersetze(mail["betreff"], werte)
        vorschautext = ersetze(mail["vorschautext"], werte)
        voll = LAYOUT.format(
            betreff=html.escape(betreff),
            vorschautext=html.escape(vorschautext),
            inhalt=mail["inhalt"],
            marke=html.escape(werte.get("MARKENNAME", "")),
        )
        mails.append({
            "name": NAMENS_PRAEFIX + pfad.stem,
            "betreff": betreff,
            "tag": mail["tag"],
            "html": ersetze(voll, werte),
            "absender_name": werte.get("ABSENDER_NAME", ""),
            "datei": pfad.name,
        })
    if not mails:
        raise SystemExit("Keine Mails in mails/ gefunden")
    return mails


def api(methode: str, pfad: str, schluessel: str, daten: dict | None = None) -> dict:
    anfrage = urllib.request.Request(
        API + pfad,
        method=methode,
        data=json.dumps(daten).encode() if daten is not None else None,
        headers={"api-key": schluessel, "accept": "application/json",
                 "content-type": "application/json"},
    )
    try:
        with urllib.request.urlopen(anfrage, timeout=30) as antwort:
            inhalt = antwort.read()
            return json.loads(inhalt) if inhalt else {}
    except urllib.error.HTTPError as fehler:
        text = fehler.read().decode(errors="replace")
        raise SystemExit(f"Brevo-Fehler {fehler.code} bei {methode} {pfad}: {text}")


def vorhandene_vorlagen(schluessel: str) -> dict:
    gefunden, offset = {}, 0
    while True:
        seite = api("GET", f"/smtp/templates?limit=100&offset={offset}", schluessel)
        liste = seite.get("templates") or []
        for v in liste:
            gefunden[v["name"]] = v["id"]
        if len(liste) < 100:
            return gefunden
        offset += 100


def hochladen(mails: list[dict]) -> None:
    lade_env()
    schluessel = os.environ.get("BREVO_API_KEY", "")
    absender = os.environ.get("ABSENDER_EMAIL", "")
    if not schluessel or "HIER" in schluessel:
        raise SystemExit("BREVO_API_KEY fehlt. Lege eine .env-Datei an (siehe .env.beispiel).")
    if not absender:
        raise SystemExit("ABSENDER_EMAIL fehlt in der .env-Datei.")

    alt = vorhandene_vorlagen(schluessel)
    for mail in mails:
        daten = {
            "templateName": mail["name"],
            "subject": mail["betreff"],
            "htmlContent": mail["html"],
            "sender": {"name": mail["absender_name"], "email": absender},
            "isActive": True,
        }
        if mail["name"] in alt:
            api("PUT", f"/smtp/templates/{alt[mail['name']]}", schluessel, daten)
            print(f"aktualisiert: {mail['name']}  (Tag {mail['tag']})")
        else:
            neu = api("POST", "/smtp/templates", schluessel, daten)
            print(f"angelegt:     {mail['name']}  (Tag {mail['tag']}, ID {neu.get('id')})")
    print("\nFertig. Jetzt in Brevo die Automatisierung bauen (Anleitung, Schritt 5).")


def vorschau(mails: list[dict]) -> None:
    VORSCHAU_ORDNER.mkdir(exist_ok=True)
    for mail in mails:
        ziel = VORSCHAU_ORDNER / mail["datei"]
        ziel.write_text(mail["html"], encoding="utf-8")
        print(f"Tag {mail['tag']:>2}: {mail['betreff']}  ->  {ziel.relative_to(ORDNER)}")


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    gruppe = parser.add_mutually_exclusive_group(required=True)
    gruppe.add_argument("--vorschau", action="store_true", help="HTML-Vorschau bauen")
    gruppe.add_argument("--hochladen", action="store_true", help="Vorlagen zu Brevo hochladen")
    args = parser.parse_args()
    mails = baue_mails()
    if args.vorschau:
        vorschau(mails)
    else:
        hochladen(mails)


if __name__ == "__main__":
    sys.exit(main())
