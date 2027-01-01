#!/usr/bin/env python3
# SPDX-License-Identifier: MIT
# Copyright (c) 2026 Fabian Grewing
"""
dsd2csv.py - wandelt .dsd-Dateien (Dialogdisplay/DataCollect "DSD") in CSV um und wertet sie
je Standort aus (V85/V95/V99, qualifizierte Einhaltungsquote, Einhaltungsquote ohne Toleranz) als YAML.

Dateiformat (durch Analyse ermittelt, nicht offiziell dokumentiert):

  Kopf      6 Byte  "004DSD"
  Konfig    Folge von Key/Value-Records:
              [Typ 1B][0x00][Wertlaenge 1B][Namenslaenge 1B][Name][Wert][2 Byte Pruefsumme]
            Ein 0xFF-Byte trennt Bloecke (Konfig, Aktiv-Flags, Signatur).
  Daten     Folge von Records, jeweils mit CRC-8/MAXIM ueber alle Bytes davor
            (Poly 0x31 reflektiert, Init 0) als letztem Byte:
              Typ 0x0F  Fahrzeug (9 Byte): 0F  v  YY MM DD hh mm ss  crc
                                   v = Geschwindigkeit in km/h (1 Byte), Richtung "kommend" (auf das Display zu)
              Typ 0x11  Fahrzeug (9 Byte): 11  v  YY MM DD hh mm ss  crc
                                   wie 0x0F, Richtung "gehend" (Gegenverkehr, nur bei two_directions_on);
                                   Richtung gehend: eigene Kennzahlen (YAML-Block gehend), in der CSV
                                   Spalte richtung; nie mit der Richtung kommend (0x0F) zusammengelegt
              Typ 0x33  Status  (9 Byte): 33  YY MM DD hh mm ss  x  crc
              Typ 0x20  Status (10 Byte): 20  YY MM DD hh mm ss  x1 x2 crc  (aeltere Firmware)
            Jahr = 2000 + YY. Abschluss mit 0xFF. Records mit falscher CRC werden
            uebersprungen und in den Warnungen gezaehlt.

Tempolimit (fuer die Quoten), in dieser Reihenfolge:
  1. --limit N                        (erzwingt N fuer alle Dateien)
  2. Korrektur aus belege/korrekturen.json: nennt die Mitteilung der Verwaltung ein anderes Limit als die DSD
                                       (metadaten.py, siehe docs/metadaten.md), gilt das Limit der Mitteilung
  3. Konfigurationswert "safety_speed" (damit schaltet das Display Smiley/Frowny; das ist eine Anzeige-Schwelle und
                                       nicht immer das vorgeschriebene Limit; stimmt mit "Vmax StVO" der DataCollect-PDFs ueberein)
  4. Zahl im Geraetenamen ("Tempo30", "Ville Norf 30", ...)

Auswertung je Datei, also je Auslesung (als <name>.yaml neben der CSV). Eine DSD-Datei ist eine Auslesung: alles, was das Geraet seit
dem letzten erfolgreichen Loeschen aufgezeichnet hat. Ausgewertet wird immer die ganze Datei, unabhaengig von Zeitraeumen der Verwaltung
(die staedtischen Auswertungen und die eigenen Auswertungen rechnet einsaetze.py aus dem Gesamtstrom je Geraet, docs/auswertungen.md):
  V85/V95/V99   kleinste Geschwindigkeit, bei der mind. 85/95/99 % der Fahrzeuge <= v
  qualifizierte Einhaltungsquote Anteil mit v - Toleranz <= Limit, massgeblich fuer jede Bewertung (docs/stufen.md)
                                 (Toleranz: 3 km/h unter 100 km/h, ab 100 km/h 3 % aufgerundet)
  Einhaltungsquote ohne Toleranz Anteil mit v <= Limit, nur zur Nachpruefung

Aufruf:
  python3 -I dsd2csv.py datei.dsd                  -> datei.csv + datei.yaml (Kurzstatistik auf stderr)
  python3 -I dsd2csv.py ordner/                    -> rekursiv je DSD eine CSV + YAML daneben,
                                                      dazu auslesungen.yaml, auswertung.json und summary.csv
  python3 -I dsd2csv.py ordner/ -o ausgabe_ordner  -> Ergebnisse unter ausgabe_ordner (Unterordner bleiben erhalten)
  Optionen: --limit 30   Tempolimit fuer alle Dateien erzwingen
            --min-kmh N  zusaetzlich Werte unter N km/h aus der Auswertung nehmen (CSV bleibt vollstaendig); Standard 0.
                         Den verkehrsunabhaengigen Rauschboden (sehr langsame Werte) rechnet rauschen.py heraus.
            --meta       Konfigurationswerte der Datei ausgeben
            --status     Status-Records (0x33/0x20) als eigene CSV mitschreiben
            --keine-csv  keine CSV je Datei schreiben (YAML, Zellen und Zusammenfassungen entstehen trotzdem)
            --cache ORDNER  Zwischenspeicher fuer Ergebnisse je Datei (siehe zwischenspeicher.py)
            --jobs N     N Dateien gleichzeitig auswerten (Standard 1)

Nur Standardbibliothek. Mit "python3 -I" starten, wenn Dateien aus unsicherer
Quelle stammen.
"""
import argparse
import bisect
import collections
import csv
import datetime as dt
import functools
import json
import math
import multiprocessing
import os
import re
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))  # python -I nimmt das Skriptverzeichnis nicht auf
import aggregat  # noqa: E402
import bruch  # noqa: E402
import kalender  # noqa: E402
import gruppen  # noqa: E402
import rauschen  # noqa: E402
import verhalten  # noqa: E402  (numpy nur dort, optional)
import zwischenspeicher  # noqa: E402

MAGIC = b"004DSD"
T_VEH = 0x0F  # Fahrzeug, Richtung kommend
T_GEH = 0x11  # Fahrzeug, Richtung gehend (Gegenverkehr; docs/dsd-format.md)
# Recordlaenge je Typ (inkl. Typ-Byte und CRC): 0x0F/0x11 Fahrzeug, 0x33/0x20 Status
REC_LEN = {0x0F: 9, 0x11: 9, 0x33: 9, 0x20: 10}


def _crc_table():
    t = []
    for i in range(256):
        c = i
        for _ in range(8):
            c = (c >> 1) ^ 0x8C if c & 1 else c >> 1
        t.append(c)
    return t


_T = _crc_table()


def crc8(data):
    """CRC-8/MAXIM (Poly 0x31 reflektiert, Init 0) - Pruefbyte am Recordende."""
    c = 0
    for x in data:
        c = _T[c ^ x]
    return c


def parse(buf, gehend=None):
    """Gibt (meta, fahrzeuge, status, warnungen) zurueck; fahrzeuge sind nur die der Richtung kommend (0x0F).

    gehend: eine Liste, an die die Fahrzeuge der Gegenrichtung (0x11) als (Zeit, v, Position) kommen; Position ist die Zahl der bis
    dahin gelesenen Fahrzeuge der Richtung kommend (Reihenfolge in der Datei, wie bei den Statusrecords)."""
    if not buf.startswith(MAGIC):
        raise ValueError("Kein DSD-Header (004DSD) gefunden")
    meta, veh, status, warn = {}, [], [], []
    p, n = len(MAGIC), len(buf)

    # --- Konfigurationsbloecke ---
    while p < n:
        if buf[p] == 0xFF:
            p += 1
            continue
        if p + 4 > n:
            break
        t, z, vl, nl = buf[p], buf[p + 1], buf[p + 2], buf[p + 3]
        name = buf[p + 4:p + 4 + nl]
        if z != 0 or nl == 0 or not all(32 <= c < 127 for c in name):
            break  # Beginn des Datenteils
        val = buf[p + 4 + nl:p + 4 + nl + vl]
        txt = val.decode("ascii") if val and all(32 <= c < 127 for c in val) else val.hex()
        meta[name.decode()] = txt
        p += 6 + nl + vl
    data_start = p

    # --- Datenrecords (Laenge je Typ, jeder Record per CRC-8 geprueft) ---
    bad_crc = skipped = 0
    while p < n:
        t = buf[p]
        L = REC_LEN.get(t)
        if t == 0xFF and L is None:
            p += 1
            continue
        if L is None or p + L > n:
            skipped += 1
            p += 1
            continue
        r = buf[p:p + L]
        if crc8(r[:-1]) != r[-1]:
            bad_crc += 1
            skipped += 1
            p += 1  # Resynchronisation: Byte fuer Byte weitersuchen
            continue
        try:
            if t == T_VEH:
                v, yy, mo, d, h, mi, s = r[1:8]
                veh.append((dt.datetime(2000 + yy, mo, d, h, mi, s), v))
            elif t == T_GEH:
                v, yy, mo, d, h, mi, s = r[1:8]
                ts = dt.datetime(2000 + yy, mo, d, h, mi, s)
                if gehend is not None:
                    gehend.append((ts, v, len(veh)))
            else:  # Statusrecords: Zeitstempel + Nutzlast
                yy, mo, d, h, mi, s = r[1:7]
                try:
                    ts = dt.datetime(2000 + yy, mo, d, h, mi, s)
                except ValueError:
                    ts = None  # z.B. Geraeteuhr noch nicht gestellt
                # vierter Wert: Anzahl der bis hier gelesenen Fahrzeuge (Reihenfolge in der Datei)
                status.append((ts, t, r[7:-1].hex(), len(veh)))
        except ValueError:
            warn.append(f"Ungueltiger Zeitstempel bei Offset {p}: {r.hex()}")
        p += L
    if skipped:
        warn.append(f"{skipped} Bytes uebersprungen (davon {bad_crc} mit falscher CRC)")
    meta["_data_offset"] = str(data_start)
    return meta, veh, status, warn


def pct(sorted_v, q):
    """Perzentil: kleinste Geschwindigkeit, bei der mind. q% der Fahrzeuge <= v."""
    k = max(0, math.ceil(q / 100 * len(sorted_v)) - 1)
    return sorted_v[k]


def byte_wert(txt):
    """Einbyte-Konfigwert: parse() liefert druckbare Bytes als Zeichen (0x32 -> "2"), sonst als Hex."""
    if not txt:
        return None
    try:
        return ord(txt) if len(txt) == 1 else int(txt, 16)
    except ValueError:
        return None


def tempolimit(meta, override=None, korrektur=None):
    """Gibt (limit, quelle) zurueck: --limit, sonst Korrektur aus den Mitteilungen, sonst safety_speed der DSD, sonst Zahl im Namen.

    Die Korrektur (belege/korrekturen.json, von metadaten.py) gilt nur, wo die Mitteilung der Verwaltung ein anderes Limit
    nennt als die Anzeige-Schwelle in der DSD-Konfiguration.
    """
    if override:
        return override, "parameter"
    if korrektur:
        return korrektur["tempolimit_kmh"], "mitteilung_verwaltung"
    v = byte_wert(meta.get("safety_speed"))
    if v and 10 <= v <= 120:
        return v, "dsd_konfiguration"
    m = re.search(r"(?:tempo|\b)\s*(\d{2,3})\s*(?:km|$)?", meta.get("name", ""), re.I)
    if m and 10 <= int(m.group(1)) <= 120:
        return int(m.group(1)), "geraetename"
    return None, None


def toleranz(v):
    """Messtoleranz: 3 km/h unter 100 km/h, ab 100 km/h 3 % (aufgerundet)."""
    return 3 if v < 100 else math.ceil(0.03 * v)


def eingehalten_bis(limit):
    """Groesste ganze Geschwindigkeit, die noch als eingehalten zaehlt: Tempolimit + 3 km/h, erst ab Limit 97 etwas mehr (3 %)."""
    v = limit
    while v + 1 - toleranz(v + 1) <= limit:
        v += 1
    return v


