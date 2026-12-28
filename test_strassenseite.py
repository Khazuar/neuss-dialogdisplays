# SPDX-License-Identifier: MIT
"""Tests für strassenseite.py (oberer Teil der Straßenseiten), die Abschnittsdateien aus seiten_bauen.py und die Adressen in site/seite.js.
Ablauf: python3 -m unittest test_strassenseite"""
import copy
import json
import os
import re
import shutil
import subprocess
import unittest

import seiten_bauen as s
import strassenseite as st
from test_seiten import zeile

HIER = os.path.dirname(os.path.abspath(__file__))
NODE = shutil.which("node")


def hist(ab, *anzahl):
    return {"ab_kmh": ab, "anzahl": list(anzahl)}


def eintrag(mid="a-1", limit=30, v85=36, quote=70.0, ab=5, status="identisch", von="2024-01-01T00:00:00", bis="2024-02-01T00:00:00", stunden=700.0, **mehr):
    h = hist(ab, *([10] * 40))
    block = {"anzahl_fahrzeuge": 400, "geschwindigkeit_kmh": {"mittel": 25, "v85": v85, "v95": v85 + 4, "v99": v85 + 8},
             "einhaltung": {"einhaltungsquote_prozent": quote}, "raten": {"fahrzeuge_je_stunde": 400 / stunden, "ueber_limit_plus_toleranz_je_stunde": 1.25},
             "histogramm": h}
    nacht = copy.deepcopy(dict(block, anzahl_fahrzeuge=50, geschwindigkeit_kmh=dict(block["geschwindigkeit_kmh"], v85=v85 + 5)))
    row = dict(copy.deepcopy(block), tempolimit_kmh=limit, bereinigt=copy.deepcopy(block), teilzeitraeume={"nacht": nacht}, standort="X", datei="x.dsd")
    return dict({"id": mid, "rel": "X", "row": row, "meta_messung": None, "metadaten": {}, "zellen": None,
                 "einsatz_daten": {"id": "e" + mid[1:], "von_zeit": von, "bis_zeit": bis, "fahrtrichtung": "GV", "status": status}}, **mehr)


