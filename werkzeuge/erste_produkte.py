"""Erzeugt die ersten 5 Etsy-Produkte von PlanMitHerzKunst.

Für jedes Produkt entsteht ein Ordner unter products/<slug>/ mit:
- <name>_A4.pdf und <name>_US-Letter.pdf (die Download-Dateien)
- bild-1-titel.jpg, bild-2-inhalt.jpg, bild-3-so-gehts.jpg (3000x2250, Etsy 4:3)
- product.yaml (Titel, Beschreibung, Preis, Tags), passend für `etsy-auto check/publish`

Aufruf im Projektordner:  python werkzeuge/erste_produkte.py
Braucht: reportlab, Pillow, PyYAML und das Programm pdftoppm (poppler-utils).
"""

from __future__ import annotations

import subprocess
import tempfile
from pathlib import Path

import yaml
from PIL import Image, ImageDraw, ImageFilter, ImageFont
from reportlab.lib.colors import HexColor
from reportlab.lib.pagesizes import A4, LETTER
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.ttfonts import TTFont
from reportlab.pdfgen import canvas

ROOT = Path(__file__).resolve().parent.parent
FONTS = ROOT / "fonts"
OUT = ROOT / "products"
SHOP = "PlanMitHerzKunst"

# Farben: warm und ruhig. Die *_DUNKEL-Töne sind für Text (Kontrast >= 4,5:1 auf Creme).
CREME = "#F6F1E9"
TINTE = "#2F2A26"
LINIE = "#DDD5C9"
SALBEI, SALBEI_DUNKEL = "#7D9A7E", "#4A644B"
TERRA, TERRA_DUNKEL = "#C2714F", "#97492B"
SAND, SAND_DUNKEL = "#B59B7A", "#6E5A40"

for name in ("Fraunces-SemiBold", "Fraunces-Regular", "Nunito-Regular", "Nunito-Bold"):
    pdfmetrics.registerFont(TTFont(name, str(FONTS / f"{name}.ttf")))

TITEL_FONT, TEXT_FONT, TEXT_BOLD = "Fraunces-SemiBold", "Nunito-Regular", "Nunito-Bold"
TAGE = ["Montag", "Dienstag", "Mittwoch", "Donnerstag", "Freitag", "Samstag", "Sonntag"]
TAGE_KURZ = ["Mo", "Di", "Mi", "Do", "Fr", "Sa", "So"]
MONATE = ["Januar", "Februar", "März", "April", "Mai", "Juni", "Juli", "August",
          "September", "Oktober", "November", "Dezember"]


def mix(hex_color: str, amount: float) -> str:
    """Farbe mit Weiß aufhellen (amount 0 = Farbe, 1 = Weiß)."""
    r, g, b = (int(hex_color[i:i + 2], 16) for i in (1, 3, 5))
    r, g, b = (round(v + (255 - v) * amount) for v in (r, g, b))
    return f"#{r:02X}{g:02X}{b:02X}"


# ---------------------------------------------------------------- PDF-Bausteine

