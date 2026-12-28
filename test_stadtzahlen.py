# SPDX-License-Identifier: MIT
"""Tests für stadtzahlen.py (Auswahlregel, Median, Stufen, Höchstwerte) und stufen.py. Ablauf: python3 -m unittest test_stadtzahlen"""
import csv
import gzip
import os
import tempfile
import unittest

import stadtzahlen as sz
import stufen


def zeit(einhaltung=80.0, v85=31, fahrzeuge=1000, v95=36, rate=5.0, zu_schnell=1.0):
    return {"fahrzeuge": fahrzeuge, "mittel": 25.0, "v85": v85, "v95": v95, "einhaltung": einhaltung, "qualifiziert": 90.0, "je_stunde": rate,
            "zu_schnell_je_stunde": zu_schnell}


def messung(mid="e-1", seite="a", limit=30, von="2024-01-01T00:00:00", bis="2024-02-01T00:00:00", status="identisch", name=None, **zeiten):
    m = {"id": mid, "seite": seite, "name": name or seite, "limit": limit, "richtung": None, "von": von, "bis": bis, "tage": sz.tage(von, bis),
         "status": status, "verdeckt": False, "zeiten": zeiten or {"alle": zeit()}, "erfasst_ab": 3, "einhaltung_unbekannt": False}
    m["ausschluss"] = sz.ausschluss(m)
    return m


class Stufen(unittest.TestCase):
    def test_grenzen(self):
        self.assertEqual([stufen.stufe(30 + d, 30) for d in (-5, 0, 1, 3, 4, 6, 7, 9, 10, 40)],
                         ["gruen", "gruen", "gelb", "gelb", "orange", "orange", "rot", "rot", "dunkelrot", "dunkelrot"])
        self.assertIsNone(stufen.stufe(None, 30))
        self.assertIsNone(stufen.stufe(35, None))
        self.assertEqual(stufen.klasse_v85(35, None), "")


class Auswahl(unittest.TestCase):
    def test_regel(self):
        self.assertIsNone(messung()["ausschluss"])
        self.assertIsNone(messung(bis="2024-01-08T00:00:00")["ausschluss"])  # genau 7 Tage zählen
        self.assertIn("kürzer", messung(bis="2024-01-07T00:00:00")["ausschluss"])
        self.assertIn("unsicher", messung(status="unsicher")["ausschluss"])
        self.assertIsNone(messung(alle=zeit(v95=89))["ausschluss"])
        self.assertIn("plausibel", messung(alle=zeit(v95=90))["ausschluss"])
        self.assertIn("Tempolimit", messung(limit=None)["ausschluss"])
        self.assertIsNone(messung(alle=zeit(fahrzeuge=1200, rate=10.0))["ausschluss"])  # 120 aufgezeichnete Stunden
        self.assertEqual(messung(alle=zeit(fahrzeuge=600, rate=10.0))["ausschluss"], "nur 60 Stunden aufgezeichnet")

    def test_begruendung_in_saetzen(self):
        def warum(teile="", abgegeben="", **mehr):
            m = messung(**mehr)
            a = {"teile": teile, "abgegeben": abgegeben, "von": "2024-01-01T00:00:00", "standort_seite": "a"}
            return sz.begruendung(m, a, {"e-7": ("b", "B-Straße"), "e-6": ("a", "A-Straße")})
        self.assertIsNone(warum())
        self.assertIn("4 Tage gemessen", warum(bis="2024-01-05T00:00:00"))
        self.assertIn("weniger als einen Tag", warum(bis="2024-01-01T08:00:00"))
        self.assertIn("nur etwa 60 Stunden", warum(alle=zeit(fahrzeuge=600, rate=10.0)))
        self.assertIn("nur ungefähr", warum(status="unsicher", teile="a-1#1 2024-01-01..2024-02-01 (eigen, unsicher)"))
        teil = warum(status="unsicher", teile="a-1#1 2024-01-01..2024-01-20 (eigen, sicher); a-2#1 2024-01-20..2024-02-01 (andere_messung, unsicher)")
        self.assertIn("vom 20.1.2024 bis 1.2.2024", teil)
        self.assertIn("Verkehrsmuster", teil)
        self.assertIn("von vorher (1.12.2023 bis 31.12.2023). Sie sind der Messstelle B-Straße", warum(status="unsicher", abgegeben="2023-12-01..2023-12-31 -> e-7"))
        self.assertIn("derselben Straße", warum(status="unsicher", abgegeben="2024-02-02..2024-02-09 -> e-6"))

    def test_einhaltung_nur_wenn_das_geraet_unter_dem_limit_misst(self):
        liste = [messung("e-9", limit=10), messung("e-8", limit=10), messung("e-3", limit=30)]
        sz.grenze_eintragen(liste, {"e-9": 9, "e-8": 8, "e-3": 11})
        self.assertEqual([m["einhaltung_unbekannt"] for m in liste], [True, False, False])
        self.assertIsNone(liste[0]["zeiten"]["alle"]["einhaltung"])
        self.assertEqual(liste[0]["zeiten"]["alle"]["v85"], 31)  # die V85 bleibt


