# SPDX-License-Identifier: MIT
"""Tests fuer tools/osm_kreuzungen.py: Stroeme je Richtung und Fall (docs/kreuzungen.md), ohne Netz."""
import os
import sys
import unittest

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "tools"))
import osm_kreuzungen as K  # noqa: E402


def arm(name, peil, weg, zufluss=True, abfluss=True):
    return {"name": name, "peilung_grad": peil, "weg": weg, "zufluss": zufluss, "abfluss": abfluss}


def namen(liste):
    return sorted(f'{x["strom"]}:{x["von"]}>{x["nach"]}' for x in liste)


class Stroeme(unittest.TestCase):
    # Kreuzung im Ursprung, Display 50 m suedlich; Messstrasse M nach Nord und Sued, W-Strasse nach Westen, O-Strasse nach Osten
    kreuzung = (51.0, 6.0)
    display = (51.0 - 50 / 110540, 6.0)

    def arme(self, **einbahn):
        return [arm("M", 180, 1, **einbahn.get("nah", {})), arm("M", 0, 2), arm("W-Strasse", 270, 3), arm("O-Strasse", 90, 4)]

    def test_fall1_kreuzung_im_feld(self):
        st = K.stroeme(self.arme(), "M", self.display, self.kreuzung)
        self.assertEqual(st["form"], "X")
        f1 = st["auf_die_kreuzung"]
        # Blick nach Norden: Westen ist links, Osten rechts
        self.assertEqual(namen(f1["kommend"]), sorted(["G:M>M", "L+:W-Strasse>M", "R+:O-Strasse>M", "L-:M>W-Strasse", "R-:M>O-Strasse",
                                                        "Q_LR:W-Strasse>O-Strasse", "Q_RL:O-Strasse>W-Strasse"]))
        self.assertEqual(len(f1["gehend"]), 7)
        self.assertIn("Q_LR:W-Strasse>O-Strasse", namen(f1["gehend"]))  # Querverkehr in beiden Richtungen

    def test_fall2_kreuzung_hinter_dem_display(self):
        f2 = K.stroeme(self.arme(), "M", self.display, self.kreuzung)["von_der_kreuzung_weg"]
        # Blick nach Sueden: Osten ist links, Westen rechts; kein Querverkehr
        self.assertEqual(namen(f2["kommend"]), sorted(["G:M>M", "L-:M>O-Strasse", "R-:M>W-Strasse"]))
        self.assertEqual(namen(f2["gehend"]), sorted(["G:M>M", "L+:O-Strasse>M", "R+:W-Strasse>M"]))

    def test_einbahn_streicht_paare(self):
        # N nur vom Display zur Kreuzung befahrbar: kein Abfluss in N, also in Fall 1 kommend weder G noch Einbieger
        f1 = K.stroeme(self.arme(nah={"abfluss": False}), "M", self.display, self.kreuzung)["auf_die_kreuzung"]
        self.assertEqual([x["strom"] for x in f1["kommend"] if not x["strom"].startswith("Q")], ["L-", "R-"])
        self.assertEqual(len([x for x in f1["gehend"] if x["von"] == "M" and x["strom"] != "L+" and x["strom"] != "R+"]), 3)

    def test_einmuendung(self):
        st = K.stroeme([arm("M", 180, 1), arm("M", 0, 2), arm("W-Strasse", 270, 3)], "M", self.display, self.kreuzung)
        self.assertEqual(st["form"], "T")
        self.assertFalse([x for x in st["auf_die_kreuzung"]["kommend"] if x["strom"].startswith("Q")])

    def test_namenswechsel_ist_fortsetzung(self):
        # M endet, geradeaus heisst die Strasse anders (wie Martinstrasse / Am Sandberg): kein Querarm, sondern F
        st = K.stroeme([arm("M", 180, 1), arm("Anders", 5, 2), arm("W-Strasse", 270, 3), arm("O-Strasse", 90, 4)], "M", self.display, self.kreuzung)
        self.assertEqual(st["form"], "X")
        self.assertIn("G:M>Anders", namen(st["auf_die_kreuzung"]["gehend"]))


def pkt(x, y):
    """(Breite, Länge) eines Punkts x Meter östlich, y Meter nördlich von (51, 6)."""
    return (51.0 + y / 110540, 6.0 + x / (111320 * 0.6293203910498374))


