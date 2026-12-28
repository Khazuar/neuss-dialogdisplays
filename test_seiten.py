# SPDX-License-Identifier: MIT
"""Tests fuer seiten_bauen.py (Detailseiten).  Aufruf: python3 -m unittest -v"""
import json
import os
import re
import tempfile
import unittest

import dsd2csv
import gruppen
import ohne_daten
import seiten_bauen as s

s.ampeltakt_eintraege = lambda *a: {}  # Tests unabhaengig von einer ampeltakt.json (Verkehrstaktung: test_taktung)
s.saettigung_eintraege = lambda *a: {}  # und von einer saettigung.json (test_saettigung)
s.umfeld_eintraege = lambda *a: {}     # und von belege/osm-umfeld.json (test_umfeld)
s.vorfahrt_eintraege = lambda *a: {}   # und von belege/vorfahrt.json (test_umfeld_vorfahrt_aus_ortskenntnis)

HIER = os.path.dirname(os.path.abspath(__file__))


def zeile(rel="07_2024_ Einsteinstraße", datei="_15.dsd", n=1000):
    k = {"mittel": 21.4, "maximal": 90, "v85": 28, "v95": 32, "v99": 40}
    h = {"einhaltungsquote_prozent": 88.5, "qualifizierte_einhaltungsquote_prozent": 40.0}
    g = {"aufprall_mittel_der_aufprallenden_kmh": 33.6, "aufprall_p95_kmh": 51.6, "aufprall_p99_kmh": 69.2,
         "aufprall_ueber_30_kmh_je_stunde": 9.0, "aufprall_ueber_50_kmh_je_stunde": 2.2, "anhaltestrecke_bei_limit_m": 27.7}
    l = {"spitzenpegel_p99_gegenueber_limit_db": 3.7, "mind_3_db_lauter_je_stunde": 0.8, "mind_6_db_lauter_je_stunde": 0.1}
    r = {"stunden": 2400, "fahrzeuge_je_stunde": 41.7, "ueber_limit_je_stunde": 4.8,
         "ueber_limit_plus_toleranz_je_stunde": 2.5, "zusatzrisiko_je_stunde": 1.07}
    teil = {"anzahl_fahrzeuge": n, "geschwindigkeit_kmh": k, "einhaltung": h, "raten": r, "gefaehrdung": g, "laerm": l}
    return {"standort": rel, "datei": datei, "seite": f"standorte/{dsd2csv.standort_slug(rel)}.html", "tempolimit_kmh": 30,
            "anzahl_fahrzeuge": n, "messzeitraum": {"start": "2024-07-24 09:48:27", "ende": "2024-12-04 10:38:55"},
            "geschwindigkeit_kmh": k, "einhaltung": h, "raten": r, "gefaehrdung": g, "laerm": l,
            "nacht_ereignisse": {"definition": "22:00 bis 06:00 Uhr Ortszeit, nur vollständig aufgezeichnete Nächte", "naechte": 154,
                                 "schwellen": [{"ab_kmh": 100, "doppeltes_tempolimit": False, "naechte_mit_fahrt": 71,
                                                "anteil_naechte_prozent": 46.1, "fahrten_gesamt": 130, "fahrten_je_nacht": 0.84}]},
            "uhr": {"nutzbarkeit": "nutzbar", "fahrzeuge_mit_nutzbarer_zeit_prozent": 100.0, "hinweise": ["Hinweis <b>fett</b>"]},
            "bereinigt": {**teil, "messzeitraum": {"start": "2024-07-24 09:48:27", "ende": "2024-12-04 10:38:55"}},
            "teilzeitraeume": {"nacht": {"anzahl_fahrzeuge": 0}, "vormittag": dict(teil), "nachmittag": dict(teil), "abend": dict(teil), "schulweg": dict(teil)}}


def eintrag(**kw):
    e = {"bezeichnung": "Einsteinstraße, FR Hertzstraße (beidseitige Messung)", "v85_kmh": 31, "mittel_kmh": 25,
         "einstufung_verwaltung": "voellig_unkritisch", "massnahmen_verwaltung": "nicht erforderlich",
         "stellungnahme_verwaltung": ["Der maßgebliche V85-Wert mit 31 km/h ist völlig unkritisch.", "Verkehrslenkende Maßnahmen sind nicht erforderlich."],
         "fahrzeuge_je_tag": {"kommend": 430, "gehend": 423},
         "zuordnung": {"methode": "name_einzige_datei"},
         "abgleich_dsd": {"v85_kmh": 28, "mittel_kmh": 21.4, "fahrzeuge_je_tag": 520,
                          "abweichung_dsd_minus_verwaltung": {"v85_kmh": -3, "mittel_kmh": -3.6, "fahrzeuge_je_tag_prozent": -39}},
         "quellen": [{"vorlage": "69/338/2025", "gremium": "Bezirksausschuss I - Innenstadt", "sitzung": "2025-02-26",
                      "dokument": "https://ris-neuss.itk-rheinland.de/x?id=1&type=do", "ris_vorlage_id": 28262}]}
    e.update(kw)
    return e


def voll(messungen, **mehr):
    """Straßenseite mit allen Abschnitten dahinter (sie stehen in eigenen Dateien, standorte/teile/)."""
    teile = {}
    haupt = s.standortseite("Einsteinstraße", messungen, teile=teile, **mehr)
    return haupt + "".join(teile.values())


def stadt_seite(row, meta, uhr, rel="07_2024_ Einsteinstraße"):
    """Standortseite mit einer staedtischen Auswertung je Angabe der Verwaltung (Zeitraum der Datei, Kennzahlen der Auslesung)."""
    metadaten = {"standorte": {rel: meta}}
    m = s.messung_eintrag(rel, row, metadaten, uhr, {})
    st = []
    for k, v in enumerate((m["meta_messung"] or {}).get("verwaltung", [])):
        x = {"id": "s-" + m["id"][2:] + (f"-{k + 1}" if k else ""), "auslesungen": [m["id"]], "seite": None, "name": "Einsteinstraße",
             "geraet": "G", "limit": row["tempolimit_kmh"], "fahrtrichtung": "", "quelle": "mitteilung", "zeitraum": ["2024-07-24", "2024-12-04"],
             "verwaltung": v, "pdf": None, "fenster": [["2024-07-24T09:48:27", "2024-12-04T10:38:55"]], "von": "2024-07-24", "bis": "2024-12-04",
             "von_zeit": "2024-07-24T09:48:27", "bis_zeit": "2024-12-04T10:38:55", "abschnitte": [], "bewegungen": [], "eigene": [],
             "weggelassen": [], "fremd_fahrzeuge": 0, "weggelassen_fahrzeuge": 0,
             "kennzahlen": {"bereinigt": row["bereinigt"], "teilzeitraeume": row["teilzeitraeume"]}}
        st.append(s.stadt_eintrag(x, m, {}))
    m["stadt_eintraege"] = st
    return voll([m])



class FotosDerVerwaltung(unittest.TestCase):
    F = {"121_Erprather Straße": [{"ordner": "121_Erprather Straße", "datei": "foto-2026-08-12.jpg", "aufnahme": "2026-08-12T10:20:00",
                                   "beschriftung": "Erprather Straße / 12.08.2026 / 10:20Uhr / Funktion I.O."}]}

    def test_foto_vor_dem_datenbeginn(self):
        h = s.fotos_html("121_Erprather Straße", "2026-09-01T11:43:16", self.F, veroeffentlicht=True)
        self.assertIn("Foto vom 12.08.2026", h)
        self.assertIn("etwa 10:20 (Richtwert)", h)
        self.assertIn("beginnt erst am 01.09.2026, 11:43 Uhr", h)
        self.assertIn("alle Rechte vorbehalten", h)
        self.assertIn('<img src="../foto/121-2026-08-12.jpg"', h)  # die Kopie, nicht das Original
        self.assertNotIn("foto-2026-08-12.jpg", h)

    def test_kopien_zu_allen_fotos(self):
        fotos, frei = s.fotos_je_ordner()
        self.assertTrue(frei)
        da = {os.path.basename(s.foto_web(rel, f)) for rel, liste in fotos.items() for f in liste if f.get("herkunft") != "privat"}
        da |= {x["kopie"] for x in ohne_daten.laden()[0]}  # laufende Messungen, noch ohne DSD-Datei
        self.assertEqual(da, set(os.listdir(os.path.join(os.path.dirname(os.path.abspath(s.__file__)), "site", "foto"))))

    def test_nicht_veroeffentlicht_ohne_verweis(self):
        h = s.fotos_html("121_Erprather Straße", "2026-09-01T11:43:16", self.F, veroeffentlicht=False)
        self.assertIn("Foto vom 12.08.2026", h)
        self.assertNotIn("<a ", h)
        self.assertNotIn("<img", h)
        self.assertIn("nicht veröffentlicht", h)
        self.assertNotIn("alle Rechte vorbehalten", h)

    def test_foto_am_tag_des_datenbeginns_ohne_hinweis(self):
        h = s.fotos_html("121_Erprather Straße", "2026-08-12T10:05:00", self.F)
        self.assertNotIn("beginnt erst", h)
        self.assertEqual(s.fotos_html("anderer Ordner", None, self.F), "")

    def test_privates_foto_mit_eigener_freigabe(self):
        p = {"ordner": "Stationär_Villestraße/FR Norf", "datei": "foto-2026-12-13.jpg", "aufnahme": "2026-12-13", "herkunft": "privat",
             "veroeffentlicht": True, "urheber": "ein Bekannter", "rechte": "Mit Erlaubnis veröffentlicht.", "beschreibung": "Display an einer Laterne"}
        f = {"Stationär_Villestraße/FR Norf": [p, dict(self.F["121_Erprather Straße"][0], ordner="Stationär_Villestraße/FR Norf")]}
        h = s.fotos_html("Stationär_Villestraße/FR Norf", "2023-03-01T17:38:07", f, veroeffentlicht=False)
        self.assertIn("<h4>Weitere Fotos</h4>", h)
        self.assertIn("Stationär".replace("ä", "%C3%A4") + "_Villestra%C3%9Fe/FR%20Norf/foto-2026-12-13.jpg", h)
        self.assertIn("Foto vom 13.12.2026</a> (Urheber: ein Bekannter): Display an einer Laterne.", h)
        self.assertEqual(h.count("<a "), 1)  # das Foto der Verwaltung bleibt ohne Verweis
        self.assertIn("nicht veröffentlicht", h)

class Hilfen(unittest.TestCase):
    def test_bereinige(self):
        self.assertEqual(s.bereinige("07_2024_ Einsteinstraße"), "Einsteinstraße")
        self.assertEqual(s.bereinige("Stationär_Villestraße/FR GV"), "Stationär Villestraße / FR GV")
        self.assertEqual(s.bereinige("02_Föhrenstraße/2023_FR Fliederstraße"), "Föhrenstraße / FR Fliederstraße")

    def test_formate(self):
        self.assertEqual((s.ganz(1234567), s.dez(21.46), s.dez(88.5, 2), s.iso_de("2025-10-26")), ("1.234.567", "21,5", "88,50", "26.10.2025"))
        self.assertEqual(s.zeit_de("2025-10-26 08:38:52"), "26.10.2025 08:38")
        self.assertEqual(s.ganz(None), "–")

    def test_slugs_aller_standorte_sind_eindeutig(self):
        rels = set()
        for ordner, _, dateien in os.walk(HIER):
            if any(d.lower().endswith(".dsd") for d in dateien):
                rels.add(os.path.relpath(ordner, HIER).replace(os.sep, "/"))
        self.assertGreater(len(rels), 50)
        slugs = {dsd2csv.standort_slug(r) for r in rels}
        self.assertEqual(len(slugs), len(rels))
        self.assertTrue(all(re.fullmatch(r"[a-z0-9-]+", x) for x in slugs))


