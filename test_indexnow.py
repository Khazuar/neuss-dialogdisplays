# SPDX-License-Identifier: MIT
"""Tests für indexnow.py: welche Seiten als geändert gelten und was gemeldet wird (ohne Netz)."""
import json
import os
import tempfile
import unittest
from unittest import mock

import indexnow
import rahmen

KEY = "0123456789abcdef"


class IndexNow(unittest.TestCase):
    def seite(self, ziel, name, text):
        pfad = os.path.join(ziel, *name.split("/"))
        os.makedirs(os.path.dirname(pfad), exist_ok=True)
        with open(pfad, "w", encoding="utf-8") as f:
            f.write(text)

    def test_nur_der_sichtbare_text_zaehlt(self):
        p = indexnow.pruefsumme
        a = p('<title>A</title><script src="x.js?v=1"></script><p class="a">V85 33 km/h</p>')
        self.assertEqual(a, p('<title>A</title><style>p{}</style><!-- neu --><p class="b">V85\n 33&#32;km/h</p>'))
        self.assertNotEqual(a, p("<title>A</title><p>V85 34 km/h</p>"))
        self.assertNotEqual(a, p("<title>B</title><p>V85 33 km/h</p>"))

    def test_bau_nennt_neue_geaenderte_und_entfernte_seiten(self):
        with tempfile.TemporaryDirectory() as ziel:
            for name, text in (("index.html", "Start"), ("befunde/index.html", "Befunde"), ("standorte/a.html", "A"), ("daten/x.csv", "1")):
                self.seite(ziel, name, text)
            self.seite(ziel, "sitemap.xml", "".join(f"<loc>{rahmen.BASIS}{p}</loc>" for p in ("", "befunde/", "standorte/a.html", "daten/x.csv")))
            self.assertEqual(indexnow.bauen(ziel, KEY, {}), ["", "befunde/", "standorte/a.html"])  # beim ersten Mal alle Seiten, keine CSV
            with open(os.path.join(ziel, KEY + ".txt"), encoding="utf-8") as f:
                self.assertEqual(f.read(), KEY)
            with open(os.path.join(ziel, indexnow.STAND), encoding="utf-8") as f:
                alt = json.load(f)
            self.assertEqual(indexnow.bauen(ziel, KEY, alt), [])
            self.seite(ziel, "index.html", "Start neu")
            self.assertEqual(indexnow.bauen(ziel, KEY, dict(alt, **{"standorte/weg.html": "0"})), ["", "standorte/weg.html"])

    def test_meldung(self):
        m = indexnow.meldung(["", "befunde/"], KEY)
        self.assertEqual(m["host"], rahmen.BASIS.split("/")[2])
        self.assertEqual(m["keyLocation"], f"{rahmen.BASIS}{KEY}.txt")
        self.assertEqual(m["urlList"], [rahmen.BASIS, rahmen.BASIS + "befunde/"])

    def test_schluessel(self):
        for wert, soll in (("", None), (KEY + "\n", KEY)):
            with mock.patch.dict(os.environ, INDEXNOW_KEY=wert):
                self.assertEqual(indexnow.schluessel(), soll)
        with mock.patch.dict(os.environ, INDEXNOW_KEY="../../etc/passwd"):
            self.assertRaises(SystemExit, indexnow.schluessel)


if __name__ == "__main__":
    unittest.main()
