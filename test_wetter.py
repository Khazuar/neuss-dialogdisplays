# SPDX-License-Identifier: MIT
"""Tests fuer wetter.py (DWD-Wetterdaten) und tageslicht.py.  Aufruf: python3 -m unittest -v"""
import datetime as dt
import io
import math
import os
import sys
import unittest
import zipfile

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import tageslicht as tl  # noqa: E402
import wetter as w  # noqa: E402

STATIONEN = """Stations_id von_datum bis_datum Stationshoehe geoBreite geoLaenge Stationsname Bundesland Abgabe
----------- --------- --------- ------------- --------- --------- ----------------------------------------- ---------- ------
01078 19950901 20261012             37     51.2960    6.7686 Düsseldorf                               Nordrhein-Westfalen                      Frei
19839 20240802 20261012             41     51.2000    6.7000 Neuss (Steinhausstraße)                  Nordrhein-Westfalen                      Frei
00003 19950901 20110401            202     50.7827    6.0941 Aachen                                   Nordrhein-Westfalen                      Frei
"""


def zip_mit(name, zeilen, weitere=()):
    puffer = io.BytesIO()
    with zipfile.ZipFile(puffer, "w") as zf:
        for n, inhalt in weitere:
            zf.writestr(n, inhalt)
        zf.writestr(name, "\n".join(zeilen))
    return puffer.getvalue()


class Einlesen(unittest.TestCase):
    def test_abstand(self):
        d = w.km(w.BEZUG, (51.2960, 6.7686))  # Duesseldorf
        self.assertTrue(10 < d < 14, d)
        self.assertEqual(w.km(w.BEZUG, w.BEZUG), 0)

    def test_stationsliste_mit_leerzeichen_im_namen(self):
        st = w.lies_stationen(STATIONEN)
        self.assertEqual([s["id"] for s in st], ["01078", "19839", "00003"])
        self.assertEqual(st[1]["name"], "Neuss (Steinhausstraße)")
        self.assertEqual((st[0]["von"], st[0]["bis"]), ("19950901", "20261012"))
        self.assertAlmostEqual(st[0]["breite"], 51.296)

    def test_stundenwerte_und_fehlwerte(self):
        z = ["STATIONS_ID;MESS_DATUM;QN_8;  R1;RS_IND;WRTR;eor",
             "      1078;2025070100;    3;   0.0;   0;   0;eor",
             "      1078;2025070101;    3;   1.2;   1;   6;eor",
             "      1078;2025070102;    3;-999.0;-999;-999;eor"]
        self.assertEqual(w.stundenwerte(z), {"2025070100": 0.0, "2025070101": 1.2, "2025070102": None})

    def test_tageswerte(self):
        kopf = "STATIONS_ID;MESS_DATUM;QN_3;  FX;  FM;QN_4; RSK;RSKF; SDK;SHK_TAG;  NM; VPM;  PM; TMK; UPM; TXK; TNK; TGK;eor"
        z = [kopf, "       1078;20251231;    3;  10.5;   3.5;    9;   0.2;   6;-999;   0;   6.4;   5.9; 1019.40;    0.2;   93.00;    3.6;   -4.9;-999;eor"]
        t = w.tageswerte(z)[dt.date(2025, 12, 31)]
        self.assertEqual((t["fx"], t["fm"], t["tmk"], t["txk"], t["tnk"], t["shk"]), (10.5, 3.5, 0.2, 3.6, -4.9, 0.0))
        self.assertIsNone(t["tgk"])  # Fehlwert

    def test_zip_liest_nur_die_produktdatei(self):
        z = zip_mit("produkt_rr_stunde_x.txt", ["a;b", "c;d"], weitere=[("Metadaten_Geographie_01078.txt", "nicht lesen")])
        self.assertEqual(w.lies_zip(z), ["a;b", "c;d"])
        self.assertEqual(w.lies_zip(zip_mit("andere.txt", ["x"])), [])


