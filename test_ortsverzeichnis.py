# SPDX-License-Identifier: MIT
"""Tests für ortsverzeichnis.py. Ablauf: python3 -m unittest test_ortsverzeichnis"""
import unittest

import ortsverzeichnis as ov


class Flaechen(unittest.TestCase):
    def test_loch_zaehlt_nicht(self):
        aussen, loch = [[0, 0], [10, 0], [10, 10], [0, 10]], [[4, 4], [6, 4], [6, 6], [4, 6]]
        g = ov.Gebiete([("A", [aussen, loch])])
        self.assertEqual([g.von(p) for p in ((1, 1), (5, 5), (11, 5))], ["A", None, None])

    def test_kleine_anteile_fallen_weg(self):
        g = ov.Gebiete([("A", [[[0, 0], [10, 0], [10, 10], [0, 10]]]), ("B", [[[10, 0], [20, 0], [20, 10], [10, 10]]])])
        self.assertEqual(g.anteile([(1, 1)] * 95 + [(11, 1)] * 5), ["A"])
        self.assertEqual(g.anteile([(1, 1)] * 5 + [(11, 1)] * 95), ["B"])
        self.assertEqual(g.anteile([(1, 1)] * 50 + [(11, 1)] * 50), ["A", "B"])


class Neuss(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.v = ov.Verzeichnis()

    def test_acht_bezirke_decken_alle_adressen(self):
        self.assertEqual([b["nr"] for b in self.v.bezirke], ["I", "II", "III", "IV", "V", "VI", "VII", "VIII"])
        ohne = [s for s, d in self.v.strassen.items() if not d["bezirke"] or not d["teile"]]
        self.assertEqual(ohne, [])

    def test_stadtteile_im_richtigen_bezirk(self):
        je = self.v.teile_je_bezirk()
        for teil, nr in (("Innenstadt", "I"), ("Weißenberg", "II"), ("Weckhoven", "III"), ("Holzheim", "IV"), ("Norf", "V"), ("Erfttal", "VI"), ("Uedesheim", "VII"), ("Rosellen", "VIII")):
            self.assertEqual([k for k, t in je.items() if teil in t], [nr], teil)

    def test_verzeichnis(self):
        def m(seite, name, breite, laenge):
            return {"seite": seite, "name": name, "breite": breite, "laenge": laenge}
        d = ov.bauen({"messungen": [m("muehlenstrasse", "Mühlenstraße (Richtung Windmühlengasse)", 51.1985, 6.6915), m("x", "Ohne Lage", None, None)]}, self.v)
        strassen = {s[0]: s for s in d["strassen"]}
        self.assertNotIn("Mühlenstraße", strassen)  # dort ist gemessen worden
        self.assertEqual(strassen["Oberstraße"][1:3], [["Innenstadt"], ["I"]])
        self.assertEqual(d["seiten"][strassen["Oberstraße"][3][0][0]], "muehlenstrasse")
        orte = {o[0]: o for o in d["orte"]}
        self.assertEqual((orte["Innenstadt"][3], orte["Norf"][3]), (1, 0))
        self.assertEqual((orte["Innenstadt"][4], len(orte["Norf"][4])), ([], 1))  # die nächste Messstelle nur, wo keine ist


if __name__ == "__main__":
    unittest.main()
