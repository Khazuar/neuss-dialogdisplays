# SPDX-License-Identifier: MIT
"""Tests für startseite_bauen.py, karten.py und site/start.js. Ablauf: python3 -m unittest test_startseite"""
import json
import os
import re
import shutil
import subprocess
import tempfile
import unittest

import karten
import ortsverzeichnis
import rahmen
import stadtzahlen as sz
import startseite_bauen as sb

HIER = os.path.dirname(os.path.abspath(__file__))


def k(v85, q, n=1000, rate=5.0):
    return {"fahrzeuge": n, "mittel": 25.0, "v85": v85, "v95": v85 + 5, "einhaltung": q, "qualifiziert": q, "je_stunde": rate, "zu_schnell_je_stunde": 1.0}


def beispiel():
    """Drei Straßen: eine zweimal gemessen, eine unsichere, die Villestraße mit und ohne Anzeige; Name mit Zeichen, die maskiert werden müssen."""
    def m(mid, seite, name, limit, von, bis, v85, q, **mehr):
        zeiten = {"alle": k(v85, q), "nacht": k(v85 + 4, q - 9.7), "vormittag": k(v85 - 1, q)}
        x = {"id": mid, "seite": seite, "name": name, "limit": limit, "richtung": None, "von": von + "T08:00:00", "bis": bis + "T08:00:00", "status": "identisch",
             "verdeckt": False, "breite": 51.18, "laenge": 6.70, "unsicherheit_m": 40, "lage": "benannt", "erfasst_ab": 3, "einhaltung_unbekannt": False, "zeiten": zeiten}
        x.update(mehr)
        x["tage"] = sz.tage(x["von"], x["bis"])
        x["ausschluss"] = sz.ausschluss(x)
        x["begruendung"] = sz.begruendung(x, {"teile": "a-1#1 2024-01-01..2024-03-01 (eigen, unsicher)", "standort_seite": seite}, {})
        return x
    liste = [m("e-1", "a-strasse", "A <Straße> & Co", 30, "2023-01-01", "2023-03-01", 41, 40.0), m("e-2", "a-strasse", "A <Straße> & Co", 50, "2024-01-01", "2024-03-01", 45, 99.7),
             m("e-3", "b-strasse", "B-Straße", 30, "2024-01-01", "2024-03-01", 60, 10.0, status="unsicher", unsicherheit_m=400, laenge=6.72),
             m("e-4", "villestrasse", "Villestraße", 50, "2023-03-01", "2024-03-01", 56, 50.0, richtung="Norf", laenge=6.74),
             m("e-5", "villestrasse", "Villestraße", 50, "2024-04-01", "2024-07-01", 58, 40.0, richtung="Norf", verdeckt=True, laenge=6.74)]
    summen = {x["id"]: [[100, 55 + h] for h in range(24)] for x in liste}
    je_tag = {("e-4", "2023-04-03"): {50: 5000, 55: 1000}, ("e-4", "2023-05-03"): {50: 5000, 55: 1000}, ("e-5", "2024-04-02"): {50: 4000, 55: 2000}, ("e-5", "2024-05-06"): {50: 4000, 55: 2000}}
    return json.loads(json.dumps(sz.rechnen(liste, summen, {"e-1": 10}, je_tag)))


class Formate(unittest.TestCase):
    def test_prozent_und_vorzeichen(self):
        self.assertEqual([sb.prozent(x) for x in (99.7, 100.0, 0.3, 0.0, 73.5, None)], ["99,7", "100", "0,3", "0", "74", "–"])
        self.assertEqual([sb.vorzeichen(x) for x in (3, 0, -3)], ["+3", "0", "−3"])
        self.assertEqual((sb.millionen(8975147), sb.millionen(950000)), ("9,0&nbsp;Mio.", "950.000"))

    def test_led_hat_alle_punkte(self):
        an, aus = sb.led_pfade("75%")
        self.assertEqual(an.count("M") + aus.count("M"), sb.LED_BREITE * sb.LED_HOEHE)
        self.assertEqual(an.count("M"), sum(sb.LED[c].count("1") for c in "75%"))
        self.assertTrue(all(len(v) == 35 for v in sb.LED.values()))


