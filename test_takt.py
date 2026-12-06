# SPDX-License-Identifier: MIT
"""Tests fuer tools/verhalten/takt.py (Ampeltakt und Lage langsamer Werte zum schnellen Verkehr) mit erzeugten Fahrzeugen."""
import datetime as dt
import os
import sys
import unittest

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "tools", "verhalten"))
import takt  # noqa: E402

np = takt.np
START = dt.datetime(2024, 3, 4, 7, 0)  # ein Montag


def tage(n=10):
    """Werktage ab START (Mo-Fr), je 7-19 Uhr."""
    out, d = [], START
    while len(out) < n:
        if d.weekday() < 5:
            out.append(d)
        d += dt.timedelta(days=1)
    return out


def ampel(umlauf=90, gruen=30, je_gruen=12, rng=None):
    """Schnelle Fahrzeuge im Pulk zu Beginn jeder Grünphase (2 s Abstand), langsame in der Rotphase."""
    rng = rng or np.random.RandomState(1)
    schnell, langsam = [], []
    for tag in tage():
        for k in range(int(12 * 3600 / umlauf)):
            t0 = tag + dt.timedelta(seconds=k * umlauf)
            for i in range(je_gruen):
                schnell.append((t0 + dt.timedelta(seconds=2 * i + rng.rand()), int(rng.randint(35, 50))))
            for _ in range(2):  # einzelne Fahrzeuge außerhalb des Pulks (Abbieger, Nachzügler)
                schnell.append((t0 + dt.timedelta(seconds=rng.rand() * umlauf), int(rng.randint(35, 50))))
            for _ in range(rng.poisson(2)):
                langsam.append((t0 + dt.timedelta(seconds=gruen + 10 + rng.rand() * (umlauf - gruen - 20)), int(rng.randint(5, 15))))
    return schnell, langsam


def zufall(n_je_tag, vmin, vmax, rng):
    out = []
    for tag in tage():
        for s in rng.rand(n_je_tag) * 12 * 3600:
            out.append((tag + dt.timedelta(seconds=float(s)), int(rng.randint(vmin, vmax))))
    return out


@unittest.skipIf(np is None, "numpy fehlt")
class Takt(unittest.TestCase):
    def test_ampel_gibt_umlauf_und_kontrast(self):
        schnell, _ = ampel(umlauf=90)
        t = np.sort(takt._sekunden([z for z, _ in schnell]))
        x = takt.takt(t)
        self.assertAlmostEqual(x["umlauf_s"], 90, delta=5)
        self.assertGreater(x["kontrast"], 3)

    def test_zufall_hat_keinen_takt(self):
        rng = np.random.RandomState(2)
        t = np.sort(takt._sekunden([z for z, _ in zufall(3000, 30, 50, rng)]))
        self.assertLess(takt.takt(t)["kontrast"], 1.3)


@unittest.skipIf(np is None, "numpy fehlt")
class Naehe(unittest.TestCase):
    def test_gegenphase_meidet_den_schnellen_verkehr(self):
        schnell, langsam = ampel()
        e = takt.auswerten({"kommend": schnell + langsam}, 50)
        b = {x["von_kmh"]: x for x in e["kommend"]["baender"]}
        self.assertLess(b[5]["gleich"], 0.5)
        self.assertLess(b[10]["gleich"] + 2 * b[10]["gleich_se"], 1)
        self.assertGreater(b[40]["gleich"], 1)  # der Pulk selbst

    def test_ohne_zusammenhang_nahe_eins(self):
        rng = np.random.RandomState(3)
        e = takt.auswerten({"kommend": zufall(2000, 30, 50, rng) + zufall(300, 5, 15, rng)}, 50)
        for b in e["kommend"]["baender"]:
            if b["bis_kmh"] <= 15:
                self.assertAlmostEqual(b["gleich"], 1, delta=0.1)
                self.assertLess(abs(b["gleich"] - 1), 3 * b["gleich_se"] + 0.02)

    def test_andere_richtung(self):
        """Gehend fährt mit dem Pulk der Richtung kommend (gleiche Grünphase): Verhältnis über 1 gegen die andere Richtung."""
        schnell, _ = ampel()
        rng = np.random.RandomState(4)
        gehend = [(z + dt.timedelta(seconds=float(rng.rand() * 6)), 40) for z, _ in schnell[::3]]
        e = takt.auswerten({"kommend": schnell, "gehend": gehend}, 50)
        b = {x["von_kmh"]: x for x in e["gehend"]["baender"]}
        self.assertGreater(b[40]["andere"], 1.5)

    def test_wochenende_und_nacht_zaehlen_nicht(self):
        sa = dt.datetime(2024, 3, 9, 10)  # Samstag
        nacht = dt.datetime(2024, 3, 4, 2)
        m = takt.tagsueber([sa, nacht, dt.datetime(2024, 3, 4, 10)])
        self.assertEqual(list(m), [False, False, True])

    def test_schnell_ab(self):
        self.assertEqual(takt.schnell_ab(30), 20)
        self.assertEqual(takt.schnell_ab(50), 30)
        self.assertEqual(takt.schnell_ab(None), 20)

    def test_paare_im_fenster_beide_seiten(self):
        b = np.array([0.0, 12.0, 30.0, 88.0, 100.0, 112.0])
        self.assertEqual(list(takt.paare_im_fenster(np.array([100.0]), b, 10, 25)), [2])  # 88 und 112
        self.assertEqual(list(takt.paare_im_fenster(np.array([12.0]), b, 10, 25)), [2])   # 0 und 30 (18 s)


if __name__ == "__main__":
    unittest.main()