def weg(wid, name, punkte, highway="secondary", **tags):
    """Weg wie aus Overpass (out geom): punkte [(Knoten-ID, x, y)]."""
    return {"id": wid, "nodes": [n for n, _, _ in punkte], "geometry": [dict(zip(("lat", "lon"), pkt(x, y))) for _, x, y in punkte],
            "tags": dict({"highway": highway, "name": name}, **tags)}


def knoten(nid, x, y, **tags):
    b, l_ = pkt(x, y)
    return {"type": "node", "id": nid, "lat": b, "lon": l_, "tags": tags}


class Netz(unittest.TestCase):
    def test_getrennte_richtungsfahrbahnen_sind_eine_kreuzung(self):
        # V mit zwei Einbahn-Fahrbahnen (Süd nach Westen, Nord nach Osten), Q kommt von Norden und endet an der Südfahrbahn
        wege = [weg(1, "V", [(10, 200, 0), (1, 0, 0), (11, -200, 0)], oneway="yes"),
                weg(2, "V", [(20, -200, 15), (2, 0, 15), (21, 200, 15)], oneway="yes"),
                weg(3, "Q", [(30, 0, 100), (31, 0, 25), (2, 0, 15), (1, 0, 0)], highway="residential")]
        ks = K.kreuzungen(wege, pkt(-40, -8), "V", 100, knoten=[knoten(31, 0, 25, highway="stop")])
        self.assertEqual(len(ks), 1)
        k = ks[0]
        self.assertEqual(k["knoten_alle"], [1, 2])
        self.assertEqual(k["stroeme"]["form"], "T")
        mess = [a for a in k["arme"] if a["name"] == "V"]
        self.assertEqual(len(mess), 2)
        self.assertTrue(all(a["zufluss"] and a["abfluss"] and len(a["wege"]) == 2 for a in mess))
        self.assertEqual([a["name"] for a in k["arme"] if a["name"] == "Q"], ["Q"])  # das Stück zwischen den Fahrbahnen zählt nicht
        self.assertEqual(k["wartepflicht"], ["Q"])
        self.assertEqual(k["ampel"], [])

    def test_abknickende_messstrasse(self):
        # H kommt von Süden und knickt nach Osten ab, geradeaus geht es als M weiter; Ampel auf H vor der Kreuzung
        wege = [weg(1, "H", [(10, 0, -150), (12, 0, -20), (1, 0, 0), (11, 120, 0)]),
                weg(2, "M", [(1, 0, 0), (20, 0, 150)], highway="residential")]
        k = K.kreuzungen(wege, pkt(0, -60), "H", 100, knoten=[knoten(12, 0, -20, highway="traffic_signals")])[0]
        self.assertEqual(k["abknickend"]["geradeaus"], "M")
        self.assertEqual(k["abknickend"]["messstrasse_grad"], 90)
        self.assertEqual(k["ampel"], [12])
        self.assertTrue(next(a for a in k["arme"] if a["peilung_grad"] == 180).get("ampel"))

    def test_ampel_gehoert_zur_naechsten_kreuzung(self):
        # H mit Einmündung A bei y=0 und Kreuzung B bei y=70; die Signalanlage 10 m vor B (y=60) liegt auch keine 60 m von A
        wege = [weg(1, "H", [(10, 0, -150), (1, 0, 0), (13, 0, 60), (2, 0, 70), (11, 0, 200)]),
                weg(2, "A", [(1, 0, 0), (20, 100, 0)], highway="residential"),
                weg(3, "B", [(30, -100, 70), (2, 0, 70), (31, 100, 70)])]
        ks = {k["quer"][0]: k for k in K.kreuzungen(wege, pkt(0, -40), "H", 150, knoten=[knoten(13, 0, 60, highway="traffic_signals")])}
        self.assertEqual(ks["A"]["ampel"], [])
        self.assertEqual(ks["B"]["ampel"], [13])

    def test_signal_nur_an_der_querstrasse_ist_keine_ampel_der_kreuzung(self):
        wege = [weg(1, "H", [(10, 0, -150), (1, 0, 0), (11, 0, 150)]),
                weg(2, "Q", [(30, -120, 0), (1, 0, 0), (32, 25, 0), (31, 120, 0)])]
        k = K.kreuzungen(wege, pkt(0, -40), "H", 100, knoten=[knoten(32, 25, 0, highway="traffic_signals", crossing="traffic_signals")])[0]
        self.assertEqual(k["ampel"], [])
        self.assertEqual(k["ampel_quer"], [32])

    def test_zufahrt_bekommt_keine_ampel(self):
        """Fußgängerampel bei y=60 an einer Parkplatzzufahrt (y=55); die Kreuzung Q liegt bei y=110: die Ampel gehört zu Q (bis 60 m)."""
        wege = [weg(1, "H", [(10, 0, -150), (1, 0, 55), (13, 0, 60), (2, 0, 110), (11, 0, 250)]),
                weg(2, None, [(1, 0, 55), (20, 40, 55)], highway="service"),
                weg(3, "Q", [(30, -100, 110), (2, 0, 110), (31, 100, 110)], highway="residential")]
        ks = K.kreuzungen(wege, pkt(0, 0), "H", 150, knoten=[knoten(13, 0, 60, highway="traffic_signals")])
        self.assertEqual({(k["quer"][0], tuple(k["ampel"])) for k in ks}, {("(ohne Namen, service)", ()), ("Q", (13,))})

    def test_gerade_messstrasse_knickt_nicht_ab(self):
        wege = [weg(1, "H", [(10, 0, -150), (1, 0, 0), (11, 0, 150)]), weg(2, "M", [(1, 0, 0), (20, 120, 0)], highway="residential")]
        k = K.kreuzungen(wege, pkt(0, -60), "H", 100)[0]
        self.assertNotIn("abknickend", k)
        self.assertNotIn("ampel", k)  # ohne Knotenabfrage keine Angabe

    def test_buendeln_nur_gleichnamige_in_gleicher_richtung(self):
        al = K.buendeln([arm("V", 90, 1, abfluss=False), arm("V", 100, 2, zufluss=False), arm("V", 270, 3), arm("Q", 95, 4)])
        self.assertEqual([(a["name"], a["peilung_grad"], a["zufluss"], a["abfluss"], a["wege"]) for a in al],
                         [("V", 90, True, True, [1, 2]), ("V", 270, True, True, [3]), ("Q", 95, True, True, [4])])


