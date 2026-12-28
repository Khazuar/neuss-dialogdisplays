# SPDX-License-Identifier: MIT
"""Tests für verkehrsfluss.py (Störungen des freien Verkehrsflusses). Ablauf: python3 -m unittest test_verkehrsfluss"""
import unittest

import stadtzahlen as sz
import startseite_bauen as sb
import strassenseite as st
import verkehrsfluss as vf
from test_stadtzahlen import messung
from test_strassenseite import eintrag


def kreuzung(m, quer="B-Straße", ampel=(), warte=(), peilung=0):
    return {"quer": [quer], "entfernung_m": m, "peilung_grad": peilung, "ampel": list(ampel), "wartepflicht": list(warte)}


def stelle(*kreuzungen, pm=10, blick=None, vorfahrt=(), ampeln=()):
    return {"A": {"strasse": "A-Straße", "unsicherheit_m": pm, "kreuzungen": list(kreuzungen), "ampeln_ohne_kreuzung": list(ampeln),
                  "blick_grad": blick, "vorfahrt": list(vorfahrt)}}


def stufe(*a, **k):
    return vf.pruefe("A", stelle(*a, **k))["stufe"]


class Stufen(unittest.TestCase):
    def test_einmuendungen_summieren_sich(self):
        self.assertEqual(stufe(), "gering")
        self.assertEqual(stufe(kreuzung(20)), "gering")  # eine kleine Einmündung allein stört wenig
        self.assertEqual(stufe(kreuzung(20), kreuzung(80)), "mehrere")
        self.assertEqual(stufe(kreuzung(80), kreuzung(90), kreuzung(101)), "gering")
        self.assertEqual(stufe(kreuzung(20, warte=["B-Straße"]), kreuzung(80)), "gering")  # dort wartet nur die Querstraße

    def test_ampel(self):
        self.assertEqual(stufe(kreuzung(110, ampel=[1])), "stark")  # 110 m ±10 m
        self.assertEqual(stufe(kreuzung(111, ampel=[1])), "gering")
        self.assertEqual(stufe(ampeln=[{"entfernung_m": 60, "peilung_grad": 0, "fussgaenger": True}]), "stark")
        p = vf.pruefe("A", stelle(kreuzung(60, ampel=[1]), kreuzung(75, ampel=[2], peilung=5), blick=350))
        self.assertEqual(p["gruende"], ["Ampel B-Straße (60 m vor dem Display, ±10 m)"])  # zwei Fahrbahnen, eine Ampel
        self.assertIn("hinter dem Display", vf.pruefe("A", stelle(kreuzung(60, ampel=[1], peilung=180), blick=350))["text"])

    def test_vorfahrt(self):
        self.assertEqual(stufe(kreuzung(60, warte=["A-Straße"])), "stark")
        self.assertEqual(stufe(kreuzung(60), vorfahrt=[{"quer": "B-Straße", "regel": "rechts_vor_links"}]), "stark")
        self.assertEqual(stufe(kreuzung(60), vorfahrt=[{"quer": "B-Straße", "regel": "stopp", "wartet": "B-Straße"}]), "gering")

    def test_unbekannt(self):
        for u in ({}, {"A": {"strasse": "A", "unsicherheit_m": 280, "lage_zu_ungenau": True}}, {"A": dict(stelle()["A"], messstrasse_gefunden=False)}):
            self.assertEqual(vf.pruefe("A", u)["stufe"], "unbekannt")

    def test_titel(self):
        def titel(*a, **k):
            return vf.pruefe("A", stelle(*a, **k))["titel"]
        t = dict(kreuzung(40), form="T")
        self.assertIsNone(titel())
        self.assertEqual(titel(t), "Direkt an einer Einmündung")
        self.assertIsNone(titel(t, pm=20))  # vielleicht weiter weg und nur eine
        self.assertEqual(titel(t, dict(t, quer=["C"])), "Direkt an mehreren Einmündungen")
        self.assertEqual(titel(t, kreuzung(30), pm=60), "In der Nähe mehrerer Kreuzungen und Einmündungen")
        self.assertEqual(titel(kreuzung(60, warte=["A-Straße"])), "Kreuzung ohne Vorfahrt in der Nähe")
        self.assertEqual(titel(kreuzung(20, "C", ampel=[1]), t, vorfahrt=[{"quer": "B-Straße", "regel": "rechts_vor_links"}]), "Direkt an einer Ampel, rechts vor links")

    def test_alle_ordner(self):
        for rel in vf.eintraege():
            self.assertIn(vf.pruefe(rel)["stufe"], vf.STUFEN)
        self.assertEqual(vf.pruefe("121_Erprather Straße")["stufe"], "stark")


ZELLEN = {"ampel": {"kern": {"z": {"1|8": [30, 170, 40, 30]}}, "takt": {"z": {"1|8": [20, 300, 30, 100], "2|8": [40, 10]}}}}


class Folgen(unittest.TestCase):
    def test_gruenphase(self):
        g = vf.gruenphase(ZELLEN, 30)
        self.assertEqual((g["n"], g["v85"], g["v85_alle"], g["einhaltung"]), (200, 30, 30, 85.0))
        self.assertIn("85,0 % (alle Phasen: 97,6 %)", vf.gruenphase_text(g))
        self.assertNotIn("%", vf.gruenphase_text(g, mit_einhaltung=False))
        self.assertIsNone(vf.gruenphase(None, 30))
        self.assertIsNone(vf.gruenphase({"ampel": {"kern": {"z": {"1|8": [30, 199]}}, "takt": ZELLEN["ampel"]["takt"]}}, 30))

    def test_strassenseite(self):
        x = st.messung(eintrag(rel="121_Erprather Straße", zellen=dict(ZELLEN, tage={"1|8": 1}, z={"1|8": [30, 5]})))
        self.assertEqual(x["bedenken"], [])  # zählt weiter mit
        h = st.ansicht(x)
        self.assertIn("Ampel Bergheimer Straße", h)
        self.assertIn("In der geschätzten Grünphase", h)
        self.assertIn("mehrere mögliche Störungen", st.ansicht(st.messung(eintrag(rel="125_Himmelgeister Straße"))))
        self.assertIn('<details class="notice"><summary>In der Nähe einer Ampel</summary>', h)  # zugeklappt
        self.assertNotIn("Verkehrsfluss", st.ansicht(st.messung(eintrag(rel="126_Neuenberger Straße"))))
        self.assertIn("<summary>Direkt an einer Einmündung</summary>", st.ansicht(st.messung(eintrag(rel="122_Lüttenglehner Straße"))))

    def test_kein_ausschluss(self):
        self.assertIsNone(sz.ausschluss(dict(messung(), verkehrsfluss="stark")))

    def test_satz_der_befunde(self):
        self.assertEqual(sb._flusssatz({}), "")
        self.assertIn(" 3 der gezählten", sb._flusssatz({"verkehrsfluss": {"stark": 3, "unbekannt": 2}}))


if __name__ == "__main__":
    unittest.main()
