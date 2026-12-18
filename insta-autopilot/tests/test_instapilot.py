import json
from datetime import datetime, timedelta
from pathlib import Path
from zoneinfo import ZoneInfo

import pytest

from instapilot import cli, instagram_api as api
from instapilot.config import MAX_BEITRAEGE_PRO_TAG, Einstellungen, Konto, lade_einstellungen
from instapilot.plan import GEPOSTET, VERPASST, Beitrag, Status, auswahl, lese_plan, pruefe_beitrag

TZ = ZoneInfo("Europe/Berlin")
ORDNER = Path(__file__).resolve().parent.parent
KOPF = "konto;datum;uhrzeit;typ;medien;caption;hashtags;cover;alt_text;ki_generiert\n"


def einstellungen(**kw) -> Einstellungen:
    konten = {
        "obst": Konto("obst", aktiv=True, ki_generiert=True, token_variable="T_OBST", user_id_variable="U_OBST"),
        "pfotenliebe": Konto("pfotenliebe", aktiv=True, token_variable="T_PF", user_id_variable="U_PF"),
    }
    return Einstellungen(konten=konten, medien_basis_url="https://example.com/medien", **kw).begrenzen()


def beitrag(konto="obst", stunden=-1, typ="reel", medien=None, jetzt=None, **kw) -> Beitrag:
    jetzt = jetzt or datetime(2026, 12, 20, 12, 0, tzinfo=TZ)
    return Beitrag(konto=konto, zeitpunkt=jetzt + timedelta(hours=stunden), typ=typ,
                   medien=medien or ["obst/a.mp4"], caption=kw.pop("caption", "Hallo"), **kw)


# --- Einstellungen -----------------------------------------------------------

def test_beispiel_config_laedt_ohne_warnungen():
    e = lade_einstellungen(ORDNER / "config.json")
    assert e.warnungen == []
    assert set(e.konten) == {"pfotenliebe", "obst"}
    assert not any(k.aktiv for k in e.konten.values()), "Konten müssen standardmäßig aus sein"
    assert e.konten["obst"].ki_generiert and not e.konten["pfotenliebe"].ki_generiert
    assert e.konten["obst"].token_variable == "IG_OBST_TOKEN"


def test_grenzen_lassen_sich_nicht_aushebeln(tmp_path):
    p = tmp_path / "c.json"
    p.write_text(json.dumps({"max_beitraege_pro_lauf": 99,
                             "konten": {"x": {"beitraege_pro_tag": 50, "min_stunden_abstand": 0}}}))
    e = lade_einstellungen(p)
    assert e.konten["x"].beitraege_pro_tag == MAX_BEITRAEGE_PRO_TAG
    assert e.konten["x"].min_stunden_abstand == 1
    assert e.max_beitraege_pro_lauf == 5
    assert len(e.warnungen) == 3


# --- Plan lesen und prüfen ---------------------------------------------------

def test_beispielplan_ist_gueltig():
    e = lade_einstellungen(ORDNER / "config.json")
    beitraege, fehler = lese_plan(ORDNER / "beitraege.beispiel.csv", e)
    assert fehler == []
    assert [b.typ for b in beitraege] == ["reel", "reel", "karussell", "story"]
    assert beitraege[2].medien == ["pfotenliebe/bela-1.jpg", "pfotenliebe/bela-2.jpg", "pfotenliebe/bela-3.jpg"]
    assert beitraege[0].konto == "pfotenliebe" and beitraege[0].ki_generiert is False
    assert beitraege[1].ki_generiert is None


def test_plan_mit_komma_und_fehlern(tmp_path):
    p = tmp_path / "plan.csv"
    p.write_text(
        "konto,datum,uhrzeit,typ,medien,caption\n"
        "obst,2026-12-22,18:00,reel,a.mp4,ok\n"
        "obst,22.12.2026,18:00,reel,a.mp4,falsches Datum\n"
        "obst,2026-12-22,18:00,bild,a.png,PNG geht nicht\n"
        "katze,2026-12-22,18:00,reel,a.mp4,unbekanntes Konto\n"
        "obst,2026-12-22,18:00,karussell,a.jpg,nur eins\n",
        encoding="utf-8",
    )
    beitraege, fehler = lese_plan(p, einstellungen())
    assert len(beitraege) == 1
    text = "\n".join(fehler)
    assert "Zeile 3" in text and "Format" in text
    assert "PNG" in text
    assert "katze" in text
    assert "Karussell braucht 2" in text


