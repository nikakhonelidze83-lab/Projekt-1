import base64
import json
from datetime import date, datetime, timedelta
from pathlib import Path
from zoneinfo import ZoneInfo

import pytest
from PIL import Image

from autopilot import cli, pinterest_api
from autopilot.bilder import BREITE, HOEHE, PALETTEN, erzeuge_pin_bild
from autopilot.config import Einstellungen, lade_einstellungen
from autopilot.produkte import Produkt, ProduktFehler, lese_produkte
from autopilot.varianten import MAX_BESCHREIBUNG, MAX_TITEL, erzeuge_varianten, link_mit_utm
from autopilot.zeitplan import GEPOSTET, Zeitplan, planen

TZ = ZoneInfo("Europe/Berlin")


def produkt(pid="p1", n_bilder=2, **kw):
    return Produkt(
        id=pid,
        titel=kw.get("titel", f"Planer {pid}"),
        link="https://www.etsy.com/listing/1/x",
        bilder=[f"bild{i}.jpg" for i in range(n_bilder)],
        beschreibung="Erster Satz. Zweiter Satz! Dritter Satz? Vierter Satz.",
        keywords=["planer", "ordnung", "druckvorlage"],
    )


# --- Einstellungen ---------------------------------------------------------

def test_spam_grenzen_werden_erzwungen(tmp_path, monkeypatch):
    monkeypatch.delenv("PINTEREST_BOARD_ID", raising=False)
    cfg = tmp_path / "c.json"
    cfg.write_text(json.dumps({
        "pins_pro_tag": 100, "tage_zwischen_pins_desselben_produkts": 0,
        "varianten_pro_produkt": 50, "max_pins_pro_lauf": 99,
        "uhrzeiten": [f"{h:02d}:00" for h in range(24)],
    }))
    e = lade_einstellungen(cfg)
    assert e.pins_pro_tag == 10
    assert e.tage_zwischen_pins_desselben_produkts == 3
    assert e.varianten_pro_produkt == 6
    assert e.max_pins_pro_lauf == 10
    assert e.warnungen


def test_board_id_aus_umgebung(tmp_path, monkeypatch):
    monkeypatch.setenv("PINTEREST_BOARD_ID", "123")
    assert lade_einstellungen(tmp_path / "fehlt.json").board_id == "123"


# --- Produkte --------------------------------------------------------------

def test_csv_lesen(tmp_path):
    f = tmp_path / "p.csv"
    f.write_text(
        "titel,link,bilder,beschreibung,keywords\n"
        "Mein Planer,https://etsy.com/listing/1,a.jpg|b.jpg,Text.,\"a, b\"\n",
        encoding="utf-8",
    )
    [p] = lese_produkte(f)
    assert p.id == "mein-planer" and p.bilder == ["a.jpg", "b.jpg"] and p.keywords == ["a", "b"]


def test_csv_fehler(tmp_path):
    f = tmp_path / "p.csv"
    f.write_text("titel,link\nX,https://a\n", encoding="utf-8")
    with pytest.raises(ProduktFehler, match="bilder"):
        lese_produkte(f)
    f.write_text("titel,link,bilder\nX,ftp://a,b.jpg\n", encoding="utf-8")
    with pytest.raises(ProduktFehler, match="https"):
        lese_produkte(f)


def test_beispiel_csv_ist_gueltig():
    ordner = Path(__file__).resolve().parent.parent
    produkte = lese_produkte(ordner / "produkte.beispiel.csv")
    assert len(produkte) == 2
    for p in produkte:
        for b in p.bilder:
            assert (ordner / b).exists()


# --- Varianten -------------------------------------------------------------

def test_varianten_sind_verschieden_und_kurz_genug():
    p = produkt(titel="X" * 30 + " sehr langer Titel " * 8)
    vs = erzeuge_varianten(p, 6, "de")
    assert len(vs) == 6
    assert len({v.titel for v in vs}) == 6
    assert len({v.beschreibung for v in vs}) == 6
    assert all(len(v.titel) <= MAX_TITEL and len(v.beschreibung) <= MAX_BESCHREIBUNG for v in vs)
    assert [v.bildquelle for v in vs[:3]] == ["bild0.jpg", "bild1.jpg", "bild0.jpg"]


