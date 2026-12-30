# SPDX-License-Identifier: MIT
"""Tests fuer bewegungen.py und uhr_rekonstruktion.py an synthetischen Datenstroemen.  Aufruf: python3 -m unittest -v"""
import datetime as dt
import math
import random
import unittest

import bewegungen as B
import dsd2csv
import uhr_rekonstruktion as U

BASIS = dt.date(2024, 1, 15)  # Montag; bis Mitte Maerz keine Ferien und Feiertage in NRW
TAG = dt.timedelta(days=1)


def tag(i):
    return BASIS + i * TAG


def standort(mittel, spitze, menge=120.0, sd=6.0):
    """Verkehr eines Standorts: mittleres Tempo, Stunde der Spitze, Fahrzeuge je Stunde in der Spitze."""
    return {"mittel": mittel, "spitze": spitze, "menge": menge, "sd": sd}


def verkehr(von, bis, profil, rnd):
    """Fahrzeuge [(Ortszeit, v)] zwischen den Zeitpunkten von und bis."""
    out = []
    d = von.date()
    while d <= bis.date():
        for h in range(24):
            faktor = 0.3 + 0.7 * math.exp(-((h - profil["spitze"]) / 3.0) ** 2) * (0.6 if d.weekday() >= 5 else 1.0)
            lam = profil["menge"] * faktor
            for _ in range(max(0, int(round(rnd.gauss(lam, math.sqrt(lam)))))):
                t = dt.datetime(d.year, d.month, d.day, h) + dt.timedelta(seconds=rnd.randrange(3600))
                if von <= t <= bis:
                    out.append((t, max(5, int(round(rnd.gauss(profil["mittel"], profil["sd"]))))))
        d += TAG
    return sorted(out)


A, Bo, C = standort(45, 8), standort(30, 17, menge=90), standort(38, 12, sd=8)


def geraet(abschnitte, dateien, rnd=None):
    """Synthetischer Gesamtstrom: abschnitte = [(von, bis, Profil, Datei-Index)] (datetime), dateien = [Messungs-ID]."""
    rnd = rnd or random.Random(7)
    s = []
    for von, bis, profil, i in abschnitte:
        s += [(t, v, i) for t, v in verkehr(von, bis, profil, rnd)]
    s.sort()
    return {"geraet": "G", "dateien": [{"id": d, "rel": d, "datei": d + ".dsd", "limit": 50} for d in dateien], "s": s,
            "spannen": [(von, bis) for von, bis, _p, _i in abschnitte], "rekon": []}


def um(i, h, m=0):
    return dt.datetime.combine(tag(i), dt.time(h, m))


