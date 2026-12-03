# SPDX-License-Identifier: MIT
"""Tests fuer die Zeitumrechnung und Uhr-Auswertung in dsd2csv.py.  Aufruf: python3 -m unittest -v"""
import datetime as dt
import os
import tempfile
import unittest

import dsd2csv as d
import zwischenspeicher


def zeit(*a):
    return dt.datetime(*a)


class Zeitumstellung(unittest.TestCase):
    def test_sommerzeit_grenzen_2024(self):
        # EU-Regel: letzter Sonntag im Maerz/Oktober, 01:00 UTC
        self.assertEqual(d._sommerzeit_utc(2024), (zeit(2024, 3, 31, 1), zeit(2024, 10, 27, 1)))
        self.assertEqual(d._sommerzeit_utc(2025), (zeit(2025, 3, 30, 1), zeit(2025, 10, 26, 1)))
        self.assertEqual(d._sommerzeit_utc(2026), (zeit(2026, 3, 29, 1), zeit(2026, 10, 25, 1)))

    def test_utc_versatz(self):
        self.assertEqual(d.utc_versatz_h(zeit(2024, 7, 1)), 2)
        self.assertEqual(d.utc_versatz_h(zeit(2024, 12, 1)), 1)
        self.assertEqual(d.utc_versatz_h(zeit(2024, 10, 27, 0, 59)), 2)
        self.assertEqual(d.utc_versatz_h(zeit(2024, 10, 27, 1, 0)), 1)

    def test_ortszeit_zu_utc(self):
        self.assertEqual(d.ortszeit_zu_utc(zeit(2024, 7, 24, 9, 0)), zeit(2024, 7, 24, 7, 0))
        self.assertEqual(d.ortszeit_zu_utc(zeit(2024, 12, 4, 9, 0)), zeit(2024, 12, 4, 8, 0))

    def test_uhr_in_sommerzeit_gestellt_laeuft_im_winter_eine_stunde_vor(self):
        f = d.geraet_zu_ortszeit(2)  # bei MESZ gestellt, nie umgestellt
        self.assertEqual(f(zeit(2024, 8, 1, 7, 30)), zeit(2024, 8, 1, 7, 30))
        self.assertEqual(f(zeit(2024, 11, 5, 7, 30)), zeit(2024, 11, 5, 6, 30))
        # Stichtag: Geraet 02:59 ist noch MESZ, 03:00 entspricht 02:00 MEZ (die Stunde wiederholt sich)
        self.assertEqual(f(zeit(2024, 10, 27, 2, 59)), zeit(2024, 10, 27, 2, 59))
        self.assertEqual(f(zeit(2024, 10, 27, 3, 0)), zeit(2024, 10, 27, 2, 0))

    def test_uhr_in_winterzeit_gestellt_laeuft_im_sommer_eine_stunde_nach(self):
        f = d.geraet_zu_ortszeit(1)  # bei MEZ gestellt, nie umgestellt
        self.assertEqual(f(zeit(2025, 3, 1, 7, 30)), zeit(2025, 3, 1, 7, 30))
        self.assertEqual(f(zeit(2025, 5, 5, 7, 30)), zeit(2025, 5, 5, 8, 30))
        # Stichtag: Geraet 01:59 ist noch MEZ, 02:00 entspricht 03:00 MESZ
        self.assertEqual(f(zeit(2025, 3, 30, 1, 59)), zeit(2025, 3, 30, 1, 59))
        self.assertEqual(f(zeit(2025, 3, 30, 2, 0)), zeit(2025, 3, 30, 3, 0))


def record(typ, *nutzlast):
    r = bytes([typ, *nutzlast])
    return r + bytes([d.crc8(r)])


def fahrzeug(typ, v, t):
    return record(typ, v, t.year - 2000, t.month, t.day, t.hour, t.minute, t.second)


