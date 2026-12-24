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


class Dateien(unittest.TestCase):
    def test_angaben_passen_zum_skript_und_zu_den_kacheln(self):
        with open(os.path.join(ORDNER, "karte.json"), encoding="utf-8") as fh:
            k = json.load(fh)
        self.assertEqual((k["west"], k["nord"], k["breite"], k["hoehe"], k["kachel"]), (kg.WEST, kg.NORD, kg.BREITE, kg.HOEHE, kg.KACHEL))
        self.assertIn("OpenStreetMap", k["quelle"])
        self.assertEqual({f"k-{x}-{y}.svg" for x, y in k["kacheln"]} | {"grund.svg", "karte.json"}, set(os.listdir(ORDNER)))

    def test_bilder_laden_nichts_nach_und_nennen_die_quelle(self):
        for name in os.listdir(ORDNER):
            if name.endswith(".svg"):
                with open(os.path.join(ORDNER, name), encoding="utf-8") as fh:
                    s = fh.read()
                self.assertIn("OpenStreetMap-Mitwirkende, ODbL", s, name)
                self.assertIsNone(re.search(r"<script|href=|url\(|@import", s), name)
        self.assertLess(os.path.getsize(os.path.join(ORDNER, "grund.svg")), 130000)


if __name__ == "__main__":
    unittest.main()
