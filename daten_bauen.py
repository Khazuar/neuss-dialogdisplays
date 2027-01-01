# SPDX-License-Identifier: MIT
"""Schreibt die bereinigten Daten als CSV-Dateien (DATEN.md): Kennzahlen je Auslesung (DSD-Datei), Abschnitt, staedtischer und eigener
Auswertung (docs/auswertungen.md), Zeitraum und Tag sowie die Fahrzeuge je Tag, Stunde und km/h.

Aufruf (nach dsd2csv.py mit --aggregat):
  python3 -I daten_bauen.py --auswertung _site/auswertung.json --aggregat _aggregat --ziel _site/daten

Eingaben: auswertung.json (dsd2csv.py), die Zwischenstaende <Ordner>/<Standort>/<Datei>.aggregat.json (dsd2csv.py --aggregat),
belege/metadaten.json und belege/uhr-bewertung.json. Ausgabe in <ziel>:
  auslesungen.csv, abschnitte.csv, kennzahlen.csv, tage.csv, luecken.csv (Klartext) sowie stunden/<standort>.csv.gz je Standortseite und
  stunden.csv.gz (alle Standorte); die Stundendateien sind gzip-komprimiert (Klartext waere rund 280 MB). Mit einsaetze.json zusaetzlich
  auswertungen-eigen.csv, auswertungen-stadt.csv, brueche.csv, bewegungen.csv, auswertungen-eigen-stunden.csv.gz und
  auswertungen-stadt-stunden.csv.gz (docs/auswertungen.md); einschwingen.csv und einschwingen-schritte.csv (docs/einschwingen.md);
  saettigung.csv, beide Richtungen in einer Datei (saettigung.json von ampelphasen.py, docs/totzeit.md).
  Die Richtung gehend (Gegenverkehr) steht getrennt in <ziel>/gehend/: dieselben Dateien und Spalten (ohne
  auslesungen, abschnitte, Auswertungen, brueche, bewegungen; deren Grenzen gelten fuer beide Richtungen), nie mit der Richtung kommend gemischt.
Die Dateien enthalten nur, was dsd2csv.py ohnehin berechnet: Ortszeit, nur nutzbare Zeit, Rauschboden und Regenanteil abgezogen,
Abschnitte nach den Bruechen. Reihenfolge und Format sind deterministisch (gleiche Eingabe, gleiche Bytes).
"""
import argparse
import collections
import csv
import datetime as dt
import gzip
import io
import json
import os
import sys

HIER = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HIER)  # python -I nimmt das Skriptverzeichnis nicht auf
import aggregat  # noqa: E402
import einhaltung  # noqa: E402
import limitwechsel  # noqa: E402
import saettigung  # noqa: E402
import verkehrsfluss  # noqa: E402
import gruppen  # noqa: E402
import kalender  # noqa: E402
import seiten_bauen  # noqa: E402
from uhr_belege import gesamturteil  # noqa: E402

ZEITRAEUME = ["alle", "nacht", "vormittag", "nachmittag", "abend", "schulweg"]
SPALTEN_EIGEN_STUNDEN = ["eigen_id", "eigen_abschnitt_nr", "datum", "wochentag", "stunde", "utc_versatz_h", "zeitraum", "ferien", "feiertag",
                         "voll", "regenklasse", "minuten_ohne_regen", "kmh", "anzahl", "anzahl_ohne_regen"]
SPALTEN_STADT_STUNDEN = ["stadt_id", "stadt_abschnitt_nr"] + SPALTEN_EIGEN_STUNDEN[2:]
KOPF_KENNZAHLEN = ["id", "bereich", "abschnitt_nr", "zeitraum"]
KENNZAHLEN = ["fahrzeuge", "mittel_kmh", "v85_kmh", "v95_kmh", "v99_kmh", "qualifiziert_prozent", "einhaltungsquote_ohne_toleranz_prozent",
              "fahrzeuge_je_stunde", "ueber_limit_plus_toleranz_je_stunde", "zusatzrisiko_je_stunde"]


def kennzahlen(d):
    """KENNZAHLEN aus einem Auswertungsblock der YAML (leer ohne Fahrzeuge); die Raten stehen nur mit vollstaendig aufgezeichneten Stunden da."""
    n = (d or {}).get("anzahl_fahrzeuge") or 0
    if not n:
        return [0] + [""] * (len(KENNZAHLEN) - 1)
    g, h, r = d.get("geschwindigkeit_kmh") or {}, d.get("einhaltung") or {}, d.get("raten") or {}
    return [n, g.get("mittel"), g.get("v85"), g.get("v95"), g.get("v99"), h.get("qualifizierte_einhaltungsquote_prozent"),
            h.get("einhaltungsquote_ohne_toleranz_prozent"), r.get("fahrzeuge_je_stunde"), r.get("ueber_limit_plus_toleranz_je_stunde"),
            r.get("zusatzrisiko_je_stunde")]