class Kopf(unittest.TestCase):
    def test_satz_und_zeitraum(self):
        x = st.messung(eintrag())
        self.assertEqual(re.sub("<[^>]+>", "", st.satz(x)), "85 von 100 Fahrzeugen fuhren höchstens 36 km/h. Erlaubt sind 30. Das Limit hielten 70 von 100 ein.")
        self.assertEqual(x["richtung"], "Grevenbroich")  # Kürzel der Dateien ausgeschrieben
        self.assertEqual(st.zeitraum_lang("2026-08-12", "2026-11-19"), "12. August bis 19. November 2026")
        self.assertEqual(st.zeitraum_lang("2025-12-02", "2026-03-01"), "2. Dezember 2025 bis 1. März 2026")
        self.assertEqual(st.zeitraum_monate("2026-08-12", "2026-08-19"), "August 2026")
        self.assertEqual([st.abstand_text(v, 30) for v in (28, 30, 33)], ["V85, 2 km/h unter dem Limit", "V85, genau am Limit", "V85, 3 km/h über dem Limit"])

    def test_einhaltung_unbekannt(self):
        x = st.messung(eintrag(limit=10, ab=9))
        self.assertTrue(x["einhaltung_unbekannt"])
        h = st.ansicht(x)
        self.assertNotIn("Das Limit hielten", h)
        self.assertIn("erst ab 9 km/h", h)
        self.assertIn('<strong data-wert="quote">–</strong>', h)

    def test_bedenken(self):
        self.assertEqual(st.messung(eintrag())["bedenken"], [])
        self.assertIn("unsicher", st.messung(eintrag(status="unsicher"))["bedenken"][0])
        self.assertIn("Nur 3 Tage", st.messung(eintrag(bis="2024-01-04T00:00:00"))["bedenken"][0])
        self.assertIn("nicht plausibel", st.messung(eintrag(v85=90))["bedenken"][0])
        self.assertIn("nur etwa 50 Stunden", st.messung(eintrag(stunden=50.0))["bedenken"][0])

    def test_hinweise_sind_zugeklappt(self):
        for x, titel in ((eintrag(status="unsicher"), "Ort oder Zeitraum unsicher"), (eintrag(bis="2024-01-04T00:00:00"), "Zu kurz gemessen"),
                         (eintrag(v85=90), "Geschwindigkeiten nicht plausibel"), (eintrag(stunden=50.0), "Zu wenige Stunden aufgezeichnet"),
                         (eintrag(meta_messung={"geraet": {"verdeckte_messung": True}}), "Anzeige abgeschaltet oder verdeckt"),
                         (eintrag(einsatz_daten=None), "Zuordnung zur Straße nicht geklärt")):
            m = st.messung(x)
            h = st.ansicht(m)
            self.assertIn(f'<details class="notice"><summary>{titel}</summary><p>', h)
            self.assertNotIn('<p class="notice"', h)
            if m["bedenken"]:
                self.assertIn(f"<summary>{titel}, zählt nicht mit</summary>", st.ansicht(dict(m, ausschluss="x")))

    def test_grund_wenn_die_messung_nicht_mitzaehlt(self):
        x = dict(st.messung(eintrag(status="unsicher")), eigen_id="e-1")
        st.begruende(x, {"messungen": [{"id": "e-1", "ausschluss": "Ort oder Zeitraum unsicher", "begruendung": "Weil <es> so ist."}]})
        self.assertIn('Weil &lt;es&gt; so ist. Die Messung zählt deshalb', st.ansicht(x))
        self.assertIn('href="../nicht-gezaehlt.html#e-1"', st.ansicht(x))
        self.assertIn("Zählt in der Übersicht nicht mit: Ort oder Zeitraum unsicher", st.liste([x, st.messung(eintrag("a-2"))], 1))
        y = dict(st.messung(eintrag()), eigen_id="e-2")
        self.assertNotIn("nicht-gezaehlt", st.ansicht(st.begruende(y, None)))

    def test_vorauswahl_ist_die_juengste_belastbare(self):
        xs = [st.messung(eintrag("a-1")), st.messung(eintrag("a-2", von="2024-03-01T00:00:00", bis="2024-04-01T00:00:00")),
              st.messung(eintrag("a-3", von="2024-05-01T00:00:00", bis="2024-06-01T00:00:00", status="unsicher"))]
        self.assertEqual(st.vorauswahl(xs), 1)
        self.assertEqual(st.vorauswahl(xs[:2] + [dict(xs[2], belastbar=True)]), 2)  # etwa an einer Limitgrenze: ordentlich gemessen, nur ohne Vergleich mit dem Limit
        h = st.liste(xs, 1)
        self.assertLess(h.index("#a-3"), h.index("#a-1"))  # neueste zuerst
        self.assertEqual(re.search(r'data-messung-link="([^"]+)" aria-current', h).group(1), "a-2")
        self.assertEqual(st.liste(xs[:1], 0), "")

    def test_daten_je_tageszeit(self):
        d = st.daten_js(st.messung(eintrag()))
        self.assertEqual(sorted(d["zeiten"]), ["alle", "nacht"])  # nur Zeiten mit Fahrzeugen
        self.assertEqual((d["zeiten"]["nacht"]["v85"], d["zeiten"]["nacht"]["stufe"]), (41, "dunkelrot"))
        self.assertEqual(len(d["zeiten"]["alle"]["h"]), len(d["zeiten"]["nacht"]["h"]))
        self.assertAlmostEqual(sum(d["zeiten"]["alle"]["h"]), 1000, delta=1)

    def test_tagesverlauf_je_aufgezeichneter_stunde(self):
        z = {"tage": {"0|7": 2.0, "1|7": 2.0, "0|8": 0.5}, "z": {"0|7": [20, 8, 40, 4], "1|7": [30, 8], "0|8": [20, 3]}}
        v = st.tagesverlauf(z, 30)
        self.assertEqual(v[7], (5.0, 4.0))
        self.assertIsNone(v[8])  # weniger als eine Stunde aufgezeichnet
        self.assertEqual(st.tagesverlauf(dict(z, trocken={"tage": {"0|7": 1.0}, "z": {"0|7": [20, 3]}}), 30)[7], (3.0, 3.0))

    def test_vorschlag_beim_schulweg_nur_wo_es_beides_gibt(self):
        def html(z):
            return st.ansicht(st.messung(eintrag(zellen={"tage": {k: 1 for k in z}, "z": z, "r": {}})))
        beides = {"0|7": [30, 40], "14|7": [30, 40]}
        self.assertIn('data-ferienwahl hidden><span>Enthält auch Schulferien.</span>', html(beides))
        for z in ({"0|7": [30, 400]}, {"10|7": [30, 400]}, dict(beides, **{"14|7": [30, 5]}), {"0|7": [30, 40], "15|7": [30, 40], "10|8": [30, 40]}):
            self.assertNotIn("data-ferienwahl", html(z))  # nur eines, zu wenige Fahrzeuge, Samstag oder andere Stunde

    def test_ohne_fahrzeuge(self):
        m = eintrag()
        m["row"] = {"tempolimit_kmh": 30, "anzahl_fahrzeuge": 0}
        self.assertIn("keine auswertbaren Fahrzeugdaten", st.ansicht(st.messung(m)))