class Bewegungen(unittest.TestCase):
    def test_umhaengen_mit_transportluecke(self):
        """Gerät hängt 30 Tage bei A, wird an einem Mittwoch 10:00 bis 10:45 umgehängt und hängt dann 30 Tage bei B."""
        x = geraet([(um(0, 0), um(30, 10), A, 0), (um(30, 10, 45), um(60, 23, 59), Bo, 0)], ["m-a"])
        B.erkennen([x])
        trennend = [k for k in x["kandidaten"] if k["stufe"] in B.TRENNEN]
        self.assertEqual(len(trennend), 1, x["kandidaten"])
        k = trennend[0]
        self.assertEqual(k["stufe"], "umhaengen")
        self.assertGreaterEqual(k["z"], B.Z_STARK)
        self.assertTrue(k["tagesprobe"]["stimmig"])
        self.assertLessEqual(abs((k["von"] - um(30, 10)).total_seconds()), 15 * 60)
        self.assertLessEqual(abs((k["bis"] - um(30, 10, 45)).total_seconds()), 15 * 60)
        auf = B.aufenthalte(x, {0: 50})
        self.assertEqual(len(auf), 2)
        self.assertEqual(auf[1]["beginn"]["stufe"], "umhaengen")
        self.assertEqual(auf[0]["ende"]["stufe"], "umhaengen")
        self.assertEqual(sum(a["fahrzeuge"] for a in auf), len(x["s"]))  # jedes Fahrzeug in genau einem Aufenthalt
        self.assertEqual(auf[0]["brueche"], [])  # die Bruchsuche findet im Aufenthalt keinen Ortswechsel mehr

    def test_umhaengen_von_laut_nach_ruhig(self):
        """Vom lauten Ort A an einen ruhigen Ort: die natuerlichen Luecken am neuen Ort sind laenger als die Transportluecke (15 Minuten);
        erkannt wird sie an den Fahrzeugen, die nach der Stunde davor in ihr zu erwarten waren."""
        ruhig = standort(28, 13, menge=8)
        x = geraet([(um(0, 0), um(30, 9), standort(45, 8, menge=300), 0), (um(30, 9, 15), um(60, 23, 59), ruhig, 0)], ["m-a"])
        B.erkennen([x])
        trennend = [k for k in x["kandidaten"] if k["stufe"] in B.TRENNEN]
        self.assertEqual(len(trennend), 1, [(k["von"], k["stufe"], k.get("z")) for k in x["kandidaten"]])
        self.assertLessEqual(abs((trennend[0]["von"] - um(30, 9)).total_seconds()), 5 * 60)  # Abbau am lauten Ort: genau
        self.assertGreaterEqual(trennend[0]["bis"], um(30, 9, 15))  # Montage am ruhigen Ort: spaetestens beim ersten Fahrzeug

    def test_bruch_wird_verfeinert(self):
        """Ein Wechsel ohne Luecke drei Tage nach der Inbetriebnahme: die Bruchsuche braucht 7 volle Tage je Abschnitt und meldet ihn spaeter;
        die Verfeinerung findet die Stunde."""
        x = geraet([(um(0, 0), um(9, 23, 59), C, 0), (um(13, 9), um(16, 14), A, 0), (um(16, 14), um(50, 23, 59), Bo, 0)], ["m-a"])
        B.erkennen([x])
        auf = B.aufenthalte(x, {0: 50})[-1]
        self.assertEqual(len(auf["brueche"]), 1, auf["brueche"])
        b = auf["brueche"][0]
        self.assertGreaterEqual(dt.date.fromisoformat(b["datum"]), tag(20))  # die Bruchsuche: frueher geht nicht
        self.assertTrue(b["verfeinert"])
        self.assertLessEqual(abs((b["zeit"] - um(16, 14)).total_seconds()), 2 * 3600)
        self.assertEqual(auf["teile"][1]["von"], min(t for t, _v, _i in x["s"] if t >= b["zeit"]))

    def test_ohne_bruchsuche_trennen_die_dateigrenzen(self):
        """Ein Geraet zeichnet werktags von 9 bis 18 Uhr nichts auf: keine vollen Tage, keine Bruchsuche. Dann trennen die Dateigrenzen."""
        x = geraet([(um(0, 0), um(20, 8), A, 0), (um(20, 8), um(40, 23, 59), A, 1)], ["m-a", "m-b"])
        x["s"] = [f for f in x["s"] if f[0].weekday() >= 5 or not 9 <= f[0].hour < 18]
        zeiten = [f[0] for f in x["s"]]
        stuecke = [0] + [i + 1 for i, (a, b) in enumerate(zip(zeiten, zeiten[1:])) if b - a > dt.timedelta(hours=3)] + [len(zeiten)]
        x["spannen"] = [(zeiten[a], zeiten[b - 1]) for a, b in zip(stuecke, stuecke[1:])]  # die Uhr-Segmente enden an den Luecken
        B.erkennen([x])
        auf = B.aufenthalte(x, {0: 50, 1: 50})
        self.assertEqual(len(auf), 1)
        self.assertEqual([b["art"] for b in auf[0]["brueche"]], ["dateigrenze"])
        self.assertEqual([t["grenze"] for t in auf[0]["teile"]], [None, "dateigrenze"])
        self.assertEqual([list(t["dateien"]) for t in auf[0]["teile"]], [["m-a"], ["m-b"]])

    def test_pause_ohne_aenderung_trennt_nicht(self):
        """Drei Tage aus (Akku?), danach derselbe Verkehr: pause_gleicher_ort, ein Aufenthalt."""
        x = geraet([(um(0, 0), um(30, 9), A, 0), (um(33, 11), um(60, 23, 59), A, 0)], ["m-a"])
        B.erkennen([x])
        self.assertEqual([k["stufe"] for k in x["kandidaten"] if k["art"] == "pause" and k["stunden"] > B.PAUSE_LANG_H], ["pause_gleicher_ort"])
        self.assertEqual(len(B.aufenthalte(x, {0: 50})), 1)

    def test_stunden_und_teile(self):
        x = geraet([(um(0, 0), um(30, 10), A, 0), (um(30, 10, 45), um(60, 23, 59), Bo, 1)], ["m-a", "m-b"])
        B.erkennen([x])
        auf = B.aufenthalte(x, {0: 50, 1: 50})
        a = auf[1]
        self.assertEqual(sum(sum(z[4][1::2]) for z in a["zeilen"]), a["fahrzeuge"])
        # die Stunde des Umhaengens ist nicht vollstaendig aufgezeichnet
        self.assertEqual([z[3] for z in a["zeilen"] if z[0] == tag(30).isoformat() and z[1] == 10], [0])
        self.assertEqual(list(a["dateien"]), ["m-b"])
        self.assertEqual(a["teile"][0]["dateien"]["m-b"]["fahrzeuge"], a["fahrzeuge"])
        self.assertGreater(a["teile"][0]["merkmal"]["fz_h"], 0)

    def test_gesamtstrom_mit_rekonstruierter_uhr(self):
        """Gueltiges Segment, dann eines mit zurueckgesetzter Uhr; mit Entscheidung kommt es mit Geraetezeit + Delta in den Strom."""
        t0 = dt.datetime(2024, 1, 15, 8)
        werk = dsd2csv.WERKSDATUM
        veh = [(t0 + dt.timedelta(minutes=i), 40) for i in range(300)] + [(werk + dt.timedelta(minutes=i), 30) for i in range(300)]
        segs = [{"idx": list(range(300)), "bewertung": "gueltig", "ortszeit": [t for t, _ in veh[:300]]},
                {"idx": list(range(300, 600)), "bewertung": "werksdatum"}]
        delta = dt.datetime(2024, 1, 20, 9) - werk  # UTC
        fz, spannen, rekon = B.fahrzeuge_der_datei("r", "d.dsd", veh, segs, {}, dt.datetime(2030, 1, 1))
        self.assertEqual(len(fz), 300)  # ohne Entscheidung nur der gueltige Teil
        fz, spannen, rekon = B.fahrzeuge_der_datei("r", "d.dsd", veh, segs, {("r", "d.dsd", 1): (delta, "belegt")}, dt.datetime(2030, 1, 1))
        self.assertEqual(len(fz), 600)
        self.assertEqual(rekon[0][0], dt.datetime(2024, 1, 20, 10))  # 9 Uhr UTC = 10 Uhr Ortszeit (Winter)
        self.assertEqual(len(spannen), 2)
        # doppelte Fahrzeuge aus zwei Dateien zaehlen einmal
        s, _sp, _rk = B.strom([{"rel": "r", "datei": "d.dsd"}, {"rel": "r2", "datei": "d.dsd"}],
                              {("r", "d.dsd"): (veh[:300], segs[:1]), ("r2", "d.dsd"): (veh[:300], segs[:1])}, {}, dt.datetime(2030, 1, 1))
        self.assertEqual(len(s), 300)


