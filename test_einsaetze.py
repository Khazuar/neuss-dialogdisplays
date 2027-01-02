# SPDX-License-Identifier: MIT
"""Tests fuer einsaetze.py (Teile den Messungen zuordnen, Einsaetze bilden, Brueche erklaeren).  Aufruf: python3 -m unittest -v"""
import datetime as dt
import os
import tempfile
import unittest

import bewegungen as B
import dsd2csv
import einsaetze as E
import test_bewegungen as TB

TAG = dt.timedelta(days=1)


def messung(mid, geraet="G", limit=50, brueche=(), verwaltung=()):
    """Messung (Auslesung) wie einsaetze.messungen_lesen; brueche: Bruchtage (date); verwaltung: Angaben der Mitteilungen."""
    return {"id": mid, "rel": mid, "datei": mid + ".dsd", "geraet": geraet, "limit": limit, "seite": mid, "name": mid, "fahrtrichtung": "",
            "brueche": [(i + 2, d, 1.0) for i, d in enumerate(brueche)], "verwaltung": list(verwaltung), "zeile": None, "ort": (51.2, 6.7)}


def tz(i, h=0):
    return dt.datetime.combine(TB.tag(i), dt.time(h))


def teil(von, bis, dateien, hist, fz_h=50.0):
    """Teil eines Aufenthalts (von, bis: Tagesindizes ab TB.BASIS); dateien: {Messung: Tage}, die Dateien in dieser Reihenfolge nacheinander."""
    tage = bis - von + 1
    info, ab = {}, von
    for mid, n in dateien.items():
        info[mid] = {"fahrzeuge": 1000 * n, "tage": n, "von": tz(ab).isoformat(), "bis": tz(ab + n - 1, 23).isoformat(), "rekonstruiert": 0}
        ab += n
    return {"von": tz(von).isoformat(), "bis": tz(bis, 23).isoformat(), "tage": tage, "fahrzeuge": 1000 * tage, "dateien": info,
            "merkmal": {"hist": hist, "fz_h": fz_h, "v85": 40, "n": 1000, "tage": tage}}


def aufenthalt(nr, teile, beginn=None):
    return {"nr": nr, "von": teile[0]["von"], "bis": teile[-1]["bis"], "beginn": beginn, "ende": None, "konfidenz": "ungeprueft",
            "brueche": [{"datum": t["von"][:10], "wahrscheinlichkeit": 1.0} for t in teile[1:]], "teile": teile, "zeilen": [],
            "voll_ohne_fahrzeuge": []}


HA, HB, HC = {"20": 50, "22": 50}, {"14": 60, "15": 40}, {"30": 100}


def synthetisch():
    """Auslesen, dann umhaengen: m-a (Standort A) bis zum Auslesen an Tag 20 um 9 Uhr; die Datei m-b beginnt dort, das Geraet haengt aber noch
    bis Tag 30 um 10 Uhr bei A und erst danach bei B."""
    x = TB.geraet([(TB.um(0, 0), TB.um(20, 9), TB.A, 0), (TB.um(20, 9, 5), TB.um(30, 10), TB.A, 1),
                   (TB.um(30, 10, 45), TB.um(60, 23, 59), TB.Bo, 1)], ["m-a", "m-b"])
    B.erkennen([x])
    return x, B._json({"aktionstage": {}, "geraete": [B.geraet_ausgabe(x)]})