def _schreiber(ziel, kopf):
    """CSV-Schreiber mit festem Zeilenende (LF) und UTF-8; None wird zur leeren Zelle."""
    fh = open(ziel, "w", encoding="utf-8", newline="")
    w = csv.writer(fh, lineterminator="\n")
    w.writerow(kopf)
    return fh, w


def _schreiber_gz(ziel, kopf):
    """Wie _schreiber, aber gzip-komprimiert und ohne Zeitstempel im Kopf (gleiche Eingabe, gleiche Bytes)."""
    fh = io.TextIOWrapper(gzip.GzipFile(ziel, "wb", mtime=0), encoding="utf-8", newline="")
    w = csv.writer(fh, lineterminator="\n")
    w.writerow(kopf)
    return fh, w


def _zelle(x):
    return "" if x is None else x


def tage_flags(datum, cache={}):
    """(Wochentag 1-7, Schulferien 0/1, Feiertag 0/1) eines Datums (ISO)."""
    if datum not in cache:
        d = dt.date.fromisoformat(datum)
        cache[datum] = (d.isoweekday(), 1 if kalender.schulferien(d) else 0, 1 if kalender.feiertag(d) else 0)
    return cache[datum]


def stunden_zeilen(mid, agg, stunde_zeitraum, einsatz=None):
    """Zeilen der Stundendatei einer Auslesung (aggregat.SPALTEN_STUNDEN). einsatz: Funktion (Datum ISO, Stunde) -> ID der eigenen
    Auswertung oder "" (in keiner: Bewegung, Wechsel am Bruch, keinem Standort zugeordnet)."""
    for datum, stunde, versatz, abschnitt, voll, klasse, flach in agg["stunden"]:
        wt, fe, ft = tage_flags(datum)
        zr = stunde_zeitraum[stunde]
        klasse = "" if klasse is None else klasse
        eid = einsatz(datum, stunde) if einsatz else ""
        for i in range(0, len(flach), 2):
            yield [mid, abschnitt, datum, wt, stunde, versatz, zr, fe, ft, voll, klasse, flach[i], flach[i + 1], eid]


def einsatz_je_stunde(einsaetze):
    """{Auslesung: Funktion (Datum ISO, Stunde) -> ID der eigenen Auswertung} aus einsaetze.json: die Einsaetze, in deren Teilen (von_zeit bis bis_zeit) die
    Stunde liegt; liegt eine Stunde in zwei Teilen (Umhaengen mitten in der Stunde), der mit dem groesseren Anteil. Sonst ""."""
    teile = collections.defaultdict(list)
    for e in (einsaetze or {}).get("einsaetze", []):
        for t in e["teile"]:
            teile[t["messung"]].append((dt.datetime.fromisoformat(t["von_zeit"]), dt.datetime.fromisoformat(t["bis_zeit"]), e["id"]))

    def finde(d, h, liste):
        a = dt.datetime.fromisoformat(d) + dt.timedelta(hours=h)
        b = a + dt.timedelta(hours=1)
        anteile = [((min(b, bis) - max(a, von)).total_seconds(), eid) for von, bis, eid in liste if von < b and bis >= a]
        return max(anteile)[1] if anteile else ""
    return {mid: (lambda d, h, liste=liste: finde(d, h, liste)) for mid, liste in teile.items()}


