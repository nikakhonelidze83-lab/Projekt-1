import unittest
from datetime import date
from pathlib import Path

from etsy_bundles import analyse, saison
from etsy_bundles.__main__ import DEMO_CSV, main


class TestAnalyse(unittest.TestCase):
    def setUp(self):
        self.verkaeufe = analyse.verkaeufe_aus_csv(DEMO_CSV)

    def test_geld(self):
        self.assertEqual(analyse._geld({"amount": 699, "divisor": 100}), 6.99)
        self.assertEqual(analyse._geld("€1.234,50"), 1234.5)
        self.assertEqual(analyse._geld("4,99"), 4.99)

    def test_bestseller_reihenfolge(self):
        top = analyse.bestseller(self.verkaeufe)
        self.assertEqual(top[0].listing_id, "11")
        self.assertEqual(top[0].stueck, 5)

    def test_zusammen_gekauft(self):
        paare = analyse.zusammen_gekauft(self.verkaeufe)
        self.assertEqual(paare[("11", "12")], 2)

    def test_bundles(self):
        bundles = analyse.schlage_bundles_vor(self.verkaeufe)
        self.assertTrue(bundles)
        erstes = bundles[0]
        self.assertEqual(erstes.name, "Oft zusammen gekauft")
        self.assertIn("11", [p.listing_id for p in erstes.produkte])
        for b in bundles:
            self.assertLess(b.bundle_preis, b.einzelpreis_summe)
            self.assertLessEqual(len(b.titel), 140)
            self.assertLessEqual(len(b.tags), 13)
            self.assertTrue(all(len(t) <= 20 for t in b.tags))
        self.assertEqual(len({frozenset(p.listing_id for p in b.produkte) for b in bundles}), len(bundles))

    def test_entwurf_ist_download(self):
        b = analyse.schlage_bundles_vor(self.verkaeufe)[0]
        daten = analyse.entwurf_daten(b, taxonomy_id=1)
        self.assertEqual(daten["type"], "download")
        self.assertNotIn("state", daten)


class TestSaison(unittest.TestCase):
    def test_ostern(self):
        self.assertEqual(saison.ostersonntag(2027), date(2027, 3, 28))
        self.assertEqual(saison.ostersonntag(2026), date(2026, 4, 5))

    def test_black_friday(self):
        bf = [a for a in saison.anlaesse(2027) if a.name.startswith("Black")][0]
        self.assertEqual(bf.start, date(2027, 11, 26))

    def test_plan(self):
        produkte = analyse.bestseller(analyse.verkaeufe_aus_csv(DEMO_CSV))
        plan = saison.plane_aktionen(produkte, date(2026, 12, 13))
        namen = [a.anlass.name for a in plan]
        self.assertEqual(namen[0], "Weihnachten")
        self.assertEqual(plan[0].anlass.start, date(2026, 12, 13))
        self.assertIn("Schulstart", namen)
        for a in plan:
            self.assertLessEqual(a.tage, saison.MAX_SALE_TAGE)
        weihnachten = plan[0]
        self.assertTrue(any("Advent" in p.titel for p in weihnachten.produkte))
        ics = saison.als_ics(plan)
        self.assertEqual(ics.count("BEGIN:VEVENT"), len(plan))


class TestCli(unittest.TestCase):
    def test_demo_lauf(self):
        import tempfile
        with tempfile.TemporaryDirectory() as ordner:
            self.assertEqual(main(["alles", "--demo", "--ausgabe", ordner, "--ab", "2026-12-13"]), 0)
            for name in ["bundles.json", "rabatt-kalender.md", "rabatt-kalender.csv", "rabatt-kalender.ics"]:
                self.assertTrue((Path(ordner) / name).exists(), name)

    def test_anlegen_ohne_api_aendert_nichts(self):
        import tempfile
        with tempfile.TemporaryDirectory() as ordner:
            self.assertEqual(main(["bundles", "--demo", "--anlegen", "--ausgabe", ordner]), 0)


if __name__ == "__main__":
    unittest.main()