def stats(veh, limit=None, min_kmh=0):
    veh = [x for x in veh if x[1] >= min_kmh]
    v = sorted(x[1] for x in veh)
    if not v:
        return {}
    n = len(v)
    s = {
        "anzahl_fahrzeuge": n,
        "messzeitraum": {"start": min(x[0] for x in veh).isoformat(sep=" "),
                         "ende": max(x[0] for x in veh).isoformat(sep=" ")},
        "geschwindigkeit_kmh": {
            "mittel": round(sum(v) / n, 2), "maximal": v[-1],
            "v85": pct(v, 85), "v95": pct(v, 95), "v99": pct(v, 99),
        },
    }
    if limit:
        ueber = sum(1 for x in v if x > limit)
        ueber_tol = sum(1 for x in v if x - toleranz(x) > limit)
        s["einhaltung"] = {
            "qualifizierte_einhaltungsquote_prozent": round(100 * (n - ueber_tol) / n, 2),
            "anzahl_ueber_limit_plus_toleranz": ueber_tol,
            "einhaltungsquote_ohne_toleranz_prozent": round(100 * (n - ueber) / n, 2),
            "anzahl_ueber_limit_ohne_toleranz": ueber,
        }
    return s


def yaml_skalar(x):
    if x is None:
        return "null"
    if isinstance(x, bool):
        return "true" if x else "false"
    if isinstance(x, (int, float)):
        return repr(x)
    return json.dumps(x, ensure_ascii=False)  # JSON-String ist gueltiges YAML


def yaml_zeilen(obj, einzug=0):
    pad = "  " * einzug
    zeilen = []
    for k, x in obj.items():
        if isinstance(x, dict):
            zeilen.append(f"{pad}{k}:")
            zeilen += yaml_zeilen(x, einzug + 1)
        elif isinstance(x, list) and not x:
            zeilen.append(f"{pad}{k}: []")
        elif isinstance(x, list) and all(isinstance(i, int) and not isinstance(i, bool) for i in x):
            zeilen.append(f"{pad}{k}: [{', '.join(str(i) for i in x)}]")  # Zahlenlisten (Histogramm) in einer Zeile
        elif isinstance(x, list) and k in ("profil", "tagesgang", "cv_gewinn") and all(i is None or isinstance(i, (int, float)) for i in x):
            zeilen.append(f"{pad}{k}: [{', '.join(yaml_skalar(i) for i in x)}]")  # Verhaltensgruppen: Profile und Tagesgang
        elif isinstance(x, list):
            zeilen.append(f"{pad}{k}:")
            for item in x:
                if isinstance(item, dict):
                    sub = yaml_zeilen(item)
                    zeilen.append(f"{pad}  - {sub[0]}")
                    zeilen += [f"{pad}    {z}" for z in sub[1:]]
                else:
                    zeilen.append(f"{pad}  - {yaml_skalar(item)}")
        else:
            zeilen.append(f"{pad}{k}: {yaml_skalar(x)}")
    return zeilen


def schreibe_yaml(pfad, zeilen):
    with open(pfad, "w", encoding="utf-8", newline="\n") as f:
        f.write("\n".join(zeilen) + "\n")


def standort_slug(standort):
    """Dateiname der Detailseite eines Standortordners: "Stationär_Villestraße/FR GV" -> "stationaer-villestrasse-fr-gv"."""
    t = standort.lower()
    for a, b in (("ä", "ae"), ("ö", "oe"), ("ü", "ue"), ("ß", "ss")):
        t = t.replace(a, b)
    return re.sub(r"[^a-z0-9]+", "-", t).strip("-")


def flach(obj, prefix=""):
    """Verschachteltes Dict -> flaches Dict (fuer summary.csv)."""
    out = {}
    for k, x in obj.items():
        if k in ("histogramm", "spektrum"):
            continue  # Zaehllisten stehen nur in der YAML
        if isinstance(x, dict):
            out.update(flach(x, f"{prefix}{k}."))
        elif isinstance(x, list):
            # Listen aus Text als eine Zelle; Listen aus Dicts (z.B. Uhr-Segmente) nur in der YAML
            if all(not isinstance(i, dict) for i in x):
                out[prefix + k] = "; ".join(str(i) for i in x)
        else:
            out[prefix + k] = x
    return out


# --- Geraeteuhr: Zeitumstellung, Uhr-Segmente, Plausibilitaet ------------------------------
# Befund (siehe docs/dsd-format.md): Die Geraete stellen nie auf Sommerzeit um, auch nicht bei
# dst_on=01. Die Uhr wird bei der Inbetriebnahme auf Ortszeit gestellt und laeuft danach durch.
# Ortszeit = Geraetezeit + (Versatz der Ortszeit zu UTC am Fahrzeugzeitpunkt - Versatz bei Segmentbeginn).

EPOCHE = dt.datetime(2000, 1, 1)
WERKSDATUM = dt.datetime(2020, 1, 1, 12, 0, 0)  # Standarduhr nach Reset (Toleranz 10 Minuten)
UHR_JAHRE = (2020, 2030)  # Zeitstempel ausserhalb gelten als unplausibel
SPRUNG_TOLERANZ = dt.timedelta(seconds=120)  # kleinere Rueckspruenge zaehlen nicht als Uhrsprung
LUECKE_MAX = dt.timedelta(days=3)  # laengere Luecke in der Aufzeichnung beginnt ein neues Segment
NACHT_MAX = 0.15  # mehr Fahrzeuge zwischen 0 und 5 Uhr Ortszeit: Uhr vermutlich um Stunden verstellt
UMSTELLUNG_MAX_MIN = 45  # Tagesgang nach der Korrektur um mehr verschoben: Korrektur passt nicht
MIN_FAHRZEUGE_PRUEFUNG = 3000  # darunter keine Tagesgang-Pruefung
def _scheibe(von, bis):
    stunden_ = frozenset(gruppen.stunden(von, bis))
    return lambda c: c.hour in stunden_


TEILZEITRAEUME = {name: (f"{von:02d}:00 bis {bis:02d}:00 Uhr Ortszeit, alle Tage", _scheibe(von, bis))
                  for name, von, bis in gruppen.ZEITSCHEIBEN}
TEILZEITRAEUME["schulweg"] = ("07:00 bis 08:00 Uhr Ortszeit, Montag bis Freitag", lambda c: c.hour == 7 and c.weekday() < 5)


@functools.lru_cache(maxsize=None)
def _sommerzeit_utc(jahr):
    """Beginn und Ende der Sommerzeit (EU-Regel): letzter Sonntag im Maerz/Oktober, 01:00 UTC."""
    def sonntag(monat):
        d = dt.date(jahr, monat, 31)
        while d.weekday() != 6:
            d -= dt.timedelta(days=1)
        return dt.datetime(d.year, d.month, d.day, 1)
    return sonntag(3), sonntag(10)


def utc_versatz_h(utc):
    """Versatz der deutschen Ortszeit zu UTC in Stunden: 2 (MESZ) oder 1 (MEZ)."""
    beginn, ende = _sommerzeit_utc(utc.year)
    return 2 if beginn <= utc < ende else 1


def ortszeit_zu_utc(lokal):
    for off in (2, 1):
        u = lokal - dt.timedelta(hours=off)
        if utc_versatz_h(u) == off:
            return u
    return lokal - dt.timedelta(hours=1)  # nicht existierende Stunde beim Vorstellen


def geraet_zu_ortszeit(versatz_h):
    """Funktion Geraetezeit -> Ortszeit fuer eine Uhr, die mit dem UTC-Versatz versatz_h gestellt wurde."""
    start_off = dt.timedelta(hours=versatz_h)
    h1, h2 = dt.timedelta(hours=1), dt.timedelta(hours=2)

    def f(geraet):
        u = geraet - start_off
        return u + (h2 if utc_versatz_h(u) == 2 else h1)
    return f