class Seite:
    """Kleine Hilfe zum Zeichnen einer Arbeitsblatt-Seite."""

    M = 40  # Rand

    def __init__(self, c: canvas.Canvas, size, akzent: str, akzent_text: str):
        self.c, self.w, self.h = c, size[0], size[1]
        self.akzent, self.akzent_text = akzent, akzent_text
        self.tint = mix(akzent, 0.82)

    def kopf(self, titel: str, unterzeile: str = "", felder: list[str] | None = None) -> float:
        c, M = self.c, self.M
        c.setFillColor(HexColor(TINTE))
        c.setFont(TITEL_FONT, 30)
        c.drawString(M, self.h - M - 30, titel)
        if unterzeile:
            c.setFillColor(HexColor(self.akzent_text))
            c.setFont(TEXT_FONT, 10.5)
            c.drawString(M, self.h - M - 48, unterzeile)
        x = self.w - M
        c.setFont(TEXT_FONT, 9.5)
        c.setFillColor(HexColor(TINTE))
        c.setStrokeColor(HexColor(LINIE))
        c.setLineWidth(0.8)
        for feld in reversed(felder or []):
            c.line(x - 70, self.h - M - 26, x, self.h - M - 26)
            label_w = pdfmetrics.stringWidth(feld, TEXT_FONT, 9.5)
            c.drawString(x - 76 - label_w, self.h - M - 24, feld)
            x -= 90 + label_w
        y = self.h - M - 62
        c.setStrokeColor(HexColor(self.akzent))
        c.setLineWidth(1.4)
        c.line(M, y, self.w - M, y)
        return y - 16

    def fuss(self) -> None:
        self.c.setFont(TEXT_FONT, 7.5)
        self.c.setFillColor(HexColor("#8A8178"))
        self.c.drawCentredString(self.w / 2, 20, f"{SHOP}  ·  nur für den privaten Gebrauch")
        self.c.showPage()

    def box(self, x, y_top, w, h, titel: str, linien: bool = True, haken: list[str] | None = None, gap=19):
        """Abgerundeter Kasten mit Überschrift, darunter Linien oder Häkchen-Zeilen."""
        c = self.c
        c.setStrokeColor(HexColor(LINIE))
        c.setLineWidth(0.9)
        c.roundRect(x, y_top - h, w, h, 7, stroke=1, fill=0)
        c.setFillColor(HexColor(self.akzent_text))
        c.setFont(TEXT_BOLD, 10.5)
        c.drawString(x + 11, y_top - 19, titel)
        ly = y_top - 19 - gap
        i = 0
        while ly > y_top - h + 8:
            c.setStrokeColor(HexColor(LINIE))
            c.setLineWidth(0.5)
            if haken is not None:
                self.haken(x + 11, ly + 1)
                c.line(x + 26, ly, x + w - 11, ly)
                if i < len(haken):
                    c.setFillColor(HexColor(TINTE))
                    c.setFont(TEXT_FONT, 9)
                    c.drawString(x + 29, ly + 3, haken[i])
            elif linien:
                c.line(x + 11, ly, x + w - 11, ly)
            ly -= gap
            i += 1

    def haken(self, x, y, s=9):
        self.c.setStrokeColor(HexColor(self.akzent))
        self.c.setLineWidth(0.8)
        self.c.roundRect(x, y, s, s, 2, stroke=1, fill=0)

    def tabelle(self, x, y_top, w, spalten: list[tuple[str, float]], zeilen: int, zh: float = 20,
                erste_spalte: list[str] | None = None, haken_spalten: tuple[int, ...] = (),
                summe: str | None = None) -> float:
        """Tabelle mit farbiger Kopfzeile. spalten = [(Name, Anteil)], Anteile summieren sich zu 1."""
        c = self.c
        kopf_h = 22
        c.setFillColor(HexColor(self.tint))
        c.roundRect(x, y_top - kopf_h, w, kopf_h, 5, stroke=0, fill=1)
        xs = [x]
        for _, anteil in spalten:
            xs.append(xs[-1] + anteil * w)
        c.setFillColor(HexColor(TINTE))
        c.setFont(TEXT_BOLD, 9)
        for (name, _), sx, ex in zip(spalten, xs, xs[1:]):
            if len(spalten) > 6 and ex - sx < 40:
                c.drawCentredString((sx + ex) / 2, y_top - 15, name)
            else:
                c.drawString(sx + 7, y_top - 15, name)
        y = y_top - kopf_h
        gesamt = zeilen + (1 if summe else 0)
        for r in range(gesamt):
            unten = y - zh
            c.setStrokeColor(HexColor(LINIE))
            c.setLineWidth(0.5)
            c.line(x, unten, x + w, unten)
            if summe and r == zeilen:
                c.setFont(TEXT_BOLD, 9.5)
                c.setFillColor(HexColor(self.akzent_text))
                c.drawString(x + 7, unten + 6, summe)
            else:
                if erste_spalte and r < len(erste_spalte):
                    c.setFont(TEXT_FONT, 9)
                    c.setFillColor(HexColor(TINTE))
                    c.drawString(x + 7, unten + (zh - 16 if zh > 32 else 6), erste_spalte[r])
                for i in haken_spalten:
                    self.haken((xs[i] + xs[i + 1]) / 2 - 4.5, unten + (zh - 9) / 2)
            y = unten
        c.setStrokeColor(HexColor(LINIE))
        for sx in xs[1:-1]:
            c.line(sx, y_top - kopf_h, sx, y)
        return y


# ---------------------------------------------------------------- Seiten je Produkt

