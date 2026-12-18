"""Redaktionsplan (beitraege.csv) lesen, prüfen und fällige Beiträge auswählen.

Der Plan ist eine CSV-Datei, die du selbst pflegst. Was schon gepostet wurde,
merkt sich der Autopilot getrennt davon in daten/status.json. So kannst du den
Plan jederzeit bearbeiten, ohne dass etwas doppelt erscheint.
"""

from __future__ import annotations

import csv
import hashlib
import json
from dataclasses import asdict, dataclass, field
from datetime import datetime, timedelta
from pathlib import Path
from zoneinfo import ZoneInfo

from .config import Einstellungen

TYPEN = ("reel", "bild", "karussell", "story")
BILD_ENDUNGEN = (".jpg", ".jpeg")
VIDEO_ENDUNGEN = (".mp4", ".mov")
MAX_CAPTION = 2200
MAX_HASHTAGS = 30
MAX_KARUSSELL = 20

GEPOSTET = "gepostet"
FEHLER = "fehler"
VERPASST = "verpasst"
MAX_VERSUCHE = 3


class PlanFehler(ValueError):
    pass


@dataclass
class Beitrag:
    konto: str
    zeitpunkt: datetime
    typ: str
    medien: list[str]
    caption: str = ""
    hashtags: str = ""
    cover: str = ""
    alt_text: str = ""
    ki_generiert: bool | None = None  # None = Standard des Kontos
    zeile: int = 0
    id: str = ""

    def __post_init__(self) -> None:
        if not self.id:
            roh = f"{self.konto}|{self.zeitpunkt.isoformat()}|{self.typ}|{'|'.join(self.medien)}"
            self.id = f"{self.konto}-{self.zeitpunkt:%Y%m%d-%H%M}-{hashlib.sha1(roh.encode()).hexdigest()[:6]}"

    @property
    def text(self) -> str:
        teile = [self.caption.strip(), self.hashtags.strip()]
        return "\n\n".join(t for t in teile if t)


def _ja_nein(wert: str) -> bool | None:
    w = (wert or "").strip().lower()
    if not w:
        return None
    if w in ("ja", "j", "yes", "y", "true", "1", "x"):
        return True
    if w in ("nein", "n", "no", "false", "0"):
        return False
    raise PlanFehler(f"'{wert}' ist weder ja noch nein")


def ist_video(pfad: str) -> bool:
    return pfad.lower().split("?")[0].endswith(VIDEO_ENDUNGEN)


def ist_bild(pfad: str) -> bool:
    return pfad.lower().split("?")[0].endswith(BILD_ENDUNGEN)


def pruefe_beitrag(b: Beitrag, e: Einstellungen) -> list[str]:
    """Gibt eine Liste verständlicher Fehler zurück (leer = alles in Ordnung)."""
    f: list[str] = []
    if b.konto not in e.konten:
        f.append(f"Konto '{b.konto}' steht nicht in config.json (bekannt: {', '.join(e.konten) or 'keine'})")
    if b.typ not in TYPEN:
        f.append(f"Typ '{b.typ}' unbekannt, erlaubt: {', '.join(TYPEN)}")
        return f
    n = len(b.medien)
    if n == 0:
        f.append("keine Mediendatei angegeben")
    elif b.typ == "karussell" and not 2 <= n <= MAX_KARUSSELL:
        f.append(f"ein Karussell braucht 2 bis {MAX_KARUSSELL} Dateien, hier sind es {n}")
    elif b.typ != "karussell" and n != 1:
        f.append(f"Typ '{b.typ}' braucht genau eine Datei, hier sind es {n}")
    for m in b.medien:
        if not (ist_bild(m) or ist_video(m)):
            f.append(f"'{m}': nur JPG-Bilder und MP4/MOV-Videos gehen (Instagram nimmt kein PNG)")
    if b.typ == "reel" and b.medien and not ist_video(b.medien[0]):
        f.append("ein Reel braucht ein Video (.mp4 oder .mov)")
    if b.typ == "bild" and b.medien and not ist_bild(b.medien[0]):
        f.append("Typ 'bild' braucht ein JPG; für Videos nimm 'reel'")
    if b.cover and not ist_bild(b.cover):
        f.append("das Titelbild (cover) muss ein JPG sein")
    if len(b.text) > MAX_CAPTION:
        f.append(f"Text ist {len(b.text)} Zeichen lang, Instagram erlaubt {MAX_CAPTION}")
    hashtags = b.text.count("#")
    if hashtags > MAX_HASHTAGS:
        f.append(f"{hashtags} Hashtags, Instagram erlaubt höchstens {MAX_HASHTAGS}")
    if b.typ == "story" and b.text:
        f.append("Storys haben über die API keinen Text; caption und hashtags leer lassen")
    return f


