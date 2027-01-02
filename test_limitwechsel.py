# SPDX-License-Identifier: MIT
"""Tests für limitwechsel.py (Messungen an der Grenze zweier Tempolimits). Ablauf: python3 -m unittest test_limitwechsel"""
import json
import os
import sys
import unittest

import limitwechsel as lw
import stadtzahlen as sz
import strassenseite as st
from test_stadtzahlen import messung
from test_strassenseite import eintrag

HIER = os.path.dirname(os.path.abspath(__file__))
NIEVENHEIM = "123_Nievenheimer Straße"


sys.path.insert(0, os.path.join(HIER, "tools"))
import osm_limitwechsel as ol  # noqa: E402


def ort(entfernung, unsicherheit=10, peilung=0, blick=None, ende="2026-11-19"):
    return {"standort": "A", "unsicherheit_m": unsicherheit, "stand": "2026-12-27", "blick_grad": blick, "messende": ende, "wechsel": [
        {"entfernung_m": entfernung, "peilung_grad": peilung, "limits": ["30", "50"], "quer": [], "wege": [{"zeitstempel": "2026-01-23T00:00:00Z"}]}]}


class Osm(unittest.TestCase):
    def test_reichweite(self):
        self.assertIsNotNone(lw.osm_wechsel(ort(110)))  # 110 m ±10 m
        self.assertIsNone(lw.osm_wechsel(ort(111)))
        self.assertIsNone(lw.osm_wechsel(None))
        self.assertIsNone(lw.pruefe("A", 50, {}, {}))

    def test_nur_vor_dem_display(self):
        self.assertTrue(lw.osm_wechsel(ort(50, peilung=10, blick=350))["vorne"])
        self.assertIsNone(lw.osm_wechsel(ort(50, peilung=180, blick=350)))
        self.assertIsNotNone(lw.osm_wechsel(ort(8, peilung=180, blick=350)))  # innerhalb der Unsicherheit der Lage

    def test_nach_der_messung_bearbeitet(self):
        self.assertNotIn("nach der Messung", lw.pruefe("A", None, {}, {"A": ort(23)})["text"])
        self.assertIn("nach der Messung", lw.pruefe("A", None, {}, {"A": ort(23, ende="2025-01-01")})["text"])

    def test_osm_allein_ist_nur_moeglich(self):
        self.assertEqual(lw.pruefe("A", None, {}, {"A": ort(23)})["stufe"], "moeglich")

    def test_richtung(self):
        for limit, wirkung in ((50, "zu hoch"), (30, "zu niedrig"), (40, None), (None, None)):
            p = lw.pruefe("A", limit, {}, {"A": ort(23)})
            self.assertEqual(p["wirkung"], wirkung)
            self.assertEqual(wirkung is not None and wirkung in lw.titel(p), wirkung is not None)
        self.assertEqual(lw.nebenan(["30", "verkehrsberuhigt"], 30), ("zu hoch", "verkehrsberuhigt"))
        self.assertEqual(lw.nebenan(["30", "verkehrsberuhigt"], 10), ("zu niedrig", "30"))

    def test_wechsel_aus_wegen(self):
        def weg(i, knoten, **tags):
            return {"type": "way", "id": i, "version": 1, "timestamp": "2026-01-01T00:00:00Z", "nodes": knoten, "tags": dict({"highway": "residential"}, **tags)}
        kn = [{"type": "node", "id": i, "lat": 51.0 + i * 0.0001, "lon": 6.0} for i in range(5)]
        w = [weg(1, [0, 1], name="A", maxspeed="50"), weg(2, [1, 2], name="A", maxspeed="30"), weg(3, [2, 3], name="A"),
             weg(4, [1, 4], name="B", maxspeed="10")]
        r = ol.wechsel(kn + w, (51.0, 6.0), "A")
        self.assertEqual([(x["knoten"], x["entfernung_m"], x["peilung_grad"], x["limits"], x["quer"]) for x in r], [(1, 11, 0, ["30", "50"], ["B"])])


class Belege(unittest.TestCase):
    def test_eintraege(self):
        with open(os.path.join(HIER, "belege", "metadaten.json"), encoding="utf-8") as fh:
            ordner = json.load(fh)["standorte"]
        for rel, x in lw.belege().items():
            self.assertIn(rel, ordner)
            self.assertIn(x["stufe"], ("belegt", "moeglich"))
            self.assertTrue(x["text"] and x["quelle"]["angabe"])

    def test_nievenheimer_strasse(self):
        p = lw.pruefe(NIEVENHEIM)
        self.assertEqual(p["stufe"], "belegt")
        self.assertIn("Thomas-Mann-Straße", p["text"])


class Folgen(unittest.TestCase):
    def test_nur_belegte_zaehlen_nicht_mit(self):
        for stufe, grund in (("belegt", lw.GRUND), ("moeglich", None), (None, None)):
            self.assertEqual(sz.ausschluss(dict(messung(), limitwechsel=stufe)), grund)

    def test_strassenseite(self):
        x = st.messung(eintrag(rel=NIEVENHEIM))
        self.assertEqual(len(x["bedenken"]), 1)
        h = st.ansicht(x)
        self.assertIn("Schild „Tempo 30“", h)
        self.assertNotIn("Das Limit hielten", h)
        self.assertNotIn("dem Limit", h)
        self.assertNotIn("halten Tempo", h)
        y = st.messung(eintrag(rel="23-2023_Im_Tal"))
        self.assertEqual(y["bedenken"], [])
        self.assertIn("Möglicherweise nahe an der Grenze", st.ansicht(y))


if __name__ == "__main__":
    unittest.main()
