"""Produkte hochladen: Entwurf anlegen, Bilder und Dateien anhängen, optional live schalten."""

from __future__ import annotations

import json
from datetime import date
from pathlib import Path

from .etsy_api import EtsyClient
from .products import Product, validate


class PublishLog:
    """Merkt sich in state/published.json, was schon hochgeladen wurde."""

    def __init__(self, path: Path):
        self.path = path
        self.data: dict = json.loads(path.read_text(encoding="utf-8")) if path.exists() else {}

    def has(self, slug: str) -> bool:
        return slug in self.data

    def count_today(self) -> int:
        today = date.today().isoformat()
        return sum(1 for entry in self.data.values() if entry.get("date") == today)

    def add(self, slug: str, listing_id: int, state: str) -> None:
        self.data[slug] = {"listing_id": listing_id, "state": state, "date": date.today().isoformat()}
        self.path.parent.mkdir(parents=True, exist_ok=True)
        self.path.write_text(json.dumps(self.data, indent=2), encoding="utf-8")


def publish_all(
    products: list[Product],
    client: EtsyClient | None,
    shop_id: int | None,
    log: PublishLog,
    mode: str = "draft",
    daily_limit: int = 5,
    dry_run: bool = False,
) -> list[str]:
    """Lädt neue Produkte hoch und gibt eine Zusammenfassung pro Produkt zurück."""
    report = []
    remaining = max(daily_limit - log.count_today(), 0)

    for product in products:
        if log.has(product.slug):
            report.append(f"übersprungen  {product.slug} (schon hochgeladen)")
            continue
        errors = validate(product)
        if errors:
            report.append(f"FEHLER        {product.slug}: " + "; ".join(errors))
            continue
        if remaining <= 0:
            report.append(f"später        {product.slug} (Tageslimit von {daily_limit} erreicht)")
            continue
        if dry_run:
            report.append(f"würde hochladen {product.slug} als {mode}")
            remaining -= 1
            continue

        listing = client.create_draft_listing(shop_id, product.listing)
        listing_id = listing["listing_id"]
        for rank, image in enumerate(product.images, start=1):
            client.upload_image(shop_id, listing_id, image, rank)
        for rank, file in enumerate(product.files, start=1):
            client.upload_file(shop_id, listing_id, file, rank)
        state = "draft"
        if mode == "active":
            client.activate_listing(shop_id, listing_id)
            state = "active"
        log.add(product.slug, listing_id, state)
        remaining -= 1
        report.append(f"hochgeladen   {product.slug} -> Inserat {listing_id} ({state})")

    return report