class Zuordnung(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.x, cls.bew = synthetisch()
        cls.ms = [messung("m-a"), messung("m-b", brueche=[TB.tag(31)])]
        cls.ein, cls.nicht, cls.ohne, cls.teile = E.einsaetze_bilden(cls.bew["geraete"], cls.ms, {})
        cls.von = {e["messung"]: e for e in cls.ein}

    def test_auslesen_dann_umhaengen(self):
        ea, eb = self.von["m-a"], self.von["m-b"]
        self.assertEqual(ea["status"], "abgeleitet")
        self.assertEqual([(t["messung"], t["herkunft"]) for t in ea["teile"]], [("m-a", "eigen"), ("m-b", "andere_messung")])
        self.assertEqual(eb["status"], "gekuerzt")
        self.assertEqual([a["an"] for a in eb["abgegeben"]], ["e-a"])
        self.assertEqual(eb["beginn"]["art"], "bewegung")
        self.assertEqual(eb["beginn"]["bewegung"]["stufe"], "umhaengen")
        self.assertEqual(ea["ende"]["bewegung"]["stufe"], "umhaengen")
        # minutengenau: der Einsatz an A endet vor der Luecke, der an B beginnt nach ihr
        self.assertLess(dt.datetime.fromisoformat(ea["bis_zeit"]), TB.um(30, 10, 5))
        self.assertGreater(dt.datetime.fromisoformat(eb["von_zeit"]), TB.um(30, 10, 40))
        self.assertEqual(self.nicht, [])
        self.assertEqual(self.ohne, [])

    def test_jedes_fahrzeug_in_genau_einem_einsatz(self):
        n = 0
        for e in self.ein:
            auftrag = E._auftrag(e, self.teile[e["id"]], None, (51.2, 6.7))
            n += sum(sum(z[4][1::2]) for a in auftrag["abschnitte"] for z in a["zeilen"])
        self.assertEqual(n, len(self.x["s"]))

    def test_bewegung_erklaert_den_bruch_der_messung(self):
        br = E.brueche_der_messungen(self.ms, self.bew["geraete"], [], {})
        self.assertEqual(len(br), 1)
        self.assertEqual((br[0]["zuordnung"]["art"], br[0]["zuordnung"]["stufe"]), ("bewegung", "belegt"))
        self.assertIn("Umhängen", br[0]["zuordnung"]["text"])

    def test_eigene_auswertung_ohne_regenstunden_stadt_mit_allen(self):
        e = self.von["m-a"]
        auftrag = E._auftrag(e, self.teile[e["id"]], None, (51.2, 6.7))
        eigen = E.einsatz_rechnen(auftrag)
        stadt = E.einsatz_rechnen(dict(auftrag, status="stadt"))
        ke, ks = eigen["kennzahlen"]["bereinigt"], stadt["kennzahlen"]["bereinigt"]
        self.assertGreater(ke["regenstunden_weggelassen"], 0)
        self.assertEqual(ke["anzahl_fahrzeuge"] + ke["fahrzeuge_in_regenstunden"], ks["anzahl_fahrzeuge"])
        self.assertNotIn("regenstunden_weggelassen", ks)
        self.assertTrue({"trocken", "regentage", "trockentage"} <= set(eigen["zellen"]))
        # Aggregat: dazu die Fenster ohne Regen und die Fahrzeuge darin; die Kennzahlen zaehlen genau diese
        self.assertTrue(all(len(z) == 9 for z in eigen["aggregat"]))
        self.assertEqual(sum(sum(z[8][1::2]) for z in eigen["aggregat"]), ke["anzahl_fahrzeuge"])
        teil = [z for z in eigen["aggregat"] if z[7] not in (0, 63)]
        self.assertTrue(teil)  # Stunden, von denen nur ein Teil ohne Regen ist
        self.assertEqual(ke["raten"]["stunden"], round(sum(bin(z[7]).count("1") for z in eigen["aggregat"] if z[4]) / 6, 2))
        self.assertIn("trocken", stadt["zellen"])
        self.assertNotIn("regentage", stadt["zellen"])

    def test_einsatz_rechnen(self):
        e = self.von["m-a"]
        auftrag = E._auftrag(e, self.teile[e["id"]], None, (51.2, 6.7))
        erg = E.einsatz_rechnen(auftrag)
        k = erg["kennzahlen"]
        n = sum(sum(z[4][1::2]) for a in auftrag["abschnitte"] for z in a["zeilen"])
        regen = k["bereinigt"].get("fahrzeuge_in_regenstunden", 0)  # eigene Auswertung: Kennzahlen ohne Regenstunden
        self.assertEqual(k["bereinigt"]["anzahl_fahrzeuge"] + regen + k["rauschen"].get("abgezogen_fahrzeuge", 0), n)
        self.assertIn("raten", k["bereinigt"])
        self.assertEqual(sum(sum(z[6][1::2]) for z in erg["aggregat"]), k["bereinigt"]["anzahl_fahrzeuge"] + regen)  # Aggregat: alle Stunden
        with tempfile.TemporaryDirectory() as ordner:  # ueber den Zwischenspeicher: beim zweiten Mal aus dem Speicher, dasselbe Ergebnis
            _, erst, _ = E._arbeit((auftrag, ordner))
            _, zweit, benutzt = E._arbeit((auftrag, ordner))
            self.assertEqual(erst, zweit)
            self.assertIn("einsatz", {x[0] for x in benutzt})


def angabe(bezeichnung, zeitraum=None, dokument="https://ris/x"):
    """Angabe einer Mitteilung wie in belege/metadaten.json (verwaltung[])."""
    v = {"bezeichnung": bezeichnung, "quellen": [{"dokument": dokument}], "v85_kmh": 40}
    if zeitraum:
        v["zeitraum"] = [d.isoformat() for d in zeitraum]
    return v


class Staedtische(unittest.TestCase):
    """Staedtische Auswertungen: Zeitraum der Verwaltung (Mitteilung, sonst Auswertungs-PDF, sonst ganze Auslesung) auf dem Gesamtstrom."""

    @classmethod
    def setUpClass(cls):
        cls.x, cls.bew = synthetisch()
        # Die Mitteilung zu m-b nennt den Zeitraum ab dem Auslesen (Tag 20); das Geraet hing aber bis Tag 30 noch bei A
        cls.ms = [messung("m-a", verwaltung=[angabe("A")]),
                  messung("m-b", brueche=[TB.tag(31)], verwaltung=[angabe("B", (TB.tag(20), TB.tag(60)))])]
        cls.ein = E.einsaetze_bilden(cls.bew["geraete"], cls.ms, {})[0]
        cls.st, cls.stuecke = E.staedtische_bilden(cls.ms, cls.bew["geraete"], cls.ein)
        cls.von = {s["id"]: s for s in cls.st}

    def test_je_angabe_eine_auswertung(self):
        self.assertEqual(sorted(self.von), ["s-a", "s-b"])
        self.assertEqual((self.von["s-a"]["quelle"], self.von["s-b"]["quelle"]), ("nicht_angegeben", "mitteilung"))
        self.assertEqual(self.von["s-b"]["zeitraum"], [TB.tag(20).isoformat(), TB.tag(60).isoformat()])

    def test_daten_eines_anderen_standorts_im_zeitraum(self):
        s = self.von["s-b"]
        eigene = {x["eigen"] for a in s["abschnitte"] for x in a["anteile"]}
        self.assertEqual(eigene, {"e-a", "e-b"})  # Tag 20 bis 30 gehoeren zu A
        self.assertGreater(s["fremd_fahrzeuge"], 0)
        self.assertTrue(any(b["stufe"] in B.TRENNEN for b in s["bewegungen"]))  # das Umhaengen an Tag 30 liegt im Zeitraum
        self.assertEqual(s["eigene"], ["e-b"])
        self.assertEqual(next(e for e in self.ein if e["id"] == "e-b")["stadt"], ["s-b"])

    def test_ohne_zeitraum_die_ganze_auslesung(self):
        s = self.von["s-a"]
        self.assertIsNone(s["zeitraum"])
        self.assertEqual(s["von"], TB.tag(0).isoformat())
        self.assertEqual(s["bis"], TB.tag(20).isoformat())  # die Datei m-a endet mit dem Auslesen
        self.assertEqual(s["fremd_fahrzeuge"], 0)
        self.assertTrue(self.stuecke["s-a"])


class Gruppen(unittest.TestCase):
    """Welche Auslesungen eine staedtische Auswertung bilden und woher ihr Zeitraum kommt."""

    def test_dieselbe_angabe_an_zwei_auslesungen_ist_eine_auswertung(self):
        v = angabe("V", (TB.tag(0), TB.tag(40)))
        gr = E.gruppen_der_verwaltung([messung("m-1", verwaltung=[v]), messung("m-2", verwaltung=[dict(v)])])
        self.assertEqual(len(gr), 1)
        self.assertEqual([m["id"] for m in gr[0]["auslesungen"]], ["m-1", "m-2"])

    def test_ohne_zeitraum_je_auslesung_eine(self):
        gr = E.gruppen_der_verwaltung([messung("m-1", verwaltung=[angabe("V")]), messung("m-2", verwaltung=[angabe("V")])])
        self.assertEqual([(g["quelle"], len(g["auslesungen"])) for g in gr], [("nicht_angegeben", 1), ("nicht_angegeben", 1)])

    def test_pdf_ergaenzt_den_zeitraum_und_ersetzt_keine_mitteilung(self):
        pdf = [{"auslesungen": ["m-1/m-1.dsd"], "von": TB.tag(2), "bis": TB.tag(9), "bezeichnung": "P"},
               {"auslesungen": ["m-2/m-2.dsd"], "von": TB.tag(3), "bis": TB.tag(8)},
               {"auslesungen": ["m-3/m-3.dsd"], "von": TB.tag(4), "bis": TB.tag(7)}]
        ms = [messung("m-1", verwaltung=[angabe("V")]), messung("m-2"), messung("m-3", verwaltung=[angabe("W", (TB.tag(0), TB.tag(5)))]),
              messung("m-4")]
        gr = {g["auslesungen"][0]["id"]: g for g in E.gruppen_der_verwaltung(ms, pdf)}
        self.assertEqual(sorted(gr), ["m-1", "m-2", "m-3"])  # m-4: weder Mitteilung noch PDF
        self.assertEqual((gr["m-1"]["quelle"], gr["m-1"]["zeitraum"]), ("pdf", (TB.tag(2).isoformat(), TB.tag(9).isoformat())))
        self.assertEqual((gr["m-2"]["quelle"], gr["m-2"]["verwaltung"]), ("pdf", None))
        self.assertEqual((gr["m-3"]["quelle"], gr["m-3"]["zeitraum"][0]), ("mitteilung", TB.tag(0).isoformat()))

    def test_zeitraeume_laden_mitteilung_vor_pdf(self):
        with tempfile.TemporaryDirectory() as d:
            p = os.path.join(d, "k.json")
            with open(p, "w", encoding="utf-8") as fh:
                fh.write('{"zeitraum": {"m-1/m-1.dsd": {"zeitraeume": [["2025-01-01", "2025-02-01"]]}}}')
            pdf = [{"auslesungen": ["m-1/m-1.dsd", "m-2/m-2.dsd"], "von": dt.date(2025, 1, 5), "bis": dt.date(2025, 1, 9)}]
            z = E.zeitraeume_laden(p, pdf)
        self.assertEqual(z["m-1/m-1.dsd"], [(dt.date(2025, 1, 1), dt.date(2025, 2, 1))])
        self.assertEqual(z["m-2/m-2.dsd"], [(dt.date(2025, 1, 5), dt.date(2025, 1, 9))])

    def test_zerlegen(self):
        t = lambda h: dt.datetime(2025, 1, 1, h)  # noqa: E731
        self.assertEqual(E._zerlegen(t(0), t(10), [(t(2), t(4), "a"), (t(6), t(12), "b")]),
                         [(t(0), t(2), None), (t(2), t(4), "a"), (t(4), t(6), None), (t(6), t(10), "b")])


class RichtungGehend(unittest.TestCase):
    """Die Richtung gehend eines Einsatzes: dieselben Grenzen, eigene Stunden, getrennt gerechnet."""

    @classmethod
    def setUpClass(cls):
        import random
        x = TB.geraet([(TB.um(0, 0), TB.um(20, 9), TB.A, 0), (TB.um(20, 9, 5), TB.um(30, 10), TB.A, 1),
                       (TB.um(30, 10, 45), TB.um(60, 23, 59), TB.Bo, 1)], ["m-a", "m-b"])
        rnd = random.Random(5)
        r = [(t, v, 0) for t, v in TB.verkehr(TB.um(0, 0), TB.um(30, 9, 30), TB.standort(60, 17, menge=40), rnd)]
        r += [(t, v, 1) for t, v in TB.verkehr(TB.um(30, 11), TB.um(60, 23, 59), TB.standort(70, 8, menge=30), rnd)]
        x["r"], x["spannen_r"] = sorted(r), [(r[0][0], TB.um(30, 9, 30)), (TB.um(30, 11), max(r)[0])]
        B.erkennen([x])
        # die Grenzen kommen von der Richtung kommend: vor ihrem ersten und nach ihrem letzten Fahrzeug liegt kein Aufenthalt
        cls.r = [f for f in x["r"] if x["s"][0][0] <= f[0] <= x["s"][-1][0]]
        bew = B._json({"aktionstage": {}, "geraete": [B.geraet_ausgabe(x)]})
        cls.ein, _, _, cls.teile = E.einsaetze_bilden(bew["geraete"], [messung("m-a"), messung("m-b", brueche=[TB.tag(31)])], {})

    def test_jedes_fahrzeug_der_richtung_gehend_in_genau_einem_einsatz(self):
        n = 0
        for e in self.ein:
            auftrag = E._auftrag(e, self.teile[e["id"]], None, (51.2, 6.7))
            self.assertEqual(len(auftrag["gehend"]), len(auftrag["abschnitte"]))  # gleiche Abschnitte
            n += sum(sum(z[4][1::2]) for a in auftrag["gehend"] for z in a["zeilen"])
        self.assertEqual(n, len(self.r))

    def test_getrennt_gerechnet(self):
        e = [x for x in self.ein if x["messung"] == "m-b"][0]
        auftrag = E._auftrag(e, self.teile[e["id"]], None, (51.2, 6.7))
        erg = E.einsatz_rechnen(auftrag)
        vorne, hinten = erg["kennzahlen"]["bereinigt"], erg["gehend"]["kennzahlen"]["bereinigt"]
        self.assertLess(vorne["geschwindigkeit_kmh"]["mittel"], 40)  # Bo: 30 km/h im Mittel
        self.assertGreater(hinten["geschwindigkeit_kmh"]["mittel"], 60)  # Richtung gehend: 70 km/h, nie gemischt
        self.assertTrue(erg["gehend"]["kennzahlen"]["verhalten"]["geprueft"])  # eigene Verhaltensgruppen der Richtung gehend
        ohne = E.einsatz_rechnen(dict(auftrag, gehend=None))
        self.assertEqual(ohne["kennzahlen"], erg["kennzahlen"])  # die Richtung kommend haengt nicht von der Richtung gehend ab
        self.assertNotIn("gehend", ohne)


class Teile(unittest.TestCase):
    def test_ortswechsel_ohne_bewegung(self):
        """Kein Umhaengen erkannt, aber ein Bruch im Aufenthalt, nach dem die Daten zur folgenden Messung passen: Schnitt am Bruch, Bruchtag
        und Vortag gehoeren zu keinem Einsatz."""
        g = {"geraet": "G", "aufenthalte": [aufenthalt(1, [teil(0, 29, {"m-a": 21, "m-b": 9}, HA), teil(30, 59, {"m-b": 30}, HB)])]}
        ein, nicht, ohne, _ = E.einsaetze_bilden([g], [messung("m-a"), messung("m-b")], {})
        von = {e["messung"]: e for e in ein}
        self.assertEqual(von["m-a"]["ende"]["art"], "ortswechsel_ohne_bewegung")
        self.assertEqual(von["m-b"]["beginn"]["art"], "ortswechsel_ohne_bewegung")
        self.assertEqual(von["m-a"]["ausgenommene_tage"], [TB.tag(29).isoformat(), TB.tag(30).isoformat()])
        self.assertEqual(von["m-a"]["bis"], TB.tag(28).isoformat())
        self.assertEqual(von["m-b"]["von"], TB.tag(31).isoformat())

    def test_von_hand_festgelegt(self):
        """Wie Viersener Straße: zwei Aufenthalte mit verschiedenem Verkehr in Datei m-a, dann ein Bruch (neues Tempolimit), kurz danach Datei m-b.
        Mit Festlegung bleibt das Teil vor dem Bruch bei m-a, und der Tag des Bruchs gehoert zu keinem Einsatz."""
        g = {"geraet": "G", "aufenthalte": [aufenthalt(1, [teil(0, 29, {"m-a": 30}, HA)]),
                                            aufenthalt(2, [teil(30, 59, {"m-a": 30}, HB), teil(60, 99, {"m-a": 1, "m-b": 39}, HC)],
                                                       {"stufe": "umhaengen", "von": TB.tag(29).isoformat(), "bis": TB.tag(30).isoformat(), "z": 20.0})]}
        mm = [messung("m-a"), messung("m-b")]
        fest = {"geraet": "G", "von": TB.tag(30).isoformat(), "bis": TB.tag(60).isoformat(), "auslesung": f'{mm[0]["rel"]}/{mm[0]["datei"]}',
                "sicher": False, "begruendung": "Test"}
        ein = {e["messung"]: e for e in E.einsaetze_bilden([g], mm, {}, feste=[fest])[0]}
        self.assertEqual([a["aufenthalt"] for a in ein["m-a"]["abschnitte"]], [1, 2])
        a = ein["m-a"]["abschnitte"][1]
        self.assertEqual((a["grenze_davor"]["art"], a["sicher"], a["abstand"]), ("bewegung", False, None))
        self.assertIn("von Hand festgelegt: Test", a["belege"])
        self.assertEqual(ein["m-b"]["beginn"]["art"], "ortswechsel_ohne_bewegung")
        self.assertIn(TB.tag(60).isoformat(), ein["m-b"]["ausgenommene_tage"])
        gleich = [dict(mm[0], seite="s", limit=50), dict(mm[1], seite="s", limit=30)]  # selber Standort, neues Limit
        ein = {e["messung"]: e for e in E.einsaetze_bilden([g], gleich, {}, feste=[fest])[0]}
        self.assertEqual((ein["m-b"]["beginn"]["art"], ein["m-b"]["beginn"]["limitwechsel"]), ("messungswechsel_am_bruch", [50, 30]))
        with self.assertRaises(ValueError):
            E.einsaetze_bilden([g], mm, {}, feste=[dict(fest, auslesung="gibt es nicht")])
        with self.assertRaises(ValueError):
            E.einsaetze_bilden([g], mm, {}, feste=[dict(fest, von="1999-01-01", bis="1999-02-01")])

    def test_bruch_im_einsatz_bleibt(self):
        """Ein Bruch, nach dem die Daten weiter zur selben Datei gehoeren: zwei Einsatz-Abschnitte, kein Schnitt."""
        g = {"geraet": "G", "aufenthalte": [aufenthalt(1, [teil(0, 29, {"m-a": 30}, HA), teil(30, 59, {"m-a": 30}, HB)])]}
        ein, _n, _o, _ = E.einsaetze_bilden([g], [messung("m-a")], {})
        self.assertEqual(len(ein[0]["abschnitte"]), 2)
        self.assertEqual(ein[0]["abschnitte"][1]["grenze_davor"]["art"], "bruch")
        self.assertEqual(ein[0]["ausgenommene_tage"], [])
        self.assertEqual(ein[0]["status"], "identisch")

    def test_ungepruefte_dateigrenze(self):
        """Ohne Bruchsuche getrennt an der Dateigrenze: jede Datei ihre Messung, kein Schnitt, Grenze als ungeprueft gekennzeichnet."""
        t1, t2 = teil(0, 19, {"m-a": 20}, HA), dict(teil(20, 39, {"m-b": 20}, HA), grenze="dateigrenze")
        a = aufenthalt(1, [t1, t2])
        a["brueche"] = [{"datum": TB.tag(20).isoformat(), "zeit": t2["von"], "art": "dateigrenze", "verfeinert": False}]
        ein, _n, _o, _ = E.einsaetze_bilden([{"geraet": "G", "aufenthalte": [a]}], [messung("m-a"), messung("m-b")], {})
        von = {e["messung"]: e for e in ein}
        self.assertEqual(von["m-a"]["ende"]["art"], "dateigrenze_ungeprueft")
        self.assertEqual(von["m-b"]["beginn"]["art"], "dateigrenze_ungeprueft")
        self.assertEqual(von["m-a"]["ausgenommene_tage"], [])
        self.assertEqual(von["m-b"]["status"], "identisch")

    def test_kurzer_fremder_ort_ohne_messung(self):
        """Fuenf Tage an einem Ort ohne Messung zwischen zwei Messungen (anderer Verkehr, ausserhalb jedes Erfassungszeitraums): keine Messung."""
        g = {"geraet": "G", "aufenthalte": [aufenthalt(1, [teil(0, 30, {"m-a": 31}, HA)]), aufenthalt(2, [teil(31, 35, {"m-b": 5}, HC, 20.0)]),
                                            aufenthalt(3, [teil(36, 70, {"m-b": 35}, HB)])]}
        zr = {"m-a/m-a.dsd": [(TB.tag(0), TB.tag(30))], "m-b/m-b.dsd": [(TB.tag(36), TB.tag(70))]}
        ein, nicht, ohne, _ = E.einsaetze_bilden([g], [messung("m-a"), messung("m-b")], zr)
        self.assertEqual(len(nicht), 1)
        self.assertEqual(nicht[0]["von"][:10], TB.tag(31).isoformat())
        eb = next(e for e in ein if e["messung"] == "m-b")
        self.assertEqual(len(eb["nicht_beruecksichtigt"]), 1)
        self.assertEqual(eb["status"], "gekuerzt")

    def test_foto_belegte_montage(self):
        """Wie 17385 (Himmelgeister Straße): die Datei m-h enthaelt vor einer langen Pause ein paar Tage anderen Verkehrs (Werkstatt, anderer
        Ort); nach der Pause belegt ein Foto die Montage. Ohne Foto zaehlen die Tage zu m-h, mit Foto nicht."""
        def pause(von, bis, beleg=None):
            return {"stufe": "inbetriebnahme_ungeprueft", "art": "pause", "von": tz(von).isoformat(), "bis": tz(bis, 11).isoformat(), "z": None,
                    "konfidenz": "ungeprueft", **({"beleg": beleg} if beleg else {})}

        def g(beleg):
            beginn = pause(44, 70, beleg)
            kurz = teil(40, 43, {"m-h": 4}, HC, 20.0)
            kurz["merkmal"]["tage"] = 2  # zwei Werktage (Fr bis Mo): zu wenig fuer ein Urteil ueber die Aehnlichkeit, wie im echten Fall
            return {"geraet": "G", "aufenthalte": [aufenthalt(1, [teil(0, 30, {"m-a": 31}, HA)]), aufenthalt(2, [kurz], pause(31, 40)),
                                                   aufenthalt(3, [teil(70, 100, {"m-h": 31}, HB)], beginn)]}
        ms = [messung("m-a"), messung("m-h")]
        zr = {"m-a/m-a.dsd": [(TB.tag(0), TB.tag(30))]}  # die vorige Messung hat einen Erfassungszeitraum, der vorher endet
        ein, nicht, _o, _t = E.einsaetze_bilden([g(None)], ms, zr)
        self.assertEqual(nicht, [])
        ein, nicht, _o, _t = E.einsaetze_bilden([g("m-h/foto-x.jpg")], ms, zr)
        self.assertEqual([n["von"][:10] for n in nicht], [TB.tag(40).isoformat()])
        eh = next(e for e in ein if e["messung"] == "m-h")
        self.assertEqual(eh["von"][:10], TB.tag(70).isoformat())

    def test_foto_belegte_montage_staerkt_den_ersten_teil(self):
        teile = [dict(teil(0, 30, {"m-a": 31}, HA), aufenthalt=1, nr_im_aufenthalt=0), dict(teil(31, 60, {"m-b": 30}, HB), aufenthalt=2, nr_im_aufenthalt=0),
                 dict(teil(61, 90, {"m-b": 30}, HB), aufenthalt=2, nr_im_aufenthalt=1)]
        reihe = [messung("m-a"), messung("m-b")]
        punkte, gruende = [[0.0, 0.0] for _ in teile], [[[], []] for _ in teile]
        E.foto_belege({"aufenthalte": [{"nr": 1}, {"nr": 2, "beginn": {"beleg": "m-b/foto.jpg"}}]}, teile, reihe, punkte, gruende)
        self.assertEqual(punkte, [[0.0, -E.FOTO_PUNKTE], [0.0, E.FOTO_PUNKTE], [0.0, 0.0]])
        self.assertIn("Foto der Verwaltung", gruende[1][1][0])

    def test_messung_ohne_daten(self):
        g = {"geraet": "G", "aufenthalte": [aufenthalt(1, [teil(0, 30, {"m-a": 31}, HA)])]}
        _e, _n, ohne, _ = E.einsaetze_bilden([g], [messung("m-a"), messung("m-c")], {})
        self.assertEqual([o["messung"] for o in ohne], ["m-c"])


class Brueche(unittest.TestCase):
    def test_bewegung_in_den_ferien_erklaert_den_bruch_am_ersten_schultag(self):
        # Osterferien 2025: 14.04. bis 26.04.; die Bruchsuche laesst Ferientage aus und findet den Bruch am 28.04.
        b = {"stufe": "umhaengen", "von": "2025-04-14T10:20:00", "bis": "2025-04-14T10:58:00", "z": 12.0}
        self.assertEqual(E.bewegung_vor(dt.date(2025, 4, 28), [b]), b)
        frueh = dict(b, von="2025-04-01T10:20:00", bis="2025-04-01T10:58:00")
        self.assertIsNone(E.bewegung_vor(dt.date(2025, 4, 28), [frueh]))
        self.assertIsNone(E.bewegung_vor(dt.date(2025, 4, 28), [dict(b, stufe="eingriff")]))

    def test_ferienende_erklaert_einen_bruch(self):
        # Herbstferien 2023 enden am 14.10. (Samstag), erster Schultag 16.10.
        zu, _ev, _v = E.erklaeren(dt.date(2023, 10, 16), "b", "m/m.dsd", [], {})
        self.assertEqual((zu["art"], zu["stufe"]), ("ereignis", "plausibel"))
        kurz = [{"von": "2023-08-25", "bis": "2023-08-29", "name": "Fest", "art": "kurz"}]
        self.assertEqual(E.ereignis_kandidaten(dt.date(2023, 8, 30), "b", kurz)[0]["erklaerung"], False)  # kurze Ereignisse nur als Hinweis

    def test_angabe_der_verwaltung_hat_vorrang(self):
        verw = {("m/m.dsd", "2023-10-16"): {"art": "ereignis", "erklaerung": "Baustelle"}}
        b = {"stufe": "umhaengen", "von": "2023-10-16T10:00:00", "bis": "2023-10-16T10:30:00", "z": 9.0}
        zu, _ev, _v = E.erklaeren(dt.date(2023, 10, 16), "b", "m/m.dsd", [], verw, b)
        self.assertEqual((zu["stufe"], zu["text"]), ("bestaetigt", "Baustelle"))


class Defekt(unittest.TestCase):
    def test_pdf_der_verwaltung(self):
        with tempfile.TemporaryDirectory() as w:
            for rel, f in (("01_A", "23_05_04_fehlerhaft_A.pdf"), ("01_A", "23_05_04_A.dsd"), ("02_B/sub", "23_05_04_B.dsd"),
                           ("02_B", "23_05_04_fehlerhaft_B.pdf"), ("03_C", "2023_07_C_defekt.pdf"), ("03_C", "_7.dsd"), ("04_D", "x.dsd"),
                           ("04_D", "2023_07_D.pdf"), ("05_E", "24_01_01_E.dsd"), ("05_E", "23_05_04_fehlerhaft_E.pdf")):
                os.makedirs(os.path.join(w, rel), exist_ok=True)
                open(os.path.join(w, rel, f), "w").close()
            ms = [dict(messung(i), rel=rel, datei=f) for i, rel, f in (("m-a", "01_A", "23_05_04_A.dsd"), ("m-b", "02_B/sub", "23_05_04_B.dsd"),
                                                                      ("m-c", "03_C", "_7.dsd"), ("m-d", "04_D", "x.dsd"), ("m-e", "05_E", "24_01_01_E.dsd"))]
            self.assertEqual(sorted(E.defekt(ms, w)), ["m-a", "m-b", "m-c"])


if __name__ == "__main__":
    unittest.main()