def einsaetze_schreiben(ziel, einsaetze, auswertung, w_k):
    """auswertungen-eigen.csv, auswertungen-stadt.csv, brueche.csv und bewegungen.csv (einsaetze.py, docs/auswertungen.md); Kennzahlen der
    eigenen Auswertungen (bereich = eigen) und der staedtischen (bereich = stadt) in kennzahlen.csv."""
    zeilen = {seiten_bauen.messung_id(r["standort"], r["datei"]): r for r in auswertung["standorte"]}
    n_e = n_b = n_k = 0
    fh_e, w_e = _schreiber(os.path.join(ziel, "auswertungen-eigen.csv"), [
        "eigen_id", "auslesung_id", "standort_seite", "standort_name", "geraet", "fahrtrichtung", "tempolimit_kmh", "von", "bis", "status",
        "beginn", "ende", "teile", "abgegeben", "nicht_beruecksichtigt", "ausgenommene_tage", "fahrzeuge_rekonstruierte_uhr", "auslesung_defekt",
        "gehend", "stadt_ids"])
    defekt = einsaetze.get("defekt") or {}
    for e in einsaetze.get("einsaetze", []):
        teile = " | ".join(f'{t["messung"]}#{t["abschnitt"]} {t["von_zeit"]}..{t["bis_zeit"]} ({t["herkunft"]}, {t["stufe"]})' for t in e["teile"])
        w_e.writerow([e["id"], e["messung"], _zelle(e["seite"]), e["name"], e["geraet"], e["fahrtrichtung"], _zelle(e["limit"]), e["von_zeit"],
                      e["bis_zeit"], e["status"], _grenze(e["beginn"]), _grenze(e["ende"]), teile,
                      " | ".join(f'{a["von"]}..{a["bis"]} -> {a["an"]}' for a in e["abgegeben"]),
                      " | ".join(f'{a["von"]}..{a["bis"]}' for a in e["nicht_beruecksichtigt"]), " ".join(e["ausgenommene_tage"]),
                      e.get("rekonstruiert") or 0, defekt.get(e["messung"], ""), 1 if (e.get("gehend") or {}).get("kennzahlen") else 0,
                      " ".join(e.get("stadt") or [])])
        n_e += 1
        k = e.get("kennzahlen")
        if not k:  # identisch mit der Auslesung: deren Kennzahlen
            r = zeilen.get(e["messung"]) or {}
            k = {"bereinigt": r.get("bereinigt") or {}, "teilzeitraeume": r.get("teilzeitraeume") or {}}
        for zr in ZEITRAEUME:
            w_k.writerow([e["id"], "eigen", "", zr] + kennzahlen(k["bereinigt"] if zr == "alle" else (k["teilzeitraeume"] or {}).get(zr)))
            n_k += 1
    fh_e.close()
    n_s, k_s = staedtische_schreiben(ziel, einsaetze, w_k)
    n_k += k_s
    fh_b, w_b = _schreiber(os.path.join(ziel, "brueche.csv"), [
        "auslesung_id", "abschnitt_nr", "datum", "wahrscheinlichkeit", "zuordnung", "stufe", "erklaerung", "bewegung_stufe", "bewegung_von",
        "bewegung_bis", "bewegung_z", "ereignisse", "gleicher_tag"])
    for b in einsaetze.get("brueche", []):
        z = b["zuordnung"]
        u = z.get("bewegung") or {}
        w_b.writerow([b["messung"], b["nr"], b["datum"], _zelle(b["wahrscheinlichkeit"]), z["art"], z["stufe"], z["text"], u.get("stufe", ""),
                      u.get("von", ""), u.get("bis", ""), _zelle(u.get("z")), " | ".join(x["name"] for x in b["ereignisse"]), " ".join(b["gleicher_tag"])])
        n_b += 1
    fh_b.close()
    # alle Bewegungen der Geraete (bewegungen.py), auch die, die nichts trennen (Eingriff, Pause am selben Ort, moeglich)
    fh_w, w_w = _schreiber(os.path.join(ziel, "bewegungen.csv"), [
        "geraet", "stufe", "art", "von", "bis", "z", "fahrzeuge_je_stunde_vorher", "fahrzeuge_je_stunde_nachher", "tempo_diff_kmh", "tvd",
        "wechsel_im_tagesverlauf", "beleg", "aktionstag_mit", "gehend_in_luecke"])
    for g in einsaetze.get("geraete", []):
        for k in g["bewegungen"]:
            fz = k.get("fz_h") or [None, None]
            w_w.writerow([g["geraet"], k["stufe"], k["art"], k["von"], k["bis"], _zelle(k.get("z")), _zelle(fz[0]), _zelle(fz[1]),
                          _zelle(k.get("tempo_diff")), _zelle(k.get("tvd")), k.get("tagesprobe") or "", k.get("beleg") or "", " ".join(k.get("mit") or []),
                          _zelle(k.get("gehend_in_luecke"))])
    fh_w.close()
    einschwingen_schreiben(ziel, einsaetze)
    return n_e, n_s, n_b, n_k


def _je_tag(f):
    """Fahrzeuge je Tag laut Verwaltung: {'gesamt': n} -> 'n', je Richtung -> 'kommend n | gehend m'."""
    if not isinstance(f, dict):
        return _zelle(f)
    if set(f) == {"gesamt"}:
        return _zelle(f["gesamt"])
    return " | ".join(f"{k} {_zelle(f[k])}" for k in sorted(f, key=lambda k: (k != "kommend", k)))