class Rechnen(unittest.TestCase):
    def liste(self):
        return [messung("e-1", "a", alle=zeit(60.0, 40, 100, rate=0.5), nacht=zeit(50.0, 42, zu_schnell=0.5), vormittag=zeit(70.0, 38, zu_schnell=2.0)),
                messung("e-2", "b", alle=zeit(90.0, 28, 9000, rate=60.0), nacht=zeit(95.0, 27, zu_schnell=3.0), vormittag=zeit(90.0, 28, zu_schnell=1.0)),
                messung("e-3", "a", bis="2024-03-01T00:00:00", alle=zeit(80.0, 32, 900, rate=6.0), nacht=zeit(70.0, 34), vormittag=zeit(82.0, 31)),
                messung("e-4", "c", status="unsicher", alle=zeit(1.0, 60))]

    def test_median_zaehlt_jede_messung_gleich(self):
        self.assertEqual(sz.median([3, 1, 2]), 2)
        self.assertEqual(sz.median([4, 1, 2, 3]), 2.5)
        s = sz.rechnen(self.liste(), {}, {})
        self.assertEqual(s["zeitraeume"]["alle"]["einhaltung_median"], 80.0)
        self.assertEqual(s["zeitraeume"]["alle"]["einhaltung_alle_fahrzeuge"], round((60 * 100 + 90 * 9000 + 80 * 900) / 10000, 2))
        self.assertEqual((s["messungen_gezaehlt"], s["messungen_gesamt"], s["standorte_gezaehlt"], s["standorte_gesamt"]), (3, 4, 2, 3))
        self.assertEqual(s["fahrzeuge"], 10000)

    def test_ohne_passende_messung_bleibt_die_liste(self):
        s = sz.rechnen([messung(status="unsicher")], {}, {})
        self.assertEqual((s["messungen_gezaehlt"], len(s["messungen"])), (0, 1))

    def test_stufen_und_vergleich(self):
        s = sz.rechnen(self.liste(), {}, {})
        self.assertEqual(s["zeitraeume"]["alle"]["stufen"], {"dunkelrot": 1, "rot": 0, "orange": 0, "gelb": 1, "gruen": 1})
        self.assertEqual(s["nacht_gegen_vormittag"], {"messungen": 3, "einhaltung_niedriger": 2, "mehr_zu_schnell_je_stunde": 1})

    def test_karte_zeigt_die_juengste_messung_je_strasse(self):
        s = sz.rechnen(self.liste(), {}, {})
        self.assertEqual(s["karte"], {"a": "e-3", "b": "e-2"})
        self.assertEqual(s["neueste"][0], "e-3")

    def test_hoechstwerte_mit_gleichstand(self):
        r = {x["art"]: x for x in sz.rechnen(self.liste() + [messung("e-5", "d", alle=zeit(90.04, 28, rate=8.0))], {}, {})["rekorde"]}
        self.assertEqual((r["einhaltung_hoch"]["wert"], r["einhaltung_hoch"]["messungen"]), (90.0, ["e-2", "e-5"]))
        self.assertEqual((r["abstand_hoch"]["wert"], r["abstand_hoch"]["messungen"]), (10, ["e-1"]))
        self.assertEqual(r["dauer"]["messungen"], ["e-3"])

    def test_stunden_nur_mit_genug_fahrzeugen(self):
        summen = {"e-1": [[20, 10]] + [[0, 0]] * 23, "e-2": [[19, 19]] + [[0, 0]] * 23}
        s = sz.rechnen(self.liste(), summen, {"e-1": 5})
        self.assertEqual(s["stunden"][0], {"stunde": 0, "einhaltung_median": 50.0, "messungen": 1})
        self.assertIsNone(s["stunden"][1]["einhaltung_median"])
        self.assertEqual(s["schneller"]["jedes"], 2000)

    def test_unbekannte_einhaltung_zaehlt_nur_bei_der_v85(self):
        liste = self.liste()
        sz.grenze_eintragen(liste, {"e-1": 30, "e-2": 3, "e-3": 3})
        s = sz.rechnen(liste, {}, {})
        z = s["zeitraeume"]["alle"]
        self.assertEqual((z["messungen"], z["einhaltung_messungen"], z["einhaltung_median"], z["stufen"]["dunkelrot"]), (3, 2, 85.0, 1))
        self.assertEqual(s["nacht_gegen_vormittag"]["messungen"], 2)
        self.assertEqual(s["einhaltung_unbekannt"], ["e-1"])
        self.assertEqual({x["art"]: x for x in s["rekorde"]}["einhaltung_tief"]["messungen"], ["e-3"])