class Karte(unittest.TestCase):
    def test_punkt_in_neuss_liegt_im_bild(self):
        x, y = karten.punkt(51.1985, 6.6915)  # Innenstadt
        self.assertTrue(600 < x < 720 and 300 < y < 400, (x, y))

    def test_je_strasse_die_juengste_die_zaehlt(self):
        p = {q["adresse"].split("#")[1]: q for q in sb.punkte(beispiel())}
        self.assertEqual(set(p), {"e-2", "e-3", "e-5"})
        self.assertEqual((p["e-2"]["stufe"], p["e-3"]["stufe"], p["e-3"]["ungenau"]), ("gruen", None, True))

    def test_ausschnitt_nennt_die_genauigkeit(self):
        s = karten.ausschnitt(51.18, 6.70, 250, "rot")
        self.assertIn("auf etwa 250 m genau", s)
        self.assertIn('class="ort rot ungenau"', s)
        self.assertIn("../karte/k-", s)
        self.assertIsNone(karten.ausschnitt(50.0, 6.7, 10, "rot"))

    def test_lagekarte(self):
        s = karten.lagekarte(51.16225, 6.67031, 10, None, " gross", strasse="Martinstrasse", haeuser=[(551.0, 452.0, None), (551.5, 452.5, "12a")], richtung=223, weite=66.0, bild=860)
        self.assertIn('data-strasse="Martinstraße"', s)  # Schreibweise der Karte
        self.assertIn('class="eigene"', s)
        self.assertIn(">12a</text>", s)
        self.assertEqual(s.count('class="haeuser'), 2)
        self.assertRegex(s, r'class="pfeil" transform="translate\([^)]*\) rotate\(223\)')
        self.assertIn("Verkehr zum Display", s)
        self.assertNotIn("gehend", s)
        beide = karten.lagekarte(51.16225, 6.67031, 10, None, richtung=223, gehend=True)
        self.assertEqual(beide.count('class="gehend"'), 2)  # Karte und Erklärung
        self.assertIn("Gegenverkehr", beide)
        self.assertNotIn("pfeil", karten.lagekarte(51.16225, 6.67031, 10, None, gehend=True))  # Ausrichtung nicht bekannt: keine Pfeile
        self.assertNotIn('class="ort-kreis"', s)  # auf 10 m genau: kein Kreis
        self.assertIn('class="zoom" hidden', s)  # Knöpfe erst mit JavaScript
        self.assertIn("openstreetmap.org/copyright", s)
        self.assertNotIn("strassen.svg", s)  # die Kacheln zeigen alle Straßen
        self.assertIn("strassen.svg", karten.lagekarte(51.18, 6.70, 2000, "rot"))  # weit weg: nur Hauptstraßen
        self.assertEqual(karten.lagekarte(50.0, 6.7, 10, None), "")