def haushaltsbuch(c, size):
    s = Seite(c, size, TERRA, TERRA_DUNKEL)
    M, W = s.M, s.w - 2 * s.M
    # 1 Monatsbudget
    y = s.kopf("Monatsbudget", "Plane dein Geld, bevor der Monat es für dich tut.", ["Monat", "Jahr"])
    bw = (W - 24) / 3
    for i, t in enumerate(["Einnahmen", "Ausgaben", "Übrig"]):
        s.box(M + i * (bw + 12), y, bw, 58, t, linien=False)
    y -= 74
    hw = (W - 16) / 2
    y_l = s.tabelle(M, y, hw, [("Einnahmen", .65), ("Betrag", .35)], 5, summe="Summe")
    s.tabelle(M, y_l - 14, hw, [("Fixkosten", .46), ("Fällig", .17), ("Betrag", .2), ("Bez.", .17)],
              int((y_l - 14 - 22 - 60) / 20) - 1,
              haken_spalten=(3,), summe="Summe")
    kategorien = ["Lebensmittel", "Drogerie", "Mobilität", "Kleidung", "Freizeit", "Essen gehen",
                  "Geschenke", "Gesundheit", "Haustier", "Sonstiges"]
    y_r = s.tabelle(M + hw + 16, y, hw, [("Variable Ausgaben", .46), ("Geplant", .27), ("Echt", .27)], 13,
                    erste_spalte=kategorien, summe="Summe")
    s.box(M + hw + 16, y_r - 14, hw, y_r - 14 - 40, "Notizen")
    s.fuss()
    # 2 Ausgaben-Tracker
    y = s.kopf("Ausgaben-Tracker", "Jeder Euro bekommt einen Namen.", ["Monat"])
    zeilen = int((y - 60) / 20) - 2
    s.tabelle(M, y, W, [("Datum", .14), ("Wofür", .44), ("Kategorie", .26), ("Betrag", .16)], zeilen,
              summe="Summe")
    s.fuss()
    # 3 Fixkosten & Abos
    y = s.kopf("Fixkosten & Abos", "Alle Verträge auf einen Blick, mit Kündigungsfrist.")
    zeilen = int((y - 60) / 22) - 2
    s.tabelle(M, y, W, [("Posten", .3), ("Anbieter", .22), ("Betrag", .14), ("Intervall", .14),
                        ("Kündbar bis", .2)], zeilen, zh=22, summe="Summe pro Monat")
    s.fuss()
    # 4 Jahresübersicht
    y = s.kopf("Jahresübersicht", "Zwölf Monate, eine Seite.", ["Jahr"])
    y = s.tabelle(M, y, W, [("Monat", .24), ("Einnahmen", .2), ("Ausgaben", .2), ("Gespart", .2), ("Geschafft", .16)],
                  12, zh=26, erste_spalte=MONATE, haken_spalten=(4,), summe="Gesamt")
    s.box(M, y - 16, W, y - 16 - 40, "Meine Geldziele für dieses Jahr")
    s.fuss()


def spar_challenge(c, size):
    s = Seite(c, size, SALBEI, SALBEI_DUNKEL)
    M, W = s.M, s.w - 2 * s.M
    # 1 52 Wochen
    y = s.kopf("52-Wochen-Challenge", "Jede Woche 1 € mehr. Am Ende: 1.378 € gespart.", ["Start"])
    cols, rows = 4, 13
    gap = 8
    cw = (W - (cols - 1) * gap) / cols
    ch = (y - 70 - (rows - 1) * gap) / rows
    for i in range(52):
        col, row = i // rows, i % rows
        x = M + col * (cw + gap)
        yt = y - row * (ch + gap)
        c.setStrokeColor(HexColor(LINIE))
        c.setLineWidth(0.8)
        c.roundRect(x, yt - ch, cw, ch, 6, stroke=1, fill=0)
        s.haken(x + 9, yt - ch / 2 - 5, 10)
        c.setFillColor(HexColor(TINTE))
        c.setFont(TEXT_FONT, 9)
        c.drawString(x + 26, yt - ch / 2 - 3, f"Woche {i + 1}")
        c.setFont(TEXT_BOLD, 11)
        c.setFillColor(HexColor(SALBEI_DUNKEL))
        c.drawRightString(x + cw - 10, yt - ch / 2 - 4, f"{i + 1} €")
    c.setFont(TEXT_BOLD, 11)
    c.setFillColor(HexColor(TINTE))
    c.drawCentredString(s.w / 2, 46, "Gesamt nach 52 Wochen: 1.378 €")
    s.fuss()
    # 2 100 Umschläge
    y = s.kopf("100-Umschläge-Challenge", "Zieh eine Zahl, leg den Betrag zurück, mal das Feld aus.")
    n = 10
    zelle = min(W / n, (y - 110) / n)
    x0 = M + (W - zelle * n) / 2
    for i in range(100):
        col, row = i % n, i // n
        cx = x0 + col * zelle + zelle / 2
        cy = y - row * zelle - zelle / 2
        c.setStrokeColor(HexColor(SALBEI))
        c.setLineWidth(1)
        c.circle(cx, cy, zelle * 0.4, stroke=1, fill=0)
        c.setFillColor(HexColor(TINTE))
        c.setFont(TEXT_FONT, 10)
        c.drawCentredString(cx, cy - 3.5, str(i + 1))
    yb = y - n * zelle - 20
    c.setFont(TEXT_FONT, 9.5)
    c.drawCentredString(s.w / 2, yb, "Alle 100 Felder ausgemalt = 5.050 €.  Kleiner starten? Nimm nur die Felder 1–50 (1.275 €).")
    s.fuss()
    # 3 Mein Sparziel
    y = s.kopf("Mein Sparziel", "Sieh zu, wie die Säule voll wird.")
    hw = (W - 16) / 2
    s.box(M, y, W, 92, "Wofür spare ich?", gap=24)
    y -= 108
    segmente = 20
    sh = (y - 70) / segmente
    for i in range(segmente):
        yy = y - (i + 1) * sh
        c.setStrokeColor(HexColor(SALBEI))
        c.setLineWidth(0.9)
        c.roundRect(M + 46, yy + 2, 90, sh - 4, 4, stroke=1, fill=0)
        c.setFillColor(HexColor(TINTE))
        c.setFont(TEXT_FONT, 8.5)
        c.drawRightString(M + 38, yy + sh / 2 - 3, f"{100 - i * 5} %")
    s.tabelle(M + 170, y, W - 170, [("Datum", .28), ("Betrag", .3), ("Stand", .42)], int((y - 70) / 22) - 1, zh=22)
    s.fuss()