def staedtische_schreiben(ziel, einsaetze, w_k):
    """auswertungen-stadt.csv (je staedtischer Auswertung) und ihre Kennzahlen in kennzahlen.csv (bereich = stadt). Gibt (Zeilen, Zeilen der
    Kennzahlen) zurueck."""
    fh, w = _schreiber(os.path.join(ziel, "auswertungen-stadt.csv"), [
        "stadt_id", "auslesung_ids", "standort_seite", "standort_name", "geraet", "fahrtrichtung", "tempolimit_kmh", "zeitraum_quelle",
        "zeitraum_von", "zeitraum_bis", "daten_von", "daten_bis", "bezeichnung_verwaltung", "v85_verwaltung_kmh", "mittel_verwaltung_kmh",
        "fahrzeuge_je_tag_verwaltung", "abschnitte", "eigen_ids", "fahrzeuge_ohne_eigene_auswertung_dieses_standorts",
        "fahrzeuge_der_eigenen_auswertung_ausserhalb", "bewegungen_im_zeitraum", "gehend"])
    n = n_k = 0
    for s in einsaetze.get("staedtische", []):
        v = s.get("verwaltung") or {}
        p = s.get("pdf") or {}
        ab = " | ".join(f'{a["von"]}..{a["bis"]}: ' + ", ".join(f'{x["eigen"] or "keine"} {x["fahrzeuge"]}' for x in a["anteile"])
                        for a in s["abschnitte"])
        bew = " | ".join(f'{b["stufe"]} {b["von"]}..{b["bis"]}' for b in s["bewegungen"])
        z = s.get("zeitraum") or [None, None]
        w.writerow([s["id"], " ".join(s["auslesungen"]), _zelle(s["seite"]), s["name"], s["geraet"], s["fahrtrichtung"], _zelle(s["limit"]),
                    s["quelle"], _zelle(z[0]), _zelle(z[1]), _zelle(s["von_zeit"]), _zelle(s["bis_zeit"]),
                    v.get("bezeichnung") or p.get("bezeichnung") or "", _zelle(v.get("v85_kmh")), _zelle(v.get("mittel_kmh")),
                    _je_tag(v.get("fahrzeuge_je_tag")), ab, " ".join(s["eigene"]), s["fremd_fahrzeuge"], s["weggelassen_fahrzeuge"], bew,
                    1 if (s.get("gehend") or {}).get("kennzahlen") else 0])
        n += 1
        k = s.get("kennzahlen")
        if k:
            for zr in ZEITRAEUME:
                w_k.writerow([s["id"], "stadt", "", zr] + kennzahlen(k["bereinigt"] if zr == "alle" else (k["teilzeitraeume"] or {}).get(zr)))
                n_k += 1
    fh.close()
    return n, n_k


def einschwingen_schreiben(ziel, einsaetze):
    """einschwingen.csv (je Abschnitt einer eigenen Auswertung: Beginn, Art der Aenderung, Urteil) und einschwingen-schritte.csv (je Schritt)."""
    fh_a, w_a = _schreiber(os.path.join(ziel, "einschwingen.csv"), [
        "eigen_id", "abschnitt_nr", "beginn", "zeit_genau", "grenze", "aenderung", "menge_ln", "tagesgang_tvd", "spitze_vorher", "spitze_nachher",
        "tempo_median_diff_kmh", "tempo_faktor", "anteil_sofort", "werktage_vorher", "werktage_nachher", "schritt_tage", "fahrzeuge_je_tag", "urteil",
        "stabil_tage"] + [f"{g}_{k}" for g in ("mittel", "v85", "v95") for k in ("stand", "schwankung", "abweichung_erster", "a", "tau", "dbic")])
    fh_s, w_s = _schreiber(os.path.join(ziel, "einschwingen-schritte.csv"), [
        "eigen_id", "abschnitt_nr", "von_tag", "bis_tag", "von", "bis", "fahrzeuge", "mittel_kmh", "v85_kmh", "v95_kmh", "abdeckung"])
    for e in einsaetze.get("einsaetze", []):
        for a in e["abschnitte"]:
            es = a.get("einschwingen") or {}
            g = a["grenze_davor"]
            k = g.get("aenderung") or {}
            w_a.writerow([e["id"], a["nr"], es.get("beginn", ""), _zelle(es.get("zeit_genau")), g["art"], k.get("klasse", "")]
                         + [_zelle(k.get(x)) for x in ("menge", "tvd_profil", "spitze_vor", "spitze_nach", "tempo", "faktor", "sofort", "tage_vor",
                                                        "tage_nach")]
                         + [_zelle(es.get(x)) for x in ("schritt_tage", "fahrzeuge_je_tag", "urteil", "stabil_tage")]
                         + [_zelle((es.get(gr) or {}).get(x)) for gr in ("mittel", "v85", "v95")
                            for x in ("stand", "schwankung", "abweichung_erster", "a", "tau", "dbic")])
            for s in es.get("schritte", []):
                w_s.writerow([e["id"], a["nr"], _zelle(s["von_tag"]), _zelle(s["bis_tag"]), s["von"], s["bis"], s["fahrzeuge"], _zelle(s["mittel"]),
                              _zelle(s["v85"]), _zelle(s["v95"]), _zelle(s["abdeckung"])])
    fh_a.close()
    fh_s.close()


