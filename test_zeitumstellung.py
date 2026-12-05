# SPDX-License-Identifier: MIT
# Copyright (c) 2026 Fabian Grewing
import datetime as dt
import os
import sys
import unittest

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "tools", "verhalten"))
import verhalten  # noqa: E402

np = verhalten.np


@unittest.skipIf(np is None, "numpy fehlt")
class Zeitumstellung(unittest.TestCase):
    def tabelle(self, takt):
        """Stundentabelle 01.02.-28.04.2025 (Umstellung 30.03.) mit Spitze um 8 Uhr, nach Ortszeit oder nach UTC."""
        import zeitumstellung as z
        rng = np.random.default_rng(1)
        zeilen, M = [], []
        tag = dt.date(2025, 2, 1)
        while tag <= dt.date(2025, 4, 28):
            off = 2 if z.sommerzeit(tag) else 1
            for h in range(24):
                hu = (h - off) % 24
                spitze = 8 if takt == "orts" else 7  # 7 UTC = 8 Uhr Winterzeit
                stunde = h if takt == "orts" else hu
                lam = 2 + 60 * np.exp(-0.5 * ((stunde - spitze) / 1.5) ** 2)
                m = np.zeros(46)
                m[10] = rng.poisson(lam)
                M.append(m)
                zeilen.append([0, 0, 0, 0, 0, 0, 0, 0, tag.weekday(), h, (tag - verhalten.EPOCHE.date()).days, 0, 0, 0])
            tag += dt.timedelta(days=1)
        return np.array(M), np.array(zeilen, dtype=float)

    def test_ortszeit_und_sonnenstand(self):
        import zeitumstellung as z
        for takt, vorzeichen in (("orts", 1), ("utc", -1)):
            erg = z.pruefen(*self.tabelle(takt))
            self.assertEqual([x["wechsel"] for x in erg], ["2025-03-30"])
            v = erg[0]["bereiche"]["14-"]
            self.assertGreater(vorzeichen * v["delta"], 50)
            self.assertGreater(erg[0]["massstab"]["bereiche"]["14-"]["delta"], 50)
            self.assertAlmostEqual(v["ortszeit"], vorzeichen, delta=0.3)


if __name__ == "__main__":
    unittest.main()
