# SPDX-License-Identifier: MIT
"""Tests für laufende Messungen (ohne_daten.py) in Suche, Karte, Liste und Straßenseiten. Ablauf: python3 -m unittest test_ohne_daten"""
import copy
import csv
import datetime as dt
import json
import math
import os
import re
import shutil
import subprocess
import unittest

import karten
import ohne_daten as od
import ortsverzeichnis as ov
import seiten_bauen
import standorte
import startseite_bauen as sb
import strassenseite as st
from test_startseite import beispiel

HIER = os.path.dirname(os.path.abspath(__file__))
FOTOS = os.path.join(HIER, "site", "foto")


def eintrag(strasse="Weingartstraße", nr="94", **mehr):
    return dict({"id": "o-" + strasse.lower(), "strasse": strasse, "hausnummer": nr, "aufnahme": "2026-12-21T15:30:00", "beschriftung": f"{strasse} {nr or ''} / 21.12.2026 / 15:30Uhr",
                 "kopie": "x.jpg", "geraet": None, "fahrtrichtung": None, "tempolimit": None, "abgehaengt": None}, **mehr)


class Belegdatei(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.liste, cls.rechte = od.laden()
        cls.nummern = {}
        with open(od.ADRESSEN, encoding="utf-8", newline="") as fh:
            for z in csv.DictReader(fh, delimiter=";"):
                cls.nummern.setdefault(z["strasse"], set()).add(z["hausnr"] + z["zusatz"].lower())

    def test_pflichtfelder_und_eindeutige_ids(self):
        self.assertEqual(len({x["id"] for x in self.liste}), len(self.liste))
        for x in self.liste:
            self.assertEqual([f for f in od.PFLICHT if f not in x], [], x["id"])
            self.assertRegex(x["id"], r"^o-[a-z0-9-]+$")  # nicht e-, s- oder a-
            self.assertTrue(x["strasse"] and x["beschriftung"] and x["kopie"])
            dt.datetime.fromisoformat(x["aufnahme"])
            if x["abgehaengt"]:
                dt.date.fromisoformat(x["abgehaengt"])

    def test_strassen_und_hausnummern_im_adressverzeichnis(self):
        for x in self.liste:
            self.assertIn(x["strasse"], self.nummern)
            if x["hausnummer"]:
                self.assertIn(x["hausnummer"], self.nummern[x["strasse"]], x["id"])

    def test_lage_und_punkte_gelten(self):
        for x, roh in zip(sorted(od.eintraege(None), key=lambda x: x["id"]), sorted(self.liste, key=lambda x: x["id"])):
            self.assertEqual(x["id"], roh["id"])
            if roh.get("punkt"):
                self.assertEqual((x["breite"], x["laenge"], x["unsicherheit_m"]), (roh["punkt"]["breite"], roh["punkt"]["laenge"], 10))
                self.assertTrue(roh["punkt"]["quelle"]["angabe"])

    def test_fotos_nur_hier_oder_in_fotos_json(self):
        fotos = {os.path.basename(seiten_bauen.foto_web(rel, f)) for rel, fs in seiten_bauen.fotos_je_ordner()[0].items() for f in fs if f.get("herkunft") != "privat"}
        self.assertEqual({x["kopie"] for x in self.liste} & fotos, set())

    def test_fotos_ohne_metadaten(self):
        for x in self.liste:
            with open(os.path.join(FOTOS, x["kopie"]), "rb") as fh:
                daten = fh.read()
            self.assertEqual([m for m in (b"Exif", b"http://ns.adobe.com", b"Photoshop") if m in daten], [], x["kopie"])

    def test_rechte_ohne_zustimmung(self):  # die ausdrückliche Zustimmung gilt für die Fotos vom August
        self.assertIn("alle Rechte vorbehalten (nicht CC0)", self.rechte)
        self.assertNotIn("Zustimmung", self.rechte)

    def test_schreibfehler_im_bild_bleibt_in_der_beschriftung(self):
        for x in self.liste:
            if x.get("korrektur"):
                k = x["korrektur"]
                self.assertIn(k["im_bild"], x["beschriftung"])
                self.assertEqual(k["richtig"], x["strasse"])
                self.assertTrue(k["quelle"]["angabe"] and k["gegenprobe"])


class Korrektur(unittest.TestCase):
    K = {"im_bild": "Weberstraße", "richtig": "Weingartstraße", "quelle": {"typ": "lieferung"}}
    SATZ = "Im Bild steht „Weberstraße 94“. Laut Verwaltung ist das ein Schreibfehler, gemeint ist die Weingartstraße 94."

    def test_satz(self):
        f = {"beschriftung": "Weberstraße 94 / 21.12.2026 / 15:30Uhr", "korrektur": self.K}
        self.assertEqual(od.korrektur_text(f), self.SATZ)
        self.assertEqual(od.korrektur_text({"beschriftung": "x"}), "")
        self.assertEqual(od.korrektur_text({"beschriftung": "Kuweg / 1.1.2026", "korrektur": {"im_bild": "Kuweg", "richtig": "Kuhweg"}}),
                         "Im Bild steht „Kuweg“. Laut Verwaltung ist das ein Schreibfehler, gemeint ist der Kuhweg.")

    def test_auf_der_strassenseite_vor_und_nach_dem_umzug(self):
        text = "Weberstraße 94 / 21.12.2026 / 15:30Uhr"
        x = od.eintraege(None, roh=[eintrag(beschriftung=text, korrektur=self.K, kopie="weingartstrasse-2026-12-21.jpg")])[0]
        h = st.laufend(x)
        for s in (self.SATZ, f"<q>{text}</q>", 'alt="Weingartstraße mit dem Display', "../foto/weingartstrasse-2026-12-21.jpg"):
            self.assertIn(s, h)
        fotos = {"127_Weingartstraße": [{"ordner": "127_Weingartstraße", "aufnahme": "2026-12-21T15:30:00", "beschriftung": text, "korrektur": self.K,
                                         "kopie": "weingartstrasse-2026-12-21.jpg", "rechte": "Alle Rechte vorbehalten."}]}
        h = seiten_bauen.fotos_html("127_Weingartstraße", None, fotos, veroeffentlicht=True)
        for s in (self.SATZ, f"<q>{text}</q>", 'src="../foto/weingartstrasse-2026-12-21.jpg"', "Alle Rechte vorbehalten."):
            self.assertIn(s, h)
        self.assertNotIn("Zustimmung", h)


class Zuordnung(unittest.TestCase):
    @staticmethod
    def m(seite, name, breite, laenge, unsicherheit_m=20):
        return {"seite": seite, "name": name, "breite": breite, "laenge": laenge, "unsicherheit_m": unsicherheit_m}

    def test_seite(self):
        st_ = {"strasse": "Kuhweg", "unsicherheit_m": 10}
        st_["utm32_ost"], st_["utm32_nord"] = standorte.wgs84_zu_utm32(51.17, 6.75)
        nah, weit = self.m("kuhweg", "Kuhweg (nahe X)", 51.171, 6.75), self.m("kuhweg-2", "Kuhweg (nahe Y)", 51.173, 6.75, 400)
        self.assertIsNone(od.seite_von(st_, None))
        self.assertIsNone(od.seite_von(st_, {"messungen": [self.m("bruecke", "Brücke", 51.17, 6.75)]}))  # andere Straße, auch wenn sie nah ist
        self.assertEqual(od.seite_von(st_, {"messungen": [nah]}), "kuhweg")  # Kreise überlappen nicht: die nächste derselben Straße
        self.assertEqual(od.seite_von(st_, {"messungen": [nah, weit]}), "kuhweg-2")  # Überlappung geht vor
        self.assertEqual(od.seite_von(st_, {"messungen": [self.m("kuhweg", "Kuhweg", None, None, None)]}), "kuhweg")

    def test_punkt_geht_vor_und_wird_geprueft(self):
        x = eintrag(punkt={"breite": 51.189, "laenge": 6.694972, "blick_zu": "Schillerstraße"})
        e = od.eintraege(None, roh=[x])[0]
        self.assertEqual((e["breite"], e["unsicherheit_m"], e["seite"], e["neu"]), (51.189, 10, "weingartstrasse", True))
        self.assertIn("verkehr_grad", e["ausrichtung"])
        with self.assertRaises(ValueError):
            od.eintraege(None, roh=[eintrag(punkt={"breite": 51.2, "laenge": 6.69})])
        with self.assertRaises(ValueError):
            od.eintraege(None, roh=[eintrag("Gibtsnichtstraße", None)])


class AufDenSeiten(unittest.TestCase):
    """Ein Eintrag in einer neuen und einer in einer schon gemessenen Straße."""

    @classmethod
    def setUpClass(cls):
        cls.start, cls.verz = beispiel(), ov.Verzeichnis()
        cls.vorher = copy.deepcopy(cls.start)
        cls.ohne = od.eintraege(cls.start, roh=[eintrag(), eintrag("Villestraße", None)])
        cls.weg = od.eintraege(cls.start, roh=[eintrag(abgehaengt="2027-01-10")])

    def test_start_json_bleibt_unveraendert(self):
        for f in (sb.startseite, sb.kartenseite, ov.bauen):
            f(*((self.start, self.verz, self.ohne)))
        self.assertEqual(self.start, self.vorher)

    def test_seiten(self):
        self.assertEqual([(x["seite"], x["neu"]) for x in self.ohne], [("villestrasse", False), ("weingartstrasse", True)])
        self.assertEqual([od.adresse(x) for x in self.ohne], ["standorte/villestrasse.html#o-villestraße", "standorte/weingartstrasse.html"])

    def test_karte_und_liste(self):
        h = sb.kartenseite(self.start, self.verz, self.ohne)
        self.assertIn("5 Messungen an 3 Messstellen, dazu 2 laufende Messungen.", h)
        self.assertEqual(len(re.findall(r'class="ort laeuft', h)), 2)
        self.assertEqual(h.count("<circle"), len(sb.punkte(self.start)) + 1)  # die farbigen Punkte bleiben, dazu der leere Kreis der Unsicherheit
        self.assertIn('<li><span class="punkt laeuft"></span>Messung läuft<span class="anzahl" data-anzahl="laeuft">2</span></li>', h)
        zeilen = re.findall(r"<tr data-nr.*?</tr>", h)
        self.assertEqual(len(zeilen), 7)
        self.assertEqual([i for i, z in enumerate(zeilen) if "Messung läuft" in z], [5, 6])  # nach dem Namen, hinter den Messungen derselben Straße
        self.assertEqual(zeilen[6].count("–"), 6)
        self.assertIn(f'<h3 data-feld="name">{sb.e(sb.titel(next(m for m in self.start["messungen"] if m["id"] == self.start["neueste"][0])))}</h3>', h)

    def test_startseite(self):
        h = sb.startseite(self.start, self.verz, self.ohne)
        self.assertIn("<h3>Laufende Messungen</h3>", h)
        self.assertIn('<a href="standorte/weingartstrasse.html"><span class="punkt laeuft"></span>Weingartstraße</a>', h)
        self.assertIn("Ergebnisse von 3 Messstellen", h)

    def test_leere_liste_ohne_reste(self):
        for h in (sb.startseite(self.start, self.verz), sb.kartenseite(self.start, self.verz)):
            for rest in ("aufende Messung", "Messung läuft", "Daten stehen aus", "laeuft", 'data-feld="status"', "undefined", "None"):
                self.assertNotIn(rest, h)
        self.assertEqual(od.eintraege(self.start, roh=[]), [])
        self.assertEqual([sb.laufende([]), od.zusatz([])], ["", ""])
        self.assertEqual(ov.bauen(self.start, self.verz), ov.bauen(self.start, self.verz, []))

    def test_daten_stehen_aus(self):
        h = sb.startseite(self.start, self.verz, self.weg)
        self.assertNotIn("Laufende Messungen", h)
        self.assertIn('data-anzahl="steht-aus">1<', h)
        h = sb.kartenseite(self.start, self.verz, self.weg)
        self.assertIn("5 Messungen an 3 Messstellen. Auf", h)
        self.assertIn("<small>Daten stehen aus, Foto vom 21.12.2026</small>", h)
        self.assertNotIn("Messung läuft", h)
        h = st.neue_seite("weingartstrasse", self.start, self.weg)
        self.assertIn("Die Messung ist beendet, die Daten liegen noch nicht vor.", h)
        self.assertNotIn("Messung läuft", h)
        self.assertEqual([od.zusatz(self.ohne[:1]), od.zusatz(self.weg + self.ohne)], [", dazu eine laufende Messung", ", dazu 2 laufende Messungen"])

    def test_verzeichnis(self):
        d = ov.bauen(self.start, self.verz, self.ohne)
        self.assertEqual(sorted(d), ["bezirke", "orte", "quelle", "seiten", "strassen"])
        self.assertEqual(d["seiten"][-2:], [x["id"] for x in self.ohne])
        namen = {s[0]: s for s in d["strassen"]}
        self.assertNotIn("Weingartstraße", namen)
        self.assertIn("Weingartstraße", {s[0] for s in ov.bauen(self.start, self.verz)["strassen"]})
        nah = [d["seiten"][i] for i, _ in namen["Schillerstraße"][3]]
        self.assertEqual(nah[0], "o-weingartstraße")
        self.assertEqual(len([s for s in nah if not s.startswith("o-")]), 3)  # die drei nächsten mit Daten bleiben
        vorher = {o[0]: o for o in ov.bauen(self.start, self.verz)["orte"]}
        for o in d["orte"]:
            self.assertEqual(o[3], vorher[o[0]][3], o[0])  # die Zahl der Messstellen zählt nur Messungen mit Daten
        teil = next(o for o in d["orte"] if o[0] == "Dreikönigenviertel")
        self.assertEqual((teil[3], teil[6:]), (0, ["Messung läuft"]) if not vorher["Dreikönigenviertel"][3] else (vorher["Dreikönigenviertel"][3], []))
        self.assertIn("Dreikönigenviertel", ov.suchorte(self.verz, self.ohne[1]))

    def test_naechste_verdraengen_nichts(self):
        stellen = [(0, (100, 0)), (1, (200, 0)), (2, (300, 0)), (3, (400, 0))]
        self.assertEqual(ov.naechste([(0, 0)], stellen, ohne=[(4, (250, 0)), (5, (350, 0))]), [[0, 1], [1, 2], [4, 2], [2, 3]])


class Strassenseite(unittest.TestCase):
    @staticmethod
    def start():
        ms = [{"id": f"e-{i}", "seite": f"s{i}", "name": f"S{i}-Weg", "limit": 30, "breite": 51.18, "laenge": 6.70 + 0.01 * i, "zeiten": {"alle": {"v85": 33}}} for i in range(6)]
        return {"messungen": ms, "karte": {m["seite"]: m["id"] for m in ms}}

    @staticmethod
    def x(seite, laenge, neu=True):
        return {"id": "o-" + seite, "seite": seite, "name": seite, "neu": neu, "laeuft": True, "status": od.LAEUFT, "breite": 51.18, "laenge": laenge}

    def test_nachbarn_kommen_dazu(self):
        ohne = [self.x("neu", 6.7055), self.x("s2", 6.7205, False), self.x("fern", 6.76)]
        self.assertEqual([m["id"] for m in st.nachbarn("s0", self.start(), ohne=ohne)], ["o-neu", "e-1", "e-2", "o-s2", "e-3", "e-4"])
        self.assertEqual([m["id"] for m in st.nachbarn("neu", self.start(), ohne=ohne)], ["e-1", "e-0", "e-2", "o-s2", "e-3"])  # eigene Seite einer laufenden Messung
        h = st.nachbarn_html("s0", self.start(), ohne)
        self.assertIn("<h2>Messstellen in der Nähe</h2>", h)
        self.assertIn('<a href="neu.html">', h)
        self.assertIn('<a href="s2.html#o-s2">', h)
        self.assertEqual(h.count("<span>Messung läuft</span>"), 2)

    def test_neue_seite(self):
        ohne = od.eintraege(self.start(), roh=[eintrag()])
        h = st.neue_seite("weingartstrasse", self.start(), ohne)
        for s in ("<h1>Weingartstraße</h1>", "<h2>Messung läuft</h2>", "Foto vom 21.12.2026", "Hier misst gerade ein Display der Stadt Neuss.", "data-lagekarte", "Messstellen in der Nähe",
                  "alle Rechte vorbehalten" if ohne[0]["rechte"] else "figcaption"):
            self.assertIn(s, h)
        for s in ("Genauer hinsehen", "data-messwahl", "data-hist", "None", "Tempolimit", "seit "):
            self.assertNotIn(s, h.split("<footer")[0])

    def test_vorhandene_seite(self):
        o = od.eintraege({"messungen": [Zuordnung.m("kuhweg", "Kuhweg", 51.172, 6.751)]}, roh=[eintrag("Kuhweg", "48")])[0]
        m = {"id": "e-1", "zeiten": {"alle": {"v85": 30, "quote": 80.0}}, "von": "2025-01-01T00:00:00", "bis": "2025-02-01T00:00:00", "richtung": None, "verdeckt": False, "limit": 30,
             "limitwechsel": None, "bedenken": [], "einhaltung_unbekannt": False, "breite": 51.172, "laenge": 6.751}
        self.assertEqual(st.liste([m], 0), "")
        h = st.liste([m], 0, [o])
        self.assertIn('<a href="#o-kuhweg"><strong>Foto vom 21.12.2026</strong><span>Höhe Nr. 48</span>', h)
        self.assertRegex(h, r'data-messung-link="e-1" aria-current=true')  # vorausgewählt bleibt die Messung mit Daten
        self.assertIn('id="o-kuhweg"', st.laufend(o))
        self.assertIn("In dieser Straße misst gerade", st.laufend(o))

    def test_ungenaue_lage(self):
        o = od.eintraege(None, roh=[eintrag("Weckhovener Straße", None)])[0]
        self.assertGreater(o["unsicherheit_m"], karten.UNGENAU_M)
        self.assertIn("Lage ungenau", st.laufend(o))


@unittest.skipUnless(shutil.which("node"), "node fehlt")
class JavaScript(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.start = beispiel()
        verz = ov.Verzeichnis()
        cls.ohne = od.eintraege(cls.start, roh=[eintrag(), eintrag("Villestraße", None)])
        cls.m = sb.daten_js(cls.start, verz, cls.ohne)["m"]
        cls.v = ov.bauen(cls.start, verz, cls.ohne)

    def js(self, ausdruck, **daten):
        code = f'const a = require({json.dumps(os.path.join(HIER, "site", "start.js"))}); const d = JSON.parse(require("fs").readFileSync(0, "utf8")); console.log(JSON.stringify({ausdruck}));'
        return json.loads(subprocess.run(["node", "-e", code], input=json.dumps(dict(daten, m=self.m)).encode(), check=True, stdout=subprocess.PIPE).stdout.decode("utf-8"))

    def test_suche(self):
        neu, alt = (self.js("a.sucheAlles(d.m, d.v, d.q, 7).treffer", v=self.v, q=q)[0] for q in ("Weingartstr.", "Villestraße"))
        self.assertEqual((neu["art"], neu["x"]["nr"]), ("messung", [6]))
        self.assertEqual(alt["x"]["nr"], [5, 4, 3])  # die laufende zuerst, dann die neueste
        self.assertEqual(self.js("d.x.map(x => a.strassenAngabe(d.m, x))", x=[neu["x"], alt["x"]]), ["Messung läuft", "2 Messungen, Messung läuft"])
        self.assertEqual(self.js("[a.passtMessung(d.m[6], 'Dreikönigenviertel'), a.passtMessung(d.m[6], 'Norf')]"), [True, False])
        self.assertEqual(self.js("[['A', 'Stadtteil', [], 0, [], [], 'Messung läuft'], ['B', 'Stadtteil', [], 1, [], []], ['C', 'Stadtteil', [], 0, [], []]].map(a.ortAngabe)"),
                         ["Stadtteil, Messung läuft", "Stadtteil, 1 Messstelle", "Stadtteil, keine Messung"])

    def test_kartenpunkte_wie_ohne_javascript(self):
        nr = self.js("a.kartenpunkte(d.m, d.m.map((_, i) => i))")
        self.assertEqual(sorted(nr), sorted(p["nr"] for p in sb.punkte(self.start, "", self.ohne)))
        self.assertEqual(nr[-2:], [5, 6])

    def test_zaehltext(self):
        self.assertEqual(self.js("[[0, 1, 2, 5, 6], [0, 5], [0], [6], [5, 6], []].map(n => a.zaehltext(d.m, n))"),
                         ["3 Messungen, dazu 2 laufende Messungen", "1 Messung, dazu eine laufende Messung", "1 Messung", "Eine laufende Messung", "2 laufende Messungen",
                          "Keine Messung passt zu dieser Auswahl."])

    def test_displays_verdecken_nichts(self):
        schilder, punkte = [{"x": 10, "y": 10}, {"x": 11, "y": 10}, {"x": 90, "y": 90}], [{"x": 10, "y": 10}, {"x": 10, "y": -8}, {"x": 26, "y": 0}]
        b, h = karten.TAFEL_HALB
        for m in (0.4, 1, 5):
            v = karten.plaetze(schilder, punkte, m)
            self.assertEqual(self.js("a.plaetze(d.s, d.p, d.k)", s=schilder, p=punkte, k=m), [list(x) for x in v])
            mitten = [(s["x"] * m + dx, s["y"] * m + dy) for s, (dx, dy) in zip(schilder, v)]
            for i, (x, y) in enumerate(mitten):
                for p in punkte:  # der ganze Punkt (Radius 8) bleibt frei
                    self.assertGreater(math.hypot(max(abs(x - p["x"] * m) - b, 0), max(abs(y - p["y"] * m) - h, 0)), 8)
                for u, w in mitten[:i]:
                    self.assertTrue(abs(x - u) > 2 * b or abs(y - w) > 2 * h)
        self.assertEqual(v[2], karten.TAFEL_PLAETZE[0])  # wo Platz ist: über dem Ort

    def test_display_gleich_gezeichnet(self):
        self.assertEqual(self.js("d.v.map(v => a.display(v[0], v[1]))", v=karten.TAFEL_PLAETZE), [karten.display(*v) for v in karten.TAFEL_PLAETZE])
        for v in karten.TAFEL_PLAETZE:  # die Spitze ragt aus dem Display heraus
            self.assertTrue(abs(v[0]) > karten.TAFEL_HALB[0] + 3 or abs(v[1]) > karten.TAFEL_HALB[1] + 3)


if __name__ == "__main__":
    unittest.main()