def lese_plan(pfad: Path, e: Einstellungen) -> tuple[list[Beitrag], list[str]]:
    """Liest die CSV. Gibt gültige Beiträge und eine Fehlerliste (mit Zeilennummer) zurück."""
    if not pfad.exists():
        raise PlanFehler(f"{pfad.name} fehlt. Kopiere beitraege.beispiel.csv und trage deine Beiträge ein.")
    tz = ZoneInfo(e.zeitzone)
    beitraege: list[Beitrag] = []
    fehler: list[str] = []
    with pfad.open(encoding="utf-8-sig", newline="") as datei:
        probe = datei.read(2048)
        datei.seek(0)
        trenner = ";" if probe.count(";") > probe.count(",") else ","
        for nr, zeile in enumerate(csv.DictReader(datei, delimiter=trenner), start=2):
            z = {(k or "").strip().lower(): (v or "").strip() for k, v in zeile.items()}
            if not any(z.values()) or z.get("konto", "").startswith("#"):
                continue
            try:
                zeitpunkt = datetime.strptime(f"{z.get('datum', '')} {z.get('uhrzeit', '')}", "%Y-%m-%d %H:%M")
                b = Beitrag(
                    konto=z.get("konto", "").lower(),
                    zeitpunkt=zeitpunkt.replace(tzinfo=tz),
                    typ=z.get("typ", "").lower(),
                    medien=[m.strip() for m in z.get("medien", "").split("|") if m.strip()],
                    caption=z.get("caption", "").replace("\\n", "\n"),
                    hashtags=z.get("hashtags", ""),
                    cover=z.get("cover", ""),
                    alt_text=z.get("alt_text", ""),
                    ki_generiert=_ja_nein(z.get("ki_generiert", "")),
                    zeile=nr,
                )
            except (ValueError, PlanFehler) as x:
                msg = str(x)
                if "does not match format" in msg:
                    msg = "Datum/Uhrzeit nicht lesbar, Format: datum 2026-12-24, uhrzeit 18:30"
                fehler.append(f"Zeile {nr}: {msg}")
                continue
            probleme = pruefe_beitrag(b, e)
            if probleme:
                fehler.extend(f"Zeile {nr}: {p}" for p in probleme)
                continue
            beitraege.append(b)
    beitraege.sort(key=lambda b: b.zeitpunkt)
    return beitraege, fehler


@dataclass
class Eintrag:
    status: str
    konto: str
    geplant_fuer: str
    media_id: str | None = None
    gepostet_am: str | None = None
    fehler: str | None = None
    versuche: int = 0


@dataclass
class Status:
    eintraege: dict[str, Eintrag] = field(default_factory=dict)

    @classmethod
    def laden(cls, pfad: Path) -> "Status":
        if not pfad.exists():
            return cls()
        roh = json.loads(pfad.read_text(encoding="utf-8"))
        return cls({k: Eintrag(**v) for k, v in roh.get("eintraege", {}).items()})

    def speichern(self, pfad: Path) -> None:
        pfad.parent.mkdir(parents=True, exist_ok=True)
        daten = {"eintraege": {k: asdict(v) for k, v in sorted(self.eintraege.items())}}
        tmp = pfad.with_suffix(".tmp")
        tmp.write_text(json.dumps(daten, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
        tmp.replace(pfad)

    def erledigt(self, b: Beitrag) -> bool:
        x = self.eintraege.get(b.id)
        return bool(x and x.status in (GEPOSTET, VERPASST, FEHLER))

    def eintrag(self, b: Beitrag) -> Eintrag:
        if b.id not in self.eintraege:
            self.eintraege[b.id] = Eintrag(status="offen", konto=b.konto,
                                           geplant_fuer=b.zeitpunkt.isoformat(timespec="minutes"))
        return self.eintraege[b.id]

    def gepostet(self, konto: str) -> list[datetime]:
        return [datetime.fromisoformat(x.gepostet_am) for x in self.eintraege.values()
                if x.konto == konto and x.status == GEPOSTET and x.gepostet_am]


def auswahl(beitraege: list[Beitrag], status: Status, e: Einstellungen, jetzt: datetime,
            nur_konto: str | None = None) -> tuple[list[Beitrag], list[Beitrag], list[str]]:
    """Was jetzt gepostet werden darf.

    Gibt (jetzt_posten, zu_spaet, hinweise) zurück. Beiträge, die länger als
    max_verspaetung_stunden überfällig sind, werden nicht nachgeholt, damit nach
    einer Pause nicht alles auf einmal erscheint (z. B. Weihnachtsposts im Januar).
    """
    tz = ZoneInfo(e.zeitzone)
    jetzt = jetzt.astimezone(tz)
    grenze = timedelta(hours=e.max_verspaetung_stunden)
    posten: list[Beitrag] = []
    zu_spaet: list[Beitrag] = []
    hinweise: list[str] = []
    verlauf = {k: status.gepostet(k) for k in e.konten}
    for b in beitraege:
        if nur_konto and b.konto != nur_konto:
            continue
        if status.erledigt(b) or b.zeitpunkt > jetzt:
            continue
        konto = e.konten[b.konto]
        if not konto.aktiv:
            hinweise.append(f"{b.konto} ist in config.json nicht aktiv, {b.id} wird übersprungen.")
            continue
        if jetzt - b.zeitpunkt > grenze:
            zu_spaet.append(b)
            continue
        if len(posten) >= e.max_beitraege_pro_lauf:
            continue
        bisher = verlauf[b.konto]
        heute = [t for t in bisher if t.astimezone(tz).date() == jetzt.date()]
        if len(heute) >= konto.beitraege_pro_tag:
            hinweise.append(f"{b.konto}: Tageslimit ({konto.beitraege_pro_tag}) erreicht, {b.id} wartet auf morgen.")
            continue
        if bisher and jetzt - max(bisher) < timedelta(hours=konto.min_stunden_abstand):
            hinweise.append(f"{b.konto}: letzter Beitrag ist noch keine {konto.min_stunden_abstand:g} Std. her, {b.id} wartet.")
            continue
        posten.append(b)
        bisher.append(jetzt)
    return posten, zu_spaet, hinweise
