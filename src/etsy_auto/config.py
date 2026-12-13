"""Einstellungen aus config.yaml und Zugangsdaten aus .env laden."""

from __future__ import annotations

import os
from dataclasses import dataclass, field
from pathlib import Path

import yaml
from dotenv import load_dotenv

VALID_MODES = ("draft", "active")


@dataclass
class Config:
    api_keystring: str
    api_shared_secret: str
    redirect_uri: str = "http://localhost:3003/callback"
    shop_id: int | None = None
    mode: str = "draft"
    daily_limit: int = 5
    products_dir: Path = Path("products")
    state_dir: Path = Path("state")
    defaults: dict = field(default_factory=dict)

    @property
    def api_key_header(self) -> str:
        # Etsy verlangt seit 2026 "keystring:shared_secret" im x-api-key-Header.
        return f"{self.api_keystring}:{self.api_shared_secret}"


def load_config(config_path: str | Path = "config.yaml", env_path: str | Path = ".env") -> Config:
    load_dotenv(env_path)
    keystring = os.getenv("ETSY_KEYSTRING", "").strip()
    secret = os.getenv("ETSY_SHARED_SECRET", "").strip()
    if not keystring or not secret:
        raise SystemExit(
            "ETSY_KEYSTRING und ETSY_SHARED_SECRET fehlen. Kopiere .env.example nach .env und trage sie ein."
        )

    data: dict = {}
    path = Path(config_path)
    if path.exists():
        data = yaml.safe_load(path.read_text(encoding="utf-8")) or {}

    mode = str(data.get("mode", "draft")).lower()
    if mode not in VALID_MODES:
        raise SystemExit(f"mode muss 'draft' oder 'active' sein, nicht '{mode}'.")

    shop_id = os.getenv("ETSY_SHOP_ID") or data.get("shop_id")
    return Config(
        api_keystring=keystring,
        api_shared_secret=secret,
        redirect_uri=os.getenv("ETSY_REDIRECT_URI", data.get("redirect_uri", Config.redirect_uri)),
        shop_id=int(shop_id) if shop_id else None,
        mode=mode,
        daily_limit=int(data.get("daily_limit", 5)),
        products_dir=Path(data.get("products_dir", "products")),
        state_dir=Path(data.get("state_dir", "state")),
        defaults=data.get("listing_defaults", {}) or {},
    )
