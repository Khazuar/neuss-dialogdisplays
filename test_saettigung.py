# SPDX-License-Identifier: MIT
"""Tests für saettigung.py (nicht erfasste Fahrzeuge bei dichtem Verkehr). Ablauf: python3 -m unittest test_saettigung"""
import csv
import datetime as dt
import os
import random
import re
import tempfile
import unittest

import daten_bauen
import saettigung as sg
import seiten_bauen as s
import strassenseite as st
from test_strassenseite import eintrag

np = sg.np
WERTE = {"blindzeit_s": 7.4, "verpasst_prozent": 27.9, "spitzenstunde": 16, "messungen_spitzenstunde": 156.6, "verpasst_spitzenstunde_prozent": 31.2, "stunden": 900}


def ankuenfte(je_stunde, stunden, start=0, seed=1):
    """Zufällige Ankunftszeiten (Sekunden) mit im Mittel je_stunde Fahrzeugen."""
    r, t, out = random.Random(seed), float(start), []
    while True:
        t += r.expovariate(je_stunde / 3600.0)
        if t >= start + stunden * 3600:
            return out
        out.append(t)


def mit_sperre(zeiten, sperre):
    out, frei = [], -1e9
    for t in zeiten:
        if t >= frei:
            out.append(t)
            frei = t + sperre
    return out


