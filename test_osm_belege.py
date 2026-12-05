# SPDX-License-Identifier: MIT
"""Tests fuer tools/osm_belege.py (Version zur Messzeit, Aenderungen) und den Abgleich von belege/osm.json mit den Standorthinweisen."""
import datetime as dt
import json
import os
import sys
import unittest

HIER = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HIER, "tools"))
import osm_belege as O  # noqa: E402


def version(v, zeit, **tags):
    return {"type": "way", "id": 1, "version": v, "timestamp": zeit, "tags": tags, "nodes": [1, 2]}


class Versionen(unittest.TestCase):
    gesch = [version(1, "2020-01-01T00:00:00Z", highway="residential"),
             version(2, "2024-06-01T00:00:00Z", highway="residential", surface="asphalt"),
             version(3, "2025-03-01T00:00:00Z", highway="residential", oneway="yes")]

    def test_version_zur_messung_und_aenderungen(self):
        e = {"messzeit": ["2024-05-01", "2024-07-01"], "elemente": [{"typ": "way", "id": 1}]}
        x = O.pruefen_eintrag(e, holen=lambda t, i: self.gesch)[0]
        self.assertEqual((x["version_zur_messung"], x["version_aktuell"]), (2, 3))
        self.assertEqual(x["ergaenzt"], {"oneway": [None, "yes"]})  # Einbahnregel erst nach der Messung erfasst
        self.assertNotIn("geaendert", x)
        self.assertNotIn("waehrend_messung", x)  # nur die Oberflaeche hat sich waehrend der Messung geaendert

    def test_schreibweisen_und_aenderung(self):
        alt = version(1, "2020-01-01T00:00:00Z", highway="residential", oneway="yes", cycleway="opposite", maxspeed="50")
        neu = version(2, "2025-01-01T00:00:00Z", highway="residential", oneway="yes", **{"oneway:bicycle": "no", "cycleway:both": "no"}, maxspeed="30")
        self.assertEqual(O.unterschiede(alt, neu), ({"maxspeed": ["50", "30"]}, {}))

    def test_vor_dem_element(self):
        self.assertIsNone(O.zur_zeit(self.gesch, dt.datetime(2019, 1, 1, tzinfo=dt.timezone.utc)))


class Belege(unittest.TestCase):
    def test_verweise_und_eintraege_passen(self):
        with open(os.path.join(HIER, "belege", "osm.json"), encoding="utf-8") as fh:
            osm = json.load(fh)
        with open(os.path.join(HIER, "belege", "standort-hinweise.json"), encoding="utf-8") as fh:
            hinweise = json.load(fh)["hinweise"]
        ids = [e["id"] for e in osm["eintraege"]]
        self.assertEqual(len(ids), len(set(ids)))
        for e in osm["eintraege"]:
            self.assertTrue(e["text"] and e["stand"] and len(e["messzeit"]) == 2, e["id"])
            self.assertIn(e["standort"], hinweise, e["id"])
        verweise = [h["osm"] for liste in hinweise.values() for h in liste if h.get("osm")]
        self.assertEqual(sorted(verweise), sorted(ids))
        # keine Angabe aus OpenStreetMap mehr in den CC0-Belegen
        for liste in hinweise.values():
            for h in liste:
                self.assertNotEqual((h.get("quelle") or {}).get("typ"), "osm", h)


if __name__ == "__main__":
    unittest.main()