def test_englische_varianten():
    vs = erzeuge_varianten(produkt(), 2, "en")
    assert "Instant Download" in vs[1].titel


def test_utm_link():
    link = link_mit_utm("https://www.etsy.com/listing/1/x?ref=shop", 1, True)
    assert "ref=shop" in link and "utm_source=pinterest" in link and "utm_content=v2" in link
    assert link_mit_utm("https://a.de/x", 0, False) == "https://a.de/x"


# --- Zeitplan --------------------------------------------------------------

def _plan(n_produkte=5, varianten=4, **e_kw):
    e = Einstellungen(**e_kw).begrenzen()
    vs = [erzeuge_varianten(produkt(f"p{i}"), varianten) for i in range(n_produkte)]
    z = Zeitplan()
    neue = planen(z, vs, e, heute=date(2026, 12, 13))
    return z, neue, e


def test_zeitplan_regeln():
    z, neue, e = _plan(n_produkte=5, varianten=4, pins_pro_tag=3, tage_zwischen_pins_desselben_produkts=7)
    assert len(neue) == 20
    pro_tag: dict = {}
    pro_produkt: dict = {}
    for x in neue:
        d = x.zeitpunkt.astimezone(TZ).date()
        pro_tag.setdefault(d, []).append(x.produkt_id)
        pro_produkt.setdefault(x.produkt_id, []).append(d)
    assert min(pro_tag) == date(2026, 12, 14)  # frühestens morgen
    for d, ps in pro_tag.items():
        assert len(ps) <= 3
        assert len(ps) == len(set(ps))  # ein Produkt höchstens einmal pro Tag
    for ds in pro_produkt.values():
        ds.sort()
        assert all((b - a).days >= 7 for a, b in zip(ds, ds[1:]))


def test_zeitplan_reihum():
    _, neue, _ = _plan(n_produkte=3, varianten=2, pins_pro_tag=3)
    ersten = sorted(neue, key=lambda x: x.geplant_fuer)[:3]
    assert {x.variante for x in ersten} == {0}


def test_neu_planen_ergaenzt_nur(tmp_path):
    e = Einstellungen(pins_pro_tag=2).begrenzen()
    z = Zeitplan()
    planen(z, [erzeuge_varianten(produkt("a"), 2)], e, heute=date(2026, 12, 13))
    z.eintraege[0].status = GEPOSTET
    pfad = tmp_path / "plan.json"
    z.speichern(pfad)
    z2 = Zeitplan.laden(pfad)
    neue = planen(z2, [erzeuge_varianten(produkt("a"), 2), erzeuge_varianten(produkt("b"), 2)], e,
                  heute=date(2026, 12, 13))
    assert {x.produkt_id for x in neue} == {"b"}
    assert len(z2.eintraege) == 4
    assert z2.eintraege[0].status == GEPOSTET


def test_faellig():
    z, neue, _ = _plan(n_produkte=2, varianten=1)
    spaeter = max(x.zeitpunkt for x in neue) + timedelta(minutes=1)
    assert len(z.faellig(spaeter)) == 2
    assert z.faellig(min(x.zeitpunkt for x in neue) - timedelta(minutes=1)) == []


# --- Bilder ----------------------------------------------------------------

def _kontrast(a: str, b: str) -> float:
    def lum(h):
        r, g, bl = (int(h[i:i + 2], 16) / 255 for i in (1, 3, 5))
        f = lambda c: c / 12.92 if c <= 0.03928 else ((c + 0.055) / 1.055) ** 2.4  # noqa: E731
        return 0.2126 * f(r) + 0.7152 * f(g) + 0.0722 * f(bl)
    l1, l2 = sorted((lum(a), lum(b)), reverse=True)
    return (l1 + 0.05) / (l2 + 0.05)


def test_paletten_kontrast():
    for hg, text, _ in PALETTEN:
        assert _kontrast(hg, text) >= 4.5, (hg, text)


