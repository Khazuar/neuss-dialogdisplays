# SPDX-License-Identifier: MIT
"""Tests für farbskala.py und das daraus erzeugte farbskala.js. Ablauf: python3 -m unittest test_farbskala"""
import json
import re
import shutil
import subprocess
import unittest

import farbskala as f


class Skala(unittest.TestCase):
    def test_anker(self):
        self.assertEqual([f.farbe(q) for q, _ in f.ANKER], [c for _, c in f.ANKER])

    def test_stufenlos_und_heller_bis_gelb(self):
        hell = [f.oklab(c)[0] for c in f.FARBEN]
        self.assertEqual(hell[:76], sorted(hell[:76]))  # von schwarz über rot bis gelb wird es nie dunkler
        for a, b in zip(f.FARBEN[5:], f.FARBEN[6:]):  # keine Sprünge wie bei Stufen; fast schwarz rundet sRGB gröber
            self.assertLess(sum((x - y) ** 2 for x, y in zip(f.oklab(a), f.oklab(b))) ** 0.5, 0.025)

    def test_schrift_ist_lesbar(self):
        for farbe, schrift in zip(f.FARBEN, f.SCHRIFT):
            self.assertGreaterEqual(f.kontrast(farbe, schrift), 4.5, farbe)

    def test_ohne_quote_keine_farbe(self):
        self.assertEqual((f.stil(None), f.farbe(None)), ("", f.GRAU))
        self.assertEqual(f.zelle(None, "–"), '<td class="num">–</td>')
        self.assertIn('class="num quote" style="--q:#f6cf4a;', f.zelle(75, "75 %"))

    def test_legende_nennt_die_marken(self):
        self.assertEqual(re.findall(r'left:(\d+)%">(\d+)&nbsp;%', f.balken()), [("0", "100"), ("25", "75"), ("50", "50"), ("100", "0")])

    @unittest.skipUnless(shutil.which("node"), "Node fehlt")
    def test_javascript_rechnet_gleich(self):
        werte = [None, 0, 0.4, 0.5, 49.5, 50, 74.49, 74.5, 82.3, 99.5, 100]
        code = f.js() + f";const F=module.exports;console.log(JSON.stringify({json.dumps(werte)}.map(q=>[F.farbe(q),F.schrift(q),F.stil(q)])))"
        out = json.loads(subprocess.run(["node", "-e", code], check=True, stdout=subprocess.PIPE).stdout.decode("utf-8"))
        self.assertEqual(out, [[f.farbe(q), f.schrift(q), f.stil(q)] for q in werte])


if __name__ == "__main__":
    unittest.main()
