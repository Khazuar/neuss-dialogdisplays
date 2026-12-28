# SPDX-License-Identifier: MIT
"""Tests für rahmen.py: jede Seite hat denselben Kopf und Fuß, und alles, worauf sie verweist, wird mit ausgeliefert."""
import os
import re
import sys
import tempfile
import unittest

HIER = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HIER)
import rahmen  # noqa: E402
sys.path.insert(0, os.path.join(HIER, "site"))
import impressum_bauen  # noqa: E402


class Rahmen(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.ordner = tempfile.TemporaryDirectory()
        cls.ziel = cls.ordner.name
        rahmen.statisch(cls.ziel)

    @classmethod
    def tearDownClass(cls):
        cls.ordner.cleanup()

    def lies(self, name):
        with open(os.path.join(self.ziel, name), encoding="utf-8") as fh:
            return fh.read()

    def test_feste_seiten_sind_gefuellt(self):
        for name in rahmen.SEITEN:
            h = self.lies(name)
            self.assertNotIn("<!--RAHMEN:", h, name)
            for teil in ('<header class="kopf">', '<footer class="fuss">', 'id="inhalt"', 'href="#inhalt"', 'href="lizenzen.html"', rahmen.PRIVAT):
                self.assertEqual(h.count(teil) >= 1, True, f"{name}: {teil}")
            self.assertEqual(h.count("<main"), 1)
            self.assertEqual(h.count("<footer"), 1)
        self.assertIn("<!--STATISCH-->", self.lies("tabelle.html"))  # füllt erst seo_bauen.py

    def test_impressum(self):
        h = self.lies("impressum.html")
        self.assertIn("noindex", h)
        self.assertIn('href="../impressum.html"', rahmen.fuss("../"))
        self.assertIn('href="../impressum.html#kontakt"', rahmen.fuss("../"))  # Kontakt auf jeder Seite
        self.assertIn('id="kontakt"', h)
        angaben = {"IMPRESSUM_STRASSE": "Musterweg 1 <a>", "IMPRESSUM_ORT": "12345 Musterstadt"}
        voll = impressum_bauen.fuelle(h, angaben)
        self.assertIn("Musterweg 1 &lt;a&gt;<br>\n    12345 Musterstadt", voll)
        self.assertNotIn("{{", voll)
        with self.assertRaises(ValueError):  # nie ohne Anschrift veröffentlichen
            impressum_bauen.fuelle(h, {"IMPRESSUM_STRASSE": "Musterweg 1", "IMPRESSUM_ORT": " "})
        self.assertIn("[PLZ und Ort]", impressum_bauen.fuelle(h, {}, muster=True))

    def test_lizenzen(self):
        h = self.lies("lizenzen.html")
        for teil in ("Quelle: <a href=\"https://www.dwd.de/\">Deutscher Wetterdienst</a>", "licenses/by/4.0/", "Datenbasis: Deutscher Wetterdienst", "OpenStreetMap-Mitwirkende", "odbl/1-0", "zero/1.0",
                     "LICENSE", "by-sa/4.0", "alle Rechte", "schrift/OFL.txt"):  # Pflichtangaben, auf die der Fuß jeder Seite verweist
            self.assertIn(teil.lower(), h.lower())
        self.assertIn('href="../lizenzen.html"', rahmen.fuss("../"))

    def test_erzeugte_seite(self):
        h = rahmen.anfang('A & "B"', "standorte/a.html", beschreibung="x < y", tiefe="../") + "<h1>A</h1>\n" + rahmen.ende("../", (("Mehr", "brueche.html"),))
        self.assertIn("<title>A &amp; &quot;B&quot; – Verkehrsmessungen in Neuss</title>", h)
        self.assertIn(f'<link rel="canonical" href="{rahmen.BASIS}standorte/a.html">', h)
        self.assertIn('<a href="../brueche.html">Mehr</a>', h)
        self.assertNotIn("noindex", h)
        self.assertEqual(h.count('content="Private Auswertung: x &lt; y"'), 2)  # description und og:description: kein Angebot der Stadt
        for tag in ("html", "head", "body", "main", "header", "footer", "nav"):
            self.assertEqual(len(re.findall(rf"<{tag}[\s>]", h)), 1, tag)
            self.assertEqual(h.count(f"</{tag}>"), 1, tag)

    def test_verweise_auf_eigene_dateien_gibt_es(self):
        texte = {"": self.lies("tabelle.html") + self.lies("datenschutz.html"), "../": rahmen.anfang("A", "a.html", tiefe="../") + rahmen.ende("../")}
        for tiefe, h in texte.items():
            for adresse in re.findall(r'(?:src|href)="([^"#:]+\.(?:css|js|svg|png|html))[#"]', h):
                self.assertTrue(adresse.startswith(tiefe), adresse)
                if adresse[len(tiefe):] in ("brueche.html", "verhaltensgruppen.html", "index.html", "karte.html", "daten.html", "befunde/index.html", "nicht-gezaehlt.html"):
                    continue  # schreiben seiten_bauen.py und startseite_bauen.py
                self.assertTrue(os.path.exists(os.path.join(self.ziel, adresse[len(tiefe):])), adresse)
        for adresse in re.findall(r'url\("([^"]+)"\)', self.lies("style.css")):
            self.assertTrue(os.path.exists(os.path.join(self.ziel, adresse)), adresse)

    def test_nichts_wird_von_fremden_servern_geladen(self):
        # die Datenschutzerklärung sagt das zu; Verweise zum Anklicken sind erlaubt, og:image rufen nur die Dienste ab, die einen Link zeigen
        h = self.lies("tabelle.html") + self.lies("datenschutz.html") + rahmen.anfang("A", "a.html") + rahmen.ende()
        self.assertEqual(re.findall(r'<(?:script|img|iframe|source)[^>]+src="(?:https?:)?//[^"]*"', h), [])
        self.assertEqual([x for x in re.findall(r"<link[^>]+>", h) if "https://" in x and 'rel="canonical"' not in x], [])
        self.assertIsNone(re.search(r"@import|url\(\"?(?:https?:)?//", self.lies("style.css")))

    def test_fehlende_oder_doppelte_marke_faellt_auf(self):
        with self.assertRaises(ValueError):
            rahmen.fuelle("<!--RAHMEN:HEAD--><!--RAHMEN:KOPF-->", "x.html")
        with self.assertRaises(ValueError):
            rahmen.fuelle("<!--RAHMEN:HEAD--><!--RAHMEN:KOPF--><!--RAHMEN:FUSS--><!--RAHMEN:FUSS-->", "x.html")

    def test_schrift_kommt_mit_ihrer_lizenz(self):
        self.assertIn("SIL Open Font License", self.lies(os.path.join("schrift", "OFL.txt")))


if __name__ == "__main__":
    unittest.main()