class ZweiRichtungen(unittest.TestCase):
    """0x11 ist ein Fahrzeug der Gegenrichtung ("gehend" in den DataCollect-PDFs), gleich aufgebaut wie 0x0F (docs/dsd-format.md)."""
    t0 = zeit(2024, 5, 6, 8, 0)

    def datei(self):
        return (d.MAGIC + b"\xff" + fahrzeug(0x0F, 30, self.t0) + fahrzeug(0x11, 25, self.t0 + dt.timedelta(seconds=5))
                + record(0x33, 24, 5, 6, 8, 10, 0, 0x80) + fahrzeug(0x0F, 41, self.t0 + dt.timedelta(minutes=11))
                + fahrzeug(0x11, 0x0F, self.t0 + dt.timedelta(minutes=12)) + b"\xff")

    def test_gehend_getrennt_und_ohne_uebersprungene_bytes(self):
        gehend = []
        meta, veh, status, warn = d.parse(self.datei(), gehend)
        self.assertEqual(veh, [(self.t0, 30), (self.t0 + dt.timedelta(minutes=11), 41)])
        self.assertEqual(gehend, [(self.t0 + dt.timedelta(seconds=5), 25, 1), (self.t0 + dt.timedelta(minutes=12), 15, 2)])
        self.assertEqual(len(status), 1)
        self.assertEqual(warn, [])

    def test_ohne_liste_bleibt_alles_wie_bisher(self):
        _, veh, status, warn = d.parse(self.datei())
        self.assertEqual(len(veh), 2)
        self.assertEqual(warn, [])

    def test_csv_in_der_reihenfolge_der_datei(self):
        gehend = []
        _, veh, _, _ = d.parse(self.datei(), gehend)
        with tempfile.TemporaryDirectory() as tmp:
            pfad = os.path.join(tmp, "x.csv")
            d.schreibe_fahrzeuge_csv(pfad, veh, gehend)
            with open(pfad, encoding="utf-8") as fh:
                zeilen = fh.read().splitlines()
        self.assertEqual(zeilen, ["zeitstempel,geschwindigkeit_kmh,richtung", "2024-05-06 08:00:00,30,kommend",
                                  "2024-05-06 08:00:05,25,gehend", "2024-05-06 08:11:00,41,kommend", "2024-05-06 08:12:00,15,gehend"])


class Rueckseite(unittest.TestCase):
    """Die Rueckseite (0x11) hat keine eigene Uhr: Ihre Fahrzeuge gehoeren ueber die Position in der Datei zu den Uhr-Segmenten der Vorderseite."""

    def segmente(self, veh):
        segs = d.uhr_segmente(veh, [])
        d.bewerte_segmente(segs, veh)
        return segs

    def test_zuordnung_ueber_die_position(self):
        t0 = zeit(2024, 10, 20, 8, 0)  # Sommerzeit-Uhr; nach dem Reset ein zweites Segment
        vorne = [(t0 + dt.timedelta(minutes=i), 30) for i in range(100)] + [(zeit(2020, 1, 1, 12, 0, 30) + dt.timedelta(minutes=i), 30)
                                                                           for i in range(50)]
        gehend = [(t0 + dt.timedelta(minutes=10, seconds=20), 25, 11),        # zwischen Fahrzeug 10 und 11
                  (zeit(2020, 1, 1, 12, 5, 10), 22, 105),                     # im Reset-Segment
                  (zeit(2055, 1, 1), 40, 50),                                 # passt zu keinem Segment
                  (t0 + dt.timedelta(minutes=99, seconds=30), 27, 100)]       # nach dem letzten Fahrzeug des ersten Segments
        segs = self.segmente(vorne)
        ohne = d.gehend_einordnen(segs, vorne, gehend)
        self.assertEqual(ohne, 1)
        self.assertEqual(segs[0]["g_idx"], [0, 3])
        self.assertEqual(segs[1]["g_idx"], [1])
        self.assertEqual(segs[0]["g_ortszeit"][0], t0 + dt.timedelta(minutes=10, seconds=20))
        uhr, bereinigt, teil, spannen, utc, _ = d.uhr_rueckseite(segs, gehend, ohne)
        self.assertEqual([v for _, v in bereinigt], [25, 27])  # das Reset-Segment hat keine nutzbare Zeit
        self.assertEqual(uhr["fahrzeuge_ohne_nutzbare_zeit"], 2)
        self.assertEqual(utc[id(bereinigt[0])], t0 + dt.timedelta(minutes=10, seconds=20) - dt.timedelta(hours=2))

    def test_spannen_trennen_an_langen_luecken(self):
        t = [zeit(2024, 5, 1), zeit(2024, 5, 2), zeit(2024, 5, 8), zeit(2024, 5, 9)]
        self.assertEqual(d.spannen_aus_zeiten(t), [(t[0], t[1]), (t[2], t[3])])  # 6 Tage ohne Fahrzeug: ausgeschaltet

    def test_rechnen_trennt_die_seiten(self):
        t0 = zeit(2024, 5, 6, 0, 0)
        vorne = [(t0 + dt.timedelta(minutes=3 * i), 30 + i % 7) for i in range(2000)]  # unter 3000: ohne Pruefung des Tagesgangs
        gehend = [(t0 + dt.timedelta(minutes=3 * i, seconds=40), 50 + i % 5, i + 1) for i in range(1000)]
        ohne_r, _ = d.rechnen({}, vorne, [], [], "x", "x.dsd", 30, None, 0)
        mit_r, daten = d.rechnen({}, vorne, [], [], "x", "x.dsd", 30, None, 0, agg_aus={}, gehend=gehend)
        r = mit_r.pop("rueckseite")
        mit_r["fahrzeuge_gehend_in_datei"] = 0
        self.assertEqual(mit_r, ohne_r)  # die Vorderseite aendert sich nicht
        self.assertEqual(r["fahrzeuge_in_datei"], 1000)
        self.assertEqual(r["anzahl_fahrzeuge"], 1000)
        self.assertEqual(r["geschwindigkeit_kmh"]["v85"], 54)  # nur die Rueckseite, nie gemischt
        self.assertEqual(r["uhr"]["nutzbarkeit"], "nutzbar")