class FotoBelege(unittest.TestCase):
    """Fotos der Verwaltung (belege/fotos.json) heben passende Luecken zum Umhaengen."""

    @staticmethod
    def luecke(von, bis, z, stufe="eingriff", **extra):
        return dict({"art": "luecke", "von": dt.datetime.fromisoformat(von), "bis": dt.datetime.fromisoformat(bis), "z": z, "stufe": stufe}, **extra)

    foto = {"datei": "foto-2026-08-13.jpg", "ordner": "120_Brücke", "aufnahme": "2026-08-13T10:00:00"}

    def test_luecke_vor_dem_foto_wird_zum_umhaengen(self):
        k = self.luecke("2026-08-13T08:50:03", "2026-08-13T09:34:07", 11.7)
        w = B.foto_belege_anwenden([k], [self.foto])
        self.assertEqual((k["stufe"], k["beleg"]), ("umhaengen", "120_Brücke/foto-2026-08-13.jpg"))
        self.assertEqual(w[0]["wirkung"], "hochgestuft")
        self.assertEqual(B.konfidenz(k), "transportluecke")

    def test_schwache_aenderung_braucht_nur_den_beleg_nicht_den_aktionstag(self):
        k = self.luecke("2026-08-13T08:50:03", "2026-08-13T09:34:07", 3.0)
        B.foto_belege_anwenden([k], [self.foto])
        B.schwache_pruefen([{"kandidaten": [k]}], {})
        self.assertEqual(k["stufe"], "umhaengen")
        ohne = self.luecke("2026-08-13T08:50:03", "2026-08-13T09:34:07", 3.0, stufe="umhaengen")
        B.schwache_pruefen([{"kandidaten": [ohne]}], {})
        self.assertEqual(ohne["stufe"], "moeglich")

    def test_was_nicht_passt_bleibt_wie_es_ist(self):
        zu_frueh = self.luecke("2026-08-13T02:00:00", "2026-08-13T03:00:00", 11.0)       # mehr als 6 Stunden vor dem Foto
        nach_foto = self.luecke("2026-08-13T10:30:00", "2026-08-13T10:45:00", 11.0)      # endet mehr als eine halbe Stunde nach dem Foto
        anderer_tag = self.luecke("2026-08-12T09:00:00", "2026-08-12T09:40:00", 11.0)
        ohne_aenderung = self.luecke("2026-08-13T09:00:00", "2026-08-13T09:40:00", 1.0)
        muster = self.luecke("2026-08-13T09:00:00", "2026-08-13T09:40:00", 11.0, wochenmuster=True)
        kand = [zu_frueh, nach_foto, anderer_tag, ohne_aenderung, muster]
        w = B.foto_belege_anwenden(kand, [self.foto])
        self.assertEqual([k["stufe"] for k in kand], ["eingriff"] * 5)
        self.assertEqual(w[0]["wirkung"], "keine_bewegung")

    def test_trennende_luecke_wird_nur_bestaetigt(self):
        k = self.luecke("2026-08-13T09:00:00", "2026-08-13T09:40:00", 9.0, stufe="umhaengen")
        w = B.foto_belege_anwenden([k], [self.foto])
        self.assertEqual((w[0]["wirkung"], k["stufe"]), ("passt", "umhaengen"))

    def test_lange_pause_wird_zur_inbetriebnahme(self):
        k = self.luecke("2026-08-10T09:00:00", "2026-08-13T09:00:00", 5.0, stufe="pause_gleicher_ort", art="pause", stunden=72.0)
        k["von"] = k["von"].replace(day=13, hour=1)  # Pause endet am Tag des Fotos, begann am selben Tag (Test der Stufe)
        k["stunden"] = 72.0
        B.foto_belege_anwenden([k], [self.foto])
        self.assertEqual(k["stufe"], "inbetriebnahme")

    def test_fotos_des_repositories_passen_zu_den_dateien(self):
        """Geraet laut belege/fotos.json = Geraet der DSD-Datei im Ordner. Die Fotos selbst liegen nur lokal (nicht veroeffentlicht)."""
        import os
        for f in B.fotos_laden():
            ordner = os.path.join(B.HIER, f["ordner"])
            dsd = [n for n in os.listdir(ordner) if n.lower().endswith(".dsd")]
            geraete = {dsd2csv.parse(open(os.path.join(ordner, n), "rb").read())[0]["configuration_number"].strip() for n in dsd}
            self.assertIn(f["geraet"], geraete, f)
            self.assertEqual(f["datei"][5:15], f["aufnahme"][:10])  # Datum im Dateinamen = Aufnahmetag

    def test_pause_die_am_fototag_endet_passt_auch_wenn_sie_frueher_begann(self):
        k = self.luecke("2026-08-12T00:00:00", "2026-08-13T09:30:00", None, stufe="inbetriebnahme_ungeprueft", art="pause", stunden=33.5)
        k["von"] = dt.datetime(2026, 7, 10, 8, 0)
        w = B.foto_belege_anwenden([k], [self.foto])
        self.assertEqual(w[0]["wirkung"], "passt")

    def test_foto_ohne_uhrzeit_belegt_kein_umhaengen(self):
        k = self.luecke("2026-08-12T00:00:00", "2026-08-13T09:30:00", None, stufe="inbetriebnahme_ungeprueft", art="pause", stunden=33.5)
        self.assertEqual(B.foto_belege_anwenden([k], [dict(self.foto, aufnahme="2026-08-13")]), [])
        self.assertEqual(k["stufe"], "inbetriebnahme_ungeprueft")

    def test_fotos_laden_ohne_datei(self):
        self.assertEqual(B.fotos_laden("gibt-es-nicht.json"), [])