@pytest.mark.parametrize("groesse", [(1600, 1200), (800, 2400), (500, 500)])
def test_pin_bild_format(groesse):
    pin = erzeuge_pin_bild(Image.new("RGB", groesse, "white"), "Ein sehr langer Titel " * 8, stil=2)
    assert pin.size == (BREITE, HOEHE)


# --- Posten (ohne echte API) -----------------------------------------------

class FakeClient:
    def __init__(self, *a, **k):
        self.gesendet = []

    def pin_erstellen(self, board_id, titel, beschreibung, link, alt_text, bild_datei=None, bild_url=None):
        assert bild_datei and Path(bild_datei).exists()
        self.gesendet.append(titel)
        return {"id": f"pin{len(self.gesendet)}"}


def test_posten_beachtet_limits(tmp_path, monkeypatch):
    bild = tmp_path / "b.jpg"
    Image.new("RGB", (800, 600), "white").save(bild)
    z = Zeitplan()
    e = Einstellungen(pins_pro_tag=3).begrenzen()
    vs = [erzeuge_varianten(Produkt(f"p{i}", f"Produkt {i}", "https://etsy.com/l/1", [str(bild)]), 1)
          for i in range(6)]
    planen(z, vs, e, heute=date.today() - timedelta(days=10))
    plan_pfad = tmp_path / "plan.json"
    z.speichern(plan_pfad)

    cfg = tmp_path / "c.json"
    cfg.write_text(json.dumps({"board_id": "b1", "pins_pro_tag": 3, "max_pins_pro_lauf": 5}))
    monkeypatch.delenv("PINTEREST_BOARD_ID", raising=False)
    monkeypatch.setenv("PINTEREST_ACCESS_TOKEN", "test")
    fake = FakeClient()
    monkeypatch.setattr(pinterest_api, "PinterestClient", lambda *a, **k: fake)
    monkeypatch.setattr(cli, "ORDNER", tmp_path)

    args = ["--config", str(cfg), "--zeitplan", str(plan_pfad), "posten"]
    assert cli.main(args) == 0
    assert len(fake.gesendet) == 3  # Tageslimit 3, obwohl 6 fällig
    assert cli.main(args) == 0
    assert len(fake.gesendet) == 3  # am selben Tag nichts mehr
    gespeichert = Zeitplan.laden(plan_pfad)
    assert sum(x.status == GEPOSTET for x in gespeichert.eintraege) == 3


def test_token_wird_erneuert(monkeypatch, tmp_path):
    aufrufe = []

    def fake_anfrage(methode, url, kopf, koerper=None, timeout=60):
        aufrufe.append((url, kopf["Authorization"], koerper))
        return {"access_token": "pina_neu", "refresh_token": "pinr_neu", "expires_in": 2592000}

    monkeypatch.setattr(pinterest_api, "_anfrage", fake_anfrage)
    monkeypatch.setenv("PINTEREST_REFRESH_TOKEN", "pinr_alt")
    monkeypatch.setenv("PINTEREST_APP_ID", "id")
    monkeypatch.setenv("PINTEREST_APP_SECRET", "geheim")
    ziel = tmp_path / "neu.txt"
    monkeypatch.setenv("PINTEREST_NEUER_REFRESH_TOKEN_DATEI", str(ziel))
    assert pinterest_api.token_aus_umgebung() == "pina_neu"
    url, auth, koerper = aufrufe[0]
    assert url.endswith("/oauth/token")
    assert auth == "Basic " + base64.b64encode(b"id:geheim").decode()
    assert b"grant_type=refresh_token" in koerper
    assert ziel.read_text() == "pinr_neu"


def test_ohne_zugang_klare_meldung(monkeypatch):
    for k in ("PINTEREST_REFRESH_TOKEN", "PINTEREST_ACCESS_TOKEN"):
        monkeypatch.delenv(k, raising=False)
    with pytest.raises(pinterest_api.ApiFehler, match="Kein Zugang"):
        pinterest_api.token_aus_umgebung()