class Teilzeitraeume(unittest.TestCase):
    def test_grenzen(self):
        scheiben = {n: d.TEILZEITRAEUME[n][1] for n in ("nacht", "vormittag", "nachmittag", "abend")}
        schule = d.TEILZEITRAEUME["schulweg"][1]
        mo = zeit(2024, 11, 4)  # Montag
        erwartet = {5: "nacht", 6: "vormittag", 11: "vormittag", 12: "nachmittag", 18: "nachmittag", 19: "abend", 21: "abend", 22: "nacht", 23: "nacht", 0: "nacht"}
        for stunde, name in erwartet.items():
            c = mo.replace(hour=stunde, minute=59)
            self.assertEqual([n for n, f in scheiben.items() if f(c)], [name], c)  # jede Stunde liegt in genau einer Scheibe
        self.assertTrue(schule(mo.replace(hour=7, minute=0)))
        self.assertTrue(schule(mo.replace(hour=7, minute=59, second=59)))
        self.assertFalse(schule(mo.replace(hour=8)))
        self.assertFalse(schule(zeit(2024, 11, 9, 7, 30)))  # Samstag

class Uhrsegmente(unittest.TestCase):
    def aufzeichnung(self, zeiten):
        return [(z, 30) for z in zeiten], []

    def test_reset_auf_werksdatum_wird_erkannt(self):
        echte = [zeit(2023, 3, 15, 10, 0) + dt.timedelta(minutes=i) for i in range(50)]
        reset = [zeit(2020, 1, 1, 12, 0, 53) + dt.timedelta(minutes=i) for i in range(50)]
        veh, status = self.aufzeichnung(echte + reset)
        uhr, bereinigt, _ = d.analysiere_uhr(veh, status)
        self.assertEqual(len(bereinigt), 50)
        self.assertEqual(uhr["fahrzeuge_ohne_nutzbare_zeit"], 50)
        self.assertEqual(uhr["nutzbarkeit"], "teilweise_nutzbar")  # genau die Haelfte der Fahrzeuge nutzbar
        self.assertNotIn("bewertung", uhr)  # "plausibel" sagt nur uhr_belege.py
        self.assertTrue(any("zurückgesetzter Geräteuhr" in h for h in uhr["hinweise"]))

    def test_einzelner_ausreisser_zaehlt_nicht_als_segment(self):
        zeiten = [zeit(2024, 5, 6, 8, 0) + dt.timedelta(minutes=i) for i in range(200)]
        zeiten[100] = zeit(2055, 1, 1)
        veh, status = self.aufzeichnung(zeiten)
        uhr, bereinigt, _ = d.analysiere_uhr(veh, status)
        self.assertEqual(len(bereinigt), 199)
        self.assertEqual(uhr["segmente_mit_fahrzeugen"], 1)

    def test_luecke_ohne_aufzeichnung_behaelt_den_uhrversatz(self):
        # Geraet im Sommer gestellt, Luecke ueber die Zeitumstellung: danach weiter Sommerzeit-Uhr
        vor = [zeit(2024, 10, 20, 8, 0) + dt.timedelta(minutes=i) for i in range(100)]
        nach = [zeit(2024, 11, 5, 8, 0) + dt.timedelta(minutes=i) for i in range(100)]
        veh, status = self.aufzeichnung(vor + nach)
        _, bereinigt, _ = d.analysiere_uhr(veh, status)
        self.assertEqual(bereinigt[0][0], zeit(2024, 10, 20, 8, 0))
        self.assertEqual(bereinigt[100][0], zeit(2024, 11, 5, 7, 0))  # Geraet 08:00 = 07:00 MEZ