class RichtungGehend(unittest.TestCase):
    """Zweite Spur des Gesamtstroms: erkannt wird in Richtung kommend, die Grenzen gelten fuer beide Richtungen."""

    def test_spur_folgt_den_segmenten_der_richtung_kommend(self):
        t0 = dt.datetime(2024, 1, 15, 8)
        werk = dsd2csv.WERKSDATUM
        veh = [(t0 + dt.timedelta(minutes=i), 40) for i in range(300)] + [(werk + dt.timedelta(minutes=i), 30) for i in range(300)]
        gehend = [(t0 + dt.timedelta(minutes=i, seconds=30), 25, i + 1) for i in range(0, 300, 3)] + \
                 [(werk + dt.timedelta(minutes=i, seconds=30), 20, 301 + i) for i in range(0, 300, 3)]
        segs = [{"idx": list(range(300)), "bewertung": "gueltig", "ortszeit": [t for t, _ in veh[:300]], "start": t0,
                 "ende": veh[299][0], "utc_versatz_h": 1},
                {"idx": list(range(300, 600)), "bewertung": "werksdatum", "start": werk, "ende": veh[599][0]}]
        self.assertEqual(dsd2csv.gehend_einordnen(segs, veh, gehend), 0)
        fz, sp = B.gehend_der_datei("r", "d.dsd", segs, gehend, {}, dt.datetime(2030, 1, 1))
        self.assertEqual(len(fz), 100)  # ohne Entscheidung nur der gueltige Teil, wie in Richtung kommend
        delta = dt.datetime(2024, 1, 20, 9) - werk
        fz, sp = B.gehend_der_datei("r", "d.dsd", segs, gehend, {("r", "d.dsd", 1): (delta, "belegt")}, dt.datetime(2030, 1, 1))
        self.assertEqual(len(fz), 200)
        self.assertEqual(min(t for t, v in fz if v == 20), dt.datetime(2024, 1, 20, 10, 0, 30))  # gleiche Rekonstruktion wie in Richtung kommend
        self.assertEqual(len(sp), 2)

    def test_aufenthalte_und_luecke(self):
        x = geraet([(um(0, 0), um(30, 10), A, 0), (um(30, 10, 45), um(60, 23, 59), Bo, 0)], ["m-a"])
        rnd = random.Random(11)
        r = [(t, v, 0) for t, v in verkehr(um(0, 0), um(30, 9, 30), standort(40, 17, menge=60), rnd)]
        r += [(t, v, 0) for t, v in verkehr(um(30, 11), um(60, 23, 59), standort(33, 8, menge=50), rnd)]
        x["r"], x["spannen_r"] = sorted(r), [(r[0][0], um(30, 9, 30)), (um(30, 11), r[-1][0])]
        B.erkennen([x])
        aus = B.geraet_ausgabe(x)
        k = [b for b in aus["bewegungen"] if b["stufe"] == "umhaengen"][0]
        self.assertEqual(k["gehend_in_luecke"], 0)  # beim Umhaengen zaehlt das Geraet in keine Richtung
        auf = aus["aufenthalte"]
        self.assertEqual(len(auf), 2)
        drin = [f for f in r if x["s"][0][0] <= f[0] <= x["s"][-1][0]]  # Grenzen der Richtung kommend
        self.assertEqual(sum(a["gehend"]["fahrzeuge"] for a in auf), len(drin))
        self.assertEqual(sum(sum(z[4][1::2]) for a in auf for z in a["gehend"]["zeilen"]), len(drin))
        self.assertEqual(aus["fahrzeuge_gehend"], len(r))