def essensplaner(c, size):
    s = Seite(c, size, SAND, SAND_DUNKEL)
    M, W = s.M, s.w - 2 * s.M
    # 1 Wochenplan
    y = s.kopf("Essensplan der Woche", "Einmal planen, sieben Tage nicht grübeln.", ["Woche"])
    zh = (y - 170) / 7
    y2 = s.tabelle(M, y, W, [("Tag", .16), ("Frühstück", .28), ("Mittag", .28), ("Abendessen", .28)], 7,
                   zh=zh, erste_spalte=TAGE)
    s.box(M, y2 - 14, W, y2 - 14 - 40, "Für diese Woche einkaufen")
    s.fuss()
    # 2 Einkaufsliste
    y = s.kopf("Einkaufsliste", "Nach Bereichen sortiert, so wie du durch den Laden gehst.")
    bereiche = ["Obst & Gemüse", "Kühlregal", "Brot & Backwaren", "Vorrat", "Drogerie", "Sonstiges"]
    hw = (W - 14) / 2
    bh = (y - 40 - 2 * 14) / 3
    for i, b in enumerate(bereiche):
        col, row = i % 2, i // 2
        s.box(M + col * (hw + 14), y - row * (bh + 14), hw, bh, b, haken=[])
    s.fuss()
    # 3 Gerichte-Sammlung
    y = s.kopf("Gerichte, die immer gehen", "Deine Ideenliste für Tage ohne Ideen.")
    zeilen = int((y - 60) / 22) - 1
    s.tabelle(M, y, W, [("Gericht", .42), ("Dauer", .14), ("Hauptzutaten", .3), ("Liebling", .14)], zeilen, zh=22,
              haken_spalten=(3,))
    s.fuss()


def putzplan(c, size):
    s = Seite(c, size, SALBEI, SALBEI_DUNKEL)
    M, W = s.M, s.w - 2 * s.M
    # 1 Wochenputzplan
    y = s.kopf("Wochenputzplan", "Jeden Tag ein bisschen, statt am Samstag alles.", ["Woche"])
    aufgaben = ["Spülmaschine aus-/einräumen", "Küche wischen", "Staubsaugen", "Bad putzen", "Wäsche waschen",
                "Müll rausbringen", "Betten machen", "Staub wischen", "Böden wischen", "Pflanzen gießen"]
    zeilen = int((y - 60) / 24) - 1
    spalten = [("Aufgabe", .37)] + [(t, .09) for t in TAGE_KURZ]
    s.tabelle(M, y, W, spalten, zeilen, zh=24, erste_spalte=aufgaben, haken_spalten=tuple(range(1, 8)))
    s.fuss()
    # 2 Monatsplan nach Räumen
    y = s.kopf("Monatsputz nach Räumen", "Die Dinge, die man sonst vergisst.", ["Monat"])
    raeume = {
        "Küche": ["Kühlschrank auswischen", "Backofen reinigen", "Mikrowelle säubern"],
        "Bad": ["Fugen schrubben", "Duschkopf entkalken", "Abfluss reinigen"],
        "Wohnzimmer": ["Sofa absaugen", "Fenster putzen", "Lampen abstauben"],
        "Schlafzimmer": ["Bettwäsche wechseln", "Matratze lüften", "Schrank aussortieren"],
        "Flur": ["Schuhe sortieren", "Fußmatte ausklopfen", "Spiegel putzen"],
        "Extra": [],
    }
    hw = (W - 14) / 2
    bh = (y - 40 - 2 * 14) / 3
    for i, (raum, liste) in enumerate(raeume.items()):
        col, row = i % 2, i // 2
        s.box(M + col * (hw + 14), y - row * (bh + 14), hw, bh, raum, haken=liste)
    s.fuss()
    # 3 Großputz
    y = s.kopf("Großputz-Checkliste", "Für Frühjahr, Herbst oder vor dem Besuch.", ["Datum"])
    punkte = ["Fenster & Rahmen", "Gardinen waschen", "Heizkörper abwischen", "Lichtschalter & Türgriffe",
              "Hinter Möbeln saugen", "Küchenschränke auswischen", "Gewürze & Vorrat prüfen", "Dunstabzug-Filter",
              "Kühlschrank abtauen", "Waschmaschine reinigen", "Kissen & Decken waschen", "Teppiche reinigen",
              "Kleiderschrank aussortieren", "Papierkram sortieren", "Balkon / Terrasse", "Keller / Abstellraum",
              "Rauchmelder testen", "Medikamente prüfen"]
    hw = (W - 14) / 2
    s.box(M, y, hw, y - 40, "Wohnräume", haken=punkte[:9], gap=24)
    s.box(M + hw + 14, y, hw, y - 40, "Rund ums Haus", haken=punkte[9:], gap=24)
    s.fuss()