def test_lange_caption_und_zu_viele_hashtags():
    e = einstellungen()
    zu_lang = beitrag(caption="x" * 2300)
    assert any("2200" in f for f in pruefe_beitrag(zu_lang, e))
    viele = beitrag(hashtags=" ".join(f"#t{i}" for i in range(31)))
    assert any("Hashtags" in f for f in pruefe_beitrag(viele, e))
    story = beitrag(typ="story", medien=["a.jpg"], caption="Text")
    assert any("Storys" in f for f in pruefe_beitrag(story, e))


def test_id_bleibt_gleich_wenn_nur_caption_aendert():
    a = beitrag(caption="eins")
    b = beitrag(caption="zwei")
    assert a.id == b.id
    assert beitrag(medien=["obst/b.mp4"]).id != a.id


# --- Auswahl: Limits und Schutz ---------------------------------------------

JETZT = datetime(2026, 12, 20, 12, 0, tzinfo=TZ)


def test_nur_faellige_und_nicht_zukuenftige():
    e = einstellungen()
    posten, zu_spaet, _ = auswahl([beitrag(stunden=-1), beitrag(stunden=+2, medien=["obst/b.mp4"])],
                                  Status(), e, JETZT)
    assert len(posten) == 1 and not zu_spaet


def test_zu_alte_beitraege_werden_nicht_nachgeholt():
    e = einstellungen(max_verspaetung_stunden=12)
    posten, zu_spaet, _ = auswahl([beitrag(stunden=-30)], Status(), e, JETZT)
    assert posten == [] and len(zu_spaet) == 1


def test_tageslimit_und_abstand_pro_konto():
    e = einstellungen(max_beitraege_pro_lauf=5)
    e.konten["obst"].beitraege_pro_tag = 2
    e.konten["obst"].min_stunden_abstand = 3
    status = Status()
    vorher = beitrag(stunden=-5, medien=["obst/x.mp4"])
    x = status.eintrag(vorher)
    x.status, x.gepostet_am = GEPOSTET, (JETZT - timedelta(hours=1)).isoformat()
    neu = [beitrag(stunden=-1, medien=["obst/a.mp4"]), beitrag(stunden=-1, medien=["pfotenliebe/a.mp4"], konto="pfotenliebe")]
    posten, _, hinweise = auswahl(neu, status, e, JETZT)
    assert [b.konto for b in posten] == ["pfotenliebe"], "obst muss wegen 3 Std. Abstand warten"
    assert any("noch keine 3" in h for h in hinweise)


def test_inaktives_konto_postet_nichts():
    e = einstellungen()
    e.konten["obst"].aktiv = False
    posten, _, hinweise = auswahl([beitrag()], Status(), e, JETZT)
    assert posten == [] and "nicht aktiv" in hinweise[0]


def test_bereits_gepostet_wird_nicht_wiederholt():
    e = einstellungen()
    b = beitrag()
    status = Status()
    status.eintrag(b).status = GEPOSTET
    assert auswahl([b], status, e, JETZT)[0] == []


def test_max_pro_lauf():
    e = einstellungen(max_beitraege_pro_lauf=1)
    bs = [beitrag(stunden=-1), beitrag(stunden=-1, konto="pfotenliebe", medien=["p.mp4"])]
    assert len(auswahl(bs, Status(), e, JETZT)[0]) == 1


# --- Medien-Adressen ---------------------------------------------------------

def test_medien_url():
    e = einstellungen()
    assert cli.medien_url("https://cdn.example.com/a.mp4", e) == "https://cdn.example.com/a.mp4"
    assert cli.medien_url("obst/folge 1.mp4", e) == "https://example.com/medien/obst/folge%201.mp4"


# --- Instagram-API (ohne Netz) ----------------------------------------------

class FalscheApi:
    def __init__(self, status_folge=None):
        self.aufrufe = []
        self.status_folge = list(status_folge or ["FINISHED"])
        self.n = 0

    def __call__(self, methode, url, kopf, daten=None, timeout=120):
        self.aufrufe.append((methode, url, daten))
        assert kopf["Authorization"] == "Bearer TOKEN"
        if url.endswith("/media"):
            self.n += 1
            return {"id": f"C{self.n}"}
        if url.endswith("/media_publish"):
            return {"id": "M1"}
        if "fields=status_code" in url:
            return {"status_code": self.status_folge.pop(0) if self.status_folge else "FINISHED"}
        raise AssertionError(url)


def client(monkeypatch, falsch):
    monkeypatch.setattr(api, "_anfrage", falsch)
    return api.InstagramClient("TOKEN", "123", "v27.0", schlafen=lambda s: None)


