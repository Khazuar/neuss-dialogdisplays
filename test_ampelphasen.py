# SPDX-License-Identifier: MIT
"""Tests fuer ampelphasen.py (Zeitscheiben nach dem Ampeltakt) mit erzeugten Fahrzeugen."""
import datetime as dt
import unittest

import ampelphasen as P

np = P.np


@unittest.skipIf(np is None, "numpy fehlt")
class Scheiben(unittest.TestCase):
    def setUp(self):
        tag = dt.datetime(2024, 3, 4)  # Montag
        self.takt = {"umlauf_s": 85, "stunden": [{"tagestyp": "werktags", "stunde": 8}],
                     "tage": {"2024-03-04": 10.0}, "fenster": {"kommend": {"von_s": 80, "bis_s": 25, "laenge_s": 30}, "gehend": None}}
        m = P.A.sekunden(tag)
        # Phase = Sekunde des Tages - 10 (mod 85); 8 Uhr = 28800 s, 28800 mod 85 = 70
        self.s = np.array([m + 8 * 3600 + x for x in (30.0, 5.0, 60.0)] + [m + 9 * 3600 + 5.0])
        self.v = np.array([40.0, 45.0, 20.0, 30.0])

    def test_scheibe_je_fahrzeug(self):
        sc, ant = P.scheiben_je_fahrzeug(self.s, [self.takt], "kommend")
        self.assertEqual(list(ant), [(dt.date(2024, 3, 4), 8)])
        self.assertAlmostEqual(ant[(dt.date(2024, 3, 4), 8)]["rot"], 55 / 85)
        self.assertAlmostEqual(ant[(dt.date(2024, 3, 4), 8)]["kern"], 15 / 85)  # 30 s Grün ohne 10 s vorn und 5 s hinten
        # Phasen: 70+30-10=90->5 (10 s nach Grünbeginn: ohne Ränder), 65 (rot), 120->35 (rot), 9 Uhr: keine Programmstunde
        self.assertEqual(list(sc), ["gruen_kern", "rot", "rot", None])
        self.assertEqual(list(P.scheiben_je_fahrzeug(self.s, [self.takt], "gehend")[0]), [None] * 4)

    def test_zellen_mit_trocken_und_abschnitten(self):
        sc, _ = P.scheiben_je_fahrzeug(self.s, [self.takt], "kommend")
        d = dt.date(2024, 3, 4)
        stunden = {1: {(d, 8): 63, (d, 9): 63}}  # Bitmasken: alle Fenster ohne Regen
        x = P.seite_aus_scheiben(self.s, self.v, sc, stunden)
        g = x["ganz"]
        self.assertEqual(g["takt"]["tage"], {"0|8": 1})  # 9 Uhr ist keine Programmstunde
        self.assertEqual(g["gruen"]["z"], {"0|8": [40, 1]})
        self.assertEqual(g["kern"]["z"], {"0|8": [40, 1]})
        self.assertEqual(g["rot"]["z"], {"0|8": [20, 1, 45, 1]})
        self.assertEqual(g["takt"]["z"], {"0|8": [20, 1, 40, 1, 45, 1]})
        self.assertEqual(g["kern"]["trocken"]["z"], {"0|8": [40, 1]})
        self.assertNotIn(1, x)  # nur ein Abschnitt
        daten = {"z": {}, "abschnitte": [{"nr": 1}]}
        P.einfuegen(daten, x)
        self.assertEqual(sorted(daten["ampel"]), ["gruen", "kern", "rot", "takt"])

    def test_rauschboden_anteilig(self):
        """Das Aggregat hat in der Stunde zwei 45er weniger als der Strom: Rauschboden 2 bei 45 km/h, je Scheibe nach Anteil am Umlauf."""
        d = dt.date(2024, 3, 4)
        s = np.concatenate([self.s[:3]] + [self.s[1:2]] * 3)  # vier Fahrzeuge mit 45 km/h außerhalb der Grünphase
        v = np.array([40.0, 45.0, 20.0, 45.0, 45.0, 45.0])
        sc, ant = P.scheiben_je_fahrzeug(s, [self.takt], "kommend")
        rausch = P.rauschen_je_stunde(s, v, [["2024-03-04", 8, 1, 1, 1, 0, [20, 1, 40, 1, 45, 2]]])
        self.assertEqual(rausch, {(d, 8): {45: 2}})
        g = P.seite_aus_scheiben(s, v, sc, {1: {(d, 8): 63}}, ant, rausch)["ganz"]
        self.assertEqual(g["rot"]["z"], {"0|8": [20, 1, 45, 3]})  # 2 * 55/85 = 1,3 -> 1 abgezogen
        self.assertEqual(g["rot"]["r"], {"0|8": [45, 1]})
        self.assertEqual(g["takt"]["r"], {"0|8": [45, 2]})
        self.assertEqual(g["gruen"]["r"], {})  # dort fährt kein 45er: nichts abzuziehen
        self.assertEqual(g["takt"]["tage"], {"0|8": 1.0})
        self.assertEqual(g["rot"]["tage"], {"0|8": round(55 / 85, 3)})  # Stunden je Phase: Anteil am Umlauf
        self.assertEqual(g["kern"]["tage"], {"0|8": round(15 / 85, 3)})

    def test_ampel_in_der_naehe(self):
        u = {"standorte": [{"standort": "a", "kreuzungen": [{"ampel": []}, {"ampel": [1]}]}, {"standort": "b", "kreuzungen": [{"ampel": [], "ampel_quer": [2]}]},
                           {"standort": "c", "lage_zu_ungenau": True}]}
        self.assertEqual(P.ampel_in_der_naehe(u), {"a"})


if __name__ == "__main__":
    unittest.main()