class Verdeckt(unittest.TestCase):
    def test_gleiche_kalendertage_und_kontrolle(self):
        def m(mid, richtung, verdeckt):
            return dict(messung(mid, "villestrasse", limit=50), richtung=richtung, verdeckt=verdeckt)
        liste = [m("o", "Grevenbroich", False), m("v", "Speck", True), m("n", "Grevenbroich", False)]
        gut, schnell = {50: 6000}, {50: 3000, 54: 3000}
        je_tag = {("o", "2023-04-03"): gut, ("o", "2023-08-20"): schnell, ("o", "2023-12-04"): gut, ("v", "2024-04-02"): schnell, ("v", "2024-04-05"): schnell,
                  ("n", "2024-12-03"): schnell, ("n", "2024-12-05"): {50: 4000, 53: 2000}}
        v = sz.verdeckt_vergleich(liste, je_tag)["Grevenbroich"]
        self.assertEqual((v["offen"]["tage"], v["offen"]["zu_schnell_prozent"], v["verdeckt"]["zu_schnell_prozent"], v["verdeckt"]["v85"]), (1, 0.0, 50.0, 54))
        self.assertEqual((v["kontrolle"]["davor"]["zu_schnell_prozent"], v["kontrolle"]["danach"]["zu_schnell_prozent"]), (0.0, 25.0))  # 53 km/h ist Toleranz
        self.assertEqual([x["monat"] for x in v["monate"]], ["2023-04", "2023-08", "2023-12", "2024-04", "2024-12"])


class Dateien(unittest.TestCase):
    def schreibe(self, ordner, kennzahl_n):
        def tabelle(name, zeilen):
            with open(os.path.join(ordner, name), "w", encoding="utf-8", newline="") as fh:
                w = csv.DictWriter(fh, list(zeilen[0]))
                w.writeheader()
                w.writerows(zeilen)
        tabelle("auswertungen-eigen.csv", [{"eigen_id": "e-1", "auslesung_id": "a-1", "standort_seite": "a", "standort_name": "A", "tempolimit_kmh": "30",
                                            "fahrtrichtung": "", "von": "2024-01-01T00:00:00", "bis": "2024-02-01T00:00:00", "status": "identisch"}])
        tabelle("auslesungen.csv", [{"auslesung_id": "a-1", "verdeckte_messung": "0", "lage_breite": "51.2", "lage_laenge": "6.7", "lage_unsicherheit_m": "80",
                                     "lage_sicherheit": "benannt"}])
        tabelle("kennzahlen.csv", [{"id": "e-1", "bereich": "eigen", "zeitraum": "alle", "fahrzeuge": kennzahl_n, "mittel_kmh": "28.1", "v85_kmh": "33", "v95_kmh": "38",
                                    "einhaltung_prozent": "50.0", "qualifiziert_prozent": "80.0", "fahrzeuge_je_stunde": "2.5",
                                    "ueber_limit_plus_toleranz_je_stunde": "0.5"}])
        with gzip.open(os.path.join(ordner, "auswertungen-eigen-stunden.csv.gz"), "wt", encoding="utf-8", newline="") as fh:
            fh.write("eigen_id,stunde,kmh,anzahl,anzahl_ohne_regen\ne-1,7,30,20,15\ne-1,7,55,10,\ne-1,8,31,5,0\n")

    def test_lesen_ohne_regen_wie_in_den_kennzahlen(self):
        with tempfile.TemporaryDirectory() as t:
            self.schreibe(t, "25")
            liste, summen, schnell, _ = sz.lade(t)
        self.assertEqual(summen["e-1"][7], [25, 15])  # ohne Wetterwerte zählt die ganze Stunde
        self.assertEqual(summen["e-1"][8], [0, 0])
        self.assertEqual(schnell["e-1"], 10)
        self.assertEqual((liste[0]["breite"], liste[0]["unsicherheit_m"], liste[0]["erfasst_ab"], liste[0]["einhaltung_unbekannt"]), (51.2, 80, 30, True))

    def test_abweichende_zahl_der_fahrzeuge_faellt_auf(self):
        with tempfile.TemporaryDirectory() as t:
            self.schreibe(t, "26")
            with self.assertRaises(ValueError):
                sz.lade(t)


if __name__ == "__main__":
    unittest.main()