def saettigung_schreiben(ziel, eintraege):
    """saettigung.csv: je eigener Auswertung und Richtung die Blindzeit und der geschaetzte Anteil nicht erfasster Fahrzeuge (saettigung.py)."""
    fh, w = _schreiber(os.path.join(ziel, "saettigung.csv"), ["eigen_id", "richtung"] + list(saettigung.SPALTEN))
    zeilen = [[eid, r] + [x[r][k] for k in saettigung.SPALTEN] for eid, x in sorted(eintraege.items()) for r in ("kommend", "gehend") if r in x]
    w.writerows(zeilen)
    fh.close()
    return len(zeilen)


def _grenze(g):
    """Beginn oder Ende einer eigenen Auswertung (einsaetze.py) als kurze Zelle: Art, bei einer Bewegung Stufe und Zeit."""
    if not g:
        return ""
    if g["art"] == "bewegung" and g.get("bewegung"):
        b = g["bewegung"]
        return f'{b["stufe"]} {b["von"]}..{b["bis"]}'
    return g["art"] + (f' {g["datum"]}' if g.get("datum") else "")


def bauen(auswertung, metadaten, uhr, aggregat_ordner, ziel, einsaetze=None):
    """Schreibt alle Dateien nach <ziel>. Gibt eine Kurzfassung {Datei: Zeilen} zurueck. einsaetze: einsaetze.json (einsaetze.py) oder None."""
    einhaltung.streiche_auslesungen(auswertung)
    einhaltung.streiche_auswertungen(einsaetze)
    einsatz_von = einsatz_je_stunde(einsaetze)
    os.makedirs(os.path.join(ziel, "stunden"), exist_ok=True)
    stunde_zeitraum = aggregat.zeitraum_je_stunde(gruppen.ZEITSCHEIBEN)
    zaehler = {}

    fh_m, w_m = _schreiber(os.path.join(ziel, "auslesungen.csv"), [
        "auslesung_id", "standort_seite", "standort_name", "ordner", "datei", "geraet", "tempolimit_kmh", "tempolimit_quelle", "strasse", "lage_breite",
        "lage_laenge", "lage_unsicherheit_m", "lage_sicherheit", "fahrtrichtung", "beidseitige_messung", "verdeckte_messung", "messzeitraum_von", "messzeitraum_bis",
        "fahrzeuge_in_datei", "fahrzeuge_gehend_in_datei", "fahrzeuge_ohne_nutzbare_zeit", "rauschen_abgezogen", "regenanteil_abgezogen", "wetterstation", "wetterstation_abstand_km", "fahrzeuge_im_aggregat",
        "uhr_nutzbarkeit", "uhr_bewertung", "abschnitte", "bezeichnung_verwaltung", "limitwechsel", "verkehrsfluss"])
    fh_a, w_a = _schreiber(os.path.join(ziel, "abschnitte.csv"), [
        "auslesung_id", "abschnitt_nr", "von", "bis", "tage", "fahrzeuge", "bruch_wahrscheinlichkeit", "anmerkung"])
    fh_k, w_k = _schreiber(os.path.join(ziel, "kennzahlen.csv"), KOPF_KENNZAHLEN + KENNZAHLEN)
    fh_t, w_t = _schreiber(os.path.join(ziel, "tage.csv"), ["auslesung_id", "abschnitt_nr", "datum", "wochentag", "ferien", "feiertag"] + KENNZAHLEN)
    fh_l, w_l = _schreiber(os.path.join(ziel, "luecken.csv"), ["auslesung_id", "von_utc", "bis_utc", "stunden"])
    gesamt, w_g = _schreiber_gz(os.path.join(ziel, "stunden.csv.gz"), aggregat.SPALTEN_STUNDEN)
    n = {k: 0 for k in ("auslesungen", "abschnitte", "kennzahlen", "tage", "luecken", "stunden")}
    for slug, name, rels in seiten_bauen.standortgruppen(auswertung, metadaten):
        fh_s, w_s = _schreiber_gz(os.path.join(ziel, "stunden", slug + ".csv.gz"), aggregat.SPALTEN_STUNDEN)
        for rel in rels:
            for r in [z for z in auswertung["standorte"] if z["standort"] == rel]:
                mid = seiten_bauen.messung_id(rel, r["datei"])
                pfad = os.path.join(aggregat_ordner, rel.replace("/", os.sep), os.path.splitext(r["datei"])[0] + ".aggregat.json")
                agg = None
                if os.path.exists(pfad):
                    with open(pfad, encoding="utf-8") as fh:
                        agg = json.load(fh)
                bz = (r.get("bereinigt") or {}).get("messzeitraum") or r.get("messzeitraum") or {}
                liste = (r.get("abschnitte") or {}).get("liste") or []
                meta_messung = next((m for m in ((metadaten.get("standorte") or {}).get(rel) or {}).get("messungen", []) if m["datei"] == r["datei"]), {})
                verw = " | ".join(v["bezeichnung"] for v in meta_messung.get("verwaltung", []) if v.get("bezeichnung"))
                urteil = gesamturteil(((uhr.get("dateien") or {}).get(f'{rel}/{r["datei"]}') or {}).get("abschnitte", []))
                rb = r.get("rauschen") or {}
                lage = ((metadaten.get("standorte") or {}).get(rel) or {}).get("standort") or {}  # geschaetzt, docs/standorte.md
                beidseitig = lage.get("beidseitige_messung")
                w_m.writerow([mid, slug, name, rel, r["datei"], (r.get("geraet") or "").strip(), _zelle(r.get("tempolimit_kmh")), _zelle(r.get("tempolimit_quelle")),
                              _zelle(lage.get("strasse")), _zelle(lage.get("breite")), _zelle(lage.get("laenge")), _zelle(lage.get("unsicherheit_m")),
                              _zelle(lage.get("sicherheit")), ", ".join(seiten_bauen.fahrtrichtungen(meta_messung, rel)),
                              "" if beidseitig is None else int(bool(beidseitig)),
                              int(bool((meta_messung.get("geraet") or {}).get("verdeckte_messung"))), (bz.get("start") or "")[:10], (bz.get("ende") or "")[:10], r.get("fahrzeuge_in_datei"),
                              r.get("fahrzeuge_gehend_in_datei") or 0, (r.get("uhr") or {}).get("fahrzeuge_ohne_nutzbare_zeit"), rb.get("abgezogen_fahrzeuge") or 0,
                              (rb.get("regen") or {}).get("abgezogen_fahrzeuge") or 0,
                              ((rb.get("regen") or {}).get("wetterstation") or {}).get("name", ""),
                              _zelle(((rb.get("regen") or {}).get("wetterstation") or {}).get("abstand_km")),
                              (r.get("bereinigt") or {}).get("anzahl_fahrzeuge") or 0, (r.get("uhr") or {}).get("nutzbarkeit"),
                              urteil[0] if urteil else "", len(liste) or 1, verw, (limitwechsel.pruefe(rel) or {}).get("stufe", ""), verkehrsfluss.pruefe(rel)["stufe"]])
                n["auslesungen"] += 1
                if not liste:
                    von, bis = (bz.get("start") or "")[:10], (bz.get("ende") or "")[:10]
                    tage = (dt.date.fromisoformat(bis) - dt.date.fromisoformat(von)).days + 1 if von and bis else ""
                    w_a.writerow([mid, 1, von, bis, tage, (r.get("bereinigt") or {}).get("anzahl_fahrzeuge") or 0, "",
                                  "nicht prüfbar" if (r.get("abschnitte") or {}).get("geprueft") is False else "kein Bruch erkannt"])
                    n["abschnitte"] += 1
                for a in liste:
                    b = a.get("beginn") or {}
                    anm = "Bruch davor" if b.get("art") == "Bruch" else "Beginn der Auslesung"
                    w_a.writerow([mid, a["nr"], a["von"], a["bis"], a["tage"], a.get("anzahl_fahrzeuge") or 0, _zelle(b.get("wahrscheinlichkeit")), anm])
                    n["abschnitte"] += 1
                # Kennzahlen (ganze Auslesung: nutzbare Zeit, nach Abzug; je Abschnitt; je Zeitraum), Tage, Luecken, Stunden
                messung_schreiben(mid, r, agg, (w_k, w_t, w_l, w_s, w_g), n, stunde_zeitraum, einsatz_von.get(mid))
        fh_s.close()
    if einsaetze:
        n["auswertungen_eigen"], n["auswertungen_stadt"], n["brueche"], k = einsaetze_schreiben(ziel, einsaetze, auswertung, w_k)
        n["kennzahlen"] += k
        n.update(auswertung_stunden_schreiben(os.path.join(aggregat_ordner, "einsaetze.aggregat.json"), ziel, stunde_zeitraum))
    for fh in (fh_m, fh_a, fh_k, fh_t, fh_l):
        fh.close()
    gesamt.close()
    n.update({"gehend/" + k: x for k, x in gehend_bauen(auswertung, metadaten, aggregat_ordner, os.path.join(ziel, GEHEND), einsaetze,
                                                                  einsatz_von, stunde_zeitraum).items()})
    return n