class Yaml(unittest.TestCase):
    def test_listen(self):
        z = d.yaml_zeilen({"a": [], "b": ["x", "y"], "c": [{"k": 1, "m": {"n": 2}}]})
        self.assertEqual(z, ["a: []", "b:", '  - "x"', '  - "y"', "c:", "  - k: 1", "    m:", "      n: 2"])

    def test_zahlenlisten_stehen_in_einer_zeile(self):
        self.assertEqual(d.yaml_zeilen({"h": {"ab_kmh": 3, "anzahl": [1, 0, 7]}}), ["h:", "  ab_kmh: 3", "  anzahl: [1, 0, 7]"])


class MinKmh(unittest.TestCase):
    def test_stats_laesst_auf_wunsch_langsamere_fahrzeuge_weg(self):
        veh = [(dt.datetime(2025, 1, 1), v) for v in (3, 5, 12, 30, 40)]
        self.assertEqual(d.stats(veh, 30)["anzahl_fahrzeuge"], 5)  # ohne Grenze zaehlen alle
        self.assertEqual(d.stats(veh, 30, 5)["anzahl_fahrzeuge"], 4)  # 5 km/h zaehlt noch mit
        self.assertEqual(d.stats(veh, 30, 10)["anzahl_fahrzeuge"], 3)

    def test_standard_ist_keine_mindestgeschwindigkeit(self):
        import inspect
        self.assertEqual(inspect.signature(d.convert).parameters["min_kmh"].default, 0)


class Histogramm(unittest.TestCase):
    def test_zaehlt_je_kmh_und_laesst_luecken_stehen(self):
        veh = [(None, v) for v in (30, 30, 31, 33, 33, 33)]
        self.assertEqual(d.histogramm(veh), {"ab_kmh": 30, "anzahl": [2, 1, 0, 3]})
        self.assertIsNone(d.histogramm([]))

    def test_summary_csv_enthaelt_kein_histogramm(self):
        self.assertEqual(d.flach({"n": 1, "histogramm": {"ab_kmh": 3, "anzahl": [1, 2]}, "t": {"histogramm": {"ab_kmh": 1}, "x": 2}}),
                         {"n": 1, "t.x": 2})

    def test_summary_csv_enthaelt_kein_rauschspektrum(self):
        self.assertEqual(d.flach({"rauschen": {"belegt": True, "spektrum": {"ab_kmh": 3, "rausch": [5]}}}), {"rauschen.belegt": True})


def raten_von(fahrzeuge, limit, abgedeckt):
    return d.raten(fahrzeuge, limit, abgedeckt)