class Rekonstruktion(unittest.TestCase):
    def test_lage_aus_ankern(self):
        """Ein Abschnitt mit zurueckgesetzter Uhr zwischen Abbau (gueltiger Teil derselben Datei) und naechster Aufzeichnung: belegt durch
        'Beginn an Montagetag' und 'Ende an naechster Aufzeichnung'."""
        rnd = random.Random(3)
        montage = dt.datetime(2024, 1, 17, 10)  # Ortszeit = UTC + 1
        ende = dt.datetime(2024, 2, 21, 15)
        echt = verkehr(montage, ende, A, rnd)
        vorlage = U.wochenvektor_normal([t for t, _ in echt])
        referenz = dsd2csv.tagesgang([t for t, _ in echt])[0]
        delta = (montage - dt.timedelta(hours=1)) - dsd2csv.WERKSDATUM
        geraetezeit = [t - dt.timedelta(hours=1) - delta for t, _ in echt]
        werk = {"rel": "r", "datei": "d.dsd", "nr": 1, "erster_index": 100, "n": len(echt), "bewertung": "werksdatum",
                "geraet_von": min(geraetezeit), "geraet_bis": max(geraetezeit), "zeiten": geraetezeit}
        vorher = {"rel": "r", "datei": "d.dsd", "nr": 0, "erster_index": 0, "n": 100, "bewertung": "gueltig",
                  "utc_von": dt.datetime(2023, 12, 1), "utc_bis": dt.datetime(2024, 1, 16, 9)}
        naechste_utc = max(echt)[0] - dt.timedelta(hours=1) + dt.timedelta(minutes=20)
        nachher = {"rel": "r2", "datei": "e.dsd", "nr": 0, "erster_index": 0, "n": 100, "bewertung": "gueltig",
                   "utc_von": naechste_utc, "utc_bis": naechste_utc + 30 * TAG}
        erg = U.rekonstruieren({"G": [vorher, werk, nachher]}, vorlage, referenz, {montage.date()})
        e = next(e for e in erg if e["abschnitt"] == 1)
        self.assertEqual(e["stufe"], "belegt", e)
        self.assertIn("Beginn an Montagetag", e["anker"])
        self.assertIn("Ende an nächster Aufzeichnung", e["anker"])
        self.assertLessEqual(abs(e["delta_s"] - delta.total_seconds()), 3 * 3600)

    def test_feiertag_legt_die_lage_fest(self):
        """Genau die schwachen Werktage sind Feiertage: nur beim richtigen Tag, nicht um Tage oder Wochen verschoben."""
        def tag(t):
            return 60 if t.weekday() == 6 or t == dt.date(2023, 10, 3) else 100
        beginn = dt.date(2023, 9, 13)
        zeiten = [dt.datetime.combine(beginn + i * TAG, dt.time(12)) for i in range(33) for _ in range(tag(beginn + i * TAG))]
        self.assertEqual(U.feiertage_passen(zeiten), [dt.date(2023, 10, 3)])
        for versatz in (-7, -5, -1, 1, 2, 7):
            self.assertEqual(U.feiertage_passen([t + versatz * TAG for t in zeiten]), [], versatz)
        ohne = [t for t in zeiten if t.date() < dt.date(2023, 10, 2)]
        self.assertEqual(U.feiertage_passen(ohne), [])  # kein Feiertag im Abschnitt: kein Anker

    def test_kurze_abschnitte_bleiben_draussen(self):
        werk = {"rel": "r", "datei": "d.dsd", "nr": 0, "erster_index": 0, "n": 50, "bewertung": "werksdatum",
                "geraet_von": dsd2csv.WERKSDATUM, "geraet_bis": dsd2csv.WERKSDATUM + dt.timedelta(hours=20), "zeiten": []}
        erg = U.rekonstruieren({"G": [werk]}, [1] * 7, [1] * 96, set())
        self.assertEqual(erg[0]["stufe"], "nicht_rekonstruiert")

    def test_dateidatum(self):
        self.assertEqual(U.dateidatum("23_05_04_Cyriakusstraße.dsd"), dt.date(2023, 5, 4))
        self.assertEqual(U.dateidatum("2023_07_19_x.dsd"), dt.date(2023, 7, 19))
        self.assertIsNone(U.dateidatum("_7.dsd"))


if __name__ == "__main__":
    unittest.main()