def test_reel_mit_ki_label_und_cover(monkeypatch):
    f = FalscheApi(["IN_PROGRESS", "FINISHED"])
    c = client(monkeypatch, f)
    b = beitrag(hashtags="#obst")
    assert c.beitrag(b, ["https://x/a.mp4"], "https://x/c.jpg", ki_generiert=True) == "M1"
    erstellt = f.aufrufe[0]
    assert erstellt[1] == "https://graph.instagram.com/v27.0/123/media"
    assert erstellt[2] == {"media_type": "REELS", "video_url": "https://x/a.mp4", "share_to_feed": "true",
                           "caption": "Hallo\n\n#obst", "is_ai_generated": "true", "cover_url": "https://x/c.jpg"}
    assert f.aufrufe[-1][2] == {"creation_id": "C1"}


def test_karussell_kinder_ohne_ki_label(monkeypatch):
    f = FalscheApi()
    c = client(monkeypatch, f)
    b = beitrag(typ="karussell", medien=["a.jpg", "b.mp4"])
    c.beitrag(b, ["https://x/a.jpg", "https://x/b.mp4"], ki_generiert=True)
    medien = [d for m, u, d in f.aufrufe if u.endswith("/media")]
    assert medien[0] == {"is_carousel_item": "true", "image_url": "https://x/a.jpg"}
    assert medien[1] == {"is_carousel_item": "true", "media_type": "VIDEO", "video_url": "https://x/b.mp4"}
    assert medien[2]["media_type"] == "CAROUSEL" and medien[2]["children"] == "C1,C2"
    assert medien[2]["is_ai_generated"] == "true"


def test_story_ohne_text(monkeypatch):
    f = FalscheApi()
    c = client(monkeypatch, f)
    c.beitrag(beitrag(typ="story", medien=["a.jpg"], caption=""), ["https://x/a.jpg"])
    assert f.aufrufe[0][2] == {"media_type": "STORIES", "image_url": "https://x/a.jpg"}


def test_verarbeitungsfehler(monkeypatch):
    c = client(monkeypatch, FalscheApi(["ERROR"]))
    with pytest.raises(api.ApiFehler, match="nicht verarbeiten"):
        c.beitrag(beitrag(), ["https://x/a.mp4"])


# --- Ende zu Ende: posten schreibt den Status --------------------------------

def test_posten_ende_zu_ende(tmp_path, monkeypatch):
    jetzt = datetime.now(TZ).replace(second=0, microsecond=0)
    plan = tmp_path / "plan.csv"
    alt = jetzt - timedelta(hours=30)
    faellig = jetzt - timedelta(minutes=10)
    plan.write_text(
        KOPF
        + f"obst;{faellig:%Y-%m-%d};{faellig:%H:%M};reel;obst/a.mp4;Neu;;;;\n"
        + f"obst;{alt:%Y-%m-%d};{alt:%H:%M};reel;obst/alt.mp4;Alt;;;;\n",
        encoding="utf-8",
    )
    conf = tmp_path / "c.json"
    conf.write_text(json.dumps({"medien_basis_url": "https://example.com/m",
                                "konten": {"obst": {"aktiv": True, "ki_generiert": True}}}))
    monkeypatch.setenv("IG_OBST_TOKEN", "TOKEN")
    monkeypatch.setenv("IG_OBST_USER_ID", "123")
    f = FalscheApi()
    monkeypatch.setattr(api, "_anfrage", f)
    monkeypatch.setattr(api.time, "sleep", lambda s: None)
    status = tmp_path / "status.json"
    args = ["--config", str(conf), "--plan", str(plan), "--status", str(status)]
    assert cli.main(args + ["posten"]) == 0
    daten = json.loads(status.read_text())["eintraege"]
    zustaende = sorted(x["status"] for x in daten.values())
    assert zustaende == [GEPOSTET, VERPASST]
    # zweiter Lauf: nichts mehr zu tun
    f.aufrufe.clear()
    assert cli.main(args + ["posten"]) == 0
    assert f.aufrufe == []


def test_trockenlauf_sendet_nichts(tmp_path, monkeypatch, capsys):
    jetzt = datetime.now(TZ) - timedelta(minutes=5)
    plan = tmp_path / "plan.csv"
    plan.write_text(KOPF + f"obst;{jetzt:%Y-%m-%d};{jetzt:%H:%M};reel;obst/a.mp4;x;;;;\n", encoding="utf-8")
    conf = tmp_path / "c.json"
    conf.write_text(json.dumps({"medien_basis_url": "https://example.com/m", "konten": {"obst": {"aktiv": True}}}))

    def verboten(*a, **k):
        raise AssertionError("Trockenlauf darf nichts senden")

    monkeypatch.setattr(api, "_anfrage", verboten)
    status = tmp_path / "status.json"
    assert cli.main(["--config", str(conf), "--plan", str(plan), "--status", str(status), "posten", "--trockenlauf"]) == 0
    assert "würde posten" in capsys.readouterr().out
    assert not status.exists()
