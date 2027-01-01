# SPDX-License-Identifier: MIT
"""Tests für einhaltung.py: keine Quote, wo das Gerät erst ab dem Tempolimit aufzeichnete. Ablauf: python3 -m unittest test_einhaltung"""
import copy
import os
import sys
import unittest

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import daten_bauen  # noqa: E402
import einhaltung as eh  # noqa: E402
import seiten_bauen  # noqa: E402


def block(ab, n=500, **mehr):
    return dict({"anzahl_fahrzeuge": n, "geschwindigkeit_kmh": {"mittel": 18.0, "v85": 24, "v95": 28, "v99": 33},
                 "einhaltung": {"qualifizierte_einhaltungsquote_prozent": 20.1, "einhaltungsquote_ohne_toleranz_prozent": 4.5, "anzahl_ueber_limit_ohne_toleranz": 400},
                 "raten": {"fahrzeuge_je_stunde": 5.0, "ueber_limit_plus_toleranz_je_stunde": 4.0}, "histogramm": {"ab_kmh": ab - 1, "anzahl": [0, 2, n - 2]}}, **mehr)


def zeile(ab, limit=10, **mehr):
    return dict(block(3), tempolimit_kmh=limit, bereinigt=block(ab), teilzeitraeume={"nacht": block(ab + 3, 20)}, **mehr)


class Regel(unittest.TestCase):
    def test_grenze(self):
        self.assertEqual([eh.unbekannt(ab, 10) for ab in (None, 3, 8, 9, 10, 11)], [False, False, False, True, True, True])
        self.assertFalse(eh.unbekannt(11, None))
        self.assertEqual(eh.erfasst_ab({"ab_kmh": 5, "anzahl": [0, 0, 3]}), 7)
        self.assertIsNone(eh.erfasst_ab(None))
        self.assertIsNone(eh.erfasst_ab({"ab_kmh": 5, "anzahl": []}))

    def test_auslesung_mit_teilzeiten_und_gehend(self):
        a = eh.streiche_auslesungen({"standorte": [zeile(10, gehend=zeile(3))]})["standorte"][0]
        self.assertEqual(a["einhaltung_erst_ab_kmh"], 10)
        for b in (a, a["bereinigt"], a["teilzeitraeume"]["nacht"]):
            self.assertIsNone(b["einhaltung"]["einhaltungsquote_ohne_toleranz_prozent"])
            self.assertIsNone(b["einhaltung"]["qualifizierte_einhaltungsquote_prozent"])
        self.assertEqual(a["bereinigt"]["einhaltung"]["anzahl_ueber_limit_ohne_toleranz"], 400)  # gezählt ist gezählt
        self.assertEqual(a["gehend"]["bereinigt"]["einhaltung"]["einhaltungsquote_ohne_toleranz_prozent"], 4.5)  # die andere Richtung hat ihre eigene Grenze

    def test_sonst_bleibt_alles(self):
        vorher = {"standorte": [zeile(9, 30), zeile(3, 10), dict(zeile(10), bereinigt=block(10, 99))]}  # nachts fehlen langsame Fahrzeuge, das Gerät zeichnet sie aber auf
        self.assertEqual(eh.streiche_auslesungen(copy.deepcopy(vorher)), vorher)

    def test_abschnitte_einzeln(self):
        r = zeile(3, abschnitte={"liste": [dict(block(10), nr=1), dict(block(3), nr=2), dict(block(12, 20), nr=3)]})
        a = eh.streiche_auslesungen({"standorte": [r]})["standorte"][0]["abschnitte"]["liste"]
        self.assertEqual([x["einhaltung"]["einhaltungsquote_ohne_toleranz_prozent"] for x in a], [None, 4.5, 4.5])  # der dritte ist für ein eigenes Urteil zu klein

    def test_auswertungen(self):
        k = {"bereinigt": block(11), "teilzeitraeume": {}}
        ein = eh.streiche_auswertungen({"einsaetze": [{"limit": 10, "kennzahlen": copy.deepcopy(k)}, {"limit": 10, "kennzahlen": None}],
                                        "staedtische": [{"limit": 30, "kennzahlen": copy.deepcopy(k), "gehend": {"kennzahlen": copy.deepcopy(k)}}]})
        self.assertIsNone(ein["einsaetze"][0]["kennzahlen"]["bereinigt"]["einhaltung"]["einhaltungsquote_ohne_toleranz_prozent"])
        self.assertEqual(ein["staedtische"][0]["kennzahlen"], k)
        self.assertIsNone(eh.streiche_auswertungen(None))


class Ausgabe(unittest.TestCase):
    def test_leere_zellen_und_hinweis(self):
        r = eh.streiche_auslesungen({"standorte": [zeile(10)]})["standorte"][0]
        k = dict(zip(daten_bauen.KENNZAHLEN, daten_bauen.kennzahlen(r["bereinigt"])))
        self.assertEqual((k["einhaltungsquote_ohne_toleranz_prozent"], k["qualifiziert_prozent"], k["v85_kmh"], k["ueber_limit_plus_toleranz_je_stunde"]), (None, None, 24, 4.0))
        h = seiten_bauen.kennzahlen_tabelle(r)
        self.assertIn("erst ab 10&nbsp;km/h", h)
        self.assertNotIn("–&nbsp;%", h)
        self.assertNotIn("nicht bestimmbar", seiten_bauen.kennzahlen_tabelle(zeile(3)))


if __name__ == "__main__":
    unittest.main()
