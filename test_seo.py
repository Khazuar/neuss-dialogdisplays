# SPDX-License-Identifier: MIT
"""Tests für seo_bauen.py: Sitemap ohne Weiterleitungen, 404-Seite, Angaben für Suchmaschinen."""
import json
import os
import re
import tempfile
import unittest

import rahmen
import seiten_bauen
import seo_bauen


class Seo(unittest.TestCase):
    def test_sitemap_nennt_nur_seiten_die_bleiben(self):
        with tempfile.TemporaryDirectory() as ziel:
            os.makedirs(os.path.join(ziel, "standorte"))
            for name, text in (("a-strasse.html", rahmen.anfang("A", "standorte/a-strasse.html") + rahmen.ende()),
                               ("01-a-strasse.html", seiten_bauen.weiterleitung("a-strasse.html#e-1", "A"))):
                with open(os.path.join(ziel, "standorte", name), "w", encoding="utf-8") as fh:
                    fh.write(text)
            self.assertEqual(re.findall("<loc>(.*?)</loc>", seo_bauen.sitemap(ziel)), [rahmen.BASIS, rahmen.BASIS + "standorte/a-strasse.html"])

    def test_sitemap_ohne_seiten_mit_noindex(self):
        with tempfile.TemporaryDirectory() as ziel:
            for name, noindex in (("karte.html", False), ("verhaltensgruppen.html", True)):
                with open(os.path.join(ziel, name), "w", encoding="utf-8") as fh:
                    fh.write(rahmen.anfang("A", name, noindex=noindex) + rahmen.ende())
            self.assertEqual(re.findall("<loc>(.*?)</loc>", seo_bauen.sitemap(ziel)), [rahmen.BASIS, rahmen.BASIS + "karte.html"])

    def test_404_geht_unter_jeder_adresse(self):
        h = seo_bauen.nicht_gefunden()
        self.assertIn("noindex", h)
        for ziel in re.findall(r' (?:href|src)="([^"]+)"', h):  # die Seite steht unter beliebig tiefen Adressen
            self.assertRegex(ziel, r"^(https://|/|#)")

    def test_verweise_ohne_index_html(self):
        k = seo_bauen.kurze_adressen
        for alt, neu in (('<a href="index.html">', '<a href="./">'), ('<a href="../../index.html#x">', '<a href="../../#x">'), ('<a href="../befunde/index.html">', '<a href="../befunde/">'),
                         ('<a href="/index.html">', '<a href="/">'), (f'<link href="{rahmen.BASIS}befunde/index.html">', f'<link href="{rahmen.BASIS}befunde/">'),
                         ('<a href="https://example.org/index.html">', None), ('<p>index.html</p>', None)):
            self.assertEqual(k(alt), neu or alt)
        h = k(rahmen.krumen(("Befunde", "befunde/index.html"), ("A", "befunde/a.html")))
        self.assertNotIn("index.html", h)
        self.assertEqual(json.loads(re.search(r">(.*)</script>", h).group(1))["itemListElement"][1]["item"], rahmen.BASIS + "befunde/")

    def test_krumen(self):
        h = rahmen.krumen(("Karte und Liste", "karte.html"), ('A </script>"', "standorte/a.html"))
        self.assertEqual(h.count("</script>"), 1)
        d = json.loads(re.search(r">(.*)</script>", h).group(1))
        self.assertEqual([(x["position"], x["item"]) for x in d["itemListElement"]],
                         [(1, rahmen.BASIS), (2, rahmen.BASIS + "karte.html"), (3, rahmen.BASIS + "standorte/a.html")])


if __name__ == "__main__":
    unittest.main()