PRODUKTE = {
    "haushaltsbuch": dict(
        datei="Haushaltsbuch", seiten=haushaltsbuch, farbe=TERRA, farbe_text=TERRA_DUNKEL,
        kurz="Haushaltsbuch", n_seiten=4,
        unterzeile="Budget, Ausgaben, Abos, Jahr",
    ),
    "spar-challenge": dict(
        datei="Spar-Challenge", seiten=spar_challenge, farbe=SALBEI, farbe_text=SALBEI_DUNKEL,
        kurz="Spar-Challenge", n_seiten=3,
        unterzeile="52 Wochen · 100 Umschläge · Sparziel",
    ),
    "essensplaner": dict(
        datei="Essensplaner", seiten=essensplaner, farbe=SAND, farbe_text=SAND_DUNKEL,
        kurz="Essensplaner", n_seiten=3,
        unterzeile="Wochenplan · Einkaufsliste · Ideen",
    ),
    "putzplan": dict(
        datei="Putzplan", seiten=putzplan, farbe=SALBEI, farbe_text=SALBEI_DUNKEL,
        kurz="Putzplan", n_seiten=3,
        unterzeile="Woche · Monat · Großputz",
    ),
}
PRODUKTE["haushalt-im-griff-paket"] = dict(
    datei="Haushalt-im-Griff", farbe=TERRA, farbe_text=TERRA_DUNKEL, kurz="Haushalt im Griff",
    n_seiten=13, unterzeile="Alle 4 Planer · 13 Seiten",
    seiten=lambda c, size: [PRODUKTE[k]["seiten"](c, size) for k in
                            ("haushaltsbuch", "spar-challenge", "essensplaner", "putzplan")],
)


def baue_pdfs(slug: str, p: dict, ordner: Path) -> list[str]:
    namen = []
    for size, endung in ((A4, "A4"), (LETTER, "US-Letter")):
        name = f"{p['datei']}_{endung}.pdf"
        c = canvas.Canvas(str(ordner / name), pagesize=size)
        c.setTitle(f"{p['kurz']} – {SHOP}")
        c.setAuthor(SHOP)
        p["seiten"](c, size)
        c.save()
        namen.append(name)
    return namen


# ---------------------------------------------------------------- Bilder (3000x2250)

BW, BH = 3000, 2250


def pil_font(name: str, px: int) -> ImageFont.FreeTypeFont:
    return ImageFont.truetype(str(FONTS / f"{name}.ttf"), px)


def seiten_als_bilder(pdf: Path, tmp: Path) -> list[Image.Image]:
    subprocess.run(["pdftoppm", "-r", "150", "-png", str(pdf), str(tmp / "s")], check=True)
    return [Image.open(f).convert("RGB") for f in sorted(tmp.glob("s-*.png"))]