class Nachbarn(unittest.TestCase):
    @staticmethod
    def start():
        def m(seite, name, laenge, limit=30, **mehr):
            return dict({"id": "e-" + seite, "seite": seite, "name": name, "limit": limit, "von": "2025-01-01T00:00:00", "bis": "2025-02-01T00:00:00", "breite": 51.18, "laenge": laenge,
                         "einhaltung_unbekannt": False, "zeiten": {"alle": {"v85": 35, "einhaltung": 70.0}}}, **mehr)
        ms = [m("a", "A-Weg", 6.70), m("b", "B & Co", 6.71), m("c", "C-Weg", 6.72, None), m("a-2", "A-Weg (östliche Stelle)", 6.90), m("d", "D-Weg", None, breite=None),
              m("unsicher", "U-Weg", 6.701)]
        return {"messungen": ms, "karte": {x["seite"]: x["id"] for x in ms if x["seite"] != "unsicher"}}

    def test_dieselbe_strasse_zuerst_dann_nach_entfernung(self):
        self.assertEqual([x["seite"] for x in st.nachbarn("a", self.start())], ["a-2", "b", "c"])  # ohne Lage und was nicht mitzählt, fehlt
        self.assertEqual([x["seite"] for x in st.nachbarn("unsicher", self.start(), 2)], ["a", "b"])
        self.assertEqual(st.nachbarn("d", self.start()), [])

    def test_html(self):
        h = st.nachbarn_html("a", self.start())
        self.assertIn('<strong>B &amp; Co</strong></span><span>Tempo 30, V85 35</span>', h)
        self.assertNotIn("None", h)
        self.assertEqual([st.nachbarn_html(*x) for x in (("d", self.start()), ("a", None), ("a", {"messungen": []}))], [""] * 3)


class Einordnung(unittest.TestCase):
    def test_median_aller_messungen_neben_der_quote(self):
        start = {"zeitraeume": {"alle": {"einhaltung_median": 74.68}, "nacht": {"einhaltung_median": 60.7}}}
        x = {"limit": 30, "bedenken": [], "einhaltung_unbekannt": False, "zeiten": {"alle": {}, "nacht": {}, "abend": {}}}
        x["vergleich"] = st.vergleich(x, start)
        self.assertEqual(st.vergleich_text(x, "alle"), "Median aller Messungen: 75 %")
        self.assertEqual(st.vergleich_text(x, "nacht"), "Median aller Messungen zu dieser Zeit: 61 %")
        self.assertEqual(st.vergleich_text(x, "abend"), "")
        for anders in ({"limit": None}, {"bedenken": ["x"]}, {"einhaltung_unbekannt": True}):
            self.assertEqual(st.vergleich(dict(x, **anders), start), {})
        self.assertEqual(st.vergleich(x, None), {})


