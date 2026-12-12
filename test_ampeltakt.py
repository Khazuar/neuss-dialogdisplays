# SPDX-License-Identifier: MIT
"""Tests fuer tools/verhalten/ampeltakt.py (Ampeltakt, Gang der Geraeteuhr, Spruenge an Dateigrenzen) mit erzeugten Fahrzeugen."""
import datetime as dt
import io
import os
import sys
import tempfile
import unittest
from unittest import mock

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "tools", "verhalten"))
import ampeltakt as A  # noqa: E402

np = A.np
START = dt.datetime(2024, 3, 4)  # ein Montag


def fahrzeuge(tage, umlauf=85, gang=0.0, gestellt=0, datei=0, phase=10.0, fehler0=0.0, rng=None, stunden=range(7, 19)):
    """Pulks (schnell, kommend) zu Beginn jeder Grünphase in echter Ortszeit, gesehen von einer Uhr mit Gang (s/Tag), die am Tag
    'gestellt' (Tage seit START) mit Fehler fehler0 gestellt wurde. Dazu Zufallsverkehr in beiden Richtungen."""
    rng = rng or np.random.RandomState(1)
    zeilen = []
    for t in tage:
        tag = START + dt.timedelta(days=t)
        if tag.weekday() >= 5:
            continue
        mitternacht = A.sekunden(tag)
        fehler = fehler0 + gang * (t - gestellt)
        for h in stunden:
            k0 = int(np.ceil((h * 3600 - phase) / umlauf))
            for k in range(k0, int((h + 1) * 3600 // umlauf)):
                for i in range(3):
                    echt = phase + k * umlauf + 6 * i + rng.rand()
                    zeilen.append((mitternacht + echt + fehler, rng.randint(35, 50), datei, 1))
            for s in rng.rand(60) * 3600:
                zeilen.append((mitternacht + h * 3600 + s + fehler, rng.randint(20, 50), datei, int(rng.rand() < 0.5)))
    return zeilen


def array(zeilen):
    b = np.array(zeilen, dtype=float)
    return b[np.argsort(b[:, 0], kind="stable")]


@unittest.skipIf(np is None, "numpy fehlt")
class Takt(unittest.TestCase):
    def test_programm_findet_den_umlauf(self):
        b = array(fahrzeuge(range(14)))
        haupt = A.hauptumlauf(A.programme(b))
        self.assertIsNotNone(haupt)
        self.assertEqual(haupt[0], 85)
        self.assertEqual(haupt[1], "kommend")
        self.assertIn(("werktags", 8), haupt[2])

    def test_zufall_hat_keinen_takt(self):
        rng = np.random.RandomState(5)
        z = []
        for t in range(14):
            tag = START + dt.timedelta(days=t)
            for s in rng.rand(3000) * 12 * 3600:
                z.append((A.sekunden(tag) + 7 * 3600 + s, rng.randint(20, 50), 0, 1))
        self.assertIsNone(A.hauptumlauf(A.programme(array(z))))

    def test_gang_wird_gefunden(self):
        b = array(fahrzeuge(range(30), gang=-1.7))
        tag, sod, _h, _w = A.zerlegen(b[:, 0])
        m = b[:, 3] == 1
        gg = A.gang(sod[m], tag[m], 85)
        self.assertAlmostEqual(gg["gang_s_je_tag"], -1.7, delta=0.1)
        self.assertLess(gg["streuung_s"], 3)

    def test_sprung_nach_stellen(self):
        """Alte Uhr seit Tag 0 mit -2 s/Tag; an Tag 40 ausgelesen und richtig gestellt: Sprung = aufgelaufener Fehler mod Umlauf."""
        alt = array(fahrzeuge(range(0, 40), gang=-2.0, gestellt=0, datei=0, rng=np.random.RandomState(2)))
        neu = array(fahrzeuge(range(40, 70), gang=-2.0, gestellt=40, datei=1, rng=np.random.RandomState(3)))
        b = np.concatenate([alt, neu])
        b = b[np.argsort(b[:, 0], kind="stable")]
        start = {0: float(alt[0, 0]) - 7 * 3600, 1: A.sekunden(START + dt.timedelta(days=40))}
        x = A.abschnitt_auswerten(b, ["a/alt.dsd", "a/neu.dsd"], start)
        self.assertEqual(x["umlauf_s"], 85)
        self.assertEqual(len(x["grenzen"]), 1)
        g = x["grenzen"][0]
        self.assertLess(abs(g["abweichung_s"]), 3)
        self.assertAlmostEqual(g["erwartet_s"], A.wickeln(80, 85), delta=1)  # 40 Tage * 2 s = 80 s, mod 85 = -5

    def test_grenze_nach_zeit_nicht_nach_dateinummer(self):
        """Die ältere Datei hat den höheren Index (Ordnerliste): Die Grenze liegt trotzdem am Beginn der jüngeren."""
        alt = array(fahrzeuge(range(0, 40), gang=-2.0, datei=1, rng=np.random.RandomState(2)))
        neu = array(fahrzeuge(range(40, 70), gang=-2.0, gestellt=40, datei=0, rng=np.random.RandomState(3)))
        b = np.concatenate([alt, neu])
        b = b[np.argsort(b[:, 0], kind="stable")]
        start = {1: float(alt[0, 0]) - 7 * 3600, 0: A.sekunden(START + dt.timedelta(days=40))}
        g = A.abschnitt_auswerten(b, ["a/neu.dsd", "a/alt.dsd"], start)["grenzen"][0]
        self.assertEqual(g["alte_datei"], "a/alt.dsd")
        self.assertLess(abs(g["abweichung_s"]), 3)

    def test_falsch_gestellte_uhr_weicht_ab(self):
        alt = array(fahrzeuge(range(0, 40), gang=-2.0, datei=0, rng=np.random.RandomState(2)))
        neu = array(fahrzeuge(range(40, 70), gang=-2.0, gestellt=40, datei=1, fehler0=20.0, rng=np.random.RandomState(3)))
        b = np.concatenate([alt, neu])
        b = b[np.argsort(b[:, 0], kind="stable")]
        start = {0: float(alt[0, 0]) - 7 * 3600, 1: A.sekunden(START + dt.timedelta(days=40))}
        g = A.abschnitt_auswerten(b, ["a/alt.dsd", "a/neu.dsd"], start)["grenzen"][0]
        self.assertAlmostEqual(g["abweichung_s"], 20, delta=3)

    def test_takte_mit_phase_je_tag_und_zeitfenster(self):
        """Uhr mit Gang: die Phase je Tag folgt ihm; das Zeitfenster der schnellen Fahrzeuge liegt um die Pulkmitte (Phase 0)."""
        b = array(fahrzeuge(range(21), gang=-2.0, rng=np.random.RandomState(4)))
        x = A.takte(b, A.programme(b), 50)
        self.assertEqual([t["umlauf_s"] for t in x], [85])
        t = x[0]
        tage = sorted(t["tage"].items())
        self.assertGreaterEqual(len(tage), 14)
        d0 = dt.date.fromisoformat(tage[0][0])
        for d, p in tage:  # phase = 10 + 6 (Pulkmitte) - 2 s je Tag
            erwartet = (10 + 6.5 - 2.0 * (dt.date.fromisoformat(d) - START.date()).days) % 85
            self.assertLess(abs(A.wickeln(p - erwartet, 85)), 2.5, d)
        f = t["fenster"]["kommend"]
        self.assertIsNotNone(f)
        self.assertLess(f["laenge_s"], 40)
        self.assertLess(abs(A.wickeln(f["von_s"] + f["laenge_s"] / 2, 85)), 8)  # Fenster um die Pulkmitte
        self.assertEqual(len(t["profil"]["kommend"]), 17)  # 85 s in 5-s-Klassen
        self.assertEqual(t["profil_null_s"]["kommend"], f["von_s"])  # Klassen ab dem Fensterbeginn
        self.assertEqual(t["profil_null_s"]["gehend"], f["von_s"])   # gehend ohne Fenster: das der Bezugsrichtung
        erste = sum(t["profil"]["kommend"][0][b] for b in range(5, 10))  # schnell, erste Klasse: im Fenster
        self.assertGreater(erste, sum(t["profil"]["kommend"][-1][b] for b in range(5, 10)))
        self.assertIsNone(t["fenster"]["gehend"])  # gehend nur Zufallsverkehr
        self.assertLess(t["takt_z"]["gehend"], A.MIN_RICHTUNG_Z)
        self.assertGreater(t["takt_z"]["kommend"], 5)
        self.assertNotIn("versatz_gehend_s", t)

    def test_versatz_beider_richtungen(self):
        """Gehend fährt derselbe Pulk 20 s später: beide Richtungen getaktet, Versatz +20 s."""
        rng = np.random.RandomState(7)
        z = fahrzeuge(range(21), rng=rng)
        z += [(s + 20, v, d, 0) for s, v, d, r in z if r == 1 and v >= 35]
        x = A.takte(array(z), A.programme(array(z)), 50)[0]
        self.assertIsNotNone(x["fenster"]["gehend"])
        self.assertAlmostEqual(x["versatz_gehend_s"]["median"], 20, delta=2)

    def test_scheiben(self):
        f = {"von_s": 80, "bis_s": 25, "laenge_s": 30}
        ph = np.array([80.0, 87.0, 5.0, 15.0, 19.9, 24.9, 40.0, np.nan])
        sc, kern = A.scheibe(ph, f, 85)
        self.assertEqual(list(sc), ["gruen", "gruen", "gruen", "gruen", "gruen", "gruen", "rot", None])
        self.assertEqual(list(kern), [False, False, True, True, True, False, False, False])  # 10 s vorn, 5 s hinten weg

    def test_stufenmodell(self):
        """Hohe Rate von 20 bis 60 s, niedrige sonst: das Stufenmodell findet Beginn 20 und Länge 40, ohne Schwelle."""
        rng = np.random.RandomState(3)
        tage = np.repeat(np.arange(30), 200)
        ph = np.where(rng.rand(len(tage)) < 0.8, 20 + rng.rand(len(tage)) * 40, rng.rand(len(tage)) * 85)
        f = A.zeitfenster(ph, 85, tage)
        self.assertLessEqual(abs(f["von_s"] - 20), 1)
        self.assertLessEqual(abs(f["laenge_s"] - 40), 2)
        self.assertLess(f["von_unsicher_s"], 2)
        self.assertGreater(f["kontrast"], 5)

    def test_kein_fenster_ohne_kontrast(self):
        rng = np.random.RandomState(6)
        self.assertIsNone(A.zeitfenster(rng.rand(5000) * 85, 85))

    def test_wickeln(self):
        self.assertEqual(A.wickeln(80, 85), -5)
        self.assertEqual(A.wickeln(-50, 85), 35)



@unittest.skipIf(np is None, "numpy fehlt")
class Zwischenspeicher(unittest.TestCase):
    """abschnitte_rechnen: Ergebnis je Abschnitt aus dem Zwischenspeicher, neu bei geänderten Daten, Tempolimit oder Verfahren."""

    def setUp(self):
        rng = np.random.RandomState(5)
        zufall = []
        for t in range(14):
            for s in rng.rand(2000) * 12 * 3600:
                zufall.append((A.sekunden(START + dt.timedelta(days=t)) + 7 * 3600 + s, rng.randint(20, 50), 0, 1))
        self.stroeme = {"G1": (array(fahrzeuge(range(14))), ["a/x.dsd"], {0: 0.0}),
                        "G2": (array(zufall), ["b/y.dsd"], {0: 0.0})}
        von, bis = START.isoformat(), (START + dt.timedelta(days=14)).isoformat()
        self.einsaetze = [{"id": "e-1-takt", "geraet": "G1", "limit": 50, "abschnitte": [{"nr": 1, "von": von, "bis": bis}]},
                          {"id": "e-2-ohne", "geraet": "G2", "limit": 30, "abschnitte": [{"nr": 1, "von": von, "bis": bis}]}]

    def rechnen(self, ordner, **kw):
        return A.abschnitte_rechnen(self.einsaetze, self.stroeme, ordner, ausgabe=io.StringIO(), **kw)

    def test_wiederverwenden_und_neu_rechnen(self):
        with tempfile.TemporaryDirectory() as d:
            liste, benutzt, neu, alt = self.rechnen(d)
            self.assertEqual([x["eigen_id"] for x in liste], ["e-1-takt"])
            self.assertEqual((neu, alt, len(benutzt)), (2, 0, 2))  # auch der Abschnitt ohne Takt kommt in den Zwischenspeicher
            liste2, _, neu, alt = self.rechnen(d)
            self.assertEqual((neu, alt), (0, 2))
            self.assertEqual(liste2, liste)
            self.einsaetze[0]["limit"] = 30  # anderes Tempolimit: nur dieser Abschnitt neu
            _, _, neu, alt = self.rechnen(d)
            self.assertEqual((neu, alt), (1, 1))
            a, dateien, start = self.stroeme["G2"]  # andere Fahrzeuge
            self.stroeme["G2"] = (a[1:], dateien, start)
            _, _, neu, alt = self.rechnen(d)
            self.assertEqual((neu, alt), (1, 1))
            with mock.patch.object(A, "CODE", "anderes-verfahren"):
                _, _, neu, alt = self.rechnen(d)
            self.assertEqual((neu, alt), (2, 0))

    def test_ohne_zwischenspeicher_und_auswahl(self):
        liste, benutzt, neu, alt = self.rechnen(None, nur=lambda i: i == "e-2-ohne")
        self.assertEqual((liste, benutzt, neu, alt), ([], set(), 1, 0))


if __name__ == "__main__":
    unittest.main()