def messung_schreiben(mid, r, agg, schreiber, n, stunde_zeitraum, einsatz=None):
    """Kennzahlen (ganze Auslesung und je Abschnitt, je Zeitraum), Tage, Luecken und Stunden einer Auslesung; r: Auswertung einer Seite (die
    Zeile der Auslesung oder ihr Block "gehend"), agg: ihr Aggregat oder None. schreiber: (kennzahlen, tage, luecken, stunden des Standorts,
    alle Stunden)."""
    w_k, w_t, w_l, w_s, w_g = schreiber
    liste = (r.get("abschnitte") or {}).get("liste") or []
    quellen = [("auslesung", "", r.get("bereinigt") or {}, r.get("teilzeitraeume") or {})]
    if liste:
        quellen += [("abschnitt", a["nr"], a, a.get("teilzeitraeume") or {}) for a in liste]
    else:
        quellen.append(("abschnitt", 1, r.get("bereinigt") or {}, r.get("teilzeitraeume") or {}))
    for bereich, nr, block, teil in quellen:
        for zr in ZEITRAEUME:
            w_k.writerow([mid, bereich, nr, zr] + kennzahlen(block if zr == "alle" else teil.get(zr)))
            n["kennzahlen"] += 1
    je_nr = {a["nr"]: a for a in liste}

    def ohne_quote(nr):
        return "einhaltung_erst_ab_kmh" in je_nr.get(nr, r)
    if agg:
        for t in agg["tage"]:
            wt, fe, ft = tage_flags(t[1])
            # Spalten wie KENNZAHLEN ohne die Raten; ohne Aussage zur Einhaltung bleiben die beiden Quoten am Ende leer (einhaltung.py)
            w_t.writerow([mid, t[0], t[1], wt, fe, ft] + (t[2:7] + ["", ""] if ohne_quote(t[0]) else t[2:]))
            n["tage"] += 1
        for lk in agg["luecken"]:
            w_l.writerow([mid] + lk)
            n["luecken"] += 1
        for z in stunden_zeilen(mid, agg, stunde_zeitraum, einsatz):
            w_s.writerow(z)
            w_g.writerow(z)
            n["stunden"] += 1