class Stellen(unittest.TestCase):
    def test_name_aus_der_lage_sonst_himmelsrichtung(self):
        def lage(text, ost=0, nord=0):
            return {"beschreibung": text, "utm32_ost": ost, "utm32_nord": nord}
        self.assertEqual(s.stellen_name(lage("an der Kreuzung mit Kuhweg"), []), "nahe Kuhweg")
        self.assertEqual(s.stellen_name(lage("Hausnummer 109 im Verzeichnis"), []), "Höhe Nr. 109")
        self.assertEqual(s.stellen_name(lage("Mitte der Straße", 200, 50), [lage("", 0, 0), None]), "östliche Stelle")
        self.assertEqual(s.stellen_name(lage("Mitte der Straße", 10, -50), [lage("", 0, 0)]), "südliche Stelle")
        self.assertIsNone(s.stellen_name(None, [lage("")]))


class Einschwingen(unittest.TestCase):
    def test_grosser_sprung_ist_kein_einspielen(self):
        def es(a, **mehr):
            return {"urteil": "einschwingen", "stabil_tage": 21, "mittel": dict({"a": a, "tau": 7.0, "belegt": True}, **mehr), "v85": {"a": a, "tau": 7.0, "belegt": True}}
        self.assertIn("im Mittel etwa 4,0&nbsp;km/h schneller als später. Der stabile Stand war nach etwa 21 Tagen erreicht.", s.einschwingen_urteil(es(4)))
        self.assertIn("lag die V85 etwa 4,0&nbsp;km/h niedriger", s.einschwingen_urteil(es(-4, belegt=False)))
        t = s.einschwingen_urteil(es(-24.7))
        self.assertIn("belegt ist die Ursache nicht", t)
        self.assertNotIn("stabile Stand", t)


class Fahrzeugzahlen(unittest.TestCase):
    def test_von_der_datei_bis_zu_den_vollen_stunden(self):
        m = {"id": "e-1", "einsatz": True, "row": {"fahrzeuge_in_datei": 49180, "bereinigt": {"anzahl_fahrzeuge": 45412, "fahrzeuge_in_regenstunden": 3728, "regenstunden_weggelassen": 43}},
             "zellen": {"trocken": {"z": {"0|7": [30, 45000, 31, 290]}}, "z": {"0|7": [30, 9]}}}
        h = s.fahrzeugzahlen(m)
        self.assertEqual(re.findall(r'class="num">([\d.]+)<', h), ["49.180", "49.140", "45.412", "45.290"])
        self.assertIn("steht oben auf der Seite", h)
        m["row"]["bereinigt"] = {"anzahl_fahrzeuge": 49140}  # ohne Regenabzug: alle Stunden
        self.assertEqual(re.findall(r'class="num">([\d.]+)<', s.fahrzeugzahlen(m)), ["49.180", "49.140", "9"])
        self.assertEqual(s.fahrzeugzahlen({"row": {}}), "")


class Abschnitte(unittest.TestCase):
    def test_jeder_verweis_hat_seine_datei(self):
        teile = {}
        rel = "07_2024_ Einsteinstraße"
        m = s.messung_eintrag(rel, zeile(), {"standorte": {rel: {"messungen": []}}}, {}, {})
        h = s.standortseite("Einsteinstraße", [m], teile=teile)
        self.assertEqual(sorted(re.findall(r'href="teile/([^"]+)"', h)), sorted(teile))
        for datei, t in teile.items():
            self.assertIn('name="robots" content="noindex"', t)
            self.assertEqual(t.count('<div id="teil"'), 1)
            for ziel in re.findall(r' (?:href|src)="([^"]+)"', t):  # alles liegt zwei Ebenen höher oder ist die Straßenseite
                self.assertRegex(ziel, r"^(https?://|\.\./|#)", (datei, ziel))

    def test_verweise_im_abschnitt(self):
        self.assertEqual(s._tiefer('<a href="#e-1/daten"><a href="x.html#y"><img src="../k.svg"><a href="https://a.de/">', "strasse"),
                         '<a href="../strasse.html#e-1/daten"><a href="../x.html#y"><img src="../../k.svg"><a href="https://a.de/">')
        self.assertEqual(s._tiefer('<tr id="MS-1"><a href="#MS-1">', "strasse"), '<tr id="MS-1"><a href="#MS-1">')

    def test_eigene_auswertung_gleich_auslesung_hat_beide_ids(self):
        rel = "07_2024_ Einsteinstraße"
        m = s.messung_eintrag(rel, zeile(), {"standorte": {rel: {"messungen": []}}}, {}, {})
        m["einsatz_daten"] = {"id": "e-07-2024-einsteinstrasse-15", "von": "2024-07-24", "bis": "2024-12-04", "von_zeit": "2024-07-24T09:48:27",
                              "bis_zeit": "2024-12-04T10:38:55", "status": "identisch", "limit": 30, "abschnitte": []}
        self.assertIn('<option value="a-07-2024-einsteinstrasse-15" data-auch="e-07-2024-einsteinstrasse-15" selected>', s.standortseite("Einsteinstraße", [m]))


