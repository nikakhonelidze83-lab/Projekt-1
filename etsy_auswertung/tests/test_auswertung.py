import ast
import json
import sys
import tempfile
import unittest
from datetime import date, datetime, timedelta, timezone
from pathlib import Path

ORDNER = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ORDNER))

from auswertung import (  # noqa: E402
    aufrufe_vor_einer_woche,
    inserate_aus_api,
    lade_suchbegriffe,
    speichere_aufrufe,
    verkaeufe_aus_api,
    werte_aus,
)
from bericht import als_markdown  # noqa: E402

HEUTE = date(2026, 12, 14)
ENDE = datetime(2026, 12, 14, tzinfo=timezone.utc)


def inserat(lid, titel="Planer", preis=500, views=100, tags=None, fav=0, alter=200):
    return {
        "listing_id": lid, "title": titel, "views": views, "num_favorers": fav,
        "tags": tags if tags is not None else ["planer"],
        "price": {"amount": preis, "divisor": 100, "currency_code": "EUR"},
        "original_creation_timestamp": int((ENDE - timedelta(days=alter)).timestamp()),
    }


def bestellung(rid, lid, tage_her, preis=500, menge=1, status="Completed"):
    t = int((ENDE - timedelta(days=tage_her)).timestamp())
    return {"receipt_id": rid, "status": status, "created_timestamp": t, "transactions": [
        {"listing_id": lid, "title": f"Produkt {lid}", "quantity": menge,
         "price": {"amount": preis, "divisor": 100}, "paid_timestamp": t}]}


class AuswertungTest(unittest.TestCase):
    def test_wochen_vergleich_und_stornos(self):
        ins = inserate_aus_api([inserat(1)])
        ver = verkaeufe_aus_api([
            bestellung(1, 1, 1), bestellung(2, 1, 3, menge=2),
            bestellung(3, 1, 9),
            bestellung(4, 1, 2, status="Canceled"),
            bestellung(5, 1, 0.0 - 1),  # in der Zukunft / nach Stichtag: zählt nicht
        ])
        b = werte_aus(ins, ver, HEUTE)
        self.assertEqual(b.woche, {"umsatz": 15.0, "bestellungen": 2, "stueck": 3})
        self.assertEqual(b.vorwoche, {"umsatz": 5.0, "bestellungen": 1, "stueck": 1})
        self.assertEqual(b.produkte[0].stueck_90, 4)

    def test_nicht_mehr_aktives_produkt_wird_angezeigt(self):
        b = werte_aus(inserate_aus_api([inserat(1)]), verkaeufe_aus_api([bestellung(1, 99, 20)]), HEUTE)
        alt = [p for p in b.produkte if p.inserat_id == 99][0]
        self.assertFalse(alt.aktiv)
        self.assertEqual(alt.umsatz_90, 5.0)

    def test_aufrufe_der_woche_aus_verlauf(self):
        with tempfile.TemporaryDirectory() as tmp:
            ordner = Path(tmp)
            speichere_aufrufe(ordner, inserate_aus_api([inserat(1, views=100)]), HEUTE - timedelta(days=7))
            speichere_aufrufe(ordner, inserate_aus_api([inserat(1, views=90)]), HEUTE - timedelta(days=30))
            vorher, datum = aufrufe_vor_einer_woche(ordner, HEUTE)
            self.assertEqual(datum, HEUTE - timedelta(days=7))
            b = werte_aus(inserate_aus_api([inserat(1, views=150)]),
                          verkaeufe_aus_api([bestellung(1, 1, 2)]), HEUTE, vorher, datum)
            self.assertEqual(b.produkte[0].aufrufe_woche, 50)
            self.assertAlmostEqual(b.produkte[0].conversion_woche, 0.02)

    def test_tags_und_preisstufen(self):
        ins = inserate_aus_api([
            inserat(1, preis=490, tags=["budget planer", "sparen"]),
            inserat(2, preis=2400, tags=["content kalender", "sparen"]),
        ])
        b = werte_aus(ins, verkaeufe_aus_api([bestellung(1, 1, 5, preis=490)]), HEUTE)
        self.assertEqual(b.tags[0]["name"], "budget planer")
        sparen = [t for t in b.tags if t["name"] == "sparen"][0]
        self.assertEqual((sparen["inserate"], sparen["stueck_90"]), (2, 1))
        self.assertEqual([s["name"] for s in b.preisstufen], ["3–5 €", "20–50 €"])

    def test_empfehlungen(self):
        ins = inserate_aus_api([
            inserat(1, titel="Bestseller", views=1000, tags=["a"] * 13),
            inserat(2, titel="Angeschaut", views=2000, fav=20),
            inserat(3, titel="Unsichtbar", views=3, alter=60),
            inserat(4, titel="Mittel", views=500),
        ])
        ver = verkaeufe_aus_api([bestellung(i, 1, 1 + i) for i in range(5)])
        text = " ".join(werte_aus(ins, ver, HEUTE).empfehlungen)
        self.assertIn("„Bestseller“", text)
        self.assertIn("„Angeschaut“ wird oft angesehen", text)
        self.assertIn("20 Favoriten", text)
        self.assertIn("„Unsichtbar“", text)
        self.assertIn("weniger als 13 Tags", text)

    def test_suchbegriffe_csv(self):
        with tempfile.TemporaryDirectory() as tmp:
            pfad = Path(tmp) / "s.csv"
            pfad.write_text("Suchbegriff;Besuche\nHaushaltsbuch;1.200\nplaner;30\n", encoding="utf-8")
            self.assertEqual(lade_suchbegriffe(pfad), [("haushaltsbuch", 1200), ("planer", 30)])

    def test_beispielbericht_laeuft(self):
        roh = json.loads((ORDNER / "beispieldaten" / "shop.json").read_text(encoding="utf-8"))
        b = werte_aus(inserate_aus_api(roh["inserate"]), verkaeufe_aus_api(roh["bestellungen"]), HEUTE)
        md = als_markdown(b)
        self.assertIn("# Etsy-Wochenbericht vom 14.12.2026", md)
        self.assertIn("## Preise", md)
        self.assertGreaterEqual(len(b.empfehlungen), 3)


