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


if __name__ == "__main__":
    unittest.main()