@unittest.skipUnless(NODE, "node fehlt")
class Adressen(unittest.TestCase):
    def test_alte_und_neue_adressen(self):
        js = """const a=require('./site/seite.js'); const ids={'e-1':'a-1','a-1':'a-1','s-1':'s-1'}, arten=['daten','gefaehrdung','verwaltung','einschwingen'];
        console.log(JSON.stringify(process.argv.slice(1).map(h=>a.zerlege(h,x=>ids[x]||null,arten))));"""
        faelle = [("#e-1", ("a-1", None, None, "kommend")), ("#a-1/analyse/gehend", ("a-1", None, None, "gehend")), ("#a-1/gegenverkehr", ("a-1", None, None, "gehend")), ("#m-1/messung", ("a-1", "daten", None, "kommend")),
                  ("#s-1/vergleich", ("s-1", "verwaltung", None, "kommend")), ("#a-1/laerm", ("a-1", "gefaehrdung", "laerm", "kommend")),
                  ("#a-1/allgemein", ("a-1", "daten", None, "kommend")), ("", (None, None, None, "kommend")), ("#%E0%A4%A", (None, None, None, "kommend"))]
        aus = json.loads(subprocess.run([NODE, "-e", js] + [f for f, _ in faelle], cwd=HIER, stdout=subprocess.PIPE, check=True).stdout.decode("utf-8"))
        for (adresse, soll), ist in zip(faelle, aus):
            self.assertEqual((ist["eintrag"], ist["abschnitt"], ist["anker"], ist["seite"]), soll, adresse)
            self.assertEqual(ist["mehr"], "analyse" in adresse)  # früherer Abschnitt „Eigene Auswahl“: öffnet die Filter oben

    def test_filter_in_der_adresse(self):
        js = "console.log(JSON.stringify(require('./site/seite.js').zerlege('#e-1/zeit-nacht/tage-samstag/ferien-nein/abschnitt-2/daten/gehend',x=>x==='e-1'?x:null,['daten'])))"
        ist = json.loads(subprocess.run([NODE, "-e", js], cwd=HIER, stdout=subprocess.PIPE, check=True).stdout.decode("utf-8"))
        self.assertEqual((ist["filter"], ist["abschnitt"], ist["seite"]), ({"zeit": "nacht", "tage": "samstag", "ferien": "nein", "abschnitt": "2"}, "daten", "gehend"))