def _fremd_im_nachbarn(secs, fenster=50, schwelle=86400):
    """True = Zeitstempel liegt hoechstens einen Tag neben dem gleitenden Median seiner Nachbarn."""
    n = len(secs)
    ok = [True] * n
    if not n:
        return ok
    win = sorted(secs[:fenster + 1])
    for i in range(n):
        ok[i] = abs(secs[i] - win[len(win) // 2]) <= schwelle
        j = i + fenster + 1
        if j < n:
            bisect.insort(win, secs[j])
        k = i - fenster
        if k >= 0:
            del win[bisect.bisect_left(win, secs[k])]
    return ok


def uhr_segmente(veh, status):
    """Zerlegt die Aufzeichnung (Dateireihenfolge, Fahrzeuge + 10-Minuten-Heartbeats) in Uhr-Segmente."""
    beats = [(pos, ts) for ts, t, _, pos in status if t == 0x33 and ts]
    seq = []  # (Zeitstempel, Fahrzeugindex oder -1 fuer Heartbeat)
    b = 0
    for i, (ts, _) in enumerate(veh):
        while b < len(beats) and beats[b][0] <= i:
            seq.append((beats[b][1], -1))
            b += 1
        seq.append((ts, i))
    seq += [(ts, -1) for _, ts in beats[b:]]
    ok = _fremd_im_nachbarn([(ts - EPOCHE).total_seconds() for ts, _ in seq])
    segs, cur, prev = [], None, None
    for (ts, idx), gut in zip(seq, ok):
        if not gut:
            continue  # einzelne Ausreisser-Zeitstempel (z.B. Jahr 2255) bilden kein Segment
        if prev is not None and (ts < prev - SPRUNG_TOLERANZ or ts > prev + LUECKE_MAX):
            segs.append(cur)
            cur = None
        if cur is None:
            cur = {"start": ts, "ende": ts, "idx": [], "heartbeats": 0}
        cur["start"], cur["ende"] = min(cur["start"], ts), max(cur["ende"], ts)
        if idx >= 0:
            cur["idx"].append(idx)
        else:
            cur["heartbeats"] += 1
        prev = ts
    if cur:
        segs.append(cur)
    return segs


def tagesgang(zeiten):
    """Werktags-Tagesgang in 96 Viertelstunden (Anteile, leicht geglaettet) und Anzahl Werktage."""
    c, tage = [0] * 96, set()
    for t in zeiten:
        if t.weekday() < 5:
            c[(t.hour * 60 + t.minute) // 15] += 1
            tage.add(t.date())
    s = sum(c)
    if not s:
        return None, 0
    c = [x / s for x in c]
    return [(c[i - 1] + 2 * c[i] + c[(i + 1) % 96]) / 4 for i in range(96)], len(tage)


def _pearson(x, y):
    mx, my = sum(x) / len(x), sum(y) / len(y)
    sxy = sum((a - mx) * (b - my) for a, b in zip(x, y))
    sx = math.sqrt(sum((a - mx) ** 2 for a in x))
    sy = math.sqrt(sum((b - my) ** 2 for b in y))
    return sxy / (sx * sy) if sx and sy else 0


def tagesgang_verschiebung_min(vorher, nachher):
    """Um wie viele Minuten liegt der Werktags-Tagesgang 'nachher' spaeter als 'vorher' (None: zu wenig Daten)."""
    if len(vorher) < MIN_FAHRZEUGE_PRUEFUNG or len(nachher) < MIN_FAHRZEUGE_PRUEFUNG:
        return None
    pv, dv = tagesgang(vorher)
    pn, dn = tagesgang(nachher)
    if pv is None or pn is None or dv < 10 or dn < 10:
        return None
    beste = max(range(-8, 9), key=lambda k: _pearson([pv[(i - k) % 96] for i in range(96)], pn))
    return beste * 15


def letzter_sonntag(jahr, monat):
    d = dt.date(jahr, monat, 31)
    while d.weekday() != 6:
        d -= dt.timedelta(days=1)
    return d


def umstellungs_pruefung(ortszeiten, start, ende):
    """Tagesgang 35 Tage vor/nach jeder Zeitumstellung im Segment (in Ortszeit, sollte ~0 min Versatz haben)."""
    erg = []
    for jahr in range(start.year, ende.year + 1):
        for monat in (3, 10):
            tag = letzter_sonntag(jahr, monat)
            if not (start.date() + dt.timedelta(days=7) < tag < ende.date() - dt.timedelta(days=7)):
                continue
            t0 = dt.datetime(tag.year, tag.month, tag.day)
            w = dt.timedelta(days=35)
            vor = [c for c in ortszeiten if t0 - w <= c < t0]
            nach = [c for c in ortszeiten if t0 + dt.timedelta(days=1) <= c < t0 + dt.timedelta(days=1) + w]
            abw = tagesgang_verschiebung_min(vor, nach)
            if abw is not None:
                erg.append({"datum": tag.isoformat(), "abweichung_min": abw})
    return erg


def bewerte_segmente(segs, veh):
    """Erste Einstufung der Uhr-Segmente (veraendert segs).

    Setzt je Segment: bewertung (None = nur Heartbeats, "werksdatum", "ungueltiges_datum", "gueltig",
    "auffaellig"), grund, sprung_min (Abstand zum vorigen glaubwuerdigen Segment) und fuer Segmente
    mit gueltigem Datum utc_versatz_h, ortszeit (umgerechnete Zeiten), nachtanteil_prozent und
    zeitumstellung (Pruefung des Tagesgangs vor und nach jeder Umstellung).
    """
    vorher = None  # letztes glaubwuerdiges Segment: Datum plausibel, keine zurueckgesetzte Standarduhr
    anker_h = None  # UTC-Versatz, mit dem die Uhr zuletzt auf Ortszeit gestellt wurde
    for s in segs:
        n = len(s["idx"])
        s["bewertung"], s["sprung_min"] = None, None  # Bewertung None: nur Heartbeats, keine Fahrzeuge
        if WERKSDATUM <= s["start"] < WERKSDATUM + dt.timedelta(minutes=10):
            if n:
                s["bewertung"], s["grund"] = "werksdatum", "Uhr nach Reset nicht gestellt (Standarddatum 2020-01-01 12:00)"
            anker_h = None  # Reset: eine spaeter wieder plausible Uhr wurde neu gestellt
            continue
        if not UHR_JAHRE[0] <= s["start"].year <= UHR_JAHRE[1]:
            if n:
                s["bewertung"], s["grund"] = "ungueltiges_datum", f"Zeitstempel im Jahr {s['start'].year}"
            continue
        if vorher is not None:
            s["sprung_min"] = round((s["start"] - vorher["ende"]).total_seconds() / 60)
            if s["sprung_min"] < -24 * 60:
                # kein Nachstellen der Uhr, sondern ein Block mit versprungenem Datum mitten in der Aufzeichnung
                if n:
                    s["bewertung"] = "ungueltiges_datum"
                    s["grund"] = f"Zeitstempel springen um {round(-s['sprung_min'] / 1440)} Tage zurück"
                continue
        # Uhr gilt als neu gestellt (Beginn, Reset, Rueckwaertssprung); nach einer reinen Luecke
        # ohne Aufzeichnung (Sprung vorwaerts) laeuft sie mit dem alten Versatz weiter.
        weiter = (vorher is not None and anker_h is not None and s["sprung_min"] >= 0
                  and vorher.get("bewertung") in ("gueltig", "auffaellig"))
        vorher = s
        if not n:
            continue
        if not weiter:
            anker_h = utc_versatz_h(ortszeit_zu_utc(s["start"]))
        umrechnen = geraet_zu_ortszeit(anker_h)
        s["utc_versatz_h"] = anker_h
        s["ortszeit"] = [umrechnen(veh[i][0]) for i in s["idx"]]
        s["bewertung"] = "gueltig"
        if n >= MIN_FAHRZEUGE_PRUEFUNG:
            s["nachtanteil_prozent"] = round(100 * sum(1 for c in s["ortszeit"] if c.hour < 5) / n, 1)
            s["zeitumstellung"] = umstellungs_pruefung(s["ortszeit"], s["start"], s["ende"])
            if s["nachtanteil_prozent"] > 100 * NACHT_MAX:
                s["bewertung"] = "auffaellig"
                s["grund"] = f"{s['nachtanteil_prozent']} % der Fahrzeuge zwischen 0 und 5 Uhr, Uhr vermutlich um Stunden verstellt"
            else:
                # nur Hinweis: auch Ferien oder Baustellen verschieben den Tagesgang vor/nach dem Stichtag
                s["umstellung_auffaellig"] = [u for u in s["zeitumstellung"] if abs(u["abweichung_min"]) >= UMSTELLUNG_MAX_MIN]


def gehend_einordnen(segs, veh, gehend):
    """Ordnet die Fahrzeuge der Richtung gehend (, parse(buf, gehend)) den Uhr-Segmenten der Richtung kommend zu (nach
    bewerte_segmente; veraendert segs). Die Richtung gehend hat keine eigene Uhr-Pruefung: Beide Richtungen stehen in derselben Datei mit derselben
    Geraeteuhr, die Position in der Datei sagt, zwischen welchen Fahrzeugen der Richtung kommend ein Fahrzeug der Richtung gehend liegt.

    Ein Fahrzeug gehoert zum Segment des letzten Fahrzeugs der Richtung kommend davor, wenn seine Zeit dazu passt (hoechstens SPRUNG_TOLERANZ
    vor diesem Fahrzeug und nicht nach dem Ende des Segments), sonst zu dem des naechsten danach (hoechstens SPRUNG_TOLERANZ nach diesem und
    nicht vor dem Beginn des Segments); passt keins, hat es keine nutzbare Zeit. Je Segment kommt "g_idx" (Indizes in gehend) dazu, bei
    Segmenten mit Ortszeit (gueltig, auffaellig) auch "g_ortszeit". Gibt die Zahl der Fahrzeuge ohne Segment zurueck."""
    seg_von = [None] * len(veh)
    for k, s in enumerate(segs):
        s["g_idx"] = []
        for i in s["idx"]:
            seg_von[i] = k
    vor, nach = [None] * (len(veh) + 1), [None] * (len(veh) + 1)  # letztes Fahrzeug mit Segment vor Position p, erstes ab p
    letzt = None
    for p in range(len(veh) + 1):
        vor[p] = letzt
        if p < len(veh) and seg_von[p] is not None:
            letzt = p
    letzt = None
    for p in range(len(veh), -1, -1):
        if p < len(veh) and seg_von[p] is not None:
            letzt = p
        nach[p] = letzt
    ohne = 0
    for j, (ts, _v, pos) in enumerate(gehend):
        a, b = vor[min(pos, len(veh))], nach[min(pos, len(veh))]
        if a is not None and veh[a][0] - SPRUNG_TOLERANZ <= ts <= segs[seg_von[a]]["ende"] + SPRUNG_TOLERANZ:
            segs[seg_von[a]]["g_idx"].append(j)
        elif b is not None and segs[seg_von[b]]["start"] - SPRUNG_TOLERANZ <= ts <= veh[b][0] + SPRUNG_TOLERANZ:
            segs[seg_von[b]]["g_idx"].append(j)
        else:
            ohne += 1
    for s in segs:
        if "utc_versatz_h" in s:
            umrechnen = geraet_zu_ortszeit(s["utc_versatz_h"])
            s["g_ortszeit"] = [umrechnen(gehend[j][0]) for j in s["g_idx"]]
    return ohne


def spannen_aus_zeiten(zeiten):
    """Spannen [(erste, letzte Zeit)] aus sortierten Zeiten, getrennt an Luecken ueber LUECKE_MAX (wie die Uhr-Segmente)."""
    out = []
    for t in zeiten:
        if out and t - out[-1][1] <= LUECKE_MAX:
            out[-1] = (out[-1][0], t)
        else:
            out.append((t, t))
    return out


def uhr_gehend(segs, gehend, ohne_segment, quelle=None):
    """Wie analysiere_uhr(..., mit_utc=True) fuer die Richtung gehend, nach gehend_einordnen: (uhr, bereinigt, teilzeitraeume, spannen, utc,
    spannen_utc). Es zaehlen die Segmente, die auch in Richtung kommend gueltig sind. Die Spannen (aufgezeichnete Zeit) kommen aus den
    Fahrzeugen der Richtung gehend selbst: Die Gegenrichtung laesst sich am Geraet ein- und ausschalten; ist sie laenger als LUECKE_MAX ohne
    Fahrzeug, gilt sie dort als nicht aufgezeichnet. quelle: {id(Fahrzeug in bereinigt): Index in gehend}."""
    teil = {k: [] for k in TEILZEITRAEUME}
    bereinigt, spannen, utc, spannen_utc = [], [], {}, []
    for s in segs:
        if s["bewertung"] != "gueltig" or not s.get("g_idx"):
            continue
        versatz = dt.timedelta(hours=s["utc_versatz_h"])
        paare = sorted(zip(s["g_ortszeit"], s["g_idx"]))
        spannen += spannen_aus_zeiten([c for c, _ in paare])
        spannen_utc += spannen_aus_zeiten(sorted(gehend[j][0] - versatz for _, j in paare))
        for c, j in paare:
            v = gehend[j][1]
            bereinigt.append((c, v))
            if quelle is not None:
                quelle[id(bereinigt[-1])] = j
            utc[id(bereinigt[-1])] = gehend[j][0] - versatz
            for name, (_, in_zeitraum) in TEILZEITRAEUME.items():
                if in_zeitraum(c):
                    teil[name].append((c, v))
    gesamt, nutzbar = len(gehend), len(bereinigt)
    anteil = nutzbar / gesamt if gesamt else 0
    hinweise = [f"{ohne_segment} Fahrzeuge passen zu keinem Uhr-Segment der Richtung kommend"] if ohne_segment else []
    anders = gesamt - nutzbar - ohne_segment
    if anders:
        hinweise.append(f"{anders} Fahrzeuge in Uhr-Segmenten ohne nutzbare Zeit (siehe Uhr der Richtung kommend)")
    uhr = {"zeitmodell": "Uhr der Richtung kommend: Jedes Fahrzeug gehört über seine Position in der Datei zu einem Uhr-Segment der Richtung kommend",
           "nutzbarkeit": "nicht_nutzbar" if anteil < 0.5 else "nutzbar" if anteil >= 0.99 else "teilweise_nutzbar",
           "fahrzeuge_mit_nutzbarer_zeit_prozent": round(100 * anteil, 2) if gesamt else None,
           "fahrzeuge_ohne_nutzbare_zeit": gesamt - nutzbar, "hinweise": hinweise}
    return uhr, bereinigt, teil, sorted(spannen), utc, sorted(spannen_utc)


def analysiere_uhr(veh, status, mit_spannen=False, mit_utc=False, quelle=None, segs_aus=None):
    """Gibt (uhr, bereinigt, teilzeitraeume) zurueck, mit mit_spannen=True zusaetzlich die Spannen, mit mit_utc=True Spannen, die UTC-Zeit
    je Fahrzeug und die UTC-Spannen: (uhr, bereinigt, teilzeitraeume, spannen, utc, spannen_utc). quelle: ein dict, in das
    {id(Fahrzeug in bereinigt): Index in veh} kommt; segs_aus: eine Liste, an die die bewerteten Uhr-Segmente kommen.

    utc: {id(Fahrzeug in bereinigt): UTC-Zeit (ohne Zeitzone)}, spannen_utc: [(erste, letzte UTC-Zeit)] je Abschnitt. Die Geraeteuhr
    ist UTC plus ein fester Versatz (sie wird nie umgestellt); die UTC-Zeit ist deshalb eindeutig, auch in der Stunde der Zeitumstellung.

    uhr: Nutzbarkeit der Zeitstempel (Dict fuer die YAML; keine Aussage, ob die Uhrzeit stimmt), bereinigt: [(Ortszeit, v)]
    aller Fahrzeuge in Segmenten mit nutzbarer Zeit, teilzeitraeume: dasselbe getrennt nach TEILZEITRAEUME,
    spannen: [(erste, letzte Ortszeit)] je Abschnitt mit nutzbarer Zeit (fuer die Auswertung je Nacht).
    """
    segs = uhr_segmente(veh, status)
    bewerte_segmente(segs, veh)
    if segs_aus is not None:
        segs_aus.extend(segs)
    teil = {k: [] for k in TEILZEITRAEUME}
    bereinigt = []
    spannen = []
    utc, spannen_utc = {}, []
    for s in segs:
        if s["bewertung"] != "gueltig":
            continue
        spannen.append((min(s["ortszeit"]), max(s["ortszeit"])))
        if mit_utc:
            versatz = dt.timedelta(hours=s["utc_versatz_h"])
            zeiten_utc = [veh[i][0] - versatz for i in s["idx"]]
            spannen_utc.append((min(zeiten_utc), max(zeiten_utc)))
        for k, (c, i) in enumerate(zip(s["ortszeit"], s["idx"])):
            v = veh[i][1]
            bereinigt.append((c, v))
            if quelle is not None:
                quelle[id(bereinigt[-1])] = i
            if mit_utc:
                utc[id(bereinigt[-1])] = zeiten_utc[k]
            for name, (_, in_zeitraum) in TEILZEITRAEUME.items():
                if in_zeitraum(c):
                    teil[name].append((c, v))

    mit = [s for s in segs if s["idx"]]
    gesamt = len(veh)
    nutzbar = sum(len(s["idx"]) for s in mit if s["bewertung"] == "gueltig")
    anteil = nutzbar / gesamt if gesamt else 0
    hinweise = []
    for bew, text in (("werksdatum", "Fahrzeuge mit zurückgesetzter Geräteuhr (Standarddatum 2020-01-01), ohne gültige Uhrzeit"),
                      ("ungueltiges_datum", "Fahrzeuge mit unplausiblem Datum")):
        k = sum(len(s["idx"]) for s in mit if s["bewertung"] == bew)
        if k:
            hinweise.append(f"{k} {text}")
    einzeln = gesamt - sum(len(s["idx"]) for s in segs)
    if einzeln:
        hinweise.append(f"{einzeln} Fahrzeuge mit einzelnem Ausreißer-Zeitstempel")
    pruefen = False
    for s in mit:
        if s["bewertung"] == "auffaellig":
            hinweise.append(f"Segment ab {s['start'].isoformat(sep=' ')} ({len(s['idx'])} Fahrzeuge): {s['grund']}")
        for u in s.get("umstellung_auffaellig", []):
            pruefen = True
            hinweise.append(f"Tagesgang weicht nach der Zeitumstellung am {u['datum']} um {u['abweichung_min']} Minuten ab "
                            f"(Ferien, Baustelle oder verstellte Uhr möglich)")
    spruenge = [s for s in mit if s["bewertung"] == "gueltig" and s["sprung_min"] is not None and s["sprung_min"] <= -5]
    for s in spruenge[:3]:
        hinweise.append(f"Uhr um {-s['sprung_min']} Minuten zurückgestellt (Segment ab {s['start'].isoformat(sep=' ')})")
    if len(spruenge) > 3:
        hinweise.append(f"{len(spruenge) - 3} weitere Uhrsprünge")

    def segment_yaml(s):
        d = {"start": s["start"].isoformat(sep=" "), "ende": s["ende"].isoformat(sep=" "),
             "fahrzeuge": len(s["idx"]), "bewertung": s["bewertung"]}
        if s.get("grund"):
            d["grund"] = s["grund"]
        if "utc_versatz_h" in s:
            d["geraeteuhr_utc_versatz_h"] = s["utc_versatz_h"]
        if s.get("nachtanteil_prozent") is not None:
            d["nachtanteil_0_bis_5_uhr_prozent"] = s["nachtanteil_prozent"]
        if s.get("zeitumstellung"):
            d["zeitumstellung_abweichung_min"] = {u["datum"]: u["abweichung_min"] for u in s["zeitumstellung"]}
        if s["sprung_min"] is not None and abs(s["sprung_min"]) >= 5:
            d["abstand_zum_vorigen_segment_min"] = s["sprung_min"]  # negativ: Uhr zurueckgesprungen
        return d

    groesste = {id(s) for s in sorted(mit, key=lambda s: -len(s["idx"]))[:8]}
    uhr = {
        "zeitmodell": "Geräteuhr ohne Sommerzeitumstellung, Teilzeiträume in Ortszeit (Europe/Berlin) umgerechnet",
        # Formale Pruefung der Zeitstempel (kein Reset, keine Spruenge, kein Versatz um Stunden). Sie sagt nichts darueber,
        # ob die Uhrzeit stimmt; das belegt uhr_belege.py (belege/uhr-bewertung.json).
        "nutzbarkeit": ("nicht_nutzbar" if anteil < 0.5 else
                        "nutzbar" if anteil >= 0.99 and not pruefen else "teilweise_nutzbar"),
        "fahrzeuge_mit_nutzbarer_zeit_prozent": round(100 * anteil, 2) if gesamt else None,
        "fahrzeuge_ohne_nutzbare_zeit": gesamt - nutzbar,
        "hinweise": list(dict.fromkeys(hinweise)),
        "segmente_mit_fahrzeugen": len(mit),
        "segmente": [segment_yaml(s) for s in segs if id(s) in groesste],
    }
    if mit_utc:
        return uhr, bereinigt, teil, spannen, utc, spannen_utc
    return (uhr, bereinigt, teil, spannen) if mit_spannen else (uhr, bereinigt, teil)


# --- Gefaehrdung, Laerm und Ereignisse je Nacht --------------------------------------------------
# Alles Schaetzungen aus der Geschwindigkeitsverteilung einer Messstelle (siehe docs/gefaehrdung.md). Sie ersetzen
# weder eine Unfallanalyse noch eine Laermmessung. Die Annahmen stehen hier und in der Dokumentation.
GEFAEHRDUNG = {
    "exponent": 4,  # Potenzmodell nach Nilsson: Unfallschwere (Tote) waechst mit der 4. Potenz der Geschwindigkeit
    "reaktionszeit_s": 1.0,  # Zeit, bis die Bremsung beginnt
    "verzoegerung_m_s2": 7.0,  # Bremsverzoegerung auf trockener Fahrbahn
    "aufprall_ab_kmh": 30,  # „Aufprall 30“: gezaehlt wird, wer mit mindestens so viel auftraefe
    "aufprall_ueber_kmh": 50,  # dazu, wer mit mehr als so viel auftraefe
}
NACHT = (22, 6)  # Nacht: 22:00 bis 06:00 Uhr Ortszeit
NACHT_SCHWELLEN_KMH = (100, 120)  # zusaetzlich zum doppelten Tempolimit


def anhaltestrecke_m(v_kmh, a=None, t=None):
    a = a or GEFAEHRDUNG["verzoegerung_m_s2"]
    t = GEFAEHRDUNG["reaktionszeit_s"] if t is None else t
    v = v_kmh / 3.6
    return v * t + v * v / (2 * a)


def aufprall_kmh(v_kmh, limit):
    """Tempo, mit dem ein Fahrzeug mit v_kmh auftrifft, wo ein Fahrzeug mit dem Tempolimit gerade noch zum Stehen kommt.

    Beide haben dieselbe Reaktionszeit und Verzoegerung. Vom Fahrzeug mit v_kmh bleibt nach der Reaktionsstrecke
    nur noch die Reststrecke zum Bremsen; ist sie aufgebraucht, trifft es mit voller Geschwindigkeit.
    """
    a, t = GEFAEHRDUNG["verzoegerung_m_s2"], GEFAEHRDUNG["reaktionszeit_s"]
    v = v_kmh / 3.6
    rest = anhaltestrecke_m(limit) - v * t
    if rest <= 0:
        return float(v_kmh)
    return 3.6 * math.sqrt(max(0.0, v * v - 2 * a * rest))


def aufprall_marke(limit, schwelle=None):
    """Kleinstes ganzes Tempo, mit dem ein Fahrzeug im Szenario mit mindestens schwelle km/h auftrifft (Standard: Aufprall 30)."""
    schwelle = GEFAEHRDUNG["aufprall_ab_kmh"] if schwelle is None else schwelle
    v = int(limit)
    while aufprall_kmh(v, limit) < schwelle:
        v += 1
    return v


def histogramm(vehs):
    """Anzahl Fahrzeuge je ganzem km/h (Aufloesung der Geraete): {"ab_kmh": kleinste Geschwindigkeit, "anzahl": [...]}.

    Die Klassenbreite fuer die Darstellung waehlt seiten_bauen.py je nach Fahrzeugzahl.
    """
    zaehler = collections.Counter(v for _, v in vehs)
    if not zaehler:
        return None
    lo, hi = min(zaehler), max(zaehler)
    return {"ab_kmh": lo, "anzahl": [zaehler.get(v, 0) for v in range(lo, hi + 1)]}


def stundenzahl(abgedeckt):
    """Zahl der Stunden einer Auswahl: Menge von (Datum, Stunde) oder {(Datum, Stunde): Teil der Stunde} (Regenfenster, rauschen.anteile)."""
    return sum(abgedeckt.values()) if isinstance(abgedeckt, dict) else len(abgedeckt)


def stunden_teilmenge(abgedeckt, bedingung):
    """Die Stunden der Auswahl, fuer die bedingung((Datum, Stunde)) gilt, in derselben Form (Menge oder dict mit Teilen der Stunde)."""
    if isinstance(abgedeckt, dict):
        return {x: a for x, a in abgedeckt.items() if bedingung(x)}
    return {x for x in abgedeckt if bedingung(x)}


def raten(vehs, limit, abgedeckt):
    """Absolute Kennzahlen je Stunde statt Anteile: Fahrzeuge, Ueberschreitungen und Zusatzrisiko (docs/raten.md).

    Es zaehlen nur Fahrzeuge aus vollstaendig aufgezeichneten Stunden (abgedeckt: Menge von (Datum, Stunde) der Auswahl); die Rate
    gilt je Stunde dieser Auswahl, also auch fuer Nacht oder Schulweg unmittelbar vergleichbar. Zusatzrisiko: Summe von
    max(0, (v/(Limit + 3))^4 - 1) je Stunde; Fahrzeuge bis Limit + 3 zaehlen 0, schnellere die Mehrgefahr gegenueber einem Fahrzeug, das
    gerade noch als eingehalten zaehlt (Potenzmodell nach Nilsson). None ohne Tempolimit oder vollstaendige Stunden."""
    stunden = stundenzahl(abgedeckt)
    if not limit or not stunden:
        return None
    zaehler = collections.Counter(v for t, v in vehs if v > 0 and (t.date(), t.hour) in abgedeckt)
    ueber = sum(c for v, c in zaehler.items() if v > limit)
    ueber_tol = sum(c for v, c in zaehler.items() if v - toleranz(v) > limit)
    zusatz = sum(c * max(0.0, (v / eingehalten_bis(limit)) ** GEFAEHRDUNG["exponent"] - 1) for v, c in zaehler.items())
    return {"stunden": stunden if isinstance(stunden, int) else round(stunden, 2),
            "fahrzeuge_je_stunde": round(sum(zaehler.values()) / stunden, 2),
            "ueber_limit_plus_toleranz_je_stunde": round(ueber_tol / stunden, 2),
            "zusatzrisiko_je_stunde": round(zusatz / stunden, 3),
            "ueber_limit_ohne_toleranz_je_stunde": round(ueber / stunden, 2)}


def gefaehrdung(vehs, limit, abgedeckt=None):
    """Aufprallgeschwindigkeiten (Tempo, mit dem die Fahrzeuge auf das Hindernis treffen) und Fahrzeuge je Stunde mit starkem Aufprall.

    None ohne Fahrzeuge oder Tempolimit. Mit abgedeckt (vollstaendig aufgezeichnete Stunden der Auswahl) kommen die Raten je Stunde dazu;
    ohne sie nur die Verteilung. Die Perzentile gelten fuer alle Fahrzeuge; weil die Aufprallgeschwindigkeit mit dem Tempo steigt, ist das
    P95 der Aufprallgeschwindigkeit die Aufprallgeschwindigkeit des Fahrzeugs bei der V95. Das Zusatzrisiko je Stunde steht in raten().
    """
    if not limit:
        return None
    if abgedeckt is not None:
        vehs = [x for x in vehs if (x[0].date(), x[0].hour) in abgedeckt]
    zaehler = collections.Counter(v for _, v in vehs if v > 0)
    n = sum(zaehler.values())
    if not n:
        return None
    auf = {v: aufprall_kmh(v, limit) for v in zaehler}
    erg = {}
    if abgedeckt:
        ab, ueber = GEFAEHRDUNG["aufprall_ab_kmh"], GEFAEHRDUNG["aufprall_ueber_kmh"]
        erg[f"aufprall_ab_{ab}_kmh_je_stunde"] = round(sum(c for v, c in zaehler.items() if auf[v] >= ab) / stundenzahl(abgedeckt), 2)
        erg[f"aufprall_ueber_{ueber}_kmh_je_stunde"] = round(sum(c for v, c in zaehler.items() if auf[v] > ueber) / stundenzahl(abgedeckt), 2)
    kumul, perz = 0, {}
    for v, c in sorted(zaehler.items()):
        kumul += c
        for q in (95, 99):
            if q not in perz and kumul >= q / 100 * n:
                perz[q] = v
    for q in (95, 99):
        erg[f"aufprall_p{q}_kmh"] = round(auf[perz[q]], 1)
    erg["anhaltestrecke_bei_limit_m"] = round(anhaltestrecke_m(limit), 1)
    return erg


def pegel_pkw_db(v_kmh):
    """Geschwindigkeitsterm des Pkw-Emissionspegels nach RLS-90: 27,7 + 10 lg(1 + (0,02 v)^3) in dB(A)."""
    return 27.7 + 10 * math.log10(1 + (0.02 * v_kmh) ** 3)


def laerm(vehs, limit, abgedeckt=None):
    """Grobe Laermschaetzung relativ zu einem Fahrzeug mit Tempolimit. None ohne Fahrzeuge oder Tempolimit.

    Einzelne lautere Vorbeifahrten wirken je Fahrzeug, also zaehlt ihre Zahl je Stunde (mit abgedeckt, den vollstaendig aufgezeichneten Stunden
    der Auswahl), nicht ihr Anteil. Der Mittelungspegel ist weggefallen: Er haengt von der Masse der Fahrzeuge ab (docs/raten.md)."""
    if not limit:
        return None
    if abgedeckt is not None:
        vehs = [x for x in vehs if (x[0].date(), x[0].hour) in abgedeckt]
    zaehler = collections.Counter(v for _, v in vehs if v > 0)
    n = sum(zaehler.values())
    if not n:
        return None
    ref = pegel_pkw_db(limit)
    delta = {v: pegel_pkw_db(v) - ref for v in zaehler}
    sortiert = sorted(zaehler.items())
    kumul, v99 = 0, sortiert[-1][0]
    for v, c in sortiert:
        kumul += c
        if kumul >= 0.99 * n:
            v99 = v
            break
    erg = {"spitzenpegel_p99_gegenueber_limit_db": round(delta[v99], 1)}
    if abgedeckt:
        for db in (3, 6):
            erg[f"mind_{db}_db_lauter_je_stunde"] = round(sum(c for v, c in zaehler.items() if delta[v] >= db) / stundenzahl(abgedeckt), 2)
    return erg


def nacht_ereignisse(fahrten, spannen, limit):
    """Wie oft faehrt in einer Nacht (22-6 Uhr Ortszeit) ein Fahrzeug mit doppeltem Tempo, ab 100 oder ab 120 km/h?

    Gezaehlt werden nur vollstaendig aufgezeichnete Naechte (Beginn und Ende innerhalb eines Abschnitts mit nutzbarer
    Zeit); Naechte, in denen das Geraet ausfiel, zaehlen als Naechte ohne Ereignis.
    """
    von, bis = NACHT
    dauer = dt.timedelta(hours=(bis - von) % 24)
    naechte = set()
    for a, b in spannen:
        tag = a.date() - dt.timedelta(days=1)
        while True:
            anfang = dt.datetime.combine(tag, dt.time(von))
            if anfang > b:
                break
            if anfang >= a and anfang + dauer <= b + dt.timedelta(hours=2):  # letzte Nacht darf knapp ueber das Ende ragen
                naechte.add(tag)
            tag += dt.timedelta(days=1)
    erg = {"definition": f"{von}:00 bis {bis:02d}:00 Uhr Ortszeit, nur vollständig aufgezeichnete Nächte", "naechte": len(naechte)}
    if not naechte:
        return erg
    schwellen = sorted({*NACHT_SCHWELLEN_KMH, *([2 * limit] if limit else [])})
    je_nacht = {s: collections.Counter() for s in schwellen}
    for c, v in fahrten:
        if not (c.hour >= von or c.hour < bis):
            continue
        tag = c.date() if c.hour >= von else c.date() - dt.timedelta(days=1)
        if tag not in naechte:
            continue
        for s in schwellen:
            if v >= s:
                je_nacht[s][tag] += 1
    erg["schwellen"] = [{
        "ab_kmh": s, "doppeltes_tempolimit": bool(limit) and s == 2 * limit,
        "naechte_mit_fahrt": len(je_nacht[s]), "anteil_naechte_prozent": round(100 * len(je_nacht[s]) / len(naechte), 1),
        "fahrten_gesamt": sum(je_nacht[s].values()), "fahrten_je_nacht": round(sum(je_nacht[s].values()) / len(naechte), 2),
    } for s in schwellen]
    return erg


HINWEIS_AUSWERTUNG = ("Eigene Berechnung aus den Rohdaten, nicht amtlich. Fehler in der Auswertung (Skripte, Annahmen, "
                      "Zuordnung) können nicht ausgeschlossen werden; ohne Gewähr.")


WETTER = os.path.join(os.path.dirname(os.path.abspath(__file__)), "belege", "wetter.json")
REGEN10 = os.path.join(os.path.dirname(os.path.abspath(__file__)), "belege", "regen10.json")  # 10-Minuten-Niederschlag je Station (wetter.py)


STANDORTE = os.path.join(os.path.dirname(os.path.abspath(__file__)), "belege", "standorte.json")


def _km(a, b):
    """Abstand zweier Punkte (Breite, Laenge in Grad) in km."""
    p = math.pi / 180
    x = math.sin((b[0] - a[0]) * p / 2) ** 2 + math.cos(a[0] * p) * math.cos(b[0] * p) * math.sin((b[1] - a[1]) * p / 2) ** 2
    return 12742 * math.asin(math.sqrt(x))


@functools.lru_cache(maxsize=None)
def _wetter(pfad):
    if not os.path.exists(pfad):
        return None
    with open(pfad, encoding="utf-8") as fh:
        return json.load(fh)


@functools.lru_cache(maxsize=None)
def koordinaten(standort, pfad=STANDORTE):
    """(Breite, Laenge) des Standortordners aus belege/standorte.json (metadaten.py, docs/standorte.md) oder None."""
    if not os.path.exists(pfad):
        return None
    with open(pfad, encoding="utf-8") as fh:
        s = json.load(fh)["standorte"].get(standort)
    return (s["breite"], s["laenge"]) if s else None


def stationen_nach_abstand(ort, pfad=WETTER):
    """[(Abstand km, ID, Name)] der Stationen mit Niederschlagsreihe, naechste zuerst; [] ohne Ort oder Reihen."""
    w = _wetter(pfad)
    if not w or not ort or not w.get("reihen"):
        return []
    return sorted((round(_km(ort, (s["breite"], s["laenge"])), 1), sid, s["name"]) for sid, s in w["reihen"].items()
                  if s.get("breite") is not None)


@functools.lru_cache(maxsize=None)
def regenfunktion(pfad=WETTER, ort=None):
    """Funktion (Datum, Stunde) -> Niederschlag der Ortszeit-Stunde in mm oder None (kein Wert) aus belege/wetter.json (wetter.py);
    None, wenn es die Datei nicht gibt. Tage ohne Eintrag und Stunden ohne Wert liefern None.

    Mit `ort` (Breite, Laenge) gilt je Tag die naechste Station, die fuer den Tag Werte hat; ohne `ort` (oder ohne Reihen in der
    Datei) die Tabelle fuer Neuss, die wetter.py je Tag nach dem Abstand zur Stadtmitte gewaehlt hat."""
    w = _wetter(pfad)
    if w is None:
        return None
    folge = [w["reihen"][sid]["tage"] for _, sid, _ in stationen_nach_abstand(ort, pfad)]
    if not folge:
        folge = [w["tage"]]

    def regen(datum, stunde):
        k = datum.isoformat()
        for tage in folge:
            tag = tage.get(k)
            if tag and "mm" in tag:
                return 0.0 if "std" not in tag else tag["std"][stunde]  # ohne std: Tag unter 0,1 mm
        return None
    return regen


@functools.lru_cache(maxsize=None)
def regenstationen(pfad=WETTER, ort=None):
    """Funktion (Datum, Stunde) -> [mm] der naechsten Stationen, die fuer diese Ortszeit-Stunde einen Wert haben (naechste zuerst, hoechstens
    rauschen.REGEN_STATIONEN; [] ohne Wert) aus den Reihen je Station in belege/wetter.json. Ohne `ort` oder ohne Reihen: die Tabelle fuer
    Neuss als einzige Station (regenfunktion). None ohne Wetterdatei. Grundlage fuer rauschen.regenklassen (docs/wetter.md)."""
    w = _wetter(pfad)
    if w is None:
        return None
    folge = [w["reihen"][sid]["tage"] for _, sid, _ in stationen_nach_abstand(ort, pfad)] or [w["tage"]]
    n = rauschen.REGEN_STATIONEN

    def regen(datum, stunde):
        k = datum.isoformat()
        out = []
        for tage in folge:
            tag = tage.get(k)
            if not tag or "mm" not in tag:
                continue
            v = 0.0 if "std" not in tag else tag["std"][stunde]  # ohne std: Tag unter 0,1 mm
            if v is not None:
                out.append(v)
                if len(out) == n:
                    break
        return out
    return regen


REGENTAG_MM = 2.0  # Regentag: Tagessumme an der naechsten Station mit Tageswert ab so viel mm
TROCKENTAG_MM = 0.1  # trockener Tag: darunter
# Auswahl "Wetter" der eigenen Auswertungen (Zellen je Variante, Detailseite): alle Tage, Regentage, trockene Tage, jeweils ohne Regenstunden
WETTER_VARIANTEN = ("trocken", "regentage", "trockentage")


@functools.lru_cache(maxsize=None)
def tagesregen(pfad=WETTER, ort=None):
    """Funktion Datum -> Niederschlag des Ortszeit-Tages in mm an der naechsten Station, die fuer den Tag Werte hat (wie regenfunktion), oder None."""
    w = _wetter(pfad)
    if w is None:
        return None
    folge = [w["reihen"][sid]["tage"] for _, sid, _ in stationen_nach_abstand(ort, pfad)] or [w["tage"]]

    def mm(datum):
        k = datum.isoformat()
        for tage in folge:
            tag = tage.get(k)
            if tag and tag.get("mm") is not None:
                return tag["mm"]
        return None
    return mm


@functools.lru_cache(maxsize=None)
def regenfenster(pfad=REGEN10, ort=None):
    """Funktion (Datum, Stunde, Fenster 0-5) -> [mm] der naechsten Stationen, die fuer dieses Ortszeit-Fenster (10 Minuten) einen Wert haben
    (naechste zuerst, hoechstens rauschen.REGEN_STATIONEN; [] ohne Wert) aus belege/regen10.json (wetter.py). None ohne Datei oder `ort`.
    Grundlage fuer rauschen.fenster_ohne_regen (docs/wetter.md#regen-am-standort)."""
    w = _wetter(pfad)
    if w is None or not ort or not w.get("reihen"):
        return None
    folge = [sid for _, sid in sorted((_km(ort, (r["breite"], r["laenge"])), sid) for sid, r in w["reihen"].items() if r.get("breite") is not None)]
    von, bis = dt.date.fromisoformat(w["von"]), dt.date.fromisoformat(w["bis"])
    ohne = {sid: [(dt.date.fromisoformat(a), dt.date.fromisoformat(b)) for a, b in w["reihen"][sid].get("ohne") or ()] for sid in folge}
    tage = {}

    def tag(sid, datum):
        k = (sid, datum)
        if k not in tage:
            x = None
            if von <= datum <= bis and not any(a <= datum <= b for a, b in ohne[sid]):
                x = [0.0] * 144
                e = w["reihen"][sid]["tage"].get(datum.isoformat()) or {}
                r = e.get("r") or []
                for i in range(0, len(r), 2):
                    x[r[i]] = r[i + 1] / 100
                f = e.get("f") or []
                for i in range(0, len(f), 2):
                    for j in range(f[i], f[i + 1]):
                        x[j] = None
            tage[k] = x
        return tage[k]
    n = rauschen.REGEN_STATIONEN

    def regen(datum, stunde, fenster):
        i, out = 6 * stunde + fenster, []
        for sid in folge:
            x = tag(sid, datum)
            if x is not None and x[i] is not None:
                out.append(x[i])
                if len(out) == n:
                    break
        return out
    return regen


def ohne_regen(klasse):
    """True fuer eine Stunde ohne Regen am Standort: Regenklasse TROCKEN oder keine Klasse (kein Wetterwert; rauschen.regenklassen)."""
    return klasse is None or klasse == rauschen.TROCKEN


def maske_aus_klasse(klasse):
    """Bitmaske der Fenster einer Stunde (rauschen.fenster_ohne_regen) aus ihrer Regenklasse: alle Fenster ohne Regen (ohne_regen) oder keines."""
    return rauschen.ALLE_FENSTER if ohne_regen(klasse) else 0


def wetter_filter(maske_von, tagesregen_f):
    """{Variante aus WETTER_VARIANTEN: Filter (Datum, Stunde, Fenster) -> bool}: 10-Minuten-Fenster ohne Regen am Standort, an allen Tagen, an
    Regentagen (ab REGENTAG_MM) oder an trockenen Tagen (unter TROCKENTAG_MM). maske_von: (Datum, Stunde) -> Bitmaske der Fenster ohne Regen
    (rauschen.fenster_ohne_regen) oder None (ganze Stunde)."""
    def ohne(k):
        m = maske_von(k[:2])
        return m is None or bool(m >> k[2] & 1)
    def tag(d):
        return tagesregen_f(d) if tagesregen_f else None

    def regentag(k):
        x = tag(k[0])
        return x is not None and x >= REGENTAG_MM

    def trockentag(k):
        x = tag(k[0])
        return x is not None and x < TROCKENTAG_MM
    return {"trocken": ohne, "regentage": lambda k: ohne(k) and regentag(k), "trockentage": lambda k: ohne(k) and trockentag(k)}


def rauschen_je_abschnitt(rbs, abgezogen, roh, ort):
    """YAML-Block zum Rauschboden einer Auslesung: bei einem Abschnitt wie rauschen_block, sonst Summe und Hinweis (die Bloecke je Abschnitt stehen
    in abschnitte.liste). rbs: [(rauschen.pruefen, abgezogen, Fahrzeuge, davon Regen)] je Abschnitt."""
    if len(rbs) == 1:
        b = rauschen_block(rbs[0][0], abgezogen, roh, rbs[0][3])
    else:
        b = {"geprueft": any(r[0] for r in rbs), "je_abschnitt": True, "belegt": any(r[0] and r[0]["belegt"] for r in rbs),
             "abgezogen_fahrzeuge": abgezogen,
             "grund": "Rauschboden und Regenanteil sind je Abschnitt geschätzt, weil ein Bruch ein Ortswechsel sein kann (docs/auswertungen.md)"}
        if abgezogen and roh:
            b["abgezogen_anteil_prozent"] = round(100 * abgezogen / roh, 2)
        regen = [r[0]["regen"] for r in rbs if r[0] and r[0].get("regen")]
        if regen:
            b["regen"] = {"belegt": any(x["belegt"] for x in regen), "regenstunden": sum(x["regenstunden"] for x in regen),
                          "abgezogen_fahrzeuge": sum(r[3] for r in rbs)}
    nah = stationen_nach_abstand(ort)
    if nah and "regen" in b:  # Station, deren Niederschlag fuer diese Messstelle gilt (Rueckfall: naechste weitere)
        b["regen"]["wetterstation"] = {"name": nah[0][2], "abstand_km": nah[0][0], "weitere": [f"{n} ({k} km)" for k, _, n in nah[1:3]]}
    return b


def rauschen_block(rb, abgezogen, roh=0, regen_abgezogen=0):
    """YAML-Block zum Rauschboden (rauschen.pruefen). abgezogen: Zahl der herausgerechneten Fahrzeuge, roh: Fahrzeuge in der Datei."""
    if rb is None:
        return {"geprueft": False, "grund": f"weniger als {rauschen.MIN_FAHRZEUGE} Fahrzeuge mit nutzbarer Zeit oder kein Tempolimit"}
    b = {"geprueft": True, "belegt": rb["belegt"], "abgezogen_fahrzeuge": abgezogen}
    if rb["grund"]:
        b["grund"] = rb["grund"]
    b["anteil_prozent"] = round(100 * rb["anteil"], 2)  # Schaetzung des Modells; abgezogen wird weniger, wo nachts weniger gemessen wurde
    if abgezogen and roh:
        b["abgezogen_anteil_prozent"] = round(100 * abgezogen / roh, 2)
    if rb["mittel_kmh"] is not None:
        b["mittel_kmh"] = round(rb["mittel_kmh"], 1)
        b["obergrenze_kmh"] = rb["obergrenze_kmh"]
    b["stabil"] = rb["stabil"]
    b["anteil_gerade_tage_prozent"] = round(100 * rb["anteil_haelften"][0], 2)
    b["anteil_ungerade_tage_prozent"] = round(100 * rb["anteil_haelften"][1], 2)
    b["verkehrsschwelle_kmh"] = round(rb["verkehrsschwelle_kmh"], 1)
    if "spektrum" in rb:
        b["spektrum"] = rb["spektrum"]  # Fahrten je 1000 Stunden: rausch = verkehrsunabhaengig, alle = insgesamt
    rg = rb.get("regen")
    if rg:  # Regenanteil (docs/wetter.md): Datensaetze, die bei Regen zusaetzlich zum trockenen Rauschboden auftreten
        r = {"belegt": rg["belegt"], "regenstunden": rg["regenstunden"], "stunden_je_klasse": rg["stunden_je_klasse"],
             "zusatz_je_regenstunde": rg["zusatz_je_regenstunde"], "stabil": rg["stabil"]}
        if rg["grund"]:
            r["grund"] = rg["grund"]
        if rg["mittel_kmh"] is not None:
            r["mittel_kmh"] = rg["mittel_kmh"]
            r["obergrenze_kmh"] = rg["obergrenze_kmh"]
        r["zusatz_je_klasse"] = rg["zusatz_je_klasse"]
        if regen_abgezogen:
            r["abgezogen_fahrzeuge"] = regen_abgezogen
        b["regen"] = r
    return b


CODE_DATEIEN = ("dsd2csv.py", "rauschen.py", "gruppen.py", "bruch.py", "kalender.py", "verhalten.py", "aggregat.py", os.path.join("belege", "wetter.json"),
                os.path.join("belege", "regen10.json"), os.path.join("belege", "standorte.json"), os.path.join("belege", "verhaltensgruppen-register.json"))  # davon haengt das Ergebnis je Datei ab (Zwischenspeicher)


def _code_hash(dateien=CODE_DATEIEN):
    hier = os.path.dirname(os.path.abspath(__file__))
    vorhanden = [os.path.join(hier, f) for f in dateien if os.path.exists(os.path.join(hier, f))]
    return zwischenspeicher.code_hash(*vorhanden) + ("n" if dateien == CODE_DATEIEN and verhalten.verfuegbar() else "")  # mit numpy mehr


# Ergebnisse mit und ohne numpy (Verhaltensgruppen) liegen in getrennten Ebenen: Ein Lauf ohne numpy verdraengt die anderen nicht
DATEI_EBENE = "datei" if verhalten.verfuegbar() else "datei-ohne-numpy"
NUR_MIT_NUMPY = ("datei", "verhalten", "vorlagen")


def rechnen(meta, veh, status, warn, standort, name, limit, kor, min_kmh, speicher=None, agg_aus=None, gehend=None):
    """Alle Kennzahlen einer Datei. Gibt (res, daten) zurueck; daten sind die Zellen fuer die Filter der Detailseite.

    veh: Fahrzeuge der Richtung kommend (sehen die Anzeige); gehend: die der Richtung gehend (, parse(buf, gehend)).
    Beide Richtungen werden getrennt ausgewertet und nie zusammengelegt. Die Richtung gehend steht in res["gehend"] (gleicher Aufbau wie die
    Kennzahlen der Richtung kommend), ihre Zellen in daten["gehend"], ihr Aggregat in agg_aus["gehend"]. Uhr und Brueche kommen von der
    Richtung kommend (dieselbe Geraeteuhr; ein Umhaengen betrifft beide Richtungen), Rauschboden und Regenanteil schaetzt jede Richtung selbst.

    agg_aus: ein dict, in das das bereinigte Aggregat der Datei kommt (aggregat.bauen); es gehoert nicht in res oder daten.
    Ausgewertet wird die ganze Datei (Auslesung); Zeitraeume der Verwaltung gelten erst fuer die staedtischen Auswertungen (einsaetze.py)."""
    gehend = gehend or []
    lim, quelle = tempolimit(meta, limit, kor)
    herkunft, segs = {}, []
    uhr, bereinigt, teil, spannen, utc, spannen_utc = analysiere_uhr(veh, status, mit_utc=True, quelle=herkunft, segs_aus=segs)
    ort = koordinaten(standort)
    regen_f = regenstationen(ort=ort)
    # Brueche auf den unkorrigierten Fahrzeugen (docs/auswertungen.md): Rauschboden und Regenanteil haengen vom Ort ab, ein Ortswechsel erzeugt
    # aber auch ohne Korrektur einen Bruch. Die Bruchsuche zaehlt ohnehin erst ab der halben Hoechstgeschwindigkeit.
    br = bruch.erkenne(bereinigt, spannen, max(10, int(round(0.5 * lim))) if lim else 15, lim, kalender.besonderer_tag)
    grenzen = [dt.date.fromisoformat(b["datum"]) for b in br["brueche"]] if br.get("geprueft") else []
    gemeinsam = dict(br=br, grenzen=grenzen, lim=lim, min_kmh=min_kmh, regen_f=regen_f, ort=ort)
    agg_v = {} if agg_aus is not None else None
    unter, block, daten = _seite(veh, uhr, bereinigt, teil, spannen, utc, spannen_utc, herkunft, agg_aus=agg_v, **gemeinsam)
    res = {
        "standort": standort,
        "datei": name,
        "geraet": meta.get("configuration_number"),
        "geraetename": meta.get("name") or None,
        "tempolimit_kmh": lim,
        "tempolimit_quelle": quelle,
        **({"tempolimit_dsd_kmh": kor["tempolimit_dsd_kmh"]} if kor and quelle == "mitteilung_verwaltung" else {}),
        "erfassung_ab_kmh": byte_wert(meta.get("capture_min_speed")),
        "auswertung_ab_kmh": min_kmh,
        "fahrzeuge_unter_auswertung_ab": unter,
        "fahrzeuge_in_datei": len(veh),
        "fahrzeuge_gehend_in_datei": len(gehend),  # Richtung gehend (0x11), Kennzahlen in res["gehend"]
        "warnungen": len(warn),
        **block,
    }
    # Verhaltensgruppen gibt es je eigener Auswertung (einsaetze.py, docs/auswertungen.md), nicht je Auslesung
    res["verhalten"] = {"geprueft": False, "grund": "Verhaltensgruppen werden je eigener Auswertung gerechnet (docs/auswertungen.md)"}
    if agg_aus is not None:
        agg_aus.update(agg_v)
    if gehend:
        ohne = gehend_einordnen(segs, veh, gehend)
        herkunft_g = {}
        uhr_g, ber_g, teil_g, sp_g, utc_g, sp_utc_g = uhr_gehend(segs, gehend, ohne, herkunft_g)
        agg_r = {} if agg_aus is not None else None
        unter_g, block_g, daten_g = _seite([(t, v) for t, v, _p in gehend], uhr_g, ber_g, teil_g, sp_g, utc_g, sp_utc_g, herkunft_g,
                                                     agg_aus=agg_r, **gemeinsam)
        res["gehend"] = {"beschreibung": "Richtung gehend: Gegenverkehr, sieht die Anzeige nicht; getrennt ausgewertet, "
                                             "Uhr und Abschnitte wie die Richtung kommend (docs/dsd-format.md)",
                             "fahrzeuge_in_datei": len(gehend), "fahrzeuge_unter_auswertung_ab": unter_g, **block_g}
        if daten is not None and daten_g:
            daten["gehend"] = daten_g
        if agg_aus is not None:
            agg_aus["gehend"] = agg_r
    return res, daten


def _seite(veh, uhr, bereinigt_vorher, teil, spannen, utc, spannen_utc, herkunft, br, grenzen, lim, min_kmh, regen_f, ort, agg_aus=None):
    """Kennzahlen einer Richtung (Richtung kommend oder gehend, rechnen()) mit den Abschnitten br der Richtung kommend.

    veh: alle Fahrzeuge der Seite [(Geraetezeit, v)] (Rohdaten), bereinigt_vorher: die mit nutzbarer Zeit [(Ortszeit, v)], herkunft:
    {id(Fahrzeug in bereinigt_vorher): Index in veh}. Gibt (Fahrzeuge unter min_kmh, Kennzahlen-Block, Zellen) zurueck; agg_aus bekommt das
    Aggregat."""
    # Rauschboden und Regenanteil je Abschnitt schaetzen und abziehen (nur fuer die Auslesung; die Auswertungen schaetzen neu)
    je_abschnitt = [[] for _ in range(len(grenzen) + 1)]
    for f in bereinigt_vorher:
        je_abschnitt[bisect.bisect_right(grenzen, f[0].date())].append(f)
    rbs, bereinigt = [], []
    for i, lst in enumerate(je_abschnitt):
        von = dt.datetime.min if i == 0 else dt.datetime.combine(grenzen[i - 1], dt.time())
        bis = dt.datetime.combine(grenzen[i], dt.time()) if i < len(grenzen) else dt.datetime.max
        sp = [(max(s0, von), min(s1, bis)) for s0, s1 in spannen if s1 >= von and s0 < bis]
        rb_i = rauschen.pruefen(lst, sp, lim, regen=regen_f) if lst else None
        sauber, regen_weg = lst, 0
        if rb_i and rb_i["abzug"]:
            modell = rb_i["_modell"]
            sauber = rauschen.ohne_rauschen(lst, modell)
            if modell.get("regen"):  # davon der Regenanteil: Unterschied zum Abzug ohne ihn
                regen_weg = len(rauschen.ohne_rauschen(lst, dict(modell, regen=None))) - len(sauber)
        rbs.append((rb_i, len(lst) - len(sauber), len(lst), regen_weg))
        bereinigt += sauber
    belegt = any(r[0] and r[0]["abzug"] for r in rbs)
    if belegt:
        # Tageszeiten aus der bereinigten Liste ableiten, nicht je Liste neu ausduennen (docs/rauschen.md)
        teil = {k: [f for f in bereinigt if in_zeitraum(f[0])] for k, (_, in_zeitraum) in TEILZEITRAEUME.items()}
    anzahl_ganz = len(veh)
    if belegt:
        # Fahrzeuge ohne nutzbare Zeit (nur Ansicht "Rohdaten"): Abzug nach Geschwindigkeit mit dem Modell des groessten Abschnitts
        groesster = max(rbs, key=lambda r: r[2])[0]
        if groesster and groesster["abzug"]:
            veh = rauschen.ohne_rauschen_je_v(veh, groesster["_modell"])
    unter = sum(1 for x in veh if x[1] < min_kmh)
    res = dict(stats(veh, lim, min_kmh) or {"anzahl_fahrzeuge": 0})

    def zusatz(vehs, abged=None):
        """Histogramm, Raten, Gefaehrdung und Laerm fuer eine Auswahl von Fahrzeugen (alles ausser dem Histogramm nur mit Tempolimit).

        abged: die vollstaendig aufgezeichneten Stunden (Datum, Stunde) der Auswahl; ohne sie (Rohdaten ohne nutzbare Zeit) gibt es keine Raten."""
        vehs = [x for x in vehs if x[1] >= min_kmh]
        r = raten(vehs, lim, abged) if abged else None
        return {k: x for k, x in (("histogramm", histogramm(vehs)), ("raten", r), ("gefaehrdung", gefaehrdung(vehs, lim, abged)),
                                  ("laerm", laerm(vehs, lim, abged))) if x}

    res.update(zusatz(veh))
    res["uhr"] = uhr
    res["rauschen"] = rauschen_je_abschnitt(rbs, anzahl_ganz - len(veh) if belegt else 0, anzahl_ganz, ort)
    daten = gruppen.datentabelle(gruppen.zellen_bauen(bereinigt_vorher, bereinigt, spannen), lim)  # Zellen fuer die Auswahl der Detailseite
    # Regenklasse je Ortszeit-Stunde (wie im Rauschboden-Modell: naechste Stationen und Regenphantome): fuer die Auswahl "nur trockene Stunden"
    # und das Aggregat (docs/totzeit.md: Regenphantome verdecken Fahrzeuge, die Verkehrsmenge in Regenstunden ist zu niedrig)
    klassen = (rauschen.klassen_am_standort(regen_f, rauschen.abgedeckte_stunden(spannen) | {(t.date(), t.hour) for t, _ in bereinigt},
                                            bereinigt_vorher) if regen_f else None)
    trocken = (lambda k: ohne_regen(klassen.get(k[:2]))) if klassen else None  # je Fenster (Datum, Stunde, Fenster), hier ganze Stunden
    if daten and trocken:
        daten["trocken"] = gruppen.zellen_json(gruppen.zellen_bauen(bereinigt_vorher, bereinigt, spannen, trocken))
    res["bereinigt"], res["teilzeitraeume"] = kennzahlen_je_zeitraum(bereinigt, teil, lim, min_kmh, zusatz, rauschen.abgedeckte_stunden(spannen))
    res["nacht_ereignisse"] = nacht_ereignisse([x for x in bereinigt if x[1] >= min_kmh], spannen, lim)
    # Getrennte Auswertung der Abschnitte (docs/abschnitte.md); der Rauschboden je Abschnitt steht dort mit
    res["abschnitte"], daten_abschnitte = abschnitte_auswerten(br, bereinigt_vorher, bereinigt, teil, spannen, lim, min_kmh, zusatz, trocken)
    for e, (rb_i, weg, n_i, regen_weg) in zip(res["abschnitte"].get("liste") or [], rbs if len(rbs) > 1 else []):
        e["rauschen"] = rauschen_block(rb_i, weg, n_i, regen_weg)
    if daten and daten_abschnitte:  # Zellen je Abschnitt fuer die Auswahl auf der Detailseite
        daten["abschnitte"] = daten_abschnitte
    if agg_aus is not None:  # Fahrzeuge je Tag, Stunde und km/h (DATEN.md); "roh": vor jedem Abzug
        agg_aus.update(aggregat.bauen(bereinigt, utc, spannen_utc, utc_versatz_h, grenzen, lim, stats, min_kmh, klassen))
        agg_aus["roh"] = aggregat.bauen(bereinigt_vorher, utc, spannen_utc, utc_versatz_h, grenzen, lim, stats, min_kmh, klassen)["stunden"]
    return unter, res, daten


ORT_NEUSS = (51.2042, 6.6879)  # Stadtmitte; fuer Messstellen ohne geschaetzten Standort


def verhalten_auswerten(fahrzeuge, spannen, grenzen, lim, ort, speicher):
    """(YAML-Block 'verhalten', Zellendaten je Abschnitt) aus verhalten.py; ohne numpy oder Wetterdaten nur der Grund."""
    if not verhalten.verfuegbar():
        return {"geprueft": False, "grund": "numpy nicht installiert"}, {}
    regen = regenfunktion(ort=ort or ORT_NEUSS)
    if regen is None:
        return {"geprueft": False, "grund": "keine Wetterdaten (belege/wetter.json)"}, {}
    return verhalten.auswerten(fahrzeuge, spannen, grenzen, lim, ort or ORT_NEUSS, regen, _wetter(WETTER)["tage"], utc_versatz_h, speicher)


def kennzahlen_je_zeitraum(bereinigt, teil, lim, min_kmh, zusatz, abgedeckt):
    """(Block 'bereinigt', Block 'teilzeitraeume') fuer Fahrzeuge mit nutzbarer Zeit und die Tageszeit-Teilmengen.

    abgedeckt: vollstaendig aufgezeichnete Stunden (Datum, Stunde) der Fahrzeuge, als Menge oder mit Teil der Stunde (stundenzahl); je
    Teilzeitraum die Stunden darin (Basis der Raten)."""
    b = stats(bereinigt, lim, min_kmh) or {"anzahl_fahrzeuge": 0}
    bereinigt_block = {"beschreibung": "alle Tageszeiten, nur Fahrzeuge mit nutzbarer Zeit (siehe uhr), Zeiten in Ortszeit",
                       **b, **zusatz(bereinigt, abgedeckt)}
    teilzeitraeume = {}
    for tname, (definition, in_zeitraum) in TEILZEITRAEUME.items():
        t = stats(teil[tname], lim, min_kmh) or {"anzahl_fahrzeuge": 0}
        t.pop("messzeitraum", None)
        stunden = stunden_teilmenge(abgedeckt, lambda x: in_zeitraum(dt.datetime(x[0].year, x[0].month, x[0].day, x[1])))
        teilzeitraeume[tname] = {"definition": definition, **t, **zusatz(teil[tname], stunden)}
    return bereinigt_block, teilzeitraeume


def abschnitte_auswerten(br, vorher, nachher, teil, spannen, lim, min_kmh, zusatz, trocken=None):
    """(Block 'abschnitte', Zellen je Abschnitt): die Auslesung an den erkannten Bruechen zerlegt, jeder Abschnitt einzeln ausgewertet (wie
    die ganze Datei). Gleiche Rauschbodenabzuege wie fuer die ganze Datei.
    Die Zellen (Liste, eine je Abschnitt, wie die Zellen der Datei) braucht die Auswahl auf der Detailseite."""
    if not br.get("geprueft"):
        return {"geprueft": False, "grund": br["grund"]}, []
    blk = {"geprueft": True, "tage": br["tage"], "ab_kmh": br["ab_kmh"], "autokorrelation": br["autokorrelation"],
           "aufblaehung": br["aufblaehung"], "anzahl": len(br["abschnitte"]), "brueche": len(br["brueche"]),
           "moegliche_brueche": br["moegliche_brueche"], "ausschlaege": br["ausschlaege"],
           "verworfen_kleiner_unterschied": br["verworfen_kleiner_unterschied"], "liste": []}
    if not br["brueche"]:
        return blk, []
    grenzen = [dt.date.fromisoformat(b["datum"]) for b in br["brueche"]]

    def nr_von(datum):
        return bisect.bisect_right(grenzen, datum)
    n_abs = len(grenzen) + 1
    teile_v, teile_n = [[] for _ in range(n_abs)], [[] for _ in range(n_abs)]
    for f in vorher:
        teile_v[nr_von(f[0].date())].append(f)
    for f in nachher:
        teile_n[nr_von(f[0].date())].append(f)
    teile_t = [{k: [] for k in TEILZEITRAEUME} for _ in range(n_abs)]
    daten_liste = []
    for k, lst in teil.items():
        for f in lst:
            teile_t[nr_von(f[0].date())][k].append(f)
    for i in range(n_abs):
        a = br["abschnitte"][i]
        von = dt.datetime.min if i == 0 else dt.datetime.combine(grenzen[i - 1], dt.time())
        bis = dt.datetime.combine(grenzen[i], dt.time()) if i < len(grenzen) else dt.datetime.max
        sp = [(max(s0, von), min(s1, bis)) for s0, s1 in spannen if s1 >= von and s0 < bis]
        daten = [f[0].date() for f in teile_n[i]]
        d0 = min(daten) if daten else dt.date.fromisoformat(a["von"])
        d1 = max(daten) if daten else dt.date.fromisoformat(a["bis"])
        # Zeitraum nach den Fahrzeugen (auch Ferien, Feiertage, Teiltage); die Suche nach Bruechen zaehlte nur vollstaendige Schultage
        e = {"nr": i + 1, "von": d0.isoformat(), "bis": d1.isoformat(), "tage": (d1 - d0).days + 1,
             "tage_fuer_bruchsuche": a["tage"], "anzahl_fahrzeuge_gesamt": len(teile_n[i])}
        b = br["brueche"][i - 1] if i else None
        e["beginn"] = {"art": "Beginn der Auslesung"} if i == 0 else {"art": "Bruch", **b}
        e.update(stats(teile_n[i], lim, min_kmh) or {"anzahl_fahrzeuge": 0})
        if e["anzahl_fahrzeuge"]:
            abged = rauschen.abgedeckte_stunden(sp)
            e.update(zusatz(teile_n[i], abged))
            e["teilzeitraeume"] = kennzahlen_je_zeitraum(teile_n[i], teile_t[i], lim, min_kmh, zusatz, abged)[1]  # 'bereinigt' waere dasselbe wie oben
            zellen = gruppen.datentabelle(gruppen.zellen_bauen(teile_v[i], teile_n[i], sp), lim)
            if zellen:
                if trocken:  # dieselben Zellen nur aus trockenen Stunden (Auswahl auf der Detailseite)
                    zellen["trocken"] = gruppen.zellen_json(gruppen.zellen_bauen(teile_v[i], teile_n[i], sp, trocken))
                daten_liste.append({"nr": i + 1, "von": e["von"], "bis": e["bis"], **zellen})
        blk["liste"].append(e)
    return blk, daten_liste


def schreibe_fahrzeuge_csv(pfad, veh, gehend):
    """Die 1:1-CSV einer DSD-Datei: ein Fahrzeug je Zeile in der Reihenfolge der Datei, beide Richtungen (gehend: parse(buf, gehend))."""
    with open(pfad, "w", newline="", encoding="utf-8") as f:
        w = csv.writer(f)
        w.writerow(["zeitstempel", "geschwindigkeit_kmh", "richtung"])
        j = 0
        for i, (ts, v) in enumerate(veh):
            while j < len(gehend) and gehend[j][2] <= i:
                w.writerow([gehend[j][0].isoformat(sep=" "), gehend[j][1], "gehend"])
                j += 1
            w.writerow([ts.isoformat(sep=" "), v, "kommend"])
        for ts, v, _ in gehend[j:]:
            w.writerow([ts.isoformat(sep=" "), v, "gehend"])


def convert(path, outdir, standort, limit, show_meta, write_status, min_kmh=0, korrekturen=None, speicher=None, csv_schreiben=True,
            aggregat_ordner=None):
    """Eine DSD-Datei (Auslesung) auswerten: CSV, YAML, Zellen und Aggregat. korrekturen: Tempolimit laut Mitteilung je "Standort/Datei"."""
    with open(path, "rb") as fh:
        buf = fh.read()
    name = os.path.basename(path)
    base = os.path.splitext(name)[0]
    kor = (korrekturen or {}).get(f"{standort}/{name}")
    schluessel = (zwischenspeicher.inhalts_hash(buf, _code_hash(), standort, name, limit, kor, min_kmh)
                  if speicher else None)
    gespeichert = speicher.holen(DATEI_EBENE, schluessel) if speicher else None
    if gespeichert is None or csv_schreiben or write_status or show_meta:
        gehend = []
        meta, veh, status, warn = parse(buf, gehend)
        if csv_schreiben:
            schreibe_fahrzeuge_csv(os.path.join(outdir, base + ".csv"), veh, gehend)
        if write_status:
            with open(os.path.join(outdir, base + "_status.csv"), "w", newline="") as f:
                w = csv.writer(f)
                w.writerow(["zeitstempel", "typ", "nutzlast_hex"])
                for ts, t, pl, _ in status:
                    w.writerow([ts.isoformat(sep=" ") if ts else "", hex(t), pl])
        if show_meta:
            for k, v in meta.items():
                print(f"  {k} = {v}", file=sys.stderr)
        if warn:  # eine Zeile je Datei; die Zahl steht auch in der YAML (warnungen), Einzelheiten mit --meta
            print(f"  WARNUNG {base}: {len(warn)} Datensaetze uebersprungen ({warn[0]}" + (", ..." if len(warn) > 1 else "") + ")",
                  file=sys.stderr)
            if show_meta:
                for wmsg in warn[1:10]:
                    print(f"  WARNUNG {base}: {wmsg}", file=sys.stderr)
    if gespeichert is not None:
        res, daten = gespeichert["res"], gespeichert["daten"]
        if speicher:  # die Ebenen unter dieser Datei bleiben im Zwischenspeicher, auch wenn nur diese Ebene trifft
            speicher.benutzt.update(tuple(x) for x in gespeichert.get("abhaengig", []))
    else:
        vorher = set(speicher.benutzt) if speicher else set()
        agg = {}
        res, daten = rechnen(meta, veh, status, warn, standort, name, limit, kor, min_kmh, speicher, agg, gehend=gehend)
        # wie nach dem Zwischenspeicher: nur JSON-Typen (Treffer und neu gerechnet liefern dasselbe)
        gespeichert = json.loads(json.dumps({"res": res, "daten": daten, "aggregat": agg,
                                             "abhaengig": sorted(speicher.benutzt - vorher) if speicher else []}))
        res, daten = gespeichert["res"], gespeichert["daten"]
        if speicher:
            speicher.speichern(DATEI_EBENE, schluessel, gespeichert)
    if aggregat_ordner and gespeichert.get("aggregat"):  # Zwischenstand fuer daten_bauen.py (nicht in die Seiten)
        ziel = os.path.join(aggregat_ordner, standort.replace("/", os.sep))
        os.makedirs(ziel, exist_ok=True)
        with open(os.path.join(ziel, base + ".aggregat.json"), "w", encoding="utf-8", newline="\n") as f:
            json.dump({"standort": standort, "datei": name, "tempolimit_kmh": res.get("tempolimit_kmh"), **gespeichert["aggregat"]}, f,
                      ensure_ascii=False, separators=(",", ":"))
    schreibe_yaml(os.path.join(outdir, base + ".yaml"), ["# " + HINWEIS_AUSWERTUNG] + yaml_zeilen(res))
    if daten:
        with open(os.path.join(outdir, base + ".zellen.json"), "w", encoding="utf-8", newline="\n") as f:
            json.dump(daten, f, ensure_ascii=False, separators=(",", ":"))
            f.write("\n")
    return res


def _aufgabe(a):
    """Eine Datei auswerten (auch in einem eigenen Prozess). Gibt (Index, res oder Fehlertext, benutzte Zwischenspeicher-Eintraege)."""
    i, f, outdir, standort, limit, meta, status, min_kmh, korrekturen, cache, csv_schreiben, aggregat_ordner = a
    speicher = zwischenspeicher.Zwischenspeicher(cache) if cache else None
    try:
        res = convert(f, outdir, standort, limit, meta, status, min_kmh, korrekturen, speicher, csv_schreiben, aggregat_ordner)
    except Exception as e:  # eine fehlerhafte Datei soll den Lauf nicht beenden
        return i, f"{type(e).__name__}: {e}", set(speicher.benutzt) if speicher else set()
    return i, res, set(speicher.benutzt) if speicher else set()

def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("eingabe", help=".dsd-Datei oder Ordner mit .dsd-Dateien")
    ap.add_argument("-o", "--out", help="Ausgabeordner (Standard: neben der Eingabe)")
    ap.add_argument("--limit", type=int,
                    help="Tempolimit (km/h) fuer alle Dateien erzwingen (Standard: aus der DSD ableiten)")
    ap.add_argument("--min-kmh", type=int, default=0,
                    help="zusaetzlich Werte unter dieser Geschwindigkeit aus der Auswertung nehmen, CSV bleibt vollstaendig "
                         "(Standard: 0; den Rauschboden rechnet das Skript ohnehin heraus, siehe docs/rauschen.md)")
    ap.add_argument("--korrekturen", default=os.path.join(os.path.dirname(os.path.abspath(__file__)), "belege", "korrekturen.json"),
                    help="Korrekturen des Tempolimits aus den Mitteilungen (Standard: belege/korrekturen.json, falls vorhanden)")
    ap.add_argument("--meta", action="store_true")
    ap.add_argument("--status", action="store_true")
    ap.add_argument("--keine-csv", action="store_true", help="keine CSV je Datei schreiben")
    ap.add_argument("--cache", help="Ordner fuer den Zwischenspeicher (Ergebnisse je Datei, siehe zwischenspeicher.py)")
    ap.add_argument("--jobs", type=int, default=1, help="so viele Dateien gleichzeitig auswerten (Standard 1)")
    ap.add_argument("--aggregat", metavar="ORDNER", help="Zwischenstand des bereinigten Aggregats je Datei hierhin schreiben (daten_bauen.py macht daraus die CSV-Dateien)")
    a = ap.parse_args()

    if os.path.isdir(a.eingabe):
        wurzel = a.eingabe
        files = sorted(os.path.join(d, f) for d, _, fs in os.walk(wurzel) for f in fs if f.lower().endswith(".dsd"))
    else:
        wurzel = os.path.dirname(os.path.abspath(a.eingabe))
        files = [a.eingabe]

    korrekturen = {}
    if os.path.exists(a.korrekturen):  # nur das Tempolimit; die Zeitraeume der Mitteilungen gelten fuer die staedtischen Auswertungen
        with open(a.korrekturen, encoding="utf-8") as fh:
            korrekturen = json.load(fh).get("tempolimit", {})
    aufgaben = []
    for i, f in enumerate(files):
        # ohne -o neben der DSD, mit -o dieselbe Ordnerstruktur unter dem Ausgabeordner
        dsd_ordner = os.path.dirname(os.path.abspath(f))
        rel = os.path.relpath(dsd_ordner, os.path.abspath(wurzel)).replace(os.sep, "/")
        standort = os.path.basename(dsd_ordner) if rel == "." else rel  # relativer Ordnerpfad
        outdir = os.path.join(a.out, rel) if a.out else dsd_ordner
        os.makedirs(outdir, exist_ok=True)
        aufgaben.append((i, f, outdir, standort, a.limit, a.meta, a.status, a.min_kmh, korrekturen, a.cache, not a.keine_csv,
                         os.path.abspath(a.aggregat) if a.aggregat else None))
    if a.jobs > 1 and len(aufgaben) > 1:
        with multiprocessing.Pool(a.jobs) as pool:
            ergebnisse = list(pool.imap_unordered(_aufgabe, aufgaben))
    else:
        ergebnisse = [_aufgabe(x) for x in aufgaben]
    ergebnisse.sort(key=lambda x: x[0])
    rows, benutzt = [], set()
    for i, s, b in ergebnisse:
        benutzt |= b
        if isinstance(s, str):
            print(f"FEHLER {files[i]}: {s}", file=sys.stderr)
            continue
        s["seite"] = f"standorte/{standort_slug(aufgaben[i][3])}.html"  # Detailseite (seiten_bauen.py), nicht in der Einzel-YAML
        rows.append(s)
        g, e = s.get("geschwindigkeit_kmh", {}), s.get("einhaltung", {})
        print(f"{s['standort']} / {s['datei']}: limit={s['tempolimit_kmh']} n={s['anzahl_fahrzeuge']} "
              f"v85={g.get('v85')} v95={g.get('v95')} v99={g.get('v99')} "
              f"qual={e.get('qualifizierte_einhaltungsquote_prozent')} ohne_toleranz={e.get('einhaltungsquote_ohne_toleranz_prozent')} "
              f"warnungen={s['warnungen']}", file=sys.stderr)
    if a.cache and os.path.isdir(a.eingabe) and not any(isinstance(s, str) for _, s, _ in ergebnisse):
        # ohne numpy bleiben die Ergebnisse mit numpy stehen (ein spaeterer Lauf mit numpy braucht sie wieder)
        schonen = ("einsatz", "verhalten", "vorlagen", "ampeltakt") + (() if verhalten.verfuegbar() else NUR_MIT_NUMPY)  # einsaetze.py, ampelphasen.py
        weg = zwischenspeicher.Zwischenspeicher(a.cache).aufraeumen(benutzt, schonen)
        print(f"Zwischenspeicher: {len(benutzt)} Eintraege benutzt, {weg} veraltete entfernt", file=sys.stderr)
    if os.path.isdir(a.eingabe) and rows:
        summe = a.out or a.eingabe
        z = []
        for res in rows:
            teil = yaml_zeilen(res, 2)
            teil[0] = "  - " + teil[0].lstrip()
            z += teil
        schreibe_yaml(os.path.join(summe, "auslesungen.yaml"), ["# " + HINWEIS_AUSWERTUNG, "standorte:"] + z)
        with open(os.path.join(summe, "auswertung.json"), "w", encoding="utf-8", newline="\n") as f:
            json.dump({"standorte": rows}, f, ensure_ascii=False, indent=1)
            f.write("\n")
        flache = [flach({k: x for k, x in r.items() if k != "gehend"}) for r in rows]  # summary.csv: nur die Richtung kommend
        keys = list(dict.fromkeys(k for r in flache for k in r))
        with open(os.path.join(summe, "summary.csv"), "w", newline="", encoding="utf-8") as f:
            w = csv.DictWriter(f, fieldnames=keys)
            w.writeheader()
            w.writerows(flache)


if __name__ == "__main__":
    main()
