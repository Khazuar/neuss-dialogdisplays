# SPDX-License-Identifier: MIT
"""Tests fuer tools/ort_hausnummer.py, ohne Netz."""
import os
import sys
import unittest

HIER = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HIER)
sys.path.insert(0, os.path.join(HIER, "tools"))
import ort_hausnummer as O  # noqa: E402
import standorte as s  # noqa: E402


def haus(nr, ost, nord):
    return s.Adresse("00001", "Teststraße", nr, "", float(ost), float(nord))


class OrtHausnummer(unittest.TestCase):
    adr = [haus(i, 1000 + (0 if i % 2 else 20), 10 * i) for i in range(1, 41)]

    def test_naechstes_haus_und_gleich_nahe(self):
        h = O.naechste_haeuser([(1010.0, 345.0)], self.adr)
        self.assertEqual(h[0][1].nr, 34)
        self.assertEqual(sorted(x[1].nr for x in h), [33, 34, 35, 36])
        self.assertTrue(all(x[0] <= h[0][0] + O.GLEICH_M for x in h))

    def test_hinweis_mit_bereich_und_quelle_osm(self):
        h = O.hinweis("Teststraße", "Kita Test", O.naechste_haeuser([(1010.0, 345.0)], self.adr), text="Höhe Kita")
        self.assertEqual((h["art"], h["nr"], h["bis"], h["rolle"], h["text"]), ("adresse", "33", "36", "hoehe", "Höhe Kita"))
        self.assertIn("(OpenStreetMap)", h["ort"])
        self.assertNotIn("breite", h)  # keine Koordinaten aus OpenStreetMap im Hinweis

    def test_hinweis_wird_von_standorte_bewertet(self):
        v = s.Verzeichnis(self.adr)
        h = dict(O.hinweis("Teststraße", "Kita Test", O.naechste_haeuser([(1010.0, 345.0)], self.adr)), stufe="vorschlag",
                 quelle={"typ": "ris"})
        e, grund = s.bewerte_adresse(h, v)
        self.assertIsNone(grund)
        self.assertAlmostEqual(e["nord"], 345, delta=10)

    def test_lage_von_knoten_und_weg(self):
        self.assertEqual(O.lage({"type": "node", "lat": 51.1, "lon": 6.7}), [(51.1, 6.7)])
        self.assertEqual(O.lage({"type": "way", "geometry": [{"lat": 51.2, "lon": 6.6}, {"lat": 51.3, "lon": 6.5}]}),
                         [(51.2, 6.6), (51.3, 6.5)])
        self.assertEqual(O.lage({"type": "relation"}), [])

    def test_flaeche_zaehlt_mit_dem_rand(self):
        # Gelaende weit oestlich, ein Eckpunkt an der Strasse bei Nr. 20: der Rand entscheidet, nicht die Mitte
        h = O.naechste_haeuser([(1400.0, 100.0), (1025.0, 200.0), (1400.0, 300.0)], self.adr)
        self.assertEqual(h[0][1].nr, 20)

    def test_filter(self):
        self.assertEqual(O.filter_text(["Kita"], ["amenity=school", "traffic_sign"]),
                         ['["name"~"Kita",i]', '["amenity"="school"]', '["traffic_sign"]'])


if __name__ == "__main__":
    unittest.main()