def auswertung_stunden_schreiben(pfad, ziel, stunde_zeitraum):
    """auswertungen-eigen-stunden.csv.gz und auswertungen-stadt-stunden.csv.gz aus dem Aggregat der Auswertungen (einsaetze.py: eigener
    Rauschboden- und Regenabzug; IDs e-... und s-...); {Name: Zahl der Zeilen}."""
    if not os.path.exists(pfad):
        return {}
    with open(pfad, encoding="utf-8") as fh:
        agg_e = json.load(fh)
    out = {}
    for art, kopf, praefix in (("eigen", SPALTEN_EIGEN_STUNDEN, "e-"), ("stadt", SPALTEN_STADT_STUNDEN, "s-")):
        fh_e, w_e = _schreiber_gz(os.path.join(ziel, f"auswertungen-{art}-stunden.csv.gz"), kopf)
        n = 0
        for eid in sorted(x for x in agg_e if x.startswith(praefix)):
            for z in agg_e[eid]:
                datum, stunde, versatz, nr, voll, klasse, flach = z[:7]
                maske, ohne = (z[7], z[8]) if len(z) > 8 else (None, None)
                minuten = "" if maske is None else 10 * bin(maske).count("1")
                ohne = dict(zip(ohne[0::2], ohne[1::2])) if ohne is not None else None
                wt, fe, ft = tage_flags(datum)
                for i in range(0, len(flach), 2):
                    w_e.writerow([eid, nr, datum, wt, stunde, _zelle(versatz), stunde_zeitraum[stunde], fe, ft, voll,
                                  "" if klasse is None else klasse, minuten, flach[i], flach[i + 1], "" if ohne is None else ohne.get(flach[i], 0)])
                    n += 1
        fh_e.close()
        out[f"{art}_stunden"] = n
    return out


GEHEND = "gehend"


