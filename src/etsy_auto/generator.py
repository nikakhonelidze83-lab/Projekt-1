"""Erzeugt aus einer Vorlage mehrere Produkt-Varianten (PDF-Planer + Titelbild + product.yaml).

Eine Vorlage (z. B. vorlagen/wochenplaner.yaml) beschreibt das Grundprodukt und eine Liste
von Farbvarianten. Für jede Variante entsteht ein Ordner unter products/generiert/<slug>/.
"""

from __future__ import annotations

import re
from pathlib import Path

import yaml
from PIL import Image, ImageDraw, ImageFont
from reportlab.lib.colors import HexColor
from reportlab.lib.pagesizes import A4, LETTER
from reportlab.pdfgen import canvas

DAYS = {
    "de": ["Montag", "Dienstag", "Mittwoch", "Donnerstag", "Freitag", "Samstag", "Sonntag"],
    "en": ["Monday", "Tuesday", "Wednesday", "Thursday", "Friday", "Saturday", "Sunday"],
}
NOTES = {"de": "Notizen", "en": "Notes"}


def slugify(text: str) -> str:
    text = text.lower().replace("ä", "ae").replace("ö", "oe").replace("ü", "ue").replace("ß", "ss")
    return re.sub(r"[^a-z0-9]+", "-", text).strip("-")


def draw_weekly_planner(path: Path, title: str, color: str, lang: str = "de") -> None:
    """Ein Wochenplaner als PDF, je eine Seite in A4 und US-Letter."""
    accent = HexColor(color)
    c = canvas.Canvas(str(path))
    for size in (A4, LETTER):
        width, height = size
        c.setPageSize(size)
        margin = 36
        c.setFillColor(accent)
        c.rect(0, height - 90, width, 90, stroke=0, fill=1)
        c.setFillColor(HexColor("#FFFFFF"))
        c.setFont("Helvetica-Bold", 26)
        c.drawString(margin, height - 58, title)

        labels = DAYS.get(lang, DAYS["en"]) + [NOTES.get(lang, NOTES["en"])]
        cols, rows = 2, 4
        box_w = (width - 2 * margin - 12) / cols
        box_h = (height - 90 - 2 * margin - 3 * 12) / rows
        for i, label in enumerate(labels):
            col, row = i % cols, i // cols
            x = margin + col * (box_w + 12)
            y = height - 90 - margin - (row + 1) * box_h - row * 12
            c.setStrokeColor(accent)
            c.setLineWidth(1.2)
            c.roundRect(x, y, box_w, box_h, 8, stroke=1, fill=0)
            c.setFillColor(accent)
            c.setFont("Helvetica-Bold", 12)
            c.drawString(x + 10, y + box_h - 20, label)
            c.setStrokeColor(HexColor("#DDDDDD"))
            c.setLineWidth(0.5)
            line_y = y + box_h - 38
            while line_y > y + 10:
                c.line(x + 10, line_y, x + box_w - 10, line_y)
                line_y -= 18
        c.showPage()
    c.save()


def draw_cover(path: Path, headline: str, subline: str, color: str) -> None:
    """Einfaches, ruhiges Titelbild im Etsy-Format 2000x1600."""
    img = Image.new("RGB", (2000, 1600), "#F6F4F0")
    draw = ImageDraw.Draw(img)
    # Stilisierte Planer-Seite
    draw.rounded_rectangle((1050, 180, 1750, 1420), radius=24, fill="#FFFFFF", outline="#E2DED7", width=4)
    draw.rounded_rectangle((1050, 180, 1750, 330), radius=24, fill=color)
    draw.rectangle((1050, 300, 1750, 330), fill=color)
    for i in range(8):
        col, row = i % 2, i // 2
        x0 = 1090 + col * 320
        y0 = 370 + row * 260
        draw.rounded_rectangle((x0, y0, x0 + 300, y0 + 230), radius=12, outline=color, width=3)
    try:
        big = ImageFont.truetype("DejaVuSans-Bold.ttf", 80)
        small = ImageFont.truetype("DejaVuSans.ttf", 48)
    except OSError:
        big = small = ImageFont.load_default()
    y = 560
    for line in _wrap(headline, 14):
        draw.text((150, y), line, font=big, fill="#2B2B2B")
        y += 100
    draw.text((150, y + 30), subline, font=small, fill=color)
    img.save(path)


def _wrap(text: str, width: int) -> list[str]:
    lines, current = [], ""
    for word in text.split():
        if len(current) + len(word) + 1 > width and current:
            lines.append(current)
            current = word
        else:
            current = f"{current} {word}".strip()
    return lines + ([current] if current else [])


def generate_from_template(template_path: Path, out_dir: Path, overwrite: bool = False) -> list[Path]:
    tpl = yaml.safe_load(template_path.read_text(encoding="utf-8"))
    created = []
    for variant in tpl["variants"]:
        name = variant["name"]
        title = tpl["title"].format(variant=name)
        slug = slugify(f"{tpl['slug_prefix']}-{name}")
        folder = out_dir / slug
        if folder.exists() and not overwrite:
            continue
        folder.mkdir(parents=True, exist_ok=True)

        draw_weekly_planner(folder / "planer.pdf", tpl["pdf_title"], variant["color"], tpl.get("language", "de"))
        draw_cover(folder / "titelbild.png", tpl["cover_headline"], name, variant["color"])

        product = {
            "title": title,
            "description": tpl["description"].format(variant=name).strip() + "\n",
            "price": tpl["price"],
            "tags": [t.format(variant=name.lower())[:20] for t in tpl["tags"]][:13],
            "files": ["planer.pdf"],
            "images": ["titelbild.png"],
        }
        if "taxonomy_id" in tpl:
            product["taxonomy_id"] = tpl["taxonomy_id"]
        (folder / "product.yaml").write_text(yaml.safe_dump(product, allow_unicode=True, sort_keys=False), encoding="utf-8")
        created.append(folder)
    return created