@unittest.skipIf(np is None, "numpy fehlt")
class Schaetzung(unittest.TestCase):
    def test_findet_bekannte_sperre_und_verlust(self):
        for je_stunde, sperre in ((60, 5), (150, 5), (200, 8)):
            alle = ankuenfte(je_stunde, 1200)
            da = np.floor(np.array(mit_sperre(alle, sperre))).astype(np.int64)
            T = sg.blindzeit(da)
            self.assertAlmostEqual(T, sperre, delta=1.2)
            wahr = 100 * (1 - len(da) / len(alle))
            self.assertAlmostEqual(sg.verpasst(np.unique(da // 3600, return_counts=True)[1], T), wahr, delta=4)

    def test_ohne_sperre_fehlt_nichts(self):
        self.assertLess(sg.blindzeit(np.floor(np.array(ankuenfte(100, 1200))).astype(np.int64)), 0.5)

    def test_gruppen_verkleinern_die_blindzeit_nicht(self):
        r = random.Random(2)
        t = sorted(x for a in ankuenfte(60, 1200) for x in ([a, a + 7] if r.random() < 0.5 else [a]))
        T = sg.blindzeit(np.floor(np.array(mit_sperre(t, 5))).astype(np.int64))
        self.assertGreater(T, 3.5)

    def test_zu_wenige_messungen(self):
        self.assertIsNone(sg.blindzeit(np.arange(0, 100000, 1000)))
        self.assertIsNone(sg.blindzeit(np.zeros(0, dtype=np.int64)))

    def test_rechnen_nur_volle_trockene_stunden_je_richtung(self):
        """Montag 1. Januar 2024 ist Feiertag; die Spitzenstunde kommt aus Werktagen, Regenstunden und unvollständige Stunden zählen nicht."""
        null = dt.datetime(2020, 1, 1)
        zeilen, fahrten = [], []
        for tag in range(1, 57):
            d = dt.date(2024, 1, 1) + dt.timedelta(days=tag - 1)
            for h in range(24):
                nass, halb = h == 3, h == 4
                n = 400 if d.weekday() == 6 or nass or halb else 180 if h == 16 else 60  # sonntags, bei Regen und in halben Stunden am meisten
                a = (dt.datetime(d.year, d.month, d.day, h) - null).total_seconds()
                fahrten += ankuenfte(n, 1, a, seed=tag * 24 + h)
                zeilen.append([d.isoformat(), h, 1, 1, 0 if halb else 1, 0, [], 0 if nass else 63, []])
        arr = np.array([(int(t), 30, 0, 1) for t in mit_sperre(fahrten, 5)], dtype=float)
        e = {"id": "e-1", "geraet": "G", "von_zeit": "2024-01-01T00:00:00", "bis_zeit": "2024-02-26T00:00:00"}
        erg = sg.rechnen([e, dict(e, id="e-2", geraet="fehlt")], {"G": (arr,)}, {"kommend": {"e-1": zeilen}, "gehend": {}}, null)
        self.assertEqual(list(erg), ["e-1"])
        self.assertEqual(list(erg["e-1"]), ["kommend"])
        x = erg["e-1"]["kommend"]
        self.assertEqual((x["spitzenstunde"], x["stunden"]), (16, 56 * 22))
        self.assertAlmostEqual(x["blindzeit_s"], 5, delta=1.2)
        self.assertAlmostEqual(x["verpasst_spitzenstunde_prozent"], 20, delta=4)  # 180 je Stunde, 5 s: 180 * 5 / (3600 + 180 * 5)


class Seite(unittest.TestCase):
    def test_grenze(self):
        for p, ja in ((24.4, False), (24.6, True), (31.0, True)):
            self.assertEqual(sg.gesaettigt({"verpasst_spitzenstunde_prozent": p}), ja)
        self.assertFalse(sg.gesaettigt(None))

    def test_text(self):
        t = sg.text(WERTE)
        self.assertIn("werktags 16 bis 17 Uhr, im Mittel 157 Messungen", t)
        self.assertIn("fehlen nach unserer Schätzung mindestens etwa 30 % der Fahrzeuge, im Ganzen mindestens etwa 30 %", t)
        self.assertIn("im Ganzen mindestens etwa 1 %", sg.text(dict(WERTE, verpasst_prozent=1.0)))

    def ansicht(self, **satt):
        x = st.messung(eintrag())
        x.update(saettigung=satt, gehend=st.messung(eintrag()), gehend_text="<p>Gegenverkehr</p>", vergleich={})
        return st.ansicht(x)

    def test_hinweis(self):
        self.assertNotIn(sg.TITEL, self.ansicht())
        self.assertNotIn(sg.TITEL, self.ansicht(kommend=dict(WERTE, verpasst_spitzenstunde_prozent=20.0)))
        h = self.ansicht(kommend=WERTE)
        self.assertIn(f"<details class=\"notice\"><summary>{sg.TITEL}</summary>", h)
        self.assertNotIn("(Gegenverkehr)</summary>", h)
        h = self.ansicht(gehend=WERTE)  # der Hinweis zum Gegenverkehr erscheint erst mit dieser Richtung (site/seite.js)
        self.assertEqual(re.findall(r"<details class=\"notice\"([^>]*)><summary>" + sg.TITEL + r"([^<]*)<", h), [(" data-gegenverkehr hidden", " (Gegenverkehr)")])

    def test_datenqualitaet_und_datei(self):
        alt, s.saettigung_eintraege = s.saettigung_eintraege, lambda *a: {"e-1": {"kommend": dict(WERTE, verpasst_spitzenstunde_prozent=8.0)}}
        try:
            self.assertIn("Nicht erfasste Fahrzeuge", s.saettigung_teil(eintrag()))  # auch ohne Hinweis
            self.assertEqual(s.saettigung_teil(eintrag("a-2")), "")
            self.assertEqual(s.saettigung_teil(eintrag(einsatz_eintrag={"id": "e-1"})), "")  # Datei, die nur ein Teil der Auswertung ist
        finally:
            s.saettigung_eintraege = alt
        with tempfile.TemporaryDirectory() as d:
            pfad = os.path.join(d, "saettigung.json")
            self.assertEqual(sg.lesen(pfad), {})
            sg.schreiben(pfad, {"e-1": {"gehend": WERTE, "kommend": WERTE}})
            self.assertEqual(daten_bauen.saettigung_schreiben(d, sg.lesen(pfad)), 2)
            with open(os.path.join(d, "saettigung.csv"), encoding="utf-8") as fh:
                z = list(csv.DictReader(fh))
        self.assertEqual([(x["eigen_id"], x["richtung"], x["spitzenstunde"]) for x in z], [("e-1", "kommend", "16"), ("e-1", "gehend", "16")])


if __name__ == "__main__":
    unittest.main()