class Gefaehrdung(unittest.TestCase):
    def test_aufprall(self):
        self.assertAlmostEqual(d.aufprall_kmh(30, 30), 0.0, places=6)  # Fahrzeug mit dem Limit haelt gerade noch
        self.assertEqual(d.aufprall_kmh(20, 30), 0.0)
        self.assertAlmostEqual(d.aufprall_kmh(60, 50), 40.0, delta=0.2)  # nachgerechnet: 60 km/h in der 50er-Zone
        self.assertAlmostEqual(d.aufprall_kmh(55, 50), 27.9, delta=0.2)
        self.assertEqual(d.aufprall_kmh(100, 50), 100.0)  # Reaktionsstrecke laenger als die Anhaltestrecke bei 50: keine Bremsung
        self.assertGreater(d.aufprall_kmh(70, 50), d.aufprall_kmh(60, 50))

    def test_alle_fahren_das_limit(self):
        g = d.gefaehrdung([(None, 30)] * 100, 30)
        self.assertEqual(g["aufprall_p99_kmh"], 0.0)
        self.assertNotIn("aufprall_ueber_30_kmh_je_stunde", g)  # ohne vollstaendig aufgezeichnete Stunden keine Raten
        self.assertNotIn("aufprall_mittel_der_aufprallenden_kmh", g)  # niemand trifft auf

    def test_anhaltestrecke(self):
        g = d.gefaehrdung([(None, 30)], 30)
        self.assertAlmostEqual(g["anhaltestrecke_bei_limit_m"], 13.3, delta=0.05)  # 8,33 m Reaktion + 4,96 m Bremsweg

    def test_aufprall_verteilung(self):
        # Limit 30: 90 Fahrzeuge halten, 10 fahren 40 km/h. Reaktionsstrecke 11,1 m, Rest 2,2 m zum Bremsen: Aufprall mit 35 km/h
        g = d.gefaehrdung([(None, 30)] * 90 + [(None, 40)] * 10, 30)
        auf40 = d.aufprall_kmh(40, 30)
        self.assertAlmostEqual(auf40, 34.7, delta=0.1)
        self.assertAlmostEqual(g["aufprall_mittel_der_aufprallenden_kmh"], auf40, delta=0.1)
        self.assertEqual(g["aufprall_p95_kmh"], round(auf40, 1))  # das schnellste Zehntel liegt ueber dem P95
        self.assertEqual(g["aufprall_p99_kmh"], round(auf40, 1))

    def test_ohne_bremsung_trifft_das_fahrzeug_mit_voller_geschwindigkeit_auf(self):
        self.assertEqual(d.aufprall_kmh(60, 30), 60.0)  # Reaktionsstrecke 16,7 m ist laenger als die Anhaltestrecke 13,3 m

    def test_aufprall_perzentile_sind_geordnet(self):
        v = [(None, x) for x in range(20, 90) for _ in range(5)]
        g = d.gefaehrdung(v, 50)
        self.assertLessEqual(g["aufprall_mittel_der_aufprallenden_kmh"], g["aufprall_p99_kmh"])
        self.assertLessEqual(g["aufprall_p95_kmh"], g["aufprall_p99_kmh"])
        self.assertLessEqual(g["aufprall_p99_kmh"], d.aufprall_kmh(89, 50) + 0.1)

    def test_raten_zaehlen_absolut_nicht_anteilig(self):
        """Zehn Raser unter 100 Fahrzeugen und zehn unter 1000 haben dieselbe Rate (docs/raten.md); die langsamen gleichen nichts aus."""
        t0 = dt.datetime(2025, 3, 3, 10, 5)
        abged = {(t0.date(), 10), (t0.date(), 11)}  # zwei vollstaendig aufgezeichnete Stunden
        raser = [(t0, 40)] * 10
        wenig = raten_von(raser + [(t0, 30)] * 90, 30, abged)
        viel = raten_von(raser + [(t0, 30)] * 990 + [(t0, 20)] * 500, 30, abged)
        self.assertEqual(wenig["ueber_limit_je_stunde"], viel["ueber_limit_je_stunde"])
        self.assertEqual(wenig["zusatzrisiko_je_stunde"], viel["zusatzrisiko_je_stunde"])
        self.assertEqual(wenig["ueber_limit_je_stunde"], 5.0)  # 10 Fahrzeuge in 2 Stunden
        self.assertEqual(wenig["stunden"], 2)
        self.assertEqual(wenig["fahrzeuge_je_stunde"], 50.0)
        self.assertEqual(viel["fahrzeuge_je_stunde"], 750.0)  # die langsamen zaehlen als Verkehr, aber nicht als Ueberschreitung

    def test_zusatzrisiko_waechst_mit_der_vierten_potenz(self):
        t0 = dt.datetime(2025, 3, 3, 10, 5)
        abged = {(t0.date(), 10)}
        # ein Fahrzeug mit dem doppelten Tempolimit zaehlt 2^4 - 1 = 15, eines mit dem Limit 0
        self.assertEqual(raten_von([(t0, 60)], 30, abged)["zusatzrisiko_je_stunde"], 15.0)
        self.assertEqual(raten_von([(t0, 30), (t0, 60)], 30, abged)["zusatzrisiko_je_stunde"], 15.0)
        self.assertEqual(raten_von([(t0, 30)], 30, abged)["zusatzrisiko_je_stunde"], 0.0)

    def test_raten_nur_aus_vollstaendigen_stunden_und_mit_toleranz(self):
        t0 = dt.datetime(2025, 3, 3, 10, 5)
        abged = {(t0.date(), 10)}
        fz = [(t0, 33), (t0, 34), (t0 + dt.timedelta(hours=3), 80)]  # 33 ist ueber dem Limit, aber nicht ueber Limit + 3 km/h Toleranz
        r = raten_von(fz, 30, abged)  # die Fahrt von 13 Uhr liegt in keiner aufgezeichneten Stunde
        self.assertEqual((r["ueber_limit_je_stunde"], r["ueber_limit_plus_toleranz_je_stunde"], r["fahrzeuge_je_stunde"]), (2.0, 1.0, 2.0))
        self.assertIsNone(raten_von(fz, None, abged))
        self.assertIsNone(raten_von(fz, 30, set()))

    def test_gefaehrdung_und_laerm_mit_raten_je_stunde(self):
        t0 = dt.datetime(2025, 3, 3, 10, 5)
        abged = {(t0.date(), 10), (t0.date(), 11)}
        fz = [(t0, 30)] * 90 + [(t0, 40)] * 10
        g = d.gefaehrdung(fz, 30, abged)
        self.assertEqual(g["aufprall_ueber_30_kmh_je_stunde"], 5.0)  # 10 Fahrzeuge in 2 Stunden
        self.assertEqual(g["aufprall_ueber_50_kmh_je_stunde"], 0.0)
        l = d.laerm([(t0, 50)] * 90 + [(t0, 100)] * 10, 50, abged)
        self.assertEqual((l["mind_3_db_lauter_je_stunde"], l["mind_6_db_lauter_je_stunde"]), (5.0, 5.0))
        self.assertNotIn("mittelungspegel_gegenueber_limit_db", l)

    def test_ohne_limit_oder_fahrzeuge(self):
        self.assertIsNone(d.gefaehrdung([(None, 30)], None))
        self.assertIsNone(d.gefaehrdung([], 30))
        self.assertIsNone(d.laerm([], 30))


