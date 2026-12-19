"""Kommandozeile: etsy-auto login | shop | generate | check | publish."""

from __future__ import annotations

import argparse
from pathlib import Path

from . import auth
from .config import load_config
from .etsy_api import EtsyClient
from .generator import generate_from_template
from .products import discover_products, validate
from .publisher import PublishLog, publish_all


def main(argv: list[str] | None = None) -> None:
    parser = argparse.ArgumentParser(prog="etsy-auto", description="Digitale Produkte automatisch auf Etsy hochladen.")
    sub = parser.add_subparsers(dest="command", required=True)
    log = sub.add_parser("login", help="Einmalig bei Etsy einloggen")
    log.add_argument("--link", action="store_true", help="Nur den Login-Link ausgeben (ohne lokalen Browser)")
    log.add_argument("--adresse", help="Adresse aus dem Browser nach dem Erlauben, schließt --link ab")
    sub.add_parser("shop", help="Deine Shop-ID anzeigen")
    gen = sub.add_parser("generate", help="Varianten aus den Vorlagen erzeugen")
    gen.add_argument("--vorlagen", default="vorlagen", help="Ordner mit Vorlagen (Standard: vorlagen)")
    gen.add_argument("--neu", action="store_true", help="Schon erzeugte Varianten überschreiben")
    kat = sub.add_parser("kategorien", help="Etsy-Kategorien (taxonomy_id) nach Stichwort suchen")
    kat.add_argument("stichwort", help="z. B. planner")
    sub.add_parser("check", help="Alle Produkte prüfen, ohne etwas hochzuladen")
    pub = sub.add_parser("publish", help="Neue Produkte hochladen")
    pub.add_argument("--live", action="store_true", help="Sofort veröffentlichen statt als Entwurf")
    pub.add_argument("--probelauf", action="store_true", help="Nur anzeigen, was passieren würde")
    args = parser.parse_args(argv)

    if args.command == "generate":
        # Braucht keine Etsy-Zugangsdaten.
        for tpl in sorted(Path(args.vorlagen).glob("*.yaml")):
            for folder in generate_from_template(tpl, Path("products") / "generiert", overwrite=args.neu):
                print(f"erzeugt  {folder}")
        return

    cfg = load_config()

    if args.command == "login":
        if args.link:
            print("Öffne diesen Link, erlaube den Zugriff und kopiere danach die Adresse aus der Adresszeile:")
            print(auth.start_link_login(cfg))
            return
        if args.adresse:
            auth.finish_link_login(cfg, args.adresse)
        else:
            auth.login(cfg)
        print("Eingeloggt. Die Zugangsdaten liegen in state/tokens.json.")
    elif args.command == "shop":
        token = auth.get_access_token(cfg)
        client = EtsyClient(cfg.api_key_header, token)
        shop = client.get_shops_for_user(auth.user_id_from_token(token))
        print(f"Shop: {shop.get('shop_name')}  ID: {shop.get('shop_id')}  -> trage die ID in config.yaml ein")
    elif args.command == "kategorien":
        token = auth.get_access_token(cfg)
        nodes = EtsyClient(cfg.api_key_header, token).get_seller_taxonomy().get("results", [])
        for node in _flatten(nodes):
            if args.stichwort.lower() in node["name"].lower():
                print(f"{node['id']:>6}  {node['name']}")
    elif args.command == "check":
        products = discover_products(cfg.products_dir, cfg.defaults)
        for product in products:
            errors = validate(product)
            print(f"{'OK    ' if not errors else 'FEHLER'} {product.slug}" + (": " + "; ".join(errors) if errors else ""))
    elif args.command == "publish":
        if not cfg.shop_id:
            raise SystemExit("shop_id fehlt in config.yaml. Führe `etsy-auto shop` aus, um sie zu finden.")
        mode = "active" if args.live else cfg.mode
        client = None
        if not args.probelauf:
            client = EtsyClient(cfg.api_key_header, auth.get_access_token(cfg))
        report = publish_all(
            discover_products(cfg.products_dir, cfg.defaults),
            client,
            cfg.shop_id,
            PublishLog(cfg.state_dir / "published.json"),
            mode=mode,
            daily_limit=cfg.daily_limit,
            dry_run=args.probelauf,
        )
        print("\n".join(report) or "Keine Produkte gefunden.")


def _flatten(nodes: list[dict]) -> list[dict]:
    out = []
    for node in nodes:
        out.append(node)
        out += _flatten(node.get("children", []))
    return out


if __name__ == "__main__":
    main()