class NurLesenTest(unittest.TestCase):
    def test_leser_nutzt_nur_lesende_aufrufe(self):
        """Sicherheitsnetz: Der Wochenbericht darf vom Etsy-Client nur get/alle_seiten benutzen."""
        quelle = (ORDNER / "etsy_lesen.py").read_text(encoding="utf-8")
        aufrufe = {
            knoten.func.attr
            for knoten in ast.walk(ast.parse(quelle))
            if isinstance(knoten, ast.Call)
            and isinstance(knoten.func, ast.Attribute)
            and isinstance(knoten.func.value, ast.Attribute)
            and knoten.func.value.attr == "_client"
        }
        self.assertEqual(aufrufe, {"get", "alle_seiten"})
        for verboten in ("POST", "PUT", "PATCH", "DELETE", "_request", "create_", "upload_", "activate_"):
            self.assertNotIn(verboten, quelle)

    def test_shared_get_ist_wirklich_get(self):
        from unittest.mock import MagicMock

        sys.path.insert(0, str(ORDNER.parent / "src"))
        from etsy_auto.etsy_api import EtsyClient

        session = MagicMock()
        session.headers = {}
        session.request.return_value = MagicMock(status_code=200, content=b"{}", json=lambda: {"results": []})
        EtsyClient("k:s", "t", session=session).alle_seiten("/shops/1/receipts", {"min_created": 5})
        methode, url = session.request.call_args.args
        self.assertEqual(methode, "GET")
        self.assertTrue(url.endswith("/shops/1/receipts"))


if __name__ == "__main__":
    unittest.main()