def mit_schatten(bild: Image.Image, ziel: Image.Image, x: int, y: int) -> None:
    """Seite mit weichem Schatten auf das Zielbild legen (Unschärfe in Viertelgröße)."""
    w, h = bild.size
    pad = 60
    klein = Image.new("L", ((w + 2 * pad) // 4, (h + 2 * pad) // 4), 0)
    ImageDraw.Draw(klein).rectangle((pad // 4, pad // 4 + 4, (pad + w) // 4, (pad + h) // 4 + 4), fill=70)
    maske = klein.filter(ImageFilter.GaussianBlur(9)).resize((w + 2 * pad, h + 2 * pad))
    ziel.paste(Image.new("RGB", maske.size, "#5A4A3A"), (x - pad, y - pad + 18), maske)
    ziel.paste(bild, (x, y))


def passende_schrift(draw, text: str, font_name: str, max_w: int, start: int, max_zeilen: int):
    """Größte Schriftgröße, bei der der Text in max_zeilen Zeilen und max_w Breite passt."""
    for px in range(start, 40, -6):
        f = pil_font(font_name, px)
        zeilen, akt = [], ""
        for wort in text.split():
            probe = f"{akt} {wort}".strip()
            if draw.textlength(probe, font=f) <= max_w:
                akt = probe
            else:
                if akt:
                    zeilen.append(akt)
                akt = wort
        zeilen.append(akt)
        if len(zeilen) <= max_zeilen and all(draw.textlength(z, font=f) <= max_w for z in zeilen):
            return f, zeilen, px
    raise ValueError(text)


def bild_titel(p: dict, seiten: list[Image.Image], ziel: Path, paket: bool = False) -> None:
    img = Image.new("RGB", (BW, BH), CREME)
    d = ImageDraw.Draw(img)
    # Produkt rechts, innerhalb des quadratischen Etsy-Ausschnitts (x 375..2625)
    hoehe = 1720
    if paket:
        auswahl = [seiten[i] for i in (12, 9, 7, 4, 0)]  # je eine Seite pro Planer, Haushaltsbuch vorne
        hoehe = 1500
        for i, s in enumerate(auswahl):
            s = s.resize((round(s.width * hoehe / s.height), hoehe))
            mit_schatten(s, img, 1330 + (len(auswahl) - 1 - i) * 60, 210 + i * 70)
    else:
        vorne = seiten[0].resize((round(seiten[0].width * hoehe / seiten[0].height), hoehe))
        hinten = seiten[1].resize(vorne.size)
        mit_schatten(hinten, img, 1420, 225)
        mit_schatten(vorne, img, 1330, 300)
    # Text links
    f, zeilen, px = passende_schrift(d, p["kurz"], "Fraunces-SemiBold", 820, 230, 2)
    y = 700 - (len(zeilen) - 1) * px // 2
    for z in zeilen:
        d.text((400, y), z, font=f, fill=TINTE)
        y += int(px * 1.08)
    y += 50
    d.text((404, y), "zum Ausdrucken", font=pil_font("Nunito-Bold", 84), fill=p["farbe_text"])
    y += 150
    for z in (p["unterzeile"], "A4 & US Letter · PDF"):
        f2, zz, _ = passende_schrift(d, z, "Nunito-Regular", 820, 60, 1)
        d.text((404, y), zz[0], font=f2, fill=TINTE)
        y += 90
    img.save(ziel, quality=90)


def bild_inhalt(p: dict, seiten: list[Image.Image], ziel: Path) -> None:
    img = Image.new("RGB", (BW, BH), CREME)
    d = ImageDraw.Draw(img)
    titel = "Das steckt drin"
    f = pil_font("Fraunces-SemiBold", 170)
    d.text(((BW - d.textlength(titel, font=f)) / 2, 170), titel, font=f, fill=TINTE)
    sub = f"{p['n_seiten']} Seiten · A4 & US Letter · beliebig oft druckbar"
    f2 = pil_font("Nunito-Regular", 70)
    d.text(((BW - d.textlength(sub, font=f2)) / 2, 400), sub, font=f2, fill=p["farbe_text"])
    zeige = seiten if len(seiten) <= 4 else [seiten[i] for i in (0, 4, 7, 10)]
    n = len(zeige)
    gap = 60
    breite = min(880, (2700 - (n - 1) * gap) // n)
    hoehe = round(breite * zeige[0].height / zeige[0].width)
    x = (BW - (n * breite + (n - 1) * gap)) // 2
    for s in zeige:
        mit_schatten(s.resize((breite, hoehe)), img, x, 580 + (1560 - hoehe) // 2)
        x += breite + gap
    img.save(ziel, quality=90)


def bild_so_gehts(p: dict, ziel: Path) -> None:
    img = Image.new("RGB", (BW, BH), CREME)
    d = ImageDraw.Draw(img)
    f = pil_font("Fraunces-SemiBold", 170)
    titel = "So einfach geht's"
    d.text(((BW - d.textlength(titel, font=f)) / 2, 230), titel, font=f, fill=TINTE)
    schritte = [
        ("Kaufen", "Nach dem Kauf liegt die PDF sofort bei dir."),
        ("Herunterladen", "Unter „Käufe“ in deinem Etsy-Konto oder per Mail-Link."),
        ("Ausdrucken & los", "Zuhause oder im Copyshop, so oft du willst."),
    ]
    fz, fs, ft = pil_font("Fraunces-SemiBold", 110), pil_font("Nunito-Bold", 88), pil_font("Nunito-Regular", 62)
    y = 640
    for i, (kopf, text) in enumerate(schritte, 1):
        d.ellipse((560, y, 760, y + 200), fill=p["farbe"])
        z = str(i)
        d.text((660 - d.textlength(z, font=fz) / 2, y + 22), z, font=fz, fill="#FFFFFF")
        d.text((840, y + 8), kopf, font=fs, fill=TINTE)
        d.text((842, y + 118), text, font=ft, fill="#5C534B")
        y += 380
    hinweis = "Digitales Produkt: Es wird nichts verschickt."
    fh = pil_font("Nunito-Bold", 60)
    d.text(((BW - d.textlength(hinweis, font=fh)) / 2, 1900), hinweis, font=fh, fill=p["farbe_text"])
    img.save(ziel, quality=90)


# ---------------------------------------------------------------- Texte

KI_HINWEIS = "Gestaltet von PlanMitHerzKunst, mit Hilfe digitaler Werkzeuge (auch KI)."
SCHLUSS = """
So bekommst du die Datei:
Nach dem Kauf findest du den Download sofort in deinem Etsy-Konto unter „Käufe“.

Gut zu wissen:
- Digitales Produkt, es wird nichts verschickt.
- Druck in A4 oder US Letter, auf normalem Papier, beliebig oft.
- Farben können je nach Bildschirm und Drucker leicht abweichen.
- Nur für den privaten Gebrauch, Weiterverkauf nicht erlaubt.

Fragen? Schreib mir einfach eine Nachricht, ich antworte schnell.

""" + KI_HINWEIS + "\n"

TEXTE = {
    "haushaltsbuch": dict(
        title="Haushaltsbuch zum Ausdrucken | Budgetplaner A4 & US Letter | Ausgaben Tracker, Fixkosten, Jahresübersicht | PDF Download Deutsch",
        price=4.90,
        description="""Wohin ist das Geld diesen Monat schon wieder verschwunden?
Mit diesem Haushaltsbuch siehst du es auf einen Blick, auf Papier, ohne App und ohne Bankzugang.

Was du bekommst (4 Seiten, je als A4- und US-Letter-PDF):
- Monatsbudget: Einnahmen, Fixkosten und variable Ausgaben, geplant gegen echt
- Ausgaben-Tracker: jede Ausgabe mit Datum, Zweck und Kategorie
- Fixkosten & Abos: alle Verträge mit Kündigungsfrist, damit kein Abo heimlich weiterläuft
- Jahresübersicht: zwölf Monate Einnahmen, Ausgaben und Erspartes auf einer Seite

Druck einfach jeden Monat die Seiten neu aus, die du brauchst. Ein Kauf reicht für immer.
Für weniger als ein Coffee to go hast du deine Finanzen wieder im Griff.
""" + SCHLUSS,
        tags=["haushaltsbuch", "budgetplaner", "finanzplaner", "ausgaben tracker", "haushaltsbuch pdf",
              "budget planer a4", "sparen planer", "fixkosten liste", "geld planer", "budget printable",
              "planer zum drucken", "finanzen ordnen", "monatsbudget"],
    ),
    "spar-challenge": dict(
        title="Spar-Challenge zum Ausdrucken | 52 Wochen Challenge, 100 Umschläge Challenge, Sparziel Tracker | A4 & US Letter PDF Deutsch",
        price=2.90,
        description="""Sparen fühlt sich schwer an, bis du siehst, wie die Felder voll werden.
Diese drei Vorlagen machen aus Sparen ein kleines Spiel mit sichtbarem Fortschritt.

Was du bekommst (3 Seiten, je als A4- und US-Letter-PDF):
- 52-Wochen-Challenge: jede Woche 1 € mehr, am Ende 1.378 € gespart
- 100-Umschläge-Challenge: Zahl ziehen, Betrag zurücklegen, Feld ausmalen (bis 5.050 €, oder nur 1 bis 50 für 1.275 €)
- Mein Sparziel: Säule zum Ausmalen in 5-%-Schritten und eine Liste deiner Einzahlungen

Der erste Schritt ist winzig: Woche 1 ist nur 1 €.
Druck die Seiten aus, häng sie an den Kühlschrank und fang heute an.
""" + SCHLUSS,
        tags=["spar challenge", "52 wochen challenge", "umschlag challenge", "100 umschläge", "sparen vorlage",
              "sparplan pdf", "sparziel tracker", "geld sparen", "savings challenge", "budget challenge",
              "umschlagmethode", "sparen printable", "spar tracker"],
    ),
    "essensplaner": dict(
        title="Essensplaner zum Ausdrucken | Wochenplan Essen, Einkaufsliste nach Bereichen, Rezeptideen | A4 & US Letter PDF Deutsch",
        price=3.50,
        description="""Jeden Abend die gleiche Frage: Was essen wir heute?
Plan die Woche einmal am Sonntag und spar dir sieben Mal das Grübeln, doppelte Einkäufe und weggeworfene Lebensmittel.

Was du bekommst (3 Seiten, je als A4- und US-Letter-PDF):
- Essensplan der Woche: Frühstück, Mittag und Abendessen für Montag bis Sonntag, plus Einkaufsnotiz
- Einkaufsliste nach Bereichen: Obst & Gemüse, Kühlregal, Brot, Vorrat, Drogerie, Sonstiges, mit Kästchen zum Abhaken
- Gerichte, die immer gehen: deine Ideenliste für Tage ohne Ideen

Ein Blatt pro Woche. Ein Kauf, beliebig oft ausdrucken.
""" + SCHLUSS,
        tags=["essensplaner", "wochenplan essen", "einkaufsliste", "meal planner", "essensplan pdf",
              "mahlzeitenplaner", "einkaufsliste pdf", "küchen planer", "familien planer", "planer zum drucken",
              "rezept planer", "wochenplaner essen", "haushalt planer"],
    ),
    "putzplan": dict(
        title="Putzplan zum Ausdrucken | Wochenputzplan, Monatsputz nach Räumen, Großputz Checkliste | A4 & US Letter PDF Deutsch",
        price=3.50,
        description="""Jeden Tag 15 Minuten statt den ganzen Samstag putzen.
Dieser Putzplan verteilt die Arbeit auf die Woche, damit die Wohnung sauber bleibt und du dein Wochenende zurückbekommst.

Was du bekommst (3 Seiten, je als A4- und US-Letter-PDF):
- Wochenputzplan: zehn typische Aufgaben schon eingetragen, Platz für eigene, Kästchen für jeden Tag
- Monatsputz nach Räumen: Küche, Bad, Wohnzimmer, Schlafzimmer, Flur, mit den Dingen, die man sonst vergisst
- Großputz-Checkliste: 18 Punkte für Frühjahrsputz oder vor dem Besuch

Abhaken macht Spaß, versprochen. Ein Kauf, beliebig oft ausdrucken.
""" + SCHLUSS,
        tags=["putzplan", "putzplan pdf", "wochenputzplan", "haushaltsplan", "cleaning planner",
              "putzplan vorlage", "frühjahrsputz", "checkliste putzen", "haushalt planer", "putz checkliste",
              "planer zum drucken", "ordnung zuhause", "familien planer"],
    ),
    "haushalt-im-griff-paket": dict(
        title="Haushalt im Griff Paket | Haushaltsbuch, Spar-Challenge, Essensplaner, Putzplan | 13 Seiten zum Ausdrucken A4 & US Letter PDF",
        price=9.90,
        description="""Alle vier Planer in einem Paket: Geld, Sparen, Essen und Putzen.
Einzeln kosten sie zusammen 14,80 €, im Paket 9,90 €. Du sparst 33 %.

Was du bekommst (13 Seiten, als ein A4- und ein US-Letter-PDF):
- Haushaltsbuch (4 Seiten): Monatsbudget, Ausgaben-Tracker, Fixkosten & Abos, Jahresübersicht
- Spar-Challenge (3 Seiten): 52 Wochen, 100 Umschläge, Sparziel-Säule
- Essensplaner (3 Seiten): Wochenplan, Einkaufsliste nach Bereichen, Gerichte-Ideen
- Putzplan (3 Seiten): Woche, Monat nach Räumen, Großputz-Checkliste

Alles im gleichen ruhigen Design, damit es zusammen im Ordner oder am Kühlschrank schön aussieht.
""" + SCHLUSS,
        tags=["haushaltsplaner", "planer paket", "haushaltsbuch", "putzplan", "essensplaner", "spar challenge",
              "planer bundle", "haushalt planer pdf", "familien planer", "planer zum drucken", "budgetplaner",
              "organisation", "printable bundle"],
    ),
}


def main() -> None:
    for slug, p in PRODUKTE.items():
        ordner = OUT / slug
        ordner.mkdir(parents=True, exist_ok=True)
        pdfs = baue_pdfs(slug, p, ordner)
        with tempfile.TemporaryDirectory() as tmp:
            seiten = seiten_als_bilder(ordner / pdfs[0], Path(tmp))
        bild_titel(p, seiten, ordner / "bild-1-titel.jpg", paket=slug.endswith("paket"))
        bild_inhalt(p, seiten, ordner / "bild-2-inhalt.jpg")
        bild_so_gehts(p, ordner / "bild-3-so-gehts.jpg")
        t = TEXTE[slug]
        produkt = {
            "title": t["title"],
            "description": t["description"],
            "price": t["price"],
            "tags": t["tags"],
            "files": pdfs,
            "images": ["bild-1-titel.jpg", "bild-2-inhalt.jpg", "bild-3-so-gehts.jpg"],
        }
        (ordner / "product.yaml").write_text(
            yaml.safe_dump(produkt, allow_unicode=True, sort_keys=False, width=1000), encoding="utf-8")
        print(f"fertig  {ordner.relative_to(ROOT)}  ({len(seiten)} Seiten)")


if __name__ == "__main__":
    main()