@unittest.skipUnless(NODE, "node fehlt")
class Auswahl(unittest.TestCase):
    """Was site/seite.js für weitere Filter selbst rechnet, passt zu den fertigen Werten aus strassenseite.py."""
    ZELLEN = {"v": 1, "limit": 30, "tage": {"0|7": 10, "5|7": 10, "0|23": 5}, "z": {"0|7": [20, 60, 30, 20, 40, 20], "5|7": [32, 400], "0|23": [28, 10]}, "r": {},
              "ampel": {"gruen": {"tage": {"0|7": 4}, "z": {"0|7": [30, 20, 40, 20]}, "r": {}}, "takt": {"tage": {"0|7": 10}, "z": {"0|7": [20, 60, 30, 20, 40, 20]}, "r": {}}}}

    def rechne(self, zellen=None, **f):
        js = ("const s=require('./site/seite.js'),A=require('./site/filter.js'),[q,f]=process.argv.slice(1).map(x=>JSON.parse(x));"
              "console.log(JSON.stringify(s.rechne(A,q,f,q.limit,50)))")
        f = dict({"zeit": "alle", "tage": "alle", "wetter": "alle", "ferien": "alle", "ampel": "alle", "abschnitt": "alle"}, **f)
        return json.loads(subprocess.run([NODE, "-e", js, json.dumps(zellen or self.ZELLEN), json.dumps(f)], cwd=HIER, stdout=subprocess.PIPE, check=True).stdout.decode("utf-8"))

    def test_schulweg_ohne_wahl_der_tage_nur_werktage(self):
        x = self.rechne(zeit="schulweg")
        z = x["z"]
        self.assertEqual((z["n"], z["v85"], z["quote"], z["rate"], z["std"]), ("100", 40, "80 %", "2,0", [7]))  # 20 von 100 über 33 km/h in 10 Stunden
        self.assertEqual((z["abstand"], z["stufe"], z["wenige"]), ("V85, 10 km/h über dem Limit", "dunkelrot", True))
        self.assertEqual((len(z["h"]), z["h"][20], round(sum(z["h"]))), (51, 600, 1000))
        self.assertEqual(self.rechne(zeit="schulweg", tage="samstag")["z"]["v85"], 32)

    def test_schulferien(self):
        q = {"limit": 30, "tage": {"0|7": 10, "10|7": 5}, "z": {"0|7": [20, 60], "10|7": [40, 50]}, "r": {}}
        x = {f: self.rechne(q, zeit="schulweg", ferien=f) for f in ("alle", "ja", "nein")}
        self.assertEqual({f: (y["z"]["n"], y["z"]["v85"], y["z"]["je_stunde"]) for f, y in x.items()}, {"alle": ("110", 40, "7,3"), "ja": ("50", 40, "10"), "nein": ("60", 20, "6,0")})
        self.assertEqual((x["ja"]["verlauf"][7], x["nein"]["verlauf"][7]), ([10, 0], [6, 100]))  # der Tagesverlauf folgt der Auswahl

    def test_tagesverlauf_wie_in_python(self):
        v = self.rechne()["verlauf"]
        for h, p in enumerate(st.tagesverlauf(self.ZELLEN, 30)):
            self.assertEqual(None if p is None else [round(p[0], 6), round(100 * p[1] / p[0], 6)], None if v[h] is None else [round(a, 6) for a in v[h]])

    def test_ampelphase(self):
        z = self.rechne(ampel="gruen")["z"]
        self.assertEqual((z["n"], z["v85"], z["quote"], z["je_stunde"], z["rate"]), ("40", 40, "50 %", "10", "5,0"))  # je Stunde dieser Phase
        self.assertEqual(self.rechne(ampel="takt")["z"]["quote"], "80 %")
        self.assertEqual(self.rechne(ampel="rot")["z"]["abstand"], "Zu wenige Fahrzeuge")

    def test_hinweise_im_filterfeld_nur_wo_es_die_auswahl_gibt(self):
        h = st.leiste(st.messung(eintrag(zellen={"z": {}, "tage": {}})))
        self.assertNotIn("Ampel", h)
        self.assertNotIn("data-ampelhinweis", h)
        self.assertNotIn("Rauschboden", h)
        for zellen in ({"ampel": {"gruen": {}}, "r": {"0|7": [5, 1]}}, {"gehend": {"ampel": {"gruen": {}}}, "r": {"0|7": [5, 1]}}):
            h = st.leiste(st.messung(eintrag(zellen=dict({"z": {}, "tage": {}}, **zellen))))
            self.assertIn("data-ampelhinweis", h)
            self.assertIn("Rauschboden und einzelne Tempobereiche", h)

    def test_zu_wenige_fahrzeuge(self):
        x = self.rechne(zeit="nacht")["z"]
        self.assertEqual((x["n"], x["v85"], x["abstand"]), ("10", "–", "Zu wenige Fahrzeuge"))
        self.assertNotIn("h", x)


if __name__ == "__main__":
    unittest.main()