def gehend_bauen(auswertung, metadaten, aggregat_ordner, ziel, einsaetze, einsatz_von, stunde_zeitraum):
    """Die Richtung gehend (Gegenverkehr; sieht die Anzeige nicht) in <ziel>: dieselben Dateien und Spalten wie fuer die
    Richtung kommend, nur fuer Auslesungen und Auswertungen, in denen sie aufgezeichnet ist. Die Grenzen (Abschnitte, Brueche, Bewegungen, Auswertungen) sind dieselben
    und stehen nur im Hauptordner. Gibt {Datei: Zeilen} zurueck."""
    os.makedirs(os.path.join(ziel, "stunden"), exist_ok=True)
    fh_k, w_k = _schreiber(os.path.join(ziel, "kennzahlen.csv"), KOPF_KENNZAHLEN + KENNZAHLEN)
    fh_t, w_t = _schreiber(os.path.join(ziel, "tage.csv"), ["auslesung_id", "abschnitt_nr", "datum", "wochentag", "ferien", "feiertag"] + KENNZAHLEN)
    fh_l, w_l = _schreiber(os.path.join(ziel, "luecken.csv"), ["auslesung_id", "von_utc", "bis_utc", "stunden"])
    gesamt, w_g = _schreiber_gz(os.path.join(ziel, "stunden.csv.gz"), aggregat.SPALTEN_STUNDEN)
    n = {k: 0 for k in ("auslesungen", "kennzahlen", "tage", "luecken", "stunden")}
    for slug, _name, rels in seiten_bauen.standortgruppen(auswertung, metadaten):
        fh_s = w_s = None
        for rel in rels:
            for r in [z for z in auswertung["standorte"] if z["standort"] == rel and z.get("gehend")]:
                if fh_s is None:
                    fh_s, w_s = _schreiber_gz(os.path.join(ziel, "stunden", slug + ".csv.gz"), aggregat.SPALTEN_STUNDEN)
                mid = seiten_bauen.messung_id(rel, r["datei"])
                pfad = os.path.join(aggregat_ordner, rel.replace("/", os.sep), os.path.splitext(r["datei"])[0] + ".aggregat.json")
                agg = None
                if os.path.exists(pfad):
                    with open(pfad, encoding="utf-8") as fh:
                        agg = json.load(fh).get("gehend")
                messung_schreiben(mid, r["gehend"], agg, (w_k, w_t, w_l, w_s, w_g), n, stunde_zeitraum, einsatz_von.get(mid))
                n["auslesungen"] += 1
        if fh_s is not None:
            fh_s.close()
    if einsaetze:
        for bereich, e in [("eigen", x) for x in einsaetze.get("einsaetze", [])] + [("stadt", x) for x in einsaetze.get("staedtische", [])]:
            k = (e.get("gehend") or {}).get("kennzahlen")
            if not k:
                continue
            for zr in ZEITRAEUME:
                w_k.writerow([e["id"], bereich, "", zr] + kennzahlen(k["bereinigt"] if zr == "alle" else (k["teilzeitraeume"] or {}).get(zr)))
                n["kennzahlen"] += 1
        n.update(auswertung_stunden_schreiben(os.path.join(aggregat_ordner, "einsaetze-gehend.aggregat.json"), ziel, stunde_zeitraum))
        # Einschwingen der Richtung gehend: gleicher Beginn wie die Richtung kommend; die Art der Aenderung gibt es nur dort
        nur_r = {"einsaetze": []}
        for e in einsaetze.get("einsaetze", []):
            es_von = {x["nr"]: x["einschwingen"] for x in (e.get("gehend") or {}).get("abschnitte") or []}
            if es_von:
                nur_r["einsaetze"].append({"id": e["id"], "abschnitte": [
                    dict(a, einschwingen=es_von.get(a["nr"]), grenze_davor={"art": a["grenze_davor"]["art"]}) for a in e["abschnitte"]]})
        einschwingen_schreiben(ziel, nur_r)
    for fh in (fh_k, fh_t, fh_l, gesamt):
        fh.close()
    return n


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--auswertung", required=True, help="auswertung.json von dsd2csv.py")
    ap.add_argument("--aggregat", required=True, help="Ordner mit den Zwischenstaenden (dsd2csv.py --aggregat)")
    ap.add_argument("--metadaten", default=os.path.join(HIER, "belege", "metadaten.json"))
    ap.add_argument("--uhr", default=os.path.join(HIER, "belege", "uhr-bewertung.json"))
    ap.add_argument("--ziel", required=True, help="Ausgabeordner (zum Beispiel _site/daten)")
    ap.add_argument("--einsaetze", help="einsaetze.json (einsaetze.py); Standard: neben der auswertung.json, falls vorhanden")
    a = ap.parse_args()
    daten = []
    for pfad in (a.auswertung, a.metadaten, a.uhr):
        with open(pfad, encoding="utf-8") as fh:
            daten.append(json.load(fh))
    pfad_e = a.einsaetze or os.path.join(os.path.dirname(os.path.abspath(a.auswertung)), "einsaetze.json")
    einsaetze = None
    if os.path.exists(pfad_e):
        with open(pfad_e, encoding="utf-8") as fh:
            einsaetze = json.load(fh)
    n = bauen(daten[0], daten[1], daten[2], a.aggregat, a.ziel, einsaetze)
    n["saettigung"] = saettigung_schreiben(a.ziel, saettigung.lesen(os.path.join(os.path.dirname(os.path.abspath(a.auswertung)), "saettigung.json")))
    print("Daten in %s: %s" % (a.ziel, ", ".join("%s %d" % (k, v) for k, v in n.items())), file=sys.stderr)


if __name__ == "__main__":
    main()