class Seiten(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.ordner = tempfile.TemporaryDirectory()
        cls.ziel = cls.ordner.name
        rahmen.statisch(cls.ziel)
        cls.start = beispiel()
        cls.seiten = {}
        for name in sb.bauen(cls.start, cls.ziel, ()):
            with open(os.path.join(cls.ziel, *name.split("/")), encoding="utf-8") as fh:
                cls.seiten[name] = fh.read()

    @classmethod
    def tearDownClass(cls):
        cls.ordner.cleanup()

    def test_alle_seiten(self):
        self.assertEqual(set(self.seiten), {"index.html", "karte.html", "nicht-gezaehlt.html", "messung-vorschlagen.html", "daten.html", "befunde/index.html", "befunde/nacht.html", "befunde/abstand.html", "befunde/villestrasse.html"})
        for name, h in self.seiten.items():
            for tag in ("html", "main", "h1", "header", "footer"):
                self.assertEqual((len(re.findall(rf"<{tag}[\s>]", h)), h.count(f"</{tag}>")), (1, 1), f"{name}: {tag}")
            ids = re.findall(r'\sid="([^"]+)"', h)
            self.assertEqual(len(ids), len(set(ids)), name)
            self.assertNotIn("None", re.sub(r"<script.*?</script>", "", h, flags=re.S), name)

    def test_namen_sind_maskiert(self):
        for name, h in self.seiten.items():
            self.assertNotIn("A <Straße>", re.sub(r'<script type="application/json".*?</script>', "", h, flags=re.S), name)
        self.assertIn("A &lt;Straße&gt; &amp; Co", self.seiten["index.html"])

    def test_ohne_javascript_vollstaendig(self):
        h = self.seiten["index.html"]
        self.assertIn("der Fahrzeuge halten <strong>zwischen 12 und 13 Uhr</strong> das Tempolimit ein", h)
        self.assertEqual(h.count('<a href="standorte/a-strasse.html#e-2" data-nr='), 1)  # Punkte sind Links
        self.assertIn('<form class="suche" action="karte.html"', h)
        self.assertEqual(self.seiten["karte.html"].count("<tr data-nr="), 5)  # die Liste nennt jede Messung
        self.assertIn("Ort oder Zeitraum unsicher", self.seiten["karte.html"])

    def test_villestrasse_sagt_sofort_dass_die_ursache_offen_ist(self):
        for name in ("index.html", "befunde/index.html", "befunde/villestrasse.html"):
            self.assertIn("nicht belegt", self.seiten[name], name)
        self.assertIn("<strong>17&nbsp;%</strong>", self.seiten["index.html"])  # 1000 von 6000 über 53 km/h
        self.assertIn("33,3&nbsp;%", self.seiten["befunde/villestrasse.html"])

    def test_gefaehrdung_nicht_auf_der_startseite(self):
        self.assertNotRegex(self.seiten["index.html"].split("<footer")[0], r"(?i)gefähr|risiko|raser")

    def test_eigene_verweise_gibt_es(self):
        eigene = {"brueche.html", "verhaltensgruppen.html"}  # seiten_bauen.py
        for name, h in self.seiten.items():
            for adresse in re.findall(r'(?:src|href)="([^"#:?]+\.(?:css|js|svg|png|html|txt|md))["#?]', h):
                pfad = os.path.normpath(os.path.join(os.path.dirname(name), adresse)).replace("\\", "/")
                if not pfad.startswith("standorte/") and pfad not in eigene:
                    self.assertTrue(os.path.exists(os.path.join(self.ziel, pfad)), f"{name}: {adresse}")

    def test_nichts_von_fremden_servern(self):
        for name, h in self.seiten.items():
            self.assertEqual(re.findall(r'<(?:script|img|image|iframe|source)[^>]+(?:src|href)="(?:https?:)?//[^"]*"', h), [], name)

    def test_jede_ausgenommene_messung_steht_mit_grund_da(self):
        h = self.seiten["nicht-gezaehlt.html"]
        raus = [m for m in self.start["messungen"] if m["ausschluss"]]
        self.assertEqual([m["id"] for m in raus], ["e-3"])
        self.assertIn('<li id="e-3"><a href="standorte/b-strasse.html#e-3"', h)
        for m in raus:
            self.assertIn(m["begruendung"], h)
        for name in ("index.html", "karte.html", "daten.html"):
            self.assertIn('href="nicht-gezaehlt.html', self.seiten[name], name)

    def test_messung_vorschlagen(self):
        h = self.seiten["messung-vorschlagen.html"]
        for nr in ("i", "ii", "iii", "iv", "v", "vi", "vii", "viii"):  # site/start.js springt dorthin
            self.assertEqual(h.count(f'id="bezirk-{nr}"'), 1)
        self.assertNotIn("<form", h)  # die Seite nimmt selbst nichts an

    def test_verzeichnis_fuer_die_suche(self):
        with open(os.path.join(self.ziel, "suche.json"), encoding="utf-8") as fh:
            self.assertEqual(set(json.load(fh)), {"quelle", "bezirke", "seiten", "orte", "strassen"})

    def test_alte_adressen(self):
        self.assertIn('location.replace("daten.html#hinweise")', self.seiten["index.html"])
        self.assertIn('id="hinweise"', self.seiten["daten.html"])

    def test_probelauf_ohne_passende_messung(self):
        with tempfile.TemporaryDirectory() as t:
            self.assertEqual(sb.bauen({"messungen_gezaehlt": 0, "messungen": []}, t), ["index.html"])


@unittest.skipUnless(shutil.which("node"), "Node fehlt")
class Skript(unittest.TestCase):
    def js(self, ausdruck, **daten):
        code = f'const a = require({json.dumps(os.path.join(HIER, "site", "start.js"))}); const d = {json.dumps(daten)}; console.log(JSON.stringify({ausdruck}));'
        return json.loads(subprocess.run(["node", "-e", code], check=True, stdout=subprocess.PIPE).stdout.decode("utf-8"))

    def test_gleiche_anzeige_und_stufen_wie_im_html(self):
        an, aus = sb.led_pfade("8%")
        self.assertEqual(self.js("a.ledPfade('8%', d.led)", led=sb.LED), {"an": an, "aus": aus})
        self.assertEqual(self.js("[-3,0,1,3,4,6,7,9,10,20].map(x => a.stufe(30 + x, 30))"), [sb.stufe(30 + x, 30) for x in (-3, 0, 1, 3, 4, 6, 7, 9, 10, 20)])
        self.assertEqual(self.js("[99.7,0.3,73.5].map(a.prozent)"), ["99,7\u00a0%", "0,3\u00a0%", "74\u00a0%"])

    def test_suche(self):
        ms = [{"s": "bonner-strasse", "n": "Bonner Straße", "l": 40}, {"s": "bonner-strasse", "n": "Bonner Straße", "l": 30}, {"s": "muehlenstrasse", "n": "Mühlenstraße", "l": 10},
              {"s": "st", "n": "St.Antoniusstraße", "l": 30}, {"s": "alte", "n": "Alte Bonner Allee", "l": 30}]
        def namen(q):
            return [x["n"] for x in self.js("a.suche(d.ms, d.q, 6)", ms=ms, q=q)]
        self.assertEqual(namen("bonner str."), ["Bonner Straße"])
        self.assertEqual(namen("BONNER"), ["Bonner Straße", "Alte Bonner Allee"])
        self.assertEqual(namen("muehlen"), ["Mühlenstraße"])
        self.assertEqual(namen("Mühlenstr"), ["Mühlenstraße"])
        self.assertEqual(namen("antonius"), ["St.Antoniusstraße"])
        self.assertEqual(namen("b"), [])
        self.assertEqual(self.js("a.suche(d.ms, 'bonner strasse', 6)[0]", ms=ms), {"s": "bonner-strasse", "n": "Bonner Straße", "limits": [40, 30], "nr": [0, 1]})
        self.assertEqual(self.js("a.suche(d.ms, 'bonner', 6)[0].nr", ms=[dict(ms[0], d="2024-01-01"), dict(ms[1], d="2025-01-01")]), [1, 0])  # neueste zuerst

    def test_suche_ueber_alles(self):
        ms = [{"s": "dreikoenigenstrasse", "n": "Dreikönigenstraße", "l": 30, "o": ["Dreikönigenviertel"]}, {"s": "norfer-kirchstrasse", "n": "Norfer Kirchstraße", "l": 30, "o": ["Norf"]}]
        v = {"orte": [["Norf", "Stadtteil", ["V"], 1, [], []], ["Furth-Süd", "Stadtteil", ["I"], 0, [], ["Neusserfurth"]]], "strassen": [["Oberstraße", ["Innenstadt"], ["I"], [[0, 1]]]]}
        def finde(q, verz=v):
            r = self.js("a.sucheAlles(d.ms, d.v, d.q, 7)", ms=ms, v=verz, q=q)
            return [(t["art"], t["n"]) for t in r["treffer"]], r["ungefaehr"]
        self.assertEqual(finde("Norf"), ([("ort", "Norf"), ("messung", "Norfer Kirchstraße")], False))  # das Genaueste zuerst
        self.assertEqual(finde("oberstr."), ([("strasse", "Oberstraße")], False))
        self.assertEqual(finde("Neusserfurth"), ([("ort", "Furth-Süd")], False))
        self.assertEqual(finde("Dreikonigen"), ([("messung", "Dreikönigenstraße")], True))
        self.assertEqual(finde("Obrestraße"), ([("strasse", "Oberstraße")], True))
        self.assertEqual(finde("Xyzabc"), ([], True))
        self.assertEqual(finde("Norf", None), ([("messung", "Norfer Kirchstraße")], False))  # Verzeichnis noch nicht geladen
        self.assertEqual(self.js("d.ms.map(m => a.passtMessung(m, 'Norf'))", ms=ms), [False, True])
        treffer = [{"art": "messung", "x": {"nr": [1] * n}} for n in (1, 6, 3)] + [{"art": "ort", "x": []}]
        self.assertEqual(self.js("a.einzeln(d.t, 12)", t=treffer), [False, True, False, False])  # 4 Zeilen und 6 Messungen, für 3 weitere kein Platz
        self.assertEqual(self.js("a.einzeln(d.t, 13)", t=treffer), [False, True, True, False])
        self.assertEqual(self.js("[a.abstandText(3), a.abstandText(12)]"), ["etwa 300\u00a0m", "etwa 1,2\u00a0km"])

    def test_namen_wie_im_verzeichnis(self):
        namen = ["St.Antoniusstraße", "Sankt-Antonius-Str.", "Am Südpark", "Böhmerstr. 5", "Speck / Wehl / Helpenstein"]
        self.assertEqual(self.js("d.n.map(n => a.norm(n).replace(/ /g, \"\"))", n=namen), [ortsverzeichnis.norm(n) for n in namen])

    def test_kurzangabe_zu_einer_messung(self):
        m = {"limit": 50, "richtung": "GV", "verdeckt": True, "limitwechsel": None}
        self.assertEqual(sb.kurzangabe(m), "Tempo 50, Richtung Grevenbroich, ohne Anzeige")
        self.assertEqual(sb.kurzangabe({"limit": 30, "richtung": None, "verdeckt": False, "limitwechsel": "belegt"}), "Grenze zweier Limits")

    def test_dieselben_kartenpunkte_wie_im_html(self):
        start = beispiel()
        nr = self.js("a.kartenpunkte(d.m, d.m.map((_, i) => i))", m=sb.daten_js(start, ortsverzeichnis.Verzeichnis())["m"])
        self.assertEqual(set(nr), {p["nr"] for p in sb.punkte(start)})

    def test_naechster_punkt(self):
        self.assertEqual(self.js("[a.naechster(d.p, 1, 1, 5), a.naechster(d.p, 50, 50, 5)]", p=[{"x": 0, "y": 0}, {"x": 4, "y": 4}]), [{"x": 0, "y": 0}, None])


@unittest.skipUnless(shutil.which("node"), "node fehlt")
class Kartenskript(unittest.TestCase):
    def js(self, ausdruck):
        code = f'const k = require({json.dumps(os.path.join(HIER, "site", "karte.js"))}); console.log(JSON.stringify({ausdruck}));'
        return json.loads(subprocess.run(["node", "-e", code], check=True, stdout=subprocess.PIPE).stdout.decode("utf-8"))

    def test_massstab(self):
        self.assertEqual(self.js("[k.strecke(1, 110), k.strecke(0.4, 110), k.strecke(20, 110)]"), [[100, 100], [200, 80], [10, 200]])

    def test_nur_namen_mit_platz_im_ausschnitt(self):
        self.assertEqual(self.js("k.sichtbar([[0, 5, 5, 0, 2], [1, 5, 5, 0, 9], [2, 500, 5, 0, 2]], 4, {x: 0, y: 0}, {x: 10, y: 10})"), [0])

    def test_eigener_name_weicht_dem_punkt_aus(self):
        self.assertEqual(self.js("k.ausweichen([0, 0, 0, 0, 2], 40, {x: 0, y: 0}, null, 10)"), [5.6, 0])
        self.assertAlmostEqual(self.js("k.ausweichen([0, 0, 0, 0, 2], 40, {x: 0, y: 0}, 90, 10)")[0], -5.6)  # Pfeil nach Osten: Name nach Westen
        self.assertEqual(self.js("k.ausweichen([0, 20, 0, 0, 2], 40, {x: 0, y: 0}, null, 10)"), [20, 0])
        self.assertAlmostEqual(self.js("k.ausweichen([0, 8, 0, 0, 2], 40, {x: 0, y: 0}, 90, 10)")[0], -5.6)  # läge weiter vorn unter dem Pfeil
        self.assertEqual(self.js("k.ausweichen([0, -8, 0, 0, 2], 40, {x: 0, y: 0}, 90, 10)"), [-8, 0])  # hinter dem Display ist Platz


if __name__ == "__main__":
    unittest.main()