class Laerm(unittest.TestCase):
    def test_pegel(self):
        self.assertAlmostEqual(d.pegel_pkw_db(50), 27.7 + 10 * __import__("math").log10(2), places=6)
        self.assertGreater(d.pegel_pkw_db(100), d.pegel_pkw_db(50) + 6)

    def test_alle_fahren_das_limit(self):
        l = d.laerm([(None, 50)] * 10, 50)
        self.assertEqual(l["spitzenpegel_p99_gegenueber_limit_db"], 0.0)

    def test_schnelle_fahrzeuge_sind_lauter(self):
        l = d.laerm([(None, 50)] * 90 + [(None, 100)] * 10, 50)
        self.assertGreater(l["spitzenpegel_p99_gegenueber_limit_db"], 6)


class NachtEreignisse(unittest.TestCase):
    def test_grenzen_und_zuordnung_zur_nacht(self):
        spannen = [(dt.datetime(2025, 1, 1, 8, 0), dt.datetime(2025, 1, 4, 8, 0))]  # Naechte: 1.->2., 2.->3., 3.->4.
        fahrten = [
            (dt.datetime(2025, 1, 1, 21, 59), 130),  # noch Abend: zaehlt nicht
            (dt.datetime(2025, 1, 1, 22, 0), 105),   # Nacht vom 1.
            (dt.datetime(2025, 1, 2, 5, 59), 105),   # gehoert noch zur Nacht vom 1.
            (dt.datetime(2025, 1, 2, 6, 0), 130),    # Morgen: zaehlt nicht
            (dt.datetime(2025, 1, 3, 2, 0), 125),    # Nacht vom 2.
            (dt.datetime(2025, 1, 3, 23, 30), 60),   # Nacht vom 3., nur ab doppeltem Limit (50)
        ]
        e = d.nacht_ereignisse(fahrten, spannen, 30)
        self.assertEqual(e["naechte"], 3)
        s = {x["ab_kmh"]: x for x in e["schwellen"]}
        self.assertEqual(sorted(s), [60, 100, 120])
        self.assertTrue(s[60]["doppeltes_tempolimit"])
        self.assertEqual((s[100]["naechte_mit_fahrt"], s[100]["fahrten_gesamt"]), (2, 3))
        self.assertEqual((s[120]["naechte_mit_fahrt"], s[120]["fahrten_gesamt"]), (1, 1))
        self.assertEqual(s[60]["naechte_mit_fahrt"], 3)
        self.assertAlmostEqual(s[100]["fahrten_je_nacht"], 1.0)

    def test_unvollstaendige_naechte_zaehlen_nicht(self):
        spannen = [(dt.datetime(2025, 1, 1, 23, 0), dt.datetime(2025, 1, 2, 3, 0))]  # nur ein Teil einer Nacht
        e = d.nacht_ereignisse([(dt.datetime(2025, 1, 2, 1, 0), 130)], spannen, 50)
        self.assertEqual(e["naechte"], 0)
        self.assertNotIn("schwellen", e)

    def test_doppeltes_limit_bei_50_faellt_mit_100_zusammen(self):
        spannen = [(dt.datetime(2025, 1, 1, 8, 0), dt.datetime(2025, 1, 3, 8, 0))]
        e = d.nacht_ereignisse([], spannen, 50)
        self.assertEqual([x["ab_kmh"] for x in e["schwellen"]], [100, 120])
        self.assertTrue(e["schwellen"][0]["doppeltes_tempolimit"])

