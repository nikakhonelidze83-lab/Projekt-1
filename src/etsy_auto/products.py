"""Produkte aus products/<name>/product.yaml lesen und prüfen."""

from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path

import yaml

MAX_TITLE = 140
MAX_TAGS = 13
MAX_TAG_LEN = 20
MAX_FILES = 5
MAX_FILE_BYTES = 20 * 1024 * 1024
MAX_IMAGES = 10


@dataclass
class Product:
    slug: str
    folder: Path
    listing: dict
    files: list[Path]
    images: list[Path]


def validate(product: Product) -> list[str]:
    """Gibt eine Liste von Fehlern zurück (leer = alles in Ordnung)."""
    errors = []
    listing = product.listing
    title = str(listing.get("title", "")).strip()
    if not title:
        errors.append("Titel fehlt")
    elif len(title) > MAX_TITLE:
        errors.append(f"Titel ist länger als {MAX_TITLE} Zeichen")
    if not str(listing.get("description", "")).strip():
        errors.append("Beschreibung fehlt")
    try:
        if float(listing.get("price", 0)) <= 0:
            errors.append("Preis muss größer als 0 sein")
    except (TypeError, ValueError):
        errors.append("Preis ist keine Zahl")
    tags = listing.get("tags", [])
    if len(tags) > MAX_TAGS:
        errors.append(f"Mehr als {MAX_TAGS} Tags")
    errors += [f"Tag '{t}' ist länger als {MAX_TAG_LEN} Zeichen" for t in tags if len(t) > MAX_TAG_LEN]
    if not listing.get("taxonomy_id"):
        errors.append("taxonomy_id fehlt (Etsy-Kategorie, siehe README)")
    if not product.files:
        errors.append("Keine Download-Datei angegeben")
    if len(product.files) > MAX_FILES:
        errors.append(f"Mehr als {MAX_FILES} Download-Dateien")
    if not product.images:
        errors.append("Kein Bild angegeben")
    if len(product.images) > MAX_IMAGES:
        errors.append(f"Mehr als {MAX_IMAGES} Bilder")
    for path in product.files + product.images:
        if not path.exists():
            errors.append(f"Datei nicht gefunden: {path}")
        elif path in product.files and path.stat().st_size > MAX_FILE_BYTES:
            errors.append(f"Datei größer als 20 MB: {path.name}")
    return errors


def load_product(folder: Path, defaults: dict | None = None) -> Product:
    data = yaml.safe_load((folder / "product.yaml").read_text(encoding="utf-8")) or {}
    files = [folder / f for f in data.pop("files", [])]
    images = [folder / f for f in data.pop("images", [])]
    listing = {**(defaults or {}), **data}
    listing["tags"] = [str(t).strip() for t in listing.get("tags", []) if str(t).strip()]
    return Product(slug=folder.name, folder=folder, listing=listing, files=files, images=images)


def discover_products(products_dir: Path, defaults: dict | None = None) -> list[Product]:
    return [load_product(p.parent, defaults) for p in sorted(products_dir.rglob("product.yaml"))]