if __name__ == "__main__":
    unittest.main()


class Umfeld(unittest.TestCase):
    def test_ampel_ohne_kreuzung(self):
        """Zwei Signale (je Fahrtrichtung) 80 m vom Standort und über 60 m von der Kreuzung Q: eine Fußgängerampel ohne Kreuzung."""
        import osm_umfeld as U
        wege = [weg(1, "H", [(10, 0, -150), (13, 0, 80), (14, 0, 85), (2, 0, 160), (11, 0, 250)]),
                weg(3, "Q", [(30, -100, 160), (2, 0, 160), (31, 100, 160)], highway="residential")]
        kn = [knoten(13, 0, 80, highway="traffic_signals", crossing="traffic_signals"), knoten(14, 0, 85, highway="traffic_signals")]
        ks = K.kreuzungen(wege, pkt(0, 0), "H", 150, knoten=kn)
        self.assertEqual([k["ampel"] for k in ks], [])  # Q liegt außerhalb des Radius
        a = U.ampeln_ohne_kreuzung(wege, kn, pkt(0, 0), "H", ks)
        self.assertEqual(a, [{"entfernung_m": 80, "knoten": [13, 14], "fussgaenger": True}])
        nah = [knoten(13, 0, 120, highway="traffic_signals")]  # 40 m vor Q: Ampel der Kreuzung, nicht ohne Kreuzung
        wege[0] = weg(1, "H", [(10, 0, -150), (13, 0, 120), (2, 0, 160), (11, 0, 250)])
        self.assertEqual(U.ampeln_ohne_kreuzung(wege, nah, pkt(0, 0), "H", []), [])

    def test_fussgaengerampel(self):
        import osm_umfeld as U
        kn = [knoten(1, 0, 0, highway="traffic_signals", traffic_signals="pedestrian_crossing"), knoten(2, 0, 0, highway="traffic_signals")]
        self.assertTrue(U.fussgaengerampel([1], kn))
        self.assertFalse(U.fussgaengerampel([1, 2], kn))
        self.assertFalse(U.fussgaengerampel([], kn))
