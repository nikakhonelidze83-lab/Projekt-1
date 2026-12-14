"""Pin-Bilder im Format 1000×1500 (2:3) erzeugen.

Aufbau: großer Titel oben, darunter das echte Produktbild, unten eine
kleine Zeile. Farben ruhig und warm (Creme, Salbei, Terrakotta), je Variante
eine andere Farbe, damit die Pins sich unterscheiden.
"""

from __future__ import annotations

import io
import urllib.request
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont, ImageOps

from .config import ORDNER

BREITE, HOEHE = 1000, 1500
RAND = 70

# (Hintergrund, Text, Akzent/Fläche hinter dem Produkt)
PALETTEN = [
    ("#F6F0E6", "#2F3A2F", "#FFFFFF"),  # Creme
    ("#DDE5D6", "#24301F", "#F6F0E6"),  # Salbei
    ("#9E5038", "#FFF8EF", "#F6F0E6"),  # Terrakotta
    ("#2F3A2F", "#F6F0E6", "#F6F0E6"),  # Dunkles Salbei
]

FUSSZEILE = {"de": "Sofort-Download · im Etsy-Shop", "en": "Instant download · on Etsy"}

SCHRIFT_TITEL = ORDNER / "schriften" / "DMSerifDisplay-Regular.ttf"
SCHRIFT_TEXT = ORDNER / "schriften" / "Nunito.ttf"


def _schrift(pfad: Path | str, groesse: int, gewicht: str | None = None) -> ImageFont.FreeTypeFont:
    f = ImageFont.truetype(str(pfad), groesse)
    if gewicht:
        try:
            f.set_variation_by_name(gewicht)
        except (OSError, ValueError):
            pass
    return f


def lade_bild(quelle: str, timeout: int = 30) -> Image.Image:
    if quelle.startswith(("http://", "https://")):
        anfrage = urllib.request.Request(quelle, headers={"User-Agent": "pinterest-autopilot/0.1"})
        with urllib.request.urlopen(anfrage, timeout=timeout) as antwort:
            daten = antwort.read()
        bild = Image.open(io.BytesIO(daten))
    else:
        pfad = Path(quelle)
        if not pfad.is_absolute():
            pfad = ORDNER / pfad
        bild = Image.open(pfad)
    return ImageOps.exif_transpose(bild).convert("RGB")


def _umbrechen(text: str, schrift: ImageFont.FreeTypeFont, breite: int) -> list[str]:
    zeilen: list[str] = []
    aktuell = ""
    for wort in text.split():
        probe = f"{aktuell} {wort}".strip()
        if schrift.getlength(probe) <= breite or not aktuell:
            aktuell = probe
        else:
            zeilen.append(aktuell)
            aktuell = wort
    if aktuell:
        zeilen.append(aktuell)
    return zeilen


def _titel_setzen(text: str, pfad: Path | str, breite: int, max_zeilen: int = 4):
    """Größte Schrift wählen, bei der der Titel in max_zeilen passt."""
    for groesse in range(92, 44, -4):
        f = _schrift(pfad, groesse)
        zeilen = _umbrechen(text, f, breite)
        if len(zeilen) <= max_zeilen and all(f.getlength(z) <= breite for z in zeilen):
            return f, zeilen
    f = _schrift(pfad, 44)
    zeilen = _umbrechen(text, f, breite)[:max_zeilen]
    zeilen[-1] = zeilen[-1].rstrip(" .,") + "…"
    return f, zeilen


def _abgerundet(bild: Image.Image, radius: int) -> Image.Image:
    maske = Image.new("L", bild.size, 0)
    ImageDraw.Draw(maske).rounded_rectangle((0, 0, *bild.size), radius=radius, fill=255)
    out = Image.new("RGBA", bild.size)
    out.paste(bild, (0, 0), maske)
    return out


def _randfarbe(bild: Image.Image) -> tuple[int, int, int]:
    """Durchschnittsfarbe des Bildrands, damit freie Fläche wie Teil des Fotos wirkt."""
    klein = bild.resize((32, 32))
    px = [klein.getpixel((x, y)) for x in range(32) for y in (0, 31)]
    px += [klein.getpixel((x, y)) for y in range(32) for x in (0, 31)]
    return tuple(sum(c[i] for c in px) // len(px) for i in range(3))


def _produkt_karte(bild: Image.Image, w: int, h: int, flaeche: str) -> Image.Image:
    """Füllt die Karte mit dem Produktbild. Schneidet nur zu, wenn dabei mindestens
    80 % des Bildes sichtbar bleiben, sonst wird es ganz gezeigt."""
    verhaeltnis_bild = bild.width / bild.height
    verhaeltnis_box = w / h
    sichtbar = min(verhaeltnis_bild, verhaeltnis_box) / max(verhaeltnis_bild, verhaeltnis_box)
    if sichtbar >= 0.8:
        return ImageOps.fit(bild, (w, h), Image.LANCZOS)
    karte = Image.new("RGB", (w, h), _randfarbe(bild) if bild else flaeche)
    inhalt = ImageOps.contain(bild, (w, h), Image.LANCZOS)
    karte.paste(inhalt, ((w - inhalt.width) // 2, (h - inhalt.height) // 2))
    return karte


def erzeuge_pin_bild(
    produktbild: Image.Image,
    titel: str,
    stil: int = 0,
    sprache: str = "de",
    schrift_titel: Path | str | None = None,
) -> Image.Image:
    hg, textfarbe, flaeche = PALETTEN[stil % len(PALETTEN)]
    pin = Image.new("RGB", (BREITE, HOEHE), hg)
    zeichnen = ImageDraw.Draw(pin)
    innen = BREITE - 2 * RAND

    # Titel oben
    f_titel, zeilen = _titel_setzen(titel, schrift_titel or SCHRIFT_TITEL, innen)
    zeilenhoehe = int(f_titel.size * 1.12)
    y = RAND + 10
    for z in zeilen:
        zeichnen.text((BREITE // 2, y), z, font=f_titel, fill=textfarbe, anchor="ma")
        y += zeilenhoehe
    titel_ende = y

    # Fußzeile unten
    f_fuss = _schrift(SCHRIFT_TEXT, 34, "SemiBold")
    fuss_y = HOEHE - RAND - 10
    zeichnen.text((BREITE // 2, fuss_y), FUSSZEILE[sprache], font=f_fuss, fill=textfarbe, anchor="md")

    # Produktbild dazwischen, vollständig sichtbar (nicht abgeschnitten)
    oben = titel_ende + 40
    unten = fuss_y - 70
    box_w, box_h = innen, max(300, unten - oben)
    karte = _produkt_karte(produktbild, box_w, box_h, flaeche)
    karte = _abgerundet(karte, 28)
    pin.paste(karte, (RAND, oben), karte)
    return pin


def speichere_pin_bild(bild: Image.Image, ziel: Path) -> Path:
    ziel.parent.mkdir(parents=True, exist_ok=True)
    bild.save(ziel, "JPEG", quality=88)
    return ziel