def vg_beispiel():
    """verhaltensgruppen.json (stadtgruppen.py) mit zwei Abschnitten der Einsteinstraße, einer Stadtgruppe und einer MS-Gruppe."""
    def gruppe(name, klasse, modus, anteil, effekte=None, ms=None, korr=None):
        prof = [0.0] * 46
        prof[modus // 2] = 1.0
        return {"name": name, "kennung": "m-x/" + name, "klasse": klasse, "anteil": anteil, "fahrzeuge": 1000, "modus_kmh": modus, "mittel_kmh": modus,
                "streuung_kmh": 3, "profil": prof, "stabil": 0.99, "belastbar": True, "tagesgang": [1.0] * 24, "effekte_gegen_haupt": effekte,
                **({"stadt": "S-R1", "ms": ms, "korrelation_stadt": korr} if klasse != "haupt" else {})}
    eff = {"regen_2": {"faktor": 40.0, "z": 9.0}, "nacht": {"faktor": 1.1, "z": 0.5}, "dichte_log": {"faktor": 0.3, "z": -6.0}}
    s_r1 = {"id": "S-R1", "klasse": "rauschen", "art": "sehr langsam", "anzeige": "Regen<phantome> (S-R1)", "deutung": "Regen<phantome>",
            "stufe": "tragfähig", "kriterien": "k", "belege": ["b <1>"], "gefunden": True, "gruppen": 6, "abschnitte": 6, "placebo_gruppen": 2,
            "standorte": [{"seite": "einsteinstrasse", "name": "Einsteinstraße"}], "modus_median_kmh": 7, "anteil_median": 0.1, "anteil_spanne": [0.05, 0.2],
            "vorlagen_geprueft": 3, "vorlagen_nachgewiesen": 1,
            "effekte": {"regen_2": {"faktor": 40.0, "von": 20.0, "bis": 80.0, "placebo": 0.8, "gesichert": True}}}
    s_f1 = {"id": "S-F1", "klasse": "schnell", "art": "schneller", "anzeige": "S-F1 (Hypothese: Freie Fahrt)", "gefunden": True, "gruppen": 5,
            "abschnitte": 5, "standorte": [], "effekte": {}, "anteil_median": 0.12, "anteil_spanne": [0.08, 0.2]}
    return {"klassen_namen": {"haupt": "Hauptgruppe", "rauschen": "sehr langsam <x>", "schnell": "schneller"}, "merkmale": {"regen_2": "Regen ab 2 mm"},
            "uebersicht": {"abschnitte": 12, "mit_modell": 10, "mit_mehreren_gruppen": 6, "placebo_mit_mehreren_gruppen": 3},
            "stadt": [s_r1, s_f1],
            "standorte": {"07-2024-einsteinstrasse": [{"id": "MS-07-2024-einsteinstrasse-R1", "klasse": "rauschen", "stadt": "S-R1",
                                                       "mitglieder": ["m-x/A1·1", "m-x/A2·1"], "messungen": 1, "abschnitte": 2, "modus_kmh": 9,
                                                       "anteil_median": 0.045, "korrelation_stadt": 0.81}]},
            "abschnitte": {"07_2024_ Einsteinstraße/_15.dsd": [
                {"nr": 1, "geprueft": True, "tage": 50, "fahrzeuge": 20000, "K": 2, "cv_gewinn": [0.0, 0.02],
                 "gruppen": [gruppe("A1·1", "rauschen", 8, 0.05, eff, "MS-07-2024-einsteinstrasse-R1", 0.62), gruppe("A1·2", "haupt", 30, 0.95)],
                 "stadtgruppen": [{"stadt": "S-F1", "klasse": "schnell", "stand": "nicht_nachweisbar", "gewinn": 0.0, "erwartet_anteil": 0.12,
                                   "erwartet_spanne": [0.08, 0.2]}]},
                {"nr": 2, "geprueft": True, "tage": 40, "fahrzeuge": 15000, "K": 2, "cv_gewinn": [0.0, 0.01],
                 "gruppen": [gruppe("A2·1", "rauschen", 8, 0.04, eff, "MS-07-2024-einsteinstrasse-R1", 0.7), gruppe("A2·2", "haupt", 32, 0.96)],
                 "stadtgruppen": [{"stadt": "S-F1", "klasse": "schnell", "stand": "nachgewiesen", "gewinn": 0.004, "anteil": 0.03,
                                   "erwartet_anteil": 0.12, "erwartet_spanne": [0.08, 0.2]}]},
                {"nr": 3, "geprueft": False, "grund": "zu <kurz>", "tage": 9, "fahrzeuge": 2000,
                 "stadtgruppen": [{"stadt": "S-R1", "klasse": "rauschen", "stand": "erwartet", "erwartet_anteil": 0.1, "erwartet_spanne": [0.05, 0.2]}]}]}}


class Verhaltensgruppen(unittest.TestCase):
    def test_reiter_gruppen(self):
        h = s.seite("07_2024_ Einsteinstraße", [zeile()], {"messungen": [{"datei": "_15.dsd", "geraet": {}, "verwaltung": []}]}, {}, vg=vg_beispiel())
        self.assertIn('id="r-gruppen"', h)
        self.assertIn("Abschnitt 2 (40 Tage mit Wetterdaten", h)
        self.assertIn("Regen&lt;phantome&gt; (S-R1)", h)  # tragfähige Deutung statt Name, maskiert
        self.assertIn("Regen ab 2 mm ×40,00", h)
        self.assertIn('assoziiert mit <a href="#MS-07-2024-einsteinstrasse-R1">', h)
        self.assertIn('korreliert mit <a href="../../verhaltensgruppen.html#S-R1">S-R1</a> (62&nbsp;%)', h)
        self.assertIn('<tr id="MS-07-2024-einsteinstrasse-R1">', h)  # MS-Gruppen einmal je Seite
        self.assertIn("A1·1, A2·1", h)
        self.assertIn("lokal nachgewiesen</strong>: Anteil 3,0&nbsp;%", h)
        self.assertIn("hier nicht nachweisbar", h)
        self.assertIn("das ist keine Messung", h)  # nur erwartet
        self.assertIn("zu &lt;kurz&gt;", h)
        self.assertEqual(h.count("Verhaltensgruppen sind Teile des Verkehrs"), 1)
        self.assertNotIn("Stadtweit</h3>", h)  # die Stadtgruppen stehen auf der Übersichtsseite
        ohne = s.seite("01_Anders", [zeile("01_Anders", "x.dsd")], {"messungen": []}, {}, vg=vg_beispiel())
        self.assertIn("kein Verhaltensmodell", ohne)
        self.assertIn("Keine Gruppe kehrt an diesem Standort", ohne)

    def test_forschungsstand_ist_im_labor_modus_versteckt(self):
        h = s.seite("07_2024_ Einsteinstraße", [zeile()], {"messungen": [{"datei": "_15.dsd", "geraet": {}, "verwaltung": []}]}, {}, vg=vg_beispiel())
        self.assertIn('<script src="../labor.js"></script>', h)
        self.assertIn('<details class="tiefer labor" id="r-gruppen"', h)
        self.assertEqual(h.count('class="tiefer labor"'), 1)
        sv = s.verhaltensgruppen_seite(vg_beispiel())
        self.assertIn(s.WETTER_QUELLE, sv)
        self.assertIn('<script src="labor.js"></script>', sv)
        self.assertIn('<div class="labor">', sv)
        self.assertIn('class="kein-labor"', sv)
        self.assertIn('name="robots" content="noindex"', sv)

    def test_namen_in_der_auswahl(self):
        namen = s.vg_namen(vg_beispiel(), "07_2024_ Einsteinstraße", "_15.dsd")
        self.assertEqual(sorted(namen), [1, 2])
        self.assertEqual(namen[1][0], "A1·1 · Regen<phantome> (S-R1) · Modus 8 km/h · 5 %")
        self.assertEqual(namen[1][1], "A1·2 · Hauptgruppe · Modus 30 km/h · 95 %")

    def test_uebersichtsseite(self):
        h = s.verhaltensgruppen_seite(vg_beispiel())
        self.assertIn('id="S-R1"', h)
        self.assertIn("Regen&lt;phantome&gt; (S-R1)", h)
        self.assertIn("b &lt;1&gt;", h)
        self.assertIn("in 6 von 10 Abschnitten", h.replace("\n", " "))
        self.assertIn('<a href="standorte/einsteinstrasse.html">Einsteinstraße</a>', h)
        self.assertIn("lokal nachgewiesen in 1", h)
        self.assertIn("×0,80", h)  # Placebo
        kurz = s.verhaltensgruppen_kurz(vg_beispiel())
        self.assertEqual(kurz[0], {"id": "S-R1", "anzeige": "Regen<phantome> (S-R1)", "stufe": "tragfähig", "standorte": 1, "gefunden": True})


class V85Farben(unittest.TestCase):
    def test_abstand_zum_limit(self):
        # Tempolimit 30, ohne Zuschlag (docs/stufen.md): höchstens am Limit grün, bis +3 gelb, bis +6 orange, bis +9 rot, ab +10 dunkelrot
        erwartet = {20: " v85-gruen", 30: " v85-gruen", 31: " v85-gelb", 33: " v85-gelb", 34: " v85-orange", 36: " v85-orange", 37: " v85-rot",
                    39: " v85-rot", 40: " v85-dunkelrot", 60: " v85-dunkelrot"}
        for v, k in erwartet.items():
            self.assertEqual(s.klasse_v85(v, 30), k, v)
        self.assertEqual(s.klasse_v85(None, 30), "")
        self.assertEqual(s.klasse_v85(50, None), "")  # ohne Tempolimit keine Färbung

    def test_einhaltung_hat_dieselbe_grenze(self):
        # V85 höchstens am Limit heißt: mindestens 85 % halten es ein
        self.assertEqual([s.klasse_quote(x) for x in (100, 85, 84.99, 50, 49.9, None)], [" ok", " ok", " mid", " mid", " bad", ""])

    def test_abstand_in_worten(self):
        self.assertEqual(s.abstand_text(34, 30), "4&nbsp;km/h über dem Limit")
        self.assertEqual(s.abstand_text(28, 30), "2&nbsp;km/h unter dem Limit")
        self.assertEqual(s.abstand_text(30, 30), "genau am Limit")
        self.assertEqual(s.abstand_text(34, None), "")

    def test_einstufung_der_verwaltung_ist_als_ihre_gekennzeichnet(self):
        h = s.verwaltung_karte({"bezeichnung": "X", "einstufung_verwaltung": "unkritisch", "v85_kmh": 34, "tempolimit_kmh": 30}, mit_abgleich=False)
        self.assertIn("Einstufung der Verwaltung: ", h)
        self.assertIn("34&nbsp;km/h, 4&nbsp;km/h über dem Limit", h)

    def test_kennwerttabelle_faerbt_den_v85(self):
        z = zeile()
        z["geschwindigkeit_kmh"] = dict(z["geschwindigkeit_kmh"], v85=41)
        z["teilzeitraeume"]["vormittag"]["geschwindigkeit_kmh"] = dict(z["teilzeitraeume"]["vormittag"]["geschwindigkeit_kmh"], v85=36)
        t = s.kennzahlen_tabelle(z)
        self.assertIn('<td class="num v85-dunkelrot">41</td>', t)
        self.assertIn('<td class="num v85-orange">36</td>', t)
        self.assertIn("ab +10 km/h dunkelrot", t)  # Legende

    def test_abschnitte_einzeln_stehen_mit_auswahl_im_noscript(self):
        a = {"nr": 1, "von": "2024-07-24", "bis": "2024-09-03", "tage": 30, "anzahl_fahrzeuge": 0}
        row = dict(zeile(), abschnitte={"geprueft": True, "liste": [a, dict(a, nr=2, von="2024-09-04", bis="2024-12-04")]})
        mit = s.analyse_teil(row, {"v": 1, "limit": 30, "tage": {"0|7": 1}, "z": {"0|7": [30, 5]}, "r": {}, "abschnitte": [
            {"nr": 1, "von": "2024-07-24", "bis": "2024-09-03"}, {"nr": 2, "von": "2024-09-04", "bis": "2024-12-04"}]}, "m-x")
        m = re.search(r"<noscript>((?:(?!</noscript>).)*Abschnitte einzeln.*?)</noscript>", mit, re.S)
        self.assertIsNotNone(m)
        self.assertNotIn("Mit JavaScript", mit)
        ohne = s.analyse_teil(row, None, "m-x")  # ohne Zellen keine Auswahl: die Blöcke stehen offen
        self.assertIn("Abschnitte einzeln", ohne)
        self.assertNotIn("<noscript>", ohne)


class AbschnitteUebersicht(unittest.TestCase):
    def test_eine_zeile_je_abschnitt_und_je_messung_ohne_bruch(self):
        z = zeile()
        k = {"mittel": 18.0, "maximal": 70, "v85": 25, "v95": 30, "v99": 38}
        h = {"einhaltungsquote_prozent": 91.0, "qualifizierte_einhaltungsquote_prozent": 50.0}

        def abschnitt(nr, von, bis, beginn):
            return {"nr": nr, "von": von, "bis": bis, "tage": 40, "anzahl_fahrzeuge": 3000, "beginn": beginn, "geschwindigkeit_kmh": k,
                    "einhaltung": h, "teilzeitraeume": {"nacht": {"anzahl_fahrzeuge": 10, "geschwindigkeit_kmh": k, "einhaltung": h}}}
        mit = dict(z, abschnitte={"geprueft": True, "liste": [abschnitt(1, "2024-07-24", "2024-09-01", {"art": "Beginn der Messung"}),
                                                              abschnitt(2, "2024-09-02", "2024-12-04", {"art": "Bruch", "wahrscheinlichkeit": 0.97})]})
        ohne = dict(zeile("01_Anders", "x.dsd"), abschnitte={"geprueft": True, "liste": []})
        nicht = dict(zeile("02_Kurz", "y.dsd"), abschnitte={"geprueft": False, "grund": "zu kurz"})
        ueb = {"07_2024_ Einsteinstraße/_15.dsd": {"seite": "standorte/einstein.html#m-x", "standort": "Einsteinstraße", "verwaltung": ["V <1>"]}}
        a = s.abschnitte_uebersicht({"standorte": [mit, ohne, nicht]}, ueb)
        self.assertEqual([(x["datei"], x["nr"], x["anzahl"]) for x in a], [("_15.dsd", 1, 2), ("_15.dsd", 2, 2), ("x.dsd", 1, 1), ("y.dsd", 1, 1)])
        self.assertEqual(a[1]["bruch"], 0.97)
        self.assertEqual(a[1]["seite"], "standorte/einstein.html#m-x/daten")
        self.assertEqual(a[1]["metriken"]["roh"]["quote"], 91.0)
        self.assertEqual(a[1]["metriken"]["nacht"]["n"], 10)
        self.assertEqual(a[2]["hinweis"], "kein Bruch erkannt")
        self.assertEqual(a[3]["hinweis"], "")  # nicht prüfbar: kein Hinweis auf „kein Bruch“
        self.assertEqual(a[2]["metriken"]["roh"]["n"], 1000)  # ohne Bruch: roh wie die Datei
        self.assertEqual(a[2]["tage"], 134)  # 24.07. bis 04.12.2024


class Einsatz(unittest.TestCase):
    def einsatz(self, m, status="abgeleitet"):
        bew = {"stufe": "umhaengen", "art": "luecke", "von": "2024-12-13T11:28:00", "bis": "2024-12-13T11:55:00", "z": 23.4,
               "tagesprobe": "2024-12-13T11:50:00", "fz_h": [40, 60]}
        teil = {"messung": m["id"], "abschnitt": 1, "von": "2024-09-04", "bis": "2024-12-04", "von_zeit": "2024-09-04T14:58:00",
                "bis_zeit": "2024-12-04T10:00:00", "herkunft": "eigen", "rekonstruiert": 0, "fahrzeuge": 900, "stufe": "sicher"}
        fremd = {"messung": "a-79-rosmarinstrasse-16", "abschnitt": 1, "von": "2024-12-04", "bis": "2024-12-13", "von_zeit": "2024-12-04T10:05:00",
                 "bis_zeit": "2024-12-13T11:28:00", "herkunft": "andere_messung", "rekonstruiert": 0, "fahrzeuge": 100, "stufe": "sicher"}
        return {"id": "e-07-2024-einsteinstrasse-15", "messung": m["id"], "seite": "einsteinstrasse", "name": "Einsteinstraße", "fahrtrichtung": "",
                "geraet": "G", "limit": 30, "status": status, "von": "2024-09-04", "bis": "2024-12-13", "von_zeit": "2024-09-04T14:58:00",
                "bis_zeit": "2024-12-13T11:28:00", "beginn": {"art": "bewegung", "bewegung": dict(bew, von="2024-09-04T14:18:00", bis="2024-09-04T14:58:00")},
                "ende": {"art": "bewegung", "bewegung": bew},
                "abschnitte": [{"nr": 1, "von": "2024-09-04T14:58:00", "bis": "2024-12-13T11:28:00", "aufenthalt": 8, "grenze_davor": {"art": "bewegung", "bewegung": bew},
                                "sicher": True, "abstand": 6.2, "belege": ["92 % der Tage in der Datei"]}],
                "teile": [teil, fremd], "abgegeben": [{"von": "2024-07-24T10:00:00", "bis": "2024-09-04T14:18:00", "fahrzeuge": 500, "an": "e-76-daimlerstrasse",
                                                       "sicher": True}],
                "nicht_beruecksichtigt": [], "ausgenommene_tage": [], "rekonstruiert": 0,
                "kennzahlen": {"bereinigt": {"anzahl_fahrzeuge": 1000, "geschwindigkeit_kmh": zeile()["geschwindigkeit_kmh"]}, "teilzeitraeume": {}}}

    def index(self, m, ein):
        return {m["id"]: {"slug": "einsteinstrasse", "name": "Einsteinstraße", "datei": "_15.dsd", "einsatz": ein["id"]},
                "a-76-daimlerstrasse": {"slug": "daimlerstrasse", "name": "Daimlerstraße", "datei": "x.dsd", "einsatz": "e-76-daimlerstrasse"},
                "a-79-rosmarinstrasse-16": {"slug": "rosmarinstrasse", "name": "Rosmarinstraße", "datei": "_16.dsd", "einsatz": None}}

    def test_einsatz_und_messung_waehlbar(self):
        """Ein zusammengesetzter Einsatz steht vor seiner Messung; die Messung nennt, welche Daten zu einem anderen Einsatz gehören."""
        rel = "07_2024_ Einsteinstraße"
        m = s.messung_eintrag(rel, zeile(), {"standorte": {rel: {"messungen": []}}}, {}, {})
        ein = self.einsatz(m)
        m["einsatz_info"], m["einsatz_eintrag"] = ein, s.einsatz_eintrag(ein, m, {})
        h = voll([m], index=self.index(m, ein))
        self.assertIn('<optgroup label="Ausgelesene Dateien">', h)
        self.assertLess(h.index("data-messwahl"), h.index("Für Fachleute"))  # Dateien und Zeiträume der Verwaltung erst im Aufklapper
        self.assertLess(h.index("Für Fachleute"), h.index("data-fachwahl"))
        self.assertLess(h.index('value="e-07-2024-einsteinstrasse-15"'), h.index(f'value="{m["id"]}"'))  # eigene Auswertung zuerst
        self.assertIn("mit Daten aus anderen Auslesungen desselben Geräts (abgeleitet, nicht bestätigt)", h)
        self.assertIn("Enthält Daten eines anderen Standorts", h)  # Hinweis an der Auslesung
        self.assertIn('href="../daimlerstrasse.html#e-76-daimlerstrasse"', h)
        self.assertIn("Umhängen (Transportlücke) 13.12.2024 11:28–11:55, Änderung z = 23,4, Wechsel im Tagesverlauf um 11:50", h)
        self.assertIn('href="../rosmarinstrasse.html#a-79-rosmarinstrasse-16"', h)
        self.assertIn("92 % der Tage in der Datei", h)
        # Vergleich mit der Verwaltung nur an einer staedtischen Auswertung: ohne sie gibt es den Reiter nicht
        self.assertIn('<option value="e-07-2024-einsteinstrasse-15" selected>', h)
        self.assertNotIn("Vergleich mit den Daten", h)
        self.assertNotIn('id="r-taktung"', h)

    def test_einschwingen_je_abschnitt(self):
        """Reiter Einschwingen: am Einsatz Urteil, Art der Änderung und Diagramm; an der Messung nur der Verweis auf den Einsatz."""
        rel = "07_2024_ Einsteinstraße"
        m = s.messung_eintrag(rel, zeile(), {"standorte": {rel: {"messungen": []}}}, {}, {})
        ein = self.einsatz(m)
        schritte = [{"von_tag": i, "bis_tag": i + 1, "von": f"2024-09-{5 + i:02d}T15:00:00", "bis": f"2024-09-{6 + i:02d}T15:00:00", "abdeckung": 1.0,
                     "mittel": 30 + 4 * 0.7 ** i, "v85": 36 + 4 * 0.7 ** i, "v95": 40 + 4 * 0.7 ** i, "fahrzeuge": 1200} for i in range(24)]
        stand = {"stand": 30.0, "schwankung": 0.3, "erster": 34.0, "abweichung_erster": 4.0, "tau": 3, "a": 4.0, "dbic": 40.0, "belegt": True}
        ein["abschnitte"][0]["einschwingen"] = {"beginn": "2024-09-04T15:00:00", "schritt_tage": 1, "fahrzeuge_je_tag": 1200, "schritte": schritte,
                                                "tagtyp_versatz": {"werktag": -0.2}, "urteil": "einschwingen", "stabil_tage": 9, "zeit_genau": True,
                                                "mittel": stand, "v85": dict(stand, stand=36.0), "v95": dict(stand, stand=40.0)}
        ein["abschnitte"][0]["grenze_davor"]["aenderung"] = {"klasse": "standortwechsel"}
        m["einsatz_info"], m["einsatz_eintrag"] = ein, s.einsatz_eintrag(ein, m, {})
        h = voll([m], index=self.index(m, ein))
        self.assertIn('id="r-einschwingen"', h)
        self.assertIn("<strong>Das Tempo hat sich nach dem Beginn noch verändert.</strong> Zu Beginn fuhren die Fahrzeuge im Mittel etwa 4,0&nbsp;km/h schneller als später.", h)
        self.assertIn("Standortwechsel (Montage: das Gerät kam von einem anderen Ort)", h)
        self.assertEqual(h.count('class="es-linie es-mittel"'), 1)
        self.assertIn("stabil nach ~9 Tagen", h)
        self.assertIn('data-eintrag="e-07-2024-einsteinstrasse-15"', h.split('id="r-einschwingen"')[1].split("</details>")[0])
        self.assertNotIn(f'data-eintrag="{m["id"]}"', h.split('id="r-einschwingen"')[1].split("</details>")[0])  # nur je eigener Auswertung

    def test_defekte_messung_nur_als_einsatz(self):
        """Eine Messung, die die Verwaltung selbst „defekt“ nennt, steht nur als Einsatz da, mit Hinweis."""
        rel = "07_2024_ Einsteinstraße"
        m = s.messung_eintrag(rel, zeile(), {"standorte": {rel: {"messungen": []}}}, {}, {})
        ein = self.einsatz(m, "identisch")
        m["einsatz_info"], m["einsatz_eintrag"], m["ausblenden"] = ein, s.einsatz_eintrag(ein, m, {}), "2023_07_X_defekt.pdf"
        h = voll([m], index=self.index(m, ein))
        self.assertIn("bezeichnet die Verwaltung selbst als fehlerhaft", h)
        self.assertIn('data-ansicht="e-07-2024-einsteinstrasse-15"', h)
        self.assertNotIn(f'data-eintrag="{m["id"]}"', h)
        self.assertNotIn(f'data-ansicht="{m["id"]}"', h)
        self.assertNotIn("Vergleich mit den Daten", h)
        a = s.abschnitte_uebersicht({"standorte": [zeile()]}, {"07_2024_ Einsteinstraße/_15.dsd": {"seite": "x", "defekt": "d.pdf"}})
        self.assertEqual(a, [])


class Seite(unittest.TestCase):
    def test_reiter_und_abschnittsauswahl(self):
        z = zeile()
        daten = {"v": 1, "limit": 30, "tage": {"0|7": 1}, "z": {"0|7": [30, 5]}, "r": {},
                 "abschnitte": [{"nr": 1, "von": "2024-07-24", "bis": "2024-09-03", "tage": {}, "z": {}, "r": {}},
                                {"nr": 2, "von": "2024-09-04", "bis": "2024-12-04", "tage": {}, "z": {}, "r": {}}]}
        h = s.seite("07_2024_ Einsteinstraße", [z], {"messungen": [{"datei": "_15.dsd", "geraet": {}, "verwaltung": []}]}, {}, {"_15.dsd": daten})
        self.assertIn('data-feld="abschnitt"', h)
        self.assertIn("Abschnitt 2 (04.09.2024 bis 04.12.2024)", h)
        self.assertLess(h.index('data-feld="abschnitt"'), h.index('class="filter-ergebnis"'))
        self.assertIn('<div class="messwahl" hidden>', h)  # nur eine Messung: keine sichtbare Auswahl

    def html(self, eintraege=None, rows=None, stadt=False):
        meta = {"messungen": [{"datei": "_15.dsd", "geraet": {"konfiguration": "ABC 123", "erfassung_ab_kmh": 9},
                               "verwaltung": eintraege or []}]}
        uhr = {"07_2024_ Einsteinstraße/_15.dsd": {"abschnitte": [
            {"start": "2024-07-24 09:48:27", "ende": "2024-12-04 10:38:55", "fahrzeuge": 5000, "urteil": "plausibel", "begruendung": ["x <i>y</i>"]},
            {"start": "2024-12-05 00:00:00", "ende": "2024-12-05 01:00:00", "fahrzeuge": 10, "urteil": "unbrauchbar", "begruendung": []}]}}
        if not stadt:
            return s.seite("07_2024_ Einsteinstraße", rows or [zeile()], meta, uhr)
        return stadt_seite(rows[0] if rows else zeile(), meta, uhr)

    def test_einschaetzung_und_massnahmen_stehen_im_wortlaut_auf_der_seite(self):
        h = self.html([eintrag()])
        self.assertIn('id="r-verwaltung"', h)
        self.assertIn("völlig unkritisch", h)
        self.assertIn("Verkehrslenkende Maßnahmen sind nicht erforderlich.", h)
        self.assertIn("Einsteinstraße, FR Hertzstraße (beidseitige Messung)", h)
        self.assertIn("69/338/2025", h)
        self.assertIn("https://ris-neuss.itk-rheinland.de/x?id=1&amp;type=do", h)  # Link maskiert

    def test_staedtische_auswertung(self):
        """Eintrag der staedtischen Auswertung: eigene Gruppe in der Auswahl, Herkunft des Zeitraums, Vergleich nur dort."""
        h = self.html([eintrag(zeitraum=["2024-07-24", "2024-12-04"])], stadt=True)
        self.assertIn('<optgroup label="Zeiträume der Verwaltung">', h)
        self.assertIn("Zeitraum laut Mitteilung der Verwaltung", h)
        self.assertIn("Software der Verwaltung rechnet in Gerätezeit ohne Sommerzeit", h)
        self.assertIn('<option value="s-07-2024-einsteinstrasse-15">', h)
        self.assertIn('<option value="a-07-2024-einsteinstrasse-15" selected>', h)
        self.assertIn("<h3>Vergleich mit den Daten</h3>", h)  # an der städtischen Auswertung
        self.assertIn("<h3>Vergleich mit den Daten: 24.07.2024 bis 04.12.2024</h3>", h)  # an ihrer Auslesung, mit dem Zeitraum der Verwaltung
        self.assertIn("<h3>Städtische Auswertungen</h3>", h)  # Tabelle im Reiter Allgemein

    def test_ohne_verwaltung_steht_ein_hinweis_da(self):
        h = self.html([])
        self.assertIn("keine Einschätzung veröffentlicht", h)
        self.assertIn("Ohne Mitteilung gibt es keine städtische Auswertung", h)
        self.assertNotIn("Vergleich mit den Daten", h)  # ohne staedtische Auswertung kein Vergleich

    def test_daten_werden_maskiert(self):
        h = self.html([eintrag(bezeichnung='<script>alert(1)</script>', stellungnahme_verwaltung=["a <b>b</b> & c."])])
        self.assertNotIn("<script>alert", h)
        self.assertNotIn("<b>b</b>", h)
        self.assertNotIn("<i>y</i>", h)
        self.assertNotIn("<b>fett</b>", h)
        self.assertIn("&lt;script&gt;", h)

    def test_kennzahlen_tabelle_und_farben(self):
        h = self.html([eintrag()])
        self.assertIn("Schulweg (Mo–Fr, 7–8 Uhr)", h)
        self.assertIn("keine Fahrzeuge", h)  # Nachts ohne Daten
        self.assertIn('class="num bad">40,00&nbsp;%', h)  # Quote unter 50 %
        self.assertIn('class="num ok">88,50&nbsp;%', h)  # ab 85 % grün
        self.assertIn("1.000", h)

    def test_abgleich_und_zuordnung(self):
        h = self.html([eintrag()], stadt=True)
        self.assertIn("Vergleich mit den Daten", h)
        self.assertIn("430 (kommend) + 423 (gehend)", h)
        self.assertIn("Diese Auswertung", h)
        self.assertIn("nur über Straßenname und Sitzungsdatum", h)

    def test_aufprall_laerm_und_naechte(self):
        h = self.html([])
        self.assertIn("nicht mit ihrem Anteil am Verkehr", h)
        self.assertIn("Anhaltestrecke 27,7 m", h)
        self.assertIn('<td class="num">33,6</td>', h)  # Ø Aufprall der Fahrzeuge, die auftreffen
        self.assertIn('<td class="num">69,2</td>', h)  # Aufprall am schnellsten Prozent
        self.assertIn('<td class="num">4,8</td><td class="num">2,5</td></tr>', h)  # über Limit und über Limit plus Toleranz je Stunde
        self.assertIn('<td class="num">1,07</td><td class="num">9,0</td><td class="num">2,2</td>', h)  # Modell: je Stunde
        self.assertLess(h.index("Zu schnelle Fahrzeuge je Stunde"), h.index("Was höheres Tempo bei einem Unfall bedeutet"))
        self.assertNotIn("Risikoindex", h)  # Anteile und Mittelwerte ueber alle Fahrzeuge gibt es nicht mehr
        self.assertNotIn("Mittelungspegel</th>", h)
        self.assertIn('<td class="num">0,8</td><td class="num">0,1</td>', h)  # lautere Vorbeifahrten je Stunde
        self.assertNotIn("die auftreffen, je", h)  # gleich der Zahl der Fahrzeuge ueber dem Limit, daher keine eigene Spalte
        self.assertIn("So rechnet das Modell", h)
        self.assertIn("Bei Tempolimit 30&nbsp;km/h", h)  # Umrechnungstabelle fuer das Limit der Datei
        self.assertIn("Lärm (grobe Schätzung)", h)
        self.assertIn("Spitzenpegel", h)
        self.assertIn("Ereignisse pro Nacht", h)
        self.assertIn("In 71 von 154 Nächten (46&nbsp;%) fuhr mindestens ein Fahrzeug mit 100&nbsp;km/h oder mehr", h)

    def test_zusaetzliche_mindestgeschwindigkeit_steht_auf_der_seite(self):
        row = zeile()
        row["auswertung_ab_kmh"], row["fahrzeuge_unter_auswertung_ab"] = 5, 1234
        h = self.html([], rows=[row])
        self.assertIn("Ausgewertet ab", h)
        self.assertIn("5&nbsp;km/h (1.234 langsamere Fahrzeuge in der Datei sind nicht berücksichtigt)", h)
        self.assertNotIn("Ausgewertet ab", self.html([]))  # ohne Angabe keine Zeile

    def rauschzeile(self, **kw):
        row = zeile()
        row["fahrzeuge_in_datei"] = 1200
        row["rauschen"] = {"geprueft": True, "belegt": True, "abgezogen_fahrzeuge": 200, "anteil_prozent": 16.7, "mittel_kmh": 4.9,
                           "obergrenze_kmh": 9, "stabil": True,
                           "spektrum": {"ab_kmh": 3, "rausch": [2040, 1590, 970, 590], "alle": [3130, 2270, 1610, 980]}, **kw}
        return row

    def test_regenanteil_mit_quellenvermerk(self):
        zl = self.rauschzeile()
        zl["rauschen"]["regen"] = {"belegt": True, "regenstunden": 240, "zusatz_je_regenstunde": 12.4, "obergrenze_kmh": 11,
                                   "abgezogen_fahrzeuge": 2976, "stabil": True}
        h = s.rauschen_abschnitt(zl)
        self.assertIn("Bei Regen kommen weitere langsame Datensätze hinzu", h)
        self.assertIn("In den 240 Regenstunden", h)
        self.assertIn("im Mittel 12,4 je Stunde", h)
        self.assertIn("unter 11&nbsp;km/h", h)
        self.assertIn("2.976 Fahrzeuge", h)
        self.assertIn("Quelle: Deutscher Wetterdienst", h)  # Quellenvermerk des DWD (CC BY 4.0) an der Information
        self.assertIn("Die Verkehrsmenge in Regenstunden bleibt unsicher", h)
        zl["rauschen"]["regen"] = {"belegt": False, "regenstunden": 5, "grund": "weniger als 12 Regenstunden in der Datei"}
        h = s.rauschen_abschnitt(zl)
        self.assertIn("Ein Regenanteil ist nicht belegt (weniger als 12 Regenstunden in der Datei)", h)
        self.assertIn("Quelle: Deutscher Wetterdienst", h)
        zl["rauschen"]["regen"] = {"belegt": False, "regenstunden": 0, "grund": "x"}  # kein Regen in der Messung: nichts sagen
        self.assertNotIn("Regenanteil", s.rauschen_abschnitt(zl))
        self.assertNotIn("Regenanteil", s.rauschen_abschnitt(self.rauschzeile()))  # ohne Wetterdaten

    def test_rauschboden_belegt_mit_bild(self):
        h = self.html([], rows=[self.rauschzeile()])
        self.assertIn("Rauschboden (verkehrsunabhängige Messwerte)", h)
        self.assertIn("Bei 16,7&nbsp;% der Messwerte dieser Datei (200 Fahrzeuge)", h)
        self.assertIn("im Mittel bei 4,9&nbsp;km/h, 95&nbsp;% davon unter 9&nbsp;km/h", h)
        self.assertIn("herausgerechnet", h)
        self.assertIn('class="rausch-rot"', h)  # roter Teil im Bild
        self.assertEqual(h.count('class="rausch-alle"'), 4)  # eine graue Saeule je km/h
        self.assertIn("Fahrzeuge in der Datei</dt><dd>1.200", h)
        self.assertNotIn("Ausgewertet ab", h)  # keine Mindestgeschwindigkeit mehr

    def test_rauschbild_nur_im_noscript_wenn_die_auswahl_den_rauschboden_zeigt(self):
        zl = self.rauschzeile()
        offen = s.rauschen_abschnitt(zl)
        self.assertIn("<svg", offen)
        self.assertNotIn("<noscript>", offen)
        mit = s.rauschen_abschnitt(zl, mit_filter=True)
        m = re.search(r"<noscript>(.*?)</noscript>", mit, re.S)
        self.assertEqual(m.group(1).count("<svg"), 1)
        self.assertNotIn("<svg", mit.replace(m.group(0), ""))
        self.assertIn("Bei 16,7&nbsp;% der Messwerte", mit.replace(m.group(0), ""))  # der Text bleibt sichtbar

    def test_rauschboden_nicht_belegt_oder_nicht_nachweisbar_oder_nicht_geprueft(self):
        h = s.rauschen_abschnitt(self.rauschzeile(belegt=False, grund="Anteil in den Haelften nicht stabil"))
        self.assertIn("nicht belegt", h)
        self.assertIn("Es wurde nichts herausgerechnet", h)
        h = s.rauschen_abschnitt({"rauschen": {"geprueft": True, "belegt": False, "grund": "kein verkehrsunabhaengiger Rauschboden nachweisbar",
                                               "anteil_prozent": 0.0}})
        self.assertIn("nicht nachweisen", h)
        self.assertNotIn("<svg", h)
        h = s.rauschen_abschnitt({"rauschen": {"geprueft": False, "grund": "weniger als 3000 Fahrzeuge"}})
        self.assertIn("Nicht geprüft: weniger als 3000 Fahrzeuge", h)
        self.assertEqual(s.rauschen_abschnitt(zeile()), "")  # Altdaten ohne Block

    def test_hinweis_zu_fehlern_steht_im_fuss_jeder_seite(self):
        h = self.html([])
        self.assertEqual(h.count("Fehler in der Auswertung"), h.count("<!doctype html>"))
        self.assertIn("Schätzungen, kein Gutachten", re.sub(r"\s+", " ", h))  # am Abschnitt „Gefährdung und Lärm“, nicht im Fuß

    def test_widersprueche_stehen_auf_der_seite(self):
        e = eintrag(tempolimit_widerspruch={"dsd_kmh": 10, "mitteilung_kmh": 30, "verwendet_kmh": 30, "grund": "g"})
        e["abgleich_dsd"]["ausserhalb_des_erfassungszeitraums"] = {
            "davor": {"fahrzeuge": 19198, "v85_kmh": 32, "mittel_kmh": 20.6, "von": "2023-07-19", "bis": "2023-09-12"}}
        meta = {"messungen": [{"datei": "_15.dsd", "geraet": {}, "verwaltung": [e],
                               "doppelte_daten": [{"datei": "48_Lanzerather Dorfstraße/_7.dsd", "anteil_dieser_datei_prozent": 100.0}]}]}
        row = zeile()
        row["tempolimit_quelle"], row["tempolimit_dsd_kmh"] = "mitteilung_verwaltung", 10
        h = stadt_seite(row, meta, {})
        self.assertIn("Widersprüche zwischen Datei und Mitteilung", h)
        self.assertIn("Die Mitteilung nennt 30&nbsp;km/h, die Anzeige-Schwelle in der DSD-Konfiguration steht auf 10&nbsp;km/h", h)
        self.assertIn("Für die Einhaltungsquoten gilt 30&nbsp;km/h", h)
        self.assertIn("laut Mitteilung der Verwaltung; DSD-Konfiguration 10 km/h", h)
        self.assertIn("19.198 Fahrzeuge davor dem Erfassungszeitraum", h)
        self.assertIn("Diese Datei enthält dieselben Fahrzeugdaten wie 48_Lanzerather Dorfstraße/_7.dsd", h)
        self.assertIn("etwa so viel wie eine Richtung", h)  # 430 + 423 gegenueber 522 je Tag

    def test_ohne_widerspruch_kein_hinweisblock(self):
        h = self.html([eintrag(abgleich_dsd={"fahrzeuge_je_tag": 840, "v85_kmh": 31, "mittel_kmh": 25,
                                             "abweichung_dsd_minus_verwaltung": {}})])
        self.assertNotIn("Widersprüche zwischen Datei", h)
    def test_kurze_abschnitte_werden_zusammengefasst(self):
        h = self.html([])
        self.assertIn("1 weitere kurze Abschnitte", h)

    def test_uhr_urteil_kommt_aus_den_belegen_nicht_aus_der_nutzbarkeit(self):
        row = zeile()  # Zeitstempel zu 100 % nutzbar
        abschnitt = {"start": "2024-04-25 18:14:59", "ende": "2024-07-24 06:43:18", "fahrzeuge": 47453, "urteil": "eingeschraenkt",
                     "art": "widerspruch", "begruendung": ["tagesgang: um +90 Minuten verschoben"]}
        h = s.uhr_abschnitt(row, [abschnitt], "x")
        self.assertIn("Uhr eingeschränkt", h)
        self.assertNotIn("Uhr plausibel", h)  # frueher stand hier trotz Widerspruch "plausibel"
        self.assertIn("<strong>nutzbar</strong> (100,0&nbsp;% der Fahrzeuge", h)
        self.assertIn("sagt nicht, dass die Uhrzeit stimmt", h)
        self.assertIn("Widerspruch in den Belegen", h)
        plausibel = dict(abschnitt, urteil="plausibel", art=None)
        self.assertIn("Uhr plausibel", s.uhr_abschnitt(row, [plausibel], "x"))

    def test_uhr_ohne_belege_und_teilweise_nutzbar(self):
        row = zeile()
        row["uhr"] = {"nutzbarkeit": "teilweise_nutzbar", "fahrzeuge_mit_nutzbarer_zeit_prozent": 62.5}
        h = s.uhr_abschnitt(row, [], "x")
        self.assertIn("keine Prüfung der Uhr anhand von Belegen", h)
        self.assertNotIn('class="badge', h)
        self.assertIn("<strong>teilweise nutzbar</strong> (62,5&nbsp;%", h)

    def test_leere_datei(self):
        h = self.html([], rows=[zeile(n=0)])
        self.assertIn("keine Fahrzeugdaten", h)

    def test_abschnitte_mit_begruendung_wahrscheinlichkeit_und_gleichzeitigen_bruechen(self):
        def abschnitt(nr, von, bis, beginn):
            z = zeile()
            return {"nr": nr, "von": von, "bis": bis, "tage": 30, "anzahl_fahrzeuge": 5000, "beginn": beginn,
                    "geschwindigkeit_kmh": z["geschwindigkeit_kmh"], "einhaltung": z["einhaltung"], "teilzeitraeume": z["teilzeitraeume"],
                    "tempolimit_kmh": 30}
        bruch = {"art": "Bruch", "datum": "2025-04-14", "vorher_bis": "2025-04-13", "wahrscheinlichkeit": 0.9995, "luecke_tage": 0,
                 "unterschied_der_verteilungen": 0.4, "begruendung": ["Die Verteilung unterscheidet sich <um> 40 %."]}
        row = dict(zeile(), abschnitte={"geprueft": True, "tage": 60, "anzahl": 2, "brueche": 1, "ausschlaege": [{"von": "2025-03-01", "bis": "2025-03-05"}],
                                        "liste": [abschnitt(1, "2025-03-01", "2025-04-13", {"art": "Beginn der Messung"}),
                                                  abschnitt(2, "2025-04-14", "2025-05-30", bruch)]})
        meta = {"messungen": [{"datei": "_15.dsd", "geraet": {}, "verwaltung": [eintrag(zeitraum=["2025-04-15", "2025-06-30"], bezeichnung="Test")]}]}
        gleich = {("andere Strasse", "x.dsd"): ["2025-04-15"], ("07_2024_ Einsteinstraße", "_15.dsd"): ["2025-04-14"]}
        h = s.seite("07_2024_ Einsteinstraße", [row], meta, {}, None, None, gleich)
        self.assertIn("Abschnitte der Auslesung", h)
        self.assertIn("Abschnitt 2: 14.04.2025 bis 30.05.2025", h)
        self.assertIn("Bruch vor Abschnitt 2 am 14.04.2025", h)
        self.assertIn("über 99,9&nbsp;%", h)
        self.assertIn("Die Verteilung unterscheidet sich &lt;um&gt; 40 %.", h)
        self.assertIn("Erfassungszeitraum 15.04.2025 bis 30.06.2025", h)
        self.assertIn("von 1 anderen Standorten", h)  # nur der andere Standort zaehlt
        self.assertIn("Kurze Ausschläge", h)
        self.assertNotIn("Gruppen in der Verteilung", h)  # die Formgruppen stehen nur noch in der YAML
        self.assertIn('data-abschnitt="2"', h)  # Gefährdung und Lärm je Abschnitt
        ohne = s.seite("07_2024_ Einsteinstraße", [zeile()], {"messungen": [{"datei": "_15.dsd", "geraet": {}, "verwaltung": []}]}, {})
        self.assertNotIn("Abschnitt 2:", ohne)
        kein = dict(zeile(), abschnitte={"geprueft": True, "tage": 60, "anzahl": 1, "brueche": 0, "liste": [], "ausschlaege": []})
        self.assertIn("kein Bruch erkannt", s.seite("07_2024_ Einsteinstraße", [kein], meta, {}))

    def test_geschaetzte_lage_mit_skizze_und_belegen(self):
        import standorte
        verz = standorte.Verzeichnis([standorte.Adresse("1", "Einsteinstraße", i, "", 1000.0 + (i % 2) * 20, 2000.0 + 10 * i) for i in range(1, 30)])
        st = {"breite": 51.2, "laenge": 6.69, "utm32_ost": 1010, "utm32_nord": 2150, "unsicherheit_m": 90, "methode": "strasse",
              "sicherheit": "manuell korrigiert", "strasse": "Einsteinstraße", "beschreibung": "Mitte <der> Straße",
              "mehrdeutig": "Straße besteht aus getrennten Abschnitten",
              "fahrtrichtung": {"ziel": "Hertzstraße", "peilung_grad": 197, "unsicherheit_grad": 26},
              "belege": [{"art": "strasse", "text": "Einsteinstraße", "stufe": "benannt", "quelle": {"typ": "ordnername"}, "ort": "x",
                          "radius_m": 90, "abstand_zum_ergebnis_m": 0, "verwendet": True, "widerspricht": False},
                         {"art": "adresse", "text": "Nr. 3", "stufe": "vorschlag", "ort": "y", "radius_m": 30, "abstand_zum_ergebnis_m": 400,
                          "quelle": {"typ": "ris", "vorlage": "69/1/2024", "sitzung": "2024-06-26", "dokument": "https://ris-neuss.itk-rheinland.de/x?id=2&type=do"},
                          "verwendet": False, "widerspricht": True}]}
        meta = {"standort": st, "messungen": [{"datei": "_15.dsd", "geraet": {}, "verwaltung": []}]}
        h = s.seite("07_2024_ Einsteinstraße", [zeile()], meta, {}, None, verz)
        self.assertIn("Geschätzte Lage", h)
        self.assertIn("±90 m", h)
        self.assertIn("manuell korrigiert", h)
        self.assertIn("data-lagekarte", h)
        self.assertIn("ort-kreis", h)
        self.assertIn("rotate(197)", h)  # Pfeil der Fahrtrichtung
        self.assertEqual(h.count('class="haeuser eigene"'), 1)
        self.assertIn(">29</text>", h)  # Hausnummern der eigenen Straße
        self.assertIn("Kompassrichtung etwa 197°", h)
        self.assertIn("widerspricht", h)
        self.assertIn("Mitte &lt;der&gt; Straße", h)
        self.assertIn("openstreetmap.org/?mlat=51.2&amp;mlon=6.69", h)
        ohne = s.seite("07_2024_ Einsteinstraße", [zeile()], meta, {}, None, None)
        self.assertIn("data-lagekarte", ohne)  # die Karte braucht das Adressverzeichnis nicht, nur die Häuser fehlen
        self.assertNotIn('class="haeuser', ohne)
        self.assertIn("Geschätzte Lage", ohne)
        for url in re.findall(r'(?:href|src)="(https?://[^"]+)"', h):
            self.assertRegex(url, r"^https://(neuss\.verkehrsmessungen\.de/|www\.dwd\.de/|github\.com/Khazuar|ris-neuss\.itk-rheinland\.de|creativecommons\.org|www\.openstreetmap\.org)")

    def test_keine_externen_adressen_ausser_github_und_ris(self):
        h = self.html([eintrag()])
        for url in re.findall(r'(?:href|src)="(https?://[^"]+)"', h):
            self.assertRegex(url, r"^https://(neuss\.verkehrsmessungen\.de/|www\.dwd\.de/|github\.com/Khazuar|ris-neuss\.itk-rheinland\.de|creativecommons\.org)")


def hist(n, mitte=25, streuung=6):
    """Glockenfoermige Zaehlliste von 0 bis 80 km/h mit n Fahrzeugen (ganzzahlig)."""
    gew = [2.718281828 ** (-((v - mitte) / streuung) ** 2 / 2) for v in range(0, 81)]
    anzahl = [int(round(n * g / sum(gew))) for g in gew]
    return {"ab_kmh": 0, "anzahl": anzahl}


class Histogramme(unittest.TestCase):
    def test_klassenbreite_waechst_mit_kleinerem_n(self):
        breiten = [s.klassenbreite(**{"anzahl": h["anzahl"], "ab": 0}) for h in (hist(200000), hist(20000), hist(2000), hist(300), hist(60))]
        self.assertEqual(breiten[0], 1)
        self.assertEqual(breiten[1], 1)
        self.assertEqual(breiten, sorted(breiten))
        self.assertGreaterEqual(breiten[-1], 3)
        self.assertLessEqual(max(breiten), s.HIST_BREITE_MAX)

    def test_klassen_beginnen_bei_limit_plus_eins(self):
        h = hist(5000)
        for breite in (1, 2, 3, 5):
            kl = s.hist_klassen(h["anzahl"], 0, breite, 30, 0, 60)
            starts = [a for a, _, _ in kl]
            self.assertIn(31, starts)
            self.assertTrue(all(b - a == breite - 1 for a, b, _ in kl))
            self.assertTrue(all(not (a <= 30 < b) for a, b, _ in kl))  # keine Klasse ueber dem Limit
            self.assertEqual(sum(c for _, _, c in kl), sum(h["anzahl"][:61]))  # nichts geht verloren

    def test_svg_enthaelt_saeulen_limit_und_v85(self):
        svg, text = s.hist_svg([("alle", "", hist(20000))], 30, 33)
        self.assertGreater(svg.count("<rect"), 30)  # eine Saeule je km/h mit Fahrzeugen
        self.assertIn("hist-ueber", svg)
        self.assertIn("hist-ok", svg)
        self.assertIn("Limit 30", svg)
        self.assertIn("V85 33", svg)
        self.assertIn("Klassenbreite 1&nbsp;km/h (Auflösung der Geräte)", text)
        self.assertNotIn("xmlns", svg)  # Inline-SVG braucht keinen Namensraum, und keine fremde Adresse

    def test_wenige_fahrzeuge_werden_zusammengefasst_und_erklaert(self):
        svg, text = s.hist_svg([("alle", "", hist(120))], 30, 33)
        self.assertNotIn("Auflösung der Geräte", text)
        self.assertIn("zusammengefasst, weil nur 120 Fahrzeuge vorliegen", text)

    def test_ausreisser_werden_abgeschnitten_aber_genannt(self):
        h = hist(10000)
        h["anzahl"] += [0] * 150 + [1]  # ein Fahrzeug mit 231 km/h
        svg, text = s.hist_svg([("alle", "", h)], 30, 30)
        self.assertIn("1 Fahrzeug über", text)
        self.assertIn("schnellstes: 231", text)

    def test_abschnitt_auf_der_seite(self):
        row = zeile()
        row["histogramm"] = hist(5000)
        for k, n in (("vormittag", 2000), ("nachmittag", 2000), ("abend", 500)):
            row["teilzeitraeume"][k]["histogramm"] = hist(n)
        row["teilzeitraeume"]["nacht"]["histogramm"] = hist(400, 30)
        a = s.histogramm_abschnitt(row)
        self.assertIn("Verteilung der Geschwindigkeiten", a)
        self.assertNotIn("Tag und Nacht im Vergleich", a)  # Tag gegen Nacht zeigt die Auswahl
        self.assertEqual(a.count("<svg"), 1)

    def test_mit_filter_steht_das_feste_histogramm_nur_im_noscript(self):
        row = zeile()
        row["histogramm"] = hist(5000)
        a = s.histogramm_abschnitt(row, mit_filter=True)
        m = re.search(r"<noscript>(.*?)</noscript>", a, re.S)
        self.assertIn("Verteilung der Geschwindigkeiten", m.group(1))
        self.assertEqual(m.group(1).count("<svg"), 1)
        self.assertEqual(a.replace(m.group(0), ""), "")  # ausserhalb des noscript-Blocks steht nichts

    def test_zu_wenige_fahrzeuge_oder_kein_histogramm(self):
        row = zeile()
        self.assertEqual(s.histogramm_abschnitt(row), "")
        row["histogramm"] = hist(s.HIST_MIN_FAHRZEUGE - 10)
        self.assertEqual(s.histogramm_abschnitt(row), "")


class RichtungGehend(unittest.TestCase):
    """Beide Richtungen stehen in Analyse, Einschwingen, Gefaehrdung und Laerm nebeneinander zur Wahl, nie zusammengelegt."""

    def test_richtungswahl_nur_mit_gehend(self):
        vorne = zeile()
        ohne = s.seite("07_2024_ Einsteinstraße", [vorne], {"messungen": []}, {})
        self.assertNotIn("data-seitenwahl", ohne)
        hinten = dict(zeile(n=500), geschwindigkeit_kmh={"mittel": 45.5, "maximal": 99, "v85": 57, "v95": 63, "v99": 70})
        hinten["bereinigt"] = dict(hinten.get("bereinigt") or {}, geschwindigkeit_kmh=hinten["geschwindigkeit_kmh"])
        mit = dict(vorne, fahrzeuge_gehend_in_datei=600, gehend={k: v for k, v in hinten.items() if k not in ("standort", "datei", "seite")})
        h = s.seite("07_2024_ Einsteinstraße", [mit], {"messungen": []}, {})
        self.assertEqual(h.count("data-seitenwahl"), 3)  # Auswertung mit allen Filtern, Gefährdung und Lärm, Verhaltensgruppen (Einschwingen nur mit eigener Auswertung)
        self.assertEqual(h.count('<div data-seite="gehend">'), 3)
        self.assertIn('data-oben="gegenverkehr"', h)
        self.assertIn('data-richtung="gehend"', h)  # Richtung in der Leiste oben
        self.assertNotIn("gegenverkehr", ohne)
        self.assertNotIn("data-richtung", ohne)
        d = json.loads(re.search(r'class="ansicht-daten"[^>]*>(.*?)</script>', h).group(1))
        self.assertEqual(d["gehend"]["zeiten"]["alle"]["v85"], 57)
        self.assertNotEqual(d["zeiten"]["alle"]["v85"], 57)
        self.assertIn(s.GEHEND_TEXT, h)
        self.assertIn("Richtung gehend (Gegenverkehr)", h)  # Reiter Daten nennt die Zahl
        teil = h.split('<div data-seite="gehend">')[1]
        self.assertIn(">57<", teil)  # V85 der Richtung gehend
        self.assertNotIn(">57<", h.split('<div data-seite="gehend">')[0])

    def test_verkehrsfuehrung_steht_bei_der_richtung_gehend(self):
        vorne = zeile()
        hinten = dict(zeile(n=500), geschwindigkeit_kmh={"mittel": 15.5, "maximal": 30, "v85": 19, "v95": 22, "v99": 25})
        mit = dict(vorne, fahrzeuge_gehend_in_datei=600, gehend={k: v for k, v in hinten.items() if k not in ("standort", "datei", "seite")})
        verkehr = [{"text": "Einbahnstraße, für Räder in Gegenrichtung frei", "quelle": {"typ": "osm", "stand": "2026-12-04", "wege": [1]}},
                   {"text": "Radverkehr wird mitgemessen", "zitat": "wörtlich", "quelle": {"typ": "mitteilung", "dokument": "https://x/d.pdf",
                                                                                    "vorlage": "69/1/2026", "sitzung": "2026-12-03"}}]
        h = s.seite("07_2024_ Einsteinstraße", [mit], {"messungen": [], "standort": {
            "breite": 51.18, "laenge": 6.67, "utm32_ost": 336000, "utm32_nord": 5672000, "unsicherheit_m": 200, "methode": "strasse",
            "sicherheit": "benannt", "strasse": "Einsteinstraße", "beschreibung": "Mitte der Straße", "belege": [], "verkehr": verkehr}}, {})
        teil = h.split('<div data-seite="gehend">')[1]
        self.assertIn("Verkehrsführung an der Messstelle", teil)
        self.assertIn("Einbahnstraße, für Räder in Gegenrichtung frei", teil)
        self.assertIn("OpenStreetMap-Mitwirkende</a>, ODbL", teil)
        self.assertIn('<a href="https://x/d.pdf">Mitteilung der Verwaltung</a> (69/1/2026, 03.12.2026)', teil)
        self.assertIn("<q>wörtlich</q>", teil)
        kopf = h.split('<div data-seite="gehend">')[0]
        self.assertEqual(kopf.count("Verkehrsführung an der Messstelle"), 1)  # im Hinweis zum Gegenverkehr, der nur bei dieser Richtung erscheint
        self.assertLess(kopf.index("data-gegenverkehr hidden"), kopf.index("Verkehrsführung an der Messstelle"))
        self.assertEqual(s.verkehr_text({}), "")

    def test_verkehrsfuehrung_aus_osm_verweis(self):
        osm = {"osm-1": {"id": "osm-1", "text": "Einbahnstraße", "stand": "2026-12-04"}}
        h = s.verkehr_text({"verkehr": [{"osm": "osm-1", "quelle": {"typ": "osm"}}, {"osm": "fehlt", "quelle": {"typ": "osm"}}]}, osm)
        self.assertIn("Einbahnstraße", h)
        self.assertIn("OpenStreetMap, Stand 04.12.2026", h)
        self.assertEqual(h.count("<li>"), 1)  # unbekannter Verweis: nichts anzeigen

    def test_kreuzungen_im_feld_und_stroeme(self):
        osm = {"osm-k": {"id": "osm-k", "art": "kreuzung", "text": "Einmündung W 25 m", "stand": "2026-12-05",
                         "kreuzung": {"strasse": "M", "form": "T", "entfernung_m": 25, "fall": "auf_die_kreuzung",
                                      "arme": [{"name": "M", "peilung_grad": 180, "alpha_grad": 0, "zufluss": True, "abfluss": True},
                                               {"name": "W", "peilung_grad": 84, "alpha_grad": 96, "zufluss": True, "abfluss": False}],
                                      "stroeme": {"auf_die_kreuzung": {"kommend": ["G: M → M", "R+: W → M"], "gehend": ["R-: M → W"]}}}},
               "osm-v": {"id": "osm-v", "art": "verkehr", "text": "Einbahnstraße", "stand": "2026-12-04"}}
        st = {"verkehr": [{"osm": "osm-k"}, {"osm": "osm-v"}]}
        h = s.kreuzungen_html(st, osm)
        self.assertIn("Kreuzungen im Feld", h)
        self.assertIn("R+ (W → M)", h)
        self.assertIn("R− (M → W)", h)  # Abbieger mit Minuszeichen
        self.assertIn("W (R, α 96°, nur zur Kreuzung hin)", h)  # Blick nach Norden: Osten ist rechts
        self.assertIn("ODbL", h)
        self.assertNotIn("Einbahnstraße", h)  # Verkehrsführung steht in verkehr_text
        self.assertNotIn("Einmündung W", s.verkehr_text(st, osm))  # und die Kreuzung nicht dort
        self.assertEqual(s.kreuzungen_html({"verkehr": [{"osm": "osm-v"}]}, osm), "")
        t = s.stroeme_text({"osm": "osm-k", "stroeme": ["R+", "R-"]}, osm)
        self.assertIn("R+, R− an der Einmündung W (25 m", t)
        t = s.stroeme_text({"osm": "osm-k", "stroeme": {"auf_die_kreuzung": ["R+"], "von_der_kreuzung_weg": ["L-"]}}, osm)
        self.assertIn("Display blickt auf die Kreuzung: R+; Display blickt von ihr weg: L−", t)

    def test_umfeld(self):
        """Kreuzungen in der Nähe (belege/osm-umfeld.json): Ampel, nur Querampel, Wartepflicht; ungenaue Lage ohne Liste."""
        u = {"A": {"standort": "A", "unsicherheit_m": 30, "radius_m": 150, "stand_osm": "2023-12-11", "messzeit": ["2023-09-13", "2023-12-11"],
                   "messstrasse_gefunden": True,
                   "kreuzungen": [{"quer": ["Q"], "form": "X", "entfernung_m": 36, "ampel": [1], "ampel_quer": [], "wartepflicht": []},
                                  {"quer": ["W"], "form": "T", "entfernung_m": 90, "ampel": [], "ampel_quer": [2], "wartepflicht": ["W"]}],
                   "zufahrten": [{"entfernung_m": 50, "knoten": [3]}]},
             "B": {"standort": "B", "unsicherheit_m": 500, "lage_zu_ungenau": True},
             "C": {"standort": "C", "unsicherheit_m": 20, "radius_m": 150, "stand_osm": None, "messstrasse_gefunden": True, "kreuzungen": []}}
        h = s.umfeld_html("A", u)
        self.assertIn("<td>Kreuzung Q</td><td class=\"num\">36 m</td><td>ja</td>", h)
        self.assertIn("<td>Einmündung W</td><td class=\"num\">90 m</td><td>nur über die Querstraße</td><td>W</td>", h)
        self.assertNotIn("Zufahrt ", h.split("Unbenannte Zufahrten")[0])
        self.assertIn("11.12.2023, dem letzten Tag der Messzeit", h)
        self.assertNotIn("Messzeit", s.umfeld_html("A", dict(u, A=dict(u["A"], stand_osm="2026-12-06"))).split("Stand von")[1].split(".")[0])
        self.assertIn("ODbL", h)
        self.assertIn("±500 m", s.umfeld_html("B", u))
        self.assertNotIn("<table", s.umfeld_html("B", u))
        self.assertIn("Keine Kreuzung oder Einmündung", s.umfeld_html("C", u))
        self.assertEqual(s.umfeld_html("X", u), "")
        u["D"] = {"standort": "D", "unsicherheit_m": 20, "radius_m": 150, "messstrasse_gefunden": True,
                  "kreuzungen": [{"quer": ["G"], "form": "T", "entfernung_m": 75, "ampel": [5], "fussgaengerampel": True}],
                  "ampeln_ohne_kreuzung": [{"entfernung_m": 40, "knoten": [6, 7], "fussgaenger": True}]}
        h = s.umfeld_html("D", u)
        self.assertIn("<td>ja (in OpenStreetMap als Fußgängerampel)</td>", h)
        self.assertIn("<td>Fußgängerampel ohne Kreuzung</td><td class=\"num\">40 m</td><td>ja</td>", h)
        u["D"]["kreuzungen"] = []
        self.assertNotIn("Keine Kreuzung", s.umfeld_html("D", u))

    def test_umfeld_vorfahrt_aus_ortskenntnis(self):
        """belege/vorfahrt.json ergänzt die Spalte Wartepflicht, mit Vermerk; ein Schild aus OSM steht nicht doppelt da."""
        u = {"A": {"standort": "A", "unsicherheit_m": 10, "radius_m": 150, "messstrasse_gefunden": True,
                   "kreuzungen": [{"quer": ["Q"], "form": "T", "entfernung_m": 46, "ampel": [], "wartepflicht": []},
                                  {"quer": ["R"], "form": "T", "entfernung_m": 80, "ampel": [], "wartepflicht": []},
                                  {"quer": ["W"], "form": "T", "entfernung_m": 90, "ampel": [], "wartepflicht": ["W"]},
                                  {"quer": ["X"], "form": "T", "entfernung_m": 99, "ampel": [], "wartepflicht": []}]}}
        vf = {"A": [{"quer": "Q", "regel": "stopp", "wartet": "Q"}, {"quer": "R", "regel": "rechts_vor_links"},
                    {"quer": "W", "regel": "vorfahrt_gewaehren", "wartet": "W"}]}
        h = s.umfeld_html("A", u, vf)
        self.assertIn("<td>nein</td><td>Q (Stopp, Ortskenntnis)</td>", h)
        self.assertIn("<td>rechts vor links (Ortskenntnis)</td>", h)
        self.assertIn("<td>W (Vorfahrt gewähren, Ortskenntnis)</td>", h)
        self.assertIn("<td>Einmündung X</td><td class=\"num\">99 m</td><td>nein</td><td>–</td>", h)
        self.assertIn("belege/vorfahrt.json", h)
        self.assertNotIn("belege/vorfahrt.json", s.umfeld_html("A", u, {}))

    def test_vorfahrt_belege_passen_zum_umfeld(self):
        """Jeder Eintrag in belege/vorfahrt.json nennt eine Kreuzung aus belege/osm-umfeld.json, eine bekannte Regel und eine Quelle."""
        with open(s.VORFAHRT_BELEGE, encoding="utf-8") as fh:
            vf = json.load(fh)
        with open(s.UMFELD_BELEGE, encoding="utf-8") as fh:
            umfeld = {x["standort"]: x for x in json.load(fh)["standorte"]}
        for ordner, liste in vf["standorte"].items():
            self.assertIn(ordner, umfeld, ordner)
            quer = {q for k in umfeld[ordner].get("kreuzungen") or () for q in k["quer"]}
            for v in liste:
                self.assertIn(v["quer"], quer, (ordner, v["quer"]))
                self.assertIn(v["regel"], vf["regeln"], (ordner, v))
                self.assertEqual(v["regel"] == "rechts_vor_links", "wartet" not in v, (ordner, v))
                self.assertTrue(v["quelle"].get("typ") and v["quelle"].get("datum"), (ordner, v))

    def test_ampel_optionen_nur_mit_daten(self):
        voll = {"tage": {"0|8": 0.5}, "z": {"0|8": [40, 1]}, "r": {}}
        d = {"ampel": {"takt": voll, "gruen": voll, "kern": {"tage": {}, "z": {}, "r": {}}, "rot": voll}}
        self.assertEqual([v for v, _ in s.ampel_optionen(d)], ["alle", "takt", "gruen", "rot"])

    def test_ampelscheiben_der_gleichen_auswertung(self):
        sch = {"gruen_2": {"tage": {"0|8": 1}, "z": {"0|8": [40, 1]}, "r": {}}}
        z = {"z": {}, "abschnitte": [{"nr": 1}, {"nr": 2}], "gehend": {"z": {}}}
        ez = {"ampel": sch, "abschnitte": [{"nr": 2, "ampel": sch}], "gehend": {"ampel": sch}}
        x = s.mit_ampelscheiben(z, ez)
        self.assertEqual(x["ampel"], sch)
        self.assertEqual([a.get("ampel") for a in x["abschnitte"]], [None, sch])
        self.assertEqual(x["gehend"]["ampel"], sch)
        self.assertNotIn("ampel", z)  # die Zellen der Auslesung bleiben unverändert
        self.assertEqual(s.mit_ampelscheiben(z, {}), z)

    def test_taktung(self):
        """Reiter Verkehrstaktung nur für eine eigene Auswertung mit Takt; Programmstunden als Spannen, Fenster, Ampel laut OpenStreetMap."""
        prof = [[0.0] * 10 for _ in range(17)]
        prof[0][7] = 3.0
        t = {"umlauf_s": 85, "bezug": "kommend", "stunden": [{"tagestyp": "werktags", "stunde": h} for h in (9, 10, 11, 14)] +
             [{"tagestyp": "samstags", "stunde": 10}], "tage": {"2023-09-14": 11.8}, "profil": {"kommend": prof, "gehend": [[0.0] * 10] * 17},
             "fenster": {"kommend": {"von_s": 75, "bis_s": 20, "laenge_s": 30, "kontrast": 4.2}, "gehend": None},
             "profil_klasse_s": 5, "baender_kmh": [0, 10, 15, 20, 25, 30, 35, 40, 45, 50]}
        takt = {"e-1": [{"eigen_id": "e-1", "abschnitt": 1, "limit": 50, "von": "2023-09-13T20:00:00", "bis": "2023-12-11T15:00:00",
                         "takte": [t], "gang": [{"von": "2023-09-14T06:00:00", "bis": "2023-11-16T18:00:00", "gang_s_je_tag": -1.64}]}]}
        u = {"R": {"standort": "R", "unsicherheit_m": 30, "radius_m": 150, "kreuzungen": [{"quer": ["Q"], "form": "X", "entfernung_m": 36,
                                                                                            "ampel": [1]}]}}
        m = {"id": "e-1", "rel": "R", "einsatz": {"id": "e-1"}}
        h = s.taktung_teil(m, takt, u)
        self.assertIn("Umlauf 85 s", h)
        self.assertIn("werktags 9–12 und 14–15 Uhr; samstags 10–11 Uhr", h)
        self.assertIn("ihr Ende nach 30 s", h)
        self.assertIn("Umlauf von 85 s", h)
        self.assertIn("<title>10 bis 15 s, 40–45 km/h", h)  # Klasse 0–5 s, 0 = Fensterbeginn bei 75 s: 10 bis 15 s
        self.assertIn("1,8 Fahrzeuge je 100 Umläufe", h)  # 3 je Tag, Donnerstag mit 4 Programmstunden: 0,75 je Stunde, 85 s Umlauf
        self.assertNotIn("data-seitenwahl", h)  # gehend ohne Fahrzeuge: keine Auswahl
        self.assertIn("ab 30 km/h", h)
        self.assertIn("Kreuzung Q (36 m)", h)
        self.assertIn("-1,64 s je Tag", h)
        self.assertNotIn("Richtung gehend:", h)  # ohne Fahrzeuge kein Bild
        t["profil"]["gehend"] = prof
        h = s.taktung_teil(m, takt, u)
        self.assertIn("data-seitenwahl", h)
        self.assertIn('<div data-seite="gehend">', h)
        self.assertIn("Für den schnellen Verkehr dieser Richtung ergibt sich keine abgegrenzte Grünphase", h)
        self.assertIn("0 ist der Beginn der geschätzten Grünphase der Richtung kommend", h)
        h = s.taktung_teil(m, takt, {"R": dict(u["R"], kreuzungen=[])})  # ohne Ampel: zyklisches Muster, kein Fenster
        self.assertNotIn("geschätzten Grünphase,", h)
        self.assertIn("gehäuft ankommt", h)
        self.assertNotIn('class="hist-limit"', h)
        self.assertIsNone(s.taktung_teil({"id": "a-1", "rel": "R"}, takt, u))
        self.assertIsNone(s.taktung_teil({"id": "e-2", "einsatz": {"id": "e-2"}}, takt, u))

    def test_phasenbild_klasse_ueber_das_ende(self):
        """Fensterbeginn bei 2 s: die Klasse 0–5 s liegt bei 83 bis 3 s und wird in zwei Stücke geteilt."""
        prof = [[0.0] * 10 for _ in range(17)]
        prof[0][7] = 3.0
        t = {"umlauf_s": 85, "bezug": "kommend", "stunden": [{"tagestyp": "werktags", "stunde": 9}], "tage": {"2023-09-14": 1.0},
             "profil": {"kommend": prof}, "fenster": {"kommend": {"von_s": 2, "bis_s": 30, "laenge_s": 28, "kontrast": 3.0}},
             "profil_klasse_s": 5, "baender_kmh": [0, 10, 15, 20, 25, 30, 35, 40, 45, 50]}
        svg = s.phasenbild_svg(t, "kommend")
        self.assertEqual(svg.count("<title>83 bis 3 s"), 2)
        self.assertEqual(svg.count('class="hist-limit"'), 1)
        t["profil_null_s"] = {"kommend": 2}  # Klassen schon ab dem Fensterbeginn: keine geteilte Klasse
        svg = s.phasenbild_svg(t, "kommend")
        self.assertEqual(svg.count("<title>0 bis 5 s"), 1)
        self.assertIn('data-anteil="1.0000"', svg)

    def test_filterdaten_ohne_gehend(self):
        self.assertNotIn("gehend", s.filter_daten({"z": [1], "gehend": {"z": [2]}}))


class FilterSeite(unittest.TestCase):
    _zerlegung = None

    def daten(self):
        """Datentabelle der Testdaten (einmal gerechnet; die Tests veraendern die Rueckgabe nicht, sondern kopieren sie)."""
        import copy
        if FilterSeite._zerlegung is None:
            import test_gruppen as tg
            fahrten, spannen = tg.fahrten_und_spannen(tage=28)
            FilterSeite._zerlegung = gruppen.datentabelle(gruppen.zellen_bauen(fahrten, fahrten, spannen), 30)
        return copy.deepcopy(FilterSeite._zerlegung)

    def html(self, daten):
        row = zeile()
        return s.seite("07_2024_ Einsteinstraße", [row], {"messungen": []}, {}, {row["datei"]: daten})

    def test_abschnitt_daten_und_skript(self):
        daten = self.daten()
        daten["verhalten"] = {"profile": [[0.5, 0.5] + [0.0] * 44, [0.0] * 15 + [1.0] + [0.0] * 30], "klassen": ["rauschen", "haupt"],
                              "raten": {"0|7": [1.0, 20.0]}}
        h = self.html(daten)
        self.assertIn("Was wird gezählt, und was bedeutet „ohne Regen“?", h)
        self.assertIn("<noscript>", h)
        self.assertIn('<section class="filter" data-filter hidden>', h)  # ohne JavaScript bleibt der Abschnitt verborgen
        self.assertIn('<input type="checkbox" data-isoliert>', h)  # Auswahl isoliert darstellen (Standard aus)
        self.assertNotIn('data-isoliert checked', h)
        self.assertIn('<script src="../filter.js" defer></script>', h)
        for name in ("Alle Daten", 'value="v1">Gruppe 1<', 'value="v2">Gruppe 2<', "Ganztägig", "Nacht (22–6 Uhr)", "Schulweg (7–8 Uhr)",
                     "Werktage (Mo–Fr)", "Sonn- und Feiertage", "Feiertage an Werktagen und Samstagen", ">Montag<", "Verhaltensgruppen des Abschnitts"):
            self.assertIn(name, h, name)
        for nicht in ("Rest (nicht erklärt)", "Rauschboden (herausgerechnet)", "nachgepasst"):
            self.assertNotIn(nicht, h, nicht)  # keine Formgruppen; ohne abgezogenen Rauschboden keine solche Auswahl
        m = re.search(r'<script type="application/json" class="filter-daten">(.*?)</script>', h, re.S)
        eingebettet = json.loads(m.group(1))
        self.assertEqual(eingebettet, s.filter_daten(daten))  # die Tabelle im Seitentext ist die Datentabelle
        self.assertEqual(eingebettet["verhalten"], daten["verhalten"])
        d2 = dict(daten, r={"0|8": [10, 5]})
        self.assertIn("Rauschboden (herausgerechnet)", self.html(d2))
        d1 = {k: v for k, v in daten.items() if k != "verhalten"}  # keine Verhaltensgruppen, kein Rauschboden: kein Feld "Gruppe"
        h1 = self.html(d1)
        self.assertNotIn('data-feld="gruppe"', h1)
        self.assertIn('data-feld="zeit"', h1)
        self.assertIn('data-feld="tage"', h1)
        ferien = '<option value="alle">Alle Tage</option><option value="ja">Schulferien%s</option><option value="nein">Keine Schulferien</option>'
        self.assertIn('data-feld="ferien">' + ferien % " (keine Daten in dieser Messung)", h1)
        self.assertIn('data-feld="ferien">' + ferien % "", self.html(dict(d1, z=dict(d1["z"], **{"10|7": [30, 5]}))))

    def test_auswahl_nur_trockene_stunden(self):
        daten = self.daten()
        self.assertNotIn('data-feld="wetter"', self.html(daten))  # ohne Zellen fuer trockene Stunden keine Auswahl
        daten["trocken"] = {"tage": {"0|7": 1}, "z": {"0|7": [30, 1]}, "r": {}}
        h = self.html(daten)
        self.assertIn('data-feld="wetter"', h)
        self.assertIn(">Nur trockene Stunden<", h)
        self.assertIn(s.WETTER_QUELLE, h)  # Vermerk an der Angabe, der Fuß nennt den DWD nicht mehr
        self.assertIn("docs/totzeit.md", h)
        m = re.search(r'<script type="application/json" class="filter-daten">(.*?)</script>', h, re.S)
        self.assertEqual(json.loads(m.group(1))["trocken"], daten["trocken"])  # die Zellen kommen mit in die Datentabelle

    def test_eigene_auswertung_regentage_und_trockene_tage(self):
        daten = self.daten()
        daten["trocken"] = {"tage": {"0|7": 1}, "z": {"0|7": [30, 1]}, "r": {}}
        daten["regentage"] = {"tage": {"0|7": 1}, "z": {"0|7": [30, 1]}, "r": {}, "anzahl_tage": 1}
        h = self.html(daten)
        for t in (">Alle Tage (ohne Regen)<", ">Regentage (ab 2 mm, ohne Regen)<", ">Trockene Tage (unter 0,1 mm)<",
                  ">Alle Stunden, auch mit Regen<", "docs/wetter.md"):
            self.assertIn(t, h)
        self.assertLess(h.index(">Alle Tage (ohne Regen)<"), h.index(">Alle Stunden, auch mit Regen<"))  # ohne Regen ist die erste Wahl
        self.assertNotIn(">Nur trockene Stunden<", h)

    def test_auslesung_gleich_eigener_auswertung_nimmt_deren_kennzahlen_und_wetterzellen(self):
        row = {"anzahl_fahrzeuge": 100, "bereinigt": {"anzahl_fahrzeuge": 90}, "teilzeitraeume": {"nacht": {"anzahl_fahrzeuge": 9}},
               "abschnitte": {"liste": [{"nr": 1, "von": "2024-01-01", "anzahl_fahrzeuge": 90, "beginn": {"art": "Bruch"}}]},
               "gehend": {"bereinigt": {"anzahl_fahrzeuge": 50}}}
        x = {"kennzahlen": {"bereinigt": {"anzahl_fahrzeuge": 70, "regenstunden_weggelassen": 5}, "teilzeitraeume": {"nacht": {"anzahl_fahrzeuge": 7}},
                            "abschnitte": {"liste": [{"nr": 1, "von": "2024-01-01", "bis": "2024-02-01", "anzahl_fahrzeuge": 70}]}},
             "gehend": {"kennzahlen": {"bereinigt": {"anzahl_fahrzeuge": 40}}}}
        r = s.mit_einsatz_kennzahlen(row, x)
        self.assertEqual((r["anzahl_fahrzeuge"], r["bereinigt"]["anzahl_fahrzeuge"], r["teilzeitraeume"]["nacht"]["anzahl_fahrzeuge"]), (100, 70, 7))
        self.assertEqual(r["abschnitte"]["liste"][0]["anzahl_fahrzeuge"], 70)
        self.assertEqual(r["abschnitte"]["liste"][0]["beginn"], {"art": "Bruch"})  # Angaben der Auslesung bleiben
        self.assertEqual(r["gehend"]["bereinigt"]["anzahl_fahrzeuge"], 40)
        z = s.mit_ampelscheiben({"z": {}, "trocken": {"z": {"alt": 1}}}, {"trocken": {"z": {"neu": 1}}, "regentage": {"z": {"r": 1}}})
        self.assertEqual((z["trocken"], z["regentage"]), ({"z": {"neu": 1}}, {"z": {"r": 1}}))
        self.assertNotIn("trockentage", z)

    def test_hinweis_kennzahlen_ohne_regenstunden(self):
        h = s.messqualitaet({"bereinigt": {"regenstunden_weggelassen": 120.4, "fahrzeuge_in_regenstunden": 4567}}, mit_filter=False)
        self.assertIn("nur Zeiten ohne Regen am Standort: 120 Stunden", h)
        self.assertIn("4.567", h)
        st = {"wetterstation": {"name": "Neuss", "abstand_km": 1.2, "weitere": []}}
        self.assertIn("gelten 10 Minuten", s.messqualitaet({"bereinigt": {"regenstunden_weggelassen": 1.5}, "rauschen": {"regen": st}}, mit_filter=False))
        self.assertIn("gilt eine Stunde", s.messqualitaet({"bereinigt": {}, "rauschen": {"regen": st}}, mit_filter=False))  # Auslesung
        self.assertNotIn("ohne Regen am Standort: ", s.messqualitaet({"bereinigt": {}}, mit_filter=False))

    def test_namen_kommen_in_die_datentabelle(self):
        daten = self.daten()
        daten["abschnitte"] = [{"nr": 1, "von": "2024-07-24", "bis": "2024-09-03", "tage": {}, "z": {}, "r": {},
                                "verhalten": {"profile": [[1.0] + [0.0] * 45], "klassen": ["haupt"], "raten": {}}},
                               {"nr": 2, "von": "2024-09-04", "bis": "2024-12-04", "tage": {}, "z": {}, "r": {}}]
        d = s.filter_daten(daten, {1: ["A1·1 · Hauptgruppe"]})
        self.assertEqual(d["abschnitte"][0]["verhalten"]["namen"], ["A1·1 · Hauptgruppe"])
        self.assertNotIn("verhalten", d["abschnitte"][1])
        self.assertNotIn("namen", daten["abschnitte"][0]["verhalten"])  # die Eingabe bleibt unveraendert

    def test_feste_kennzahlentabelle_steht_mit_auswahl_nur_im_noscript(self):
        daten = self.daten()
        h = self.html(daten)
        self.assertEqual(h.count("Kennzahlen nach Zeitraum"), 1)
        m = re.search(r"<noscript>((?:(?!</noscript>).)*Kennzahlen nach Zeitraum.*?)</noscript>", h, re.S)
        self.assertIsNotNone(m)  # die Tabelle steht im noscript-Block
        self.assertIn("<th>Zeitraum</th>", m.group(1))
        ohne = self.html(None)  # ohne Zellen keine Auswahl: die Tabelle steht offen
        self.assertEqual(ohne.count("Kennzahlen nach Zeitraum"), 1)
        self.assertNotIn("<noscript>", ohne)

    def test_seite_zeigt_das_histogramm_nur_einmal_mit_javascript(self):
        daten = self.daten()
        row = zeile()
        row["histogramm"] = hist(5000)
        h = s.seite("07_2024_ Einsteinstraße", [row], {"messungen": []}, {}, {row["datei"]: daten})
        self.assertEqual(h.count("Verteilung der Geschwindigkeiten"), 1)
        self.assertLess(h.index("<noscript><h4>Verteilung der Geschwindigkeiten"), h.index("</noscript>", h.index("<noscript><h4>Verteilung")))
        ohne = s.seite("07_2024_ Einsteinstraße", [row], {"messungen": []}, {}, {})  # ohne Zellen: kein Filter, das Histogramm steht offen
        self.assertEqual(ohne.count("Verteilung der Geschwindigkeiten"), 1)
        self.assertNotIn("<noscript>", ohne)

    def test_json_kann_das_skript_nicht_beenden(self):
        self.assertNotIn("</script", s.json_in_html({"a": "</script><script>alert(1)</script>", "b": "<!--"}))
        self.assertEqual(json.loads(s.json_in_html({"a": "</x>"})), {"a": "</x>"})

    def test_ohne_zellen_kein_abschnitt_und_kein_skript(self):
        h = self.html(None)
        self.assertNotIn("Was wird gezählt", h)
        self.assertNotIn("filter.js", h)
        self.assertNotIn("<noscript>", h)

    def test_keine_externen_adressen_im_filter(self):
        h = self.html(self.daten())
        for url in re.findall(r'(?:href|src)="(https?://[^"]+)"', h):
            self.assertRegex(url, r"^https://(neuss\.verkehrsmessungen\.de/|www\.dwd\.de/|github\.com/Khazuar|ris-neuss\.itk-rheinland\.de|creativecommons\.org)")

    def test_bauen_liest_die_zellen(self):
        daten = self.daten()
        zl = zeile()
        with tempfile.TemporaryDirectory() as d:
            ordner = os.path.join(d, zl["standort"])
            os.makedirs(ordner)
            with open(os.path.join(ordner, "_15.zellen.json"), "w", encoding="utf-8") as fh:
                json.dump(daten, fh)
            seiten = s.bauen({"standorte": [zl]}, {"standorte": {}}, {"dateien": {}}, d, d)
            with open(os.path.join(d, "standorte", list(seiten)[0] + ".html"), encoding="utf-8") as fh:
                h = fh.read()
            self.assertNotIn("filter-daten", h)  # die Tabelle steht nicht in der Seite, sondern im Abschnitt
            teil = re.search(r'href="(teile/[^"]+-analyse\.html)"', h).group(1)
            with open(os.path.join(d, "standorte", teil), encoding="utf-8") as fh:
                self.assertIn("filter-daten", fh.read())


class Bauen(unittest.TestCase):
    def test_alle_seiten_werden_geschrieben(self):
        auswertung = {"standorte": [zeile(), zeile("Stationär_Villestraße/FR GV", "a.dsd")]}
        meta = {"standorte": {}}
        uhr = {"dateien": {}}
        with tempfile.TemporaryDirectory() as d:
            slugs = s.bauen(auswertung, meta, uhr, d)
            self.assertEqual(sorted(slugs), ["einsteinstrasse", "stationaer-villestrasse-fr-gv"])
            for slug in slugs:
                with open(os.path.join(d, "standorte", slug + ".html"), encoding="utf-8") as fh:
                    self.assertIn("<h1>", fh.read())
            # alte Adresse je Ordner leitet weiter
            with open(os.path.join(d, "standorte", "07-2024-einsteinstrasse.html"), encoding="utf-8") as fh:
                self.assertIn('url=einsteinstrasse.html#a-07-2024-einsteinstrasse-15', fh.read())
            with open(os.path.join(d, "uebersicht.json"), encoding="utf-8") as fh:
                ueb = json.load(fh)
            self.assertEqual(ueb["07_2024_ Einsteinstraße/_15.dsd"]["seite"], "standorte/einsteinstrasse.html#a-07-2024-einsteinstrasse-15")

    def test_messungen_derselben_strasse_auf_einer_seite(self):
        def st(ost):
            return {"standort": {"strasse": "Teststraße", "utm32_ost": ost, "utm32_nord": 0, "unsicherheit_m": 100, "breite": 51.2, "laenge": 6.7,
                                 "methode": "strasse", "sicherheit": "benannt", "beschreibung": "x", "belege": []}, "messungen": []}
        auswertung = {"standorte": [zeile("01_Teststraße", "a.dsd"), zeile("02_Teststraße", "b.dsd"), zeile("03_Teststraße", "c.dsd")]}
        meta = {"standorte": {"01_Teststraße": st(0), "02_Teststraße": st(150), "03_Teststraße": st(5000)}}
        gr = s.standortgruppen(auswertung, meta)
        self.assertEqual([(g[0], g[2]) for g in gr], [("teststrasse", ["01_Teststraße", "02_Teststraße"]), ("teststrasse-2", ["03_Teststraße"])])
        with tempfile.TemporaryDirectory() as d:
            s.bauen(auswertung, meta, {"dateien": {}}, d)
            with open(os.path.join(d, "standorte", "teststrasse.html"), encoding="utf-8") as fh:
                h = fh.read()
        self.assertIn("data-messwahl", h)
        self.assertEqual(h.count('<option value="a-'), 2)
        self.assertIn('data-ansicht="a-01-teststrasse-a"', h)
        self.assertIn("Messungen in dieser Straße", h)
        self.assertIn('data-oben="analyse"', h)  # steckt in der Leiste oben, hier nur der Verweis ohne JavaScript
        self.assertNotIn('data-reiter="analyse"', h)
        self.assertEqual(h.count('class="leiste"'), 2)  # je Messung eine Bedienung
        for art in ("verwaltung", "gefaehrdung", "gruppen", "daten"):
            self.assertIn(f'id="r-{art}"', h)
        self.assertIn('src="../seite.js"', h)


if __name__ == "__main__":
    unittest.main()