class TempolimitQuellen(unittest.TestCase):
    META = {"safety_speed": "0a", "name": "DSD 14178 325er"}  # Anzeige-Schwelle 10 km/h

    def test_dsd_konfiguration(self):
        self.assertEqual(d.tempolimit(self.META), (10, "dsd_konfiguration"))

    def test_korrektur_aus_der_mitteilung_hat_vorrang_vor_der_dsd(self):
        kor = {"tempolimit_kmh": 30, "tempolimit_dsd_kmh": 10}
        self.assertEqual(d.tempolimit(self.META, None, kor), (30, "mitteilung_verwaltung"))

    def test_parameter_hat_vorrang_vor_allem(self):
        kor = {"tempolimit_kmh": 30, "tempolimit_dsd_kmh": 10}
        self.assertEqual(d.tempolimit(self.META, 50, kor), (50, "parameter"))

class Erfassungszeitraum(unittest.TestCase):
    """Kuenstliche Grenzen am Erfassungszeitraum der Mitteilung (zeitraum_grenzen)."""
    TAGE = {dt.date(2023, 7, 19) + dt.timedelta(days=i) for i in range(121)}  # 19.07. bis 16.11.2023
    BR = {"geprueft": True, "tage": 80, "abschnitte": [{"von": "2023-07-19", "bis": "2023-09-07", "tage": 34},
                                                        {"von": "2023-09-08", "bis": "2023-11-16", "tage": 46}],
          "brueche": [{"datum": "2023-09-08", "vorher_bis": "2023-09-07", "wahrscheinlichkeit": 1.0}]}

    def test_zeitraeume_werden_zusammengefasst(self):
        z = d.zeitraeume_der_mitteilung({"zeitraeume": [["2024-01-11", "2024-03-19"], ["2024-01-11", "2024-07-24"]]})
        self.assertEqual(z, [(dt.date(2024, 1, 11), dt.date(2024, 7, 24))])

    def test_grenze_neben_einem_bruch(self):
        z = d.zeitraeume_der_mitteilung({"zeitraeume": [["2023-09-13", "2023-11-16"]]})
        br = d.zeitraum_grenzen(self.BR, z, self.TAGE)
        self.assertEqual([(b["datum"], bool(b.get("kuenstlich"))) for b in br["brueche"]], [("2023-09-08", False), ("2023-09-13", True)])
        self.assertEqual([(a["von"], a["bis"], a["tage"]) for a in br["abschnitte"]],
                         [("2023-07-19", "2023-09-07", 34), ("2023-09-08", "2023-09-12", None), ("2023-09-13", "2023-11-16", None)])

    def test_grenze_auf_dem_bruch_bleibt_bruch(self):
        z = d.zeitraeume_der_mitteilung({"zeitraeume": [["2023-09-08", "2023-11-16"]]})
        br = d.zeitraum_grenzen(self.BR, z, self.TAGE)
        self.assertEqual(len(br["brueche"]), 1)
        self.assertEqual(br["brueche"][0]["grenze_erfassungszeitraum"], "Beginn")
        self.assertFalse(br["brueche"][0].get("kuenstlich"))

    def test_alles_im_zeitraum_aendert_nichts(self):
        z = d.zeitraeume_der_mitteilung({"zeitraeume": [["2023-07-01", "2023-12-01"]]})
        self.assertIs(d.zeitraum_grenzen(self.BR, z, self.TAGE), self.BR)

    def test_ohne_bruchsuche_nur_am_zeitraum(self):
        z = d.zeitraeume_der_mitteilung({"zeitraeume": [["2023-07-19", "2023-10-31"]]})
        br = d.zeitraum_grenzen({"geprueft": False, "grund": "zu kurz", "tage": 10}, z, self.TAGE)
        self.assertTrue(br["geprueft"] and br["nur_zeitraum"])
        self.assertEqual([(b["datum"], b["grenze_erfassungszeitraum"]) for b in br["brueche"]], [("2023-11-01", "Ende")])