class Ortszeit(unittest.TestCase):
    def werte(self):
        """Ein Wert je UTC-Stunde (Zeitstempel = Ende der Stunde), der Wert ist die Nummer der Stunde seit 2025-01-01 00 UTC."""
        out, t = {}, dt.datetime(2025, 1, 1, 0)
        for i in range(24 * 400):
            out[t.strftime("%Y%m%d%H")] = float(i)
            t += dt.timedelta(hours=1)
        return out

    def test_winter_stunde_null_ist_der_zeitstempel_utc_ende(self):
        # Ortszeit 00:00 bis 01:00 am 15.1. (MEZ) = 23:00 bis 00:00 UTC; Zeitstempel = Ende = 15.1. 00 UTC
        std = w.ortszeit_stunden(dt.date(2025, 1, 15), self.werte())
        erwartet = 14 * 24 + 0  # Stundennummer des Zeitstempels 2025011500
        self.assertEqual(std[0], float(erwartet))
        self.assertEqual(std[23], float(erwartet + 23))

    def test_sommer_ist_zwei_stunden_vor_utc(self):
        std = w.ortszeit_stunden(dt.date(2025, 7, 1), self.werte())
        t = dt.datetime(2025, 7, 1, 0) - dt.timedelta(hours=2) + dt.timedelta(hours=1)  # Ortszeit 00 Uhr: 22 UTC am Vortag, Ende 23 UTC
        n = int((t - dt.datetime(2025, 1, 1)).total_seconds() // 3600)
        self.assertEqual(std[0], float(n))

    def test_station_wird_nach_gueltigen_stunden_gewaehlt(self):
        voll = self.werte()
        luecke = dict(voll)
        for h in range(0, 18):  # an dem Tag fehlen 18 Stunden
            luecke[(dt.datetime(2025, 3, 10, 0) + dt.timedelta(hours=h)).strftime("%Y%m%d%H")] = None
        sid, std = w.waehle_station(dt.date(2025, 3, 10), [("nah", luecke), ("fern", voll)])
        self.assertEqual(sid, "fern")
        self.assertEqual(len(std), 24)
        sid, _ = w.waehle_station(dt.date(2025, 3, 10), [("nah", voll), ("fern", luecke)])
        self.assertEqual(sid, "nah")
        self.assertEqual(w.waehle_station(dt.date(2025, 3, 10), [("nah", luecke)]), (None, None))
        self.assertEqual(w.waehle_station(dt.date(2025, 3, 10), []), (None, None))


class Tabelle(unittest.TestCase):
    def test_bauen(self):
        def werte(wert_je_stunde, tage):
            out = {}
            t = dt.datetime(2025, 5, 1, 0)
            for i in range(24 * tage + 6):
                out[(t + dt.timedelta(hours=i)).strftime("%Y%m%d%H")] = wert_je_stunde(i)
            return out
        nah = werte(lambda i: 0.0 if i < 24 * 1 + 6 else (0.5 if i % 5 == 0 else 0.0), 3)  # Tag 1 trocken, ab Tag 2 Regen
        for k in [k for k in nah if k >= "2025050400"]:
            nah[k] = None  # ab dem 4.5. keine Werte
        fern = werte(lambda i: 0.1 if i % 12 == 0 else 0.0, 5)
        klima = {dt.date(2025, 5, 1): {"tmk": 12.3, "tnk": None, "fx": 8.0, "shk": 0.0}}
        info = {"nah": {"id": "nah", "name": "Nah", "km": 1.0}, "fern": {"id": "fern", "name": "Fern", "km": 9.0}, "01078": {"id": "01078", "name": "K", "km": 12.0}}
        t = w.bauen(dt.date(2025, 5, 1), dt.date(2025, 5, 5), [("nah", nah), ("fern", fern)], klima, info)
        tage = t["tage"]
        self.assertEqual(sorted(tage), ["2025-05-01", "2025-05-02", "2025-05-03", "2025-05-04", "2025-05-05"])
        self.assertEqual(tage["2025-05-01"]["st"], "nah")
        self.assertEqual(tage["2025-05-01"]["mm"], 0.0)
        self.assertNotIn("std", tage["2025-05-01"])  # nur an Tagen mit mindestens 0,1 mm
        self.assertEqual((tage["2025-05-01"]["tmk"], tage["2025-05-01"]["fx"]), (12.3, 8.0))
        self.assertNotIn("tnk", tage["2025-05-01"])  # Fehlwerte stehen nicht in der Tabelle
        self.assertEqual(tage["2025-05-02"]["st"], "nah")
        self.assertIn("std", tage["2025-05-02"])
        self.assertEqual(len(tage["2025-05-02"]["std"]), 24)
        self.assertEqual(tage["2025-05-04"]["st"], "fern")  # die naechste Station hat keine Werte: Rueckfall
        self.assertEqual(t["stationswechsel"], 1)
        self.assertEqual(sorted(t["stationen"]), ["fern", "nah"])  # nur Stationen, die gebraucht wurden
        self.assertIn("CC BY 4.0", t["lizenz"])
        self.assertEqual(t["quellenvermerk"], "Quelle: Deutscher Wetterdienst")
        self.assertIn("Deutscher Wetterdienst", t["aenderungen"])

    def test_reihen_je_station_und_regenfunktion_je_messstelle(self):
        import json
        import tempfile
        import dsd2csv

        def werte(regen):
            return {(dt.datetime(2025, 5, 1) + dt.timedelta(hours=i)).strftime("%Y%m%d%H"): (regen if i == 20 else 0.0) for i in range(24 * 2 + 6)}
        info = {"nord": {"id": "nord", "name": "Nord", "km": 1.0, "breite": 51.30, "laenge": 6.70},
                "sued": {"id": "sued", "name": "Sued", "km": 2.0, "breite": 51.10, "laenge": 6.70}}
        t = w.bauen(dt.date(2025, 5, 1), dt.date(2025, 5, 2), [("nord", werte(1.0)), ("sued", werte(0.4))], {}, info)
        self.assertEqual(sorted(t["reihen"]), ["nord", "sued"])
        self.assertEqual((t["reihen"]["sued"]["breite"], t["reihen"]["sued"]["name"]), (51.10, "Sued"))
        self.assertEqual(t["reihen"]["nord"]["tage"]["2025-05-01"]["mm"], 1.0)
        with tempfile.TemporaryDirectory() as ordner:
            pfad = os.path.join(ordner, "wetter.json")
            with open(pfad, "w", encoding="utf-8") as fh:
                json.dump(t, fh)
            tag = dt.date(2025, 5, 1)
            stunde = next(h for h in range(24) if t["reihen"]["nord"]["tage"]["2025-05-01"]["std"][h])
            ohne_ort = dsd2csv.regenfunktion(pfad)
            im_norden = dsd2csv.regenfunktion(pfad, ort=(51.29, 6.70))
            im_sueden = dsd2csv.regenfunktion(pfad, ort=(51.11, 6.70))
            self.assertEqual(ohne_ort(tag, stunde), 1.0)  # Tabelle fuer Neuss: naechste Station laut Stadtmitte
            self.assertEqual(im_norden(tag, stunde), 1.0)
            self.assertEqual(im_sueden(tag, stunde), 0.4)
            self.assertEqual([n for _, _, n in dsd2csv.stationen_nach_abstand((51.11, 6.70), pfad)], ["Sued", "Nord"])
            self.assertEqual(dsd2csv.stationen_nach_abstand(None, pfad), [])
            self.assertIsNone(im_sueden(dt.date(2030, 1, 1), 5))  # kein Wert
            # Regen am Standort: die naechsten Stationen mit Wert, naechste zuerst; Tagesregen der naechsten Station
            st = dsd2csv.regenstationen(pfad, ort=(51.11, 6.70))
            self.assertEqual(st(tag, stunde), [0.4, 1.0])
            self.assertEqual(st(dt.date(2030, 1, 1), 5), [])
            self.assertEqual(dsd2csv.tagesregen(pfad, ort=(51.11, 6.70))(tag), 0.4)
            self.assertEqual(dsd2csv.tagesregen(pfad, ort=(51.29, 6.70))(tag), 1.0)
            self.assertIsNone(dsd2csv.tagesregen(pfad, ort=(51.29, 6.70))(dt.date(2030, 1, 1)))
            f = dsd2csv.wetter_filter({(tag, 3): 63, (tag, 4): 0b000110}.get, dsd2csv.tagesregen(pfad, ort=(51.29, 6.70)))
            self.assertEqual([f[k]((tag, 3, 0)) for k in ("trocken", "regentage", "trockentage")], [True, False, False])  # 1 mm: weder noch
            self.assertEqual([f["trocken"]((tag, 4, n)) for n in range(6)], [False, True, True, False, False, False])  # Fenster 1 und 2
            self.assertTrue(f["trocken"]((tag, 5, 3)))  # ohne Maske (kein Wert): gilt als ohne Regen
            f2 = dsd2csv.wetter_filter({(tag, 3): 63}.get, lambda d: 2.5)
            self.assertEqual([f2[k]((tag, 3, 5)) for k in ("regentage", "trockentage")], [True, False])
            self.assertEqual(dsd2csv.maske_aus_klasse(0), 63)
            self.assertEqual(dsd2csv.maske_aus_klasse(None), 63)
            self.assertEqual(dsd2csv.maske_aus_klasse(9), 0)

    def test_zehn_minuten_reihe_und_regenfenster(self):
        import json
        import tempfile
        import dsd2csv
        zeilen = ["STATIONS_ID;MESS_DATUM;  QN;RWS_DAU_10;RWS_10;RWS_IND_10;eor"]
        anfang = dt.datetime(2025, 4, 30, 22, 10)  # UTC, Ende des ersten Intervalls: 00:00 bis 00:10 Ortszeit (MESZ) am 1. Mai
        for i in range(144 * 2):
            u = anfang + dt.timedelta(minutes=10 * i)
            mm = "0.30" if i == 6 * 12 + 2 else ("-999" if 6 * 15 <= i < 6 * 15 + 3 else "0.00")  # 12:20 Regen, 15:00 bis 15:30 ohne Wert
            zeilen.append("19839;%s;    3;-999;%s;-999;eor" % (u.strftime("%Y%m%d%H%M"), mm))
        werte = w.zehnminutenwerte(zeilen)
        self.assertEqual(werte["202505011030"], 0.3)  # UTC 10:30 = Ende des Fensters 12:20 bis 12:30 Ortszeit
        self.assertNotIn("202505011310", werte)
        info = {"19839": {"name": "Neuss", "breite": 51.2, "laenge": 6.7}, "01078": {"name": "D", "breite": 51.3, "laenge": 6.77}}
        t = w.zehn_bauen(dt.date(2025, 5, 1), dt.date(2025, 5, 3), [("19839", werte)], info)
        r = t["reihen"]["19839"]
        self.assertEqual(r["tage"]["2025-05-01"], {"r": [74, 30], "f": [90, 93]})
        self.assertNotIn("2025-05-02", r["tage"])  # ganz trocken
        self.assertEqual(r["ohne"], [["2025-05-03", "2025-05-03"]])
        with tempfile.TemporaryDirectory() as ordner:
            pfad = os.path.join(ordner, "regen10.json")
            with open(pfad, "w", encoding="utf-8") as fh:
                json.dump(t, fh)
            f = dsd2csv.regenfenster(pfad, ort=(51.2, 6.7))
            tag = dt.date(2025, 5, 1)
            self.assertEqual(f(tag, 12, 2), [0.3])
            self.assertEqual(f(tag, 12, 3), [0.0])
            self.assertEqual(f(tag, 15, 1), [])
            self.assertEqual(f(dt.date(2025, 5, 3), 8, 0), [])
            self.assertEqual(f(dt.date(2025, 5, 4), 8, 0), [])
            self.assertIsNone(dsd2csv.regenfenster(pfad))

    def test_tage_ohne_jede_station_haben_nur_klimawerte_oder_fehlen(self):
        klima = {dt.date(2025, 5, 2): {"tmk": 5.0}}
        t = w.bauen(dt.date(2025, 5, 1), dt.date(2025, 5, 3), [], klima, {})
        self.assertEqual(list(t["tage"]), ["2025-05-02"])
        self.assertEqual(t["tage"]["2025-05-02"], {"tmk": 5.0})


class Tageslicht(unittest.TestCase):
    def test_tageslaenge_bei_neuss(self):
        sommer = tl.sonnenzeiten(dt.date(2025, 6, 21))["tageslaenge_h"]
        winter = tl.sonnenzeiten(dt.date(2025, 12, 21))["tageslaenge_h"]
        tagundnacht = tl.sonnenzeiten(dt.date(2025, 3, 20))["tageslaenge_h"]
        self.assertAlmostEqual(sommer, 16 + 35 / 60, delta=4 / 60)  # 16 h 35 min
        self.assertAlmostEqual(winter, 7 + 53 / 60, delta=4 / 60)  # 7 h 53 min
        self.assertAlmostEqual(tagundnacht, 12 + 7 / 60, delta=5 / 60)  # etwas ueber 12 h wegen Refraktion

    def test_mittag_liegt_bei_der_laengenabhaengigen_zeit(self):
        z = tl.sonnenzeiten(dt.date(2025, 6, 21))
        mitte = z["aufgang"] + (z["untergang"] - z["aufgang"]) / 2
        erwartet = dt.datetime(2025, 6, 21, 12) - dt.timedelta(minutes=4 * tl.BEZUG[1])  # ohne Zeitgleichung (unter 2 Minuten im Juni)
        self.assertLess(abs((mitte - erwartet).total_seconds()), 5 * 60)

    def test_reihenfolge_und_lichtart(self):
        z = tl.sonnenzeiten(dt.date(2025, 10, 26))
        self.assertLess(z["daemmerung_beginn"], z["aufgang"])
        self.assertLess(z["aufgang"], z["untergang"])
        self.assertLess(z["untergang"], z["daemmerung_ende"])
        self.assertEqual(tl.lichtart(dt.datetime(2025, 10, 26, 11)), "tag")
        self.assertEqual(tl.lichtart(dt.datetime(2025, 10, 26, 23, 30)), "nacht")
        self.assertEqual(tl.lichtart(z["untergang"] + dt.timedelta(minutes=10)), "daemmerung")

    def test_tage_werden_im_herbst_schnell_kuerzer(self):
        a = tl.sonnenzeiten(dt.date(2025, 9, 20))["tageslaenge_h"]
        b = tl.sonnenzeiten(dt.date(2025, 10, 20))["tageslaenge_h"]
        self.assertGreater(a - b, 1.8)  # gut zwei Stunden in einem Monat


if __name__ == "__main__":
    unittest.main()
