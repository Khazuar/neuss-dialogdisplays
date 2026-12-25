# SPDX-License-Identifier: MIT
"""Tests für tools/kartengrund.py und die abgelegten Karten in site/karte/. Ablauf: python3 -m unittest test_kartengrund"""
import json
import os
import re
import sys
import unittest

HIER = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HIER, "tools"))
import kartengrund as kg  # noqa: E402

ORDNER = os.path.join(HIER, "site", "karte")


class Rechnen(unittest.TestCase):
    def test_punkt(self):
        self.assertEqual(kg.punkt(kg.NORD, kg.WEST), (0, 0))
        x, y = kg.punkt(kg.SUED, kg.OST)
        self.assertAlmostEqual(x, kg.BREITE)
        self.assertAlmostEqual(y, kg.HOEHE, delta=1)

    def test_vereinfache(self):
        self.assertEqual(kg.vereinfache([(0, 0), (5, 0.1), (10, 0)], 0.5), [(0, 0), (10, 0)])
        self.assertEqual(kg.vereinfache([(0, 0), (5, 2), (10, 0)], 0.5), [(0, 0), (5, 2), (10, 0)])

    def test_ringe_auch_mit_umgedrehten_stuecken(self):
        fertig, offen = kg.ringe([[(0, 0), (1, 0)], [(1, 1), (1, 0)], [(1, 1), (0, 1), (0, 0)], [(5, 5), (6, 6)]])
        self.assertEqual((len(fertig), len(offen)), (1, 1))
        self.assertEqual(kg.flaeche(fertig[0]), 1)

    def test_ketten_und_schnitt(self):
        self.assertEqual(kg.ketten([[(0, 0), (1, 0)], [(1, 0), (2, 0)]]), [[(0, 0), (1, 0), (2, 0)]])
        linie = [(-20, 5), (-10, 5), (5, 5), (20, 5), (30, 5)]
        self.assertEqual(kg.schneide(linie, 0, 0, 10, 10), [[(-10, 5), (5, 5), (20, 5)]])
        self.assertEqual(kg.schneide(linie, 0, 50, 10, 60), [])


    def test_namen_nur_mit_platz_und_nie_auf_dem_kopf(self):
        def way(name, art, punkte):
            return {"tags": {"highway": art, "name": name}, "geometry": [{"lat": kg.NORD - y / kg.MASS, "lon": kg.WEST + x / (kg.KX * kg.MASS)} for x, y in punkte]}
        roh = {"klein": {"elements": [way("Kurze Gasse", "residential", [(100, 100), (102, 100)]), way("Am Bogen", "residential", [(300, 300), (301, 300), (301, 301), (300, 301)])]},
               "strassen": {"elements": [way("Lange Straße", "secondary", [(300, 100), (200, 200)])]}}
        n = kg.strassennamen(roh, [])
        self.assertEqual([(x[0], x[4]) for x in n if x[0] == "Lange Straße"][0], ("Lange Straße", 2))
        self.assertTrue(all(-90 < x[3] <= 90 for x in n))
        self.assertGreaterEqual(min([x[4] for x in n if x[0] == "Kurze Gasse"] or [99]), 13)  # 28 m lang: erst nah
        self.assertFalse([x for x in n if x[0] == "Am Bogen"])  # nirgends gerade genug

    def test_platz(self):
        p = kg.Platz(10)
        p.belege(p.kreise(0, 0, 0, 100))
        self.assertFalse(p.frei(p.kreise(5, 0.5, 0, 100)))
        self.assertTrue(p.frei(p.kreise(0, 3, 0, 100)))


class Dateien(unittest.TestCase):
    def test_angaben_passen_zum_skript_und_zu_den_kacheln(self):
        with open(os.path.join(ORDNER, "karte.json"), encoding="utf-8") as fh:
            k = json.load(fh)
        self.assertEqual((k["west"], k["nord"], k["breite"], k["hoehe"], k["kachel"]), (kg.WEST, kg.NORD, kg.BREITE, kg.HOEHE, kg.KACHEL))
        self.assertIn("OpenStreetMap", k["quelle"])
        self.assertEqual({f"k-{x}-{y}.svg" for x, y in k["kacheln"]} | {"grund.svg", "strassen.svg", "karte.json", "namen.json"}, set(os.listdir(ORDNER)))

    def test_bilder_laden_nichts_nach_und_nennen_die_quelle(self):
        for name in os.listdir(ORDNER):
            if name.endswith(".svg"):
                with open(os.path.join(ORDNER, name), encoding="utf-8") as fh:
                    s = fh.read()
                self.assertIn("OpenStreetMap-Mitwirkende, ODbL", s, name)
                self.assertIsNone(re.search(r"<script|href=\"(?!#p\d)|url\(|@import", s), name)
        self.assertLess(os.path.getsize(os.path.join(ORDNER, "grund.svg")) + os.path.getsize(os.path.join(ORDNER, "strassen.svg")), 130000)

    def test_strassennamen(self):
        with open(os.path.join(ORDNER, "namen.json"), encoding="utf-8") as fh:
            d = json.load(fh)
        self.assertIn("OpenStreetMap", d["quelle"])
        self.assertEqual({q[0] for q in d["l"]}, set(range(len(d["n"]))))
        self.assertTrue(all(0 < q[1] < kg.BREITE and 0 < q[2] < kg.HOEHE and q[4] in kg.MASSSTAEBE for q in d["l"]))
        for name in ("Martinstraße", "Bonner Straße", "Villestraße", "Görresstraße"):
            self.assertIn(name, d["n"])


if __name__ == "__main__":
    unittest.main()