class Zwischenspeicher(unittest.TestCase):
    """convert() mit Zwischenspeicher an einer echten DSD-Datei mittlerer Groesse."""

    @classmethod
    def setUpClass(cls):
        hier = os.path.dirname(os.path.abspath(__file__))
        dsds = sorted((os.path.getsize(os.path.join(o, f)), os.path.join(o, f)) for o, _, fs in os.walk(hier) for f in fs
                      if f.lower().endswith(".dsd") and os.path.getsize(os.path.join(o, f)) > 250000)
        cls.datei = dsds[0][1]

    def test_treffer_liefert_dasselbe_und_haelt_die_ebenen(self):
        with tempfile.TemporaryDirectory() as t:
            cache, a, b, c = (os.path.join(t, x) for x in ("cache", "a", "b", "c"))
            for o in (a, b, c):
                os.makedirs(o)
            sp1 = zwischenspeicher.Zwischenspeicher(cache)
            r1 = d.convert(self.datei, a, "X", None, False, False, 0, {}, sp1, False)
            self.assertFalse([f for f in os.listdir(a) if f.endswith(".csv")])  # --keine-csv
            self.assertTrue([f for f in os.listdir(a) if f.endswith(".zellen.json")])
            self.assertIn(d.DATEI_EBENE, {e for e, _ in sp1.benutzt})  # mit numpy "datei", sonst "datei-ohne-numpy"
            sp2 = zwischenspeicher.Zwischenspeicher(cache)
            r2 = d.convert(self.datei, b, "X", None, False, False, 0, {}, sp2, False)
            self.assertEqual(r1, r2)
            self.assertEqual(sp1.benutzt, sp2.benutzt)  # auch die Ebenen unter der Datei (Verhaltensgruppen) gelten als benutzt
            for f in os.listdir(a):
                with open(os.path.join(a, f), "rb") as x, open(os.path.join(b, f), "rb") as y:
                    self.assertEqual(x.read(), y.read(), f)
            d.convert(self.datei, c, "X", None, False, False, 0, {}, sp2, True)  # CSV verlangt: Treffer, aber CSV wird geschrieben
            self.assertTrue([f for f in os.listdir(c) if f.endswith(".csv")])
            # anderer Standort, anderes Limit: eigener Eintrag
            sp3 = zwischenspeicher.Zwischenspeicher(cache)
            r3 = d.convert(self.datei, c, "Y", 50, False, False, 0, {}, sp3, False)
            self.assertEqual(r3["standort"], "Y")
            self.assertEqual(r3["tempolimit_kmh"], 50)

    def test_aufraeumen_schont_ebenen(self):
        with tempfile.TemporaryDirectory() as t:
            sp = zwischenspeicher.Zwischenspeicher(t)
            sp.speichern("datei", "a", {"x": 1})
            sp.speichern("datei-ohne-numpy", "b", {"x": 2})
            sp.speichern("verhalten", "c", {"x": 3})
            self.assertEqual(sp.aufraeumen(set(), ("datei",)), 2)  # "datei" bleibt stehen
            self.assertIsNotNone(sp.holen("datei", "a"))
            self.assertIsNone(sp.holen("verhalten", "c"))
            self.assertEqual(sp.aufraeumen(set()), 1)


if __name__ == "__main__":
    unittest.main()
