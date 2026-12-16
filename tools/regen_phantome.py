# SPDX-License-Identifier: MIT
"""Regenphantome als Regenmelder am Standort und die Regel für "Stunde ohne Regen" (docs/wetter.md, Regen am Standort).

Je DSD-Datei (Richtung kommend, Fahrzeuge mit nutzbarer Zeit, vor jedem Abzug), vollständig aufgezeichnete Stunden:
  Erwartung je Zelle (Tagtyp, Stunde) aus "sicher trockenen" Stunden: alle Stationen bis 12 km (sonst die drei nächsten) in h-3..h+3 unter 0,1 mm.
  Phantome = Datensätze bis 6 km/h (Geräte mit Erfassung ab höchstens 5 km/h) bzw. 7-12 km/h (ab 7 km/h); Fahrzeuge = ab 18 km/h.
1. Radar (rauschen.radarregen) gegen die nächste Station: Anteil der Stunden mit mindestens 0,5 mm an einer Station bis 5 km, die das Radar
   meldet, und Anteil der sicher trockenen Stunden, die es meldet (Fehlalarm), nach Erfassungsgrenze.
2. Frühere Regel (nächste Station, diese Stunde, drei davor und die danach unter 0,1 mm) gegen die jetzige (rauschen.klassen_am_standort):
   behaltene Stunden, Phantome und Fahrzeuge je Stunde gegen die Erwartung. Bei der jetzigen Regel sind die Phantome nicht unabhängig (das
   Radar wählt nach ihnen aus); unabhängig sind die Fahrzeuge.
3. Stunden gegen 10-Minuten-Fenster (rauschen.fenster_ohne_regen, dazu ohne das Radar je Stunde): behaltene Zeit, Phantome und Fahrzeuge in der behaltenen Zeit gegen die
   Erwartung, und der Anteil behaltener Zeit an Regentagen (ab 2 mm an der nächsten Station mit Tageswert), anderen Tagen und trockenen Tagen
   (unter 0,1 mm). Nur Stunden, in denen alle Fenster 10-Minuten-Werte von drei Stationen haben.
Aufruf: python3 -I tools/regen_phantome.py [--auswertung _vorschau/auswertung.json] [--jobs 8]"""
import argparse
import collections
import datetime as dt
import json
import multiprocessing
import os
import sys

WURZEL = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, WURZEL)  # python -I nimmt das Skriptverzeichnis nicht auf
H = dt.timedelta(hours=1)


def eine(a):
    rel, datei = a
    import dsd2csv as d
    import rauschen as r
    ort = d.koordinaten(rel)
    if not ort:
        return None
    meta, veh, status, warn = d.parse(open(os.path.join(WURZEL, rel, datei), "rb").read())
    erf = d.byte_wert(meta.get("capture_min_speed")) or 0
    uhr, ber, teil, spannen = d.analysiere_uhr(veh, status, mit_spannen=True)
    if len(ber) < 3000:
        return None
    abged = r.abgedeckte_stunden(spannen)
    w = d._wetter(d.WETTER)
    stat = sorted((d._km(ort, (s["breite"], s["laenge"])), s["tage"]) for s in w["reihen"].values())

    def werte(t):
        out = []
        for km_, tage in stat:
            tag = tage.get(t.date().isoformat())
            if tag and "mm" in tag:
                v = 0.0 if "std" not in tag else tag["std"][t.hour]
                if v is not None:
                    out.append((km_, v))
        return out
    cache = {}

    def mw(t):
        if t not in cache:
            cache[t] = werte(t)
        return cache[t]

    def sicher(t):
        for o in range(-3, 4):
            m = mw(t + o * H)
            nah = [v for k, v in m if k <= 12] or [v for _, v in m[:3]]
            if len(m) < 3 or any(v >= 0.1 for v in nah):
                return False
        return True

    def alt_trocken(t):
        for o in range(-3, 2):
            m = mw(t + o * H)
            if not m or m[0][1] >= 0.1:
                return False
        return True
    neu = r.klassen_am_standort(d.regenstationen(ort=ort), abged, ber)
    regen10 = d.regenfenster(ort=ort)
    masken = r.fenster_ohne_regen(regen10, abged, neu, ber)
    masken_ohne = r.fenster_ohne_regen(regen10, abged, neu, ber, radar_je_stunde=False)  # zum Vergleich: ohne Radar je Stunde
    tagesregen = d.tagesregen(ort=ort)
    radar = r.radarregen(ber, abged, r.regenklassen(d.regenstationen(ort=ort), abged))
    bis = (0, 6) if erf <= 5 else (7, 12) if erf <= 7 else None
    ph, fz, phf, fzf = collections.Counter(), collections.Counter(), collections.Counter(), collections.Counter()
    for t, v in ber:
        k = (t.date(), t.hour)
        f = t.minute // 10
        if bis and bis[0] <= v <= bis[1]:
            ph[k] += 1
            phf[k + (f,)] += 1
        if v >= 18:
            fz[k] += 1
            fzf[k + (f,)] += 1
    zeit = {k: dt.datetime(k[0].year, k[0].month, k[0].day, k[1]) for k in abged}
    tr = {k for k in abged if sicher(zeit[k])}
    erw = collections.defaultdict(lambda: [0, 0, 0])
    for k in tr:
        z = erw[(r.tagtyp(zeit[k]), k[1])]
        z[0] += ph[k]
        z[1] += fz[k]
        z[2] += 1
    zeilen = []
    for k in abged:
        z = erw.get((r.tagtyp(zeit[k]), k[1]))
        m = mw(zeit[k])
        if not z or z[2] < 3 or not z[1] or not m:
            continue
        fe = [f for f in range(6) if masken[k] >> f & 1]
        fe2 = [f for f in range(6) if masken_ohne[k] >> f & 1]
        mit10 = all(len(regen10(k[0], k[1], f)) >= 3 for f in range(6)) if regen10 else False
        mm = tagesregen(k[0]) if tagesregen else None
        zeilen.append({"alt": alt_trocken(zeit[k]), "neu": d.ohne_regen(neu.get(k)), "sicher": k in tr, "radar": k in radar,
                       "st05": m[0][0] <= 5 and m[0][1] >= 0.5, "ph": ph[k], "ph_e": z[0] / z[2], "fz": fz[k], "fz_e": z[1] / z[2],
                       "mit10": mit10, "n_f": len(fe), "ph_f": sum(phf[k + (f,)] for f in fe), "fz_f": sum(fzf[k + (f,)] for f in fe),
                       "n_f2": len(fe2), "ph_f2": sum(phf[k + (f,)] for f in fe2), "fz_f2": sum(fzf[k + (f,)] for f in fe2),
                       "tag": None if mm is None else "regen" if mm >= d.REGENTAG_MM else "trocken" if mm < d.TROCKENTAG_MM else "mittel"})
    return {"datei": f"{rel}/{datei}", "erf": erf, "zeilen": zeilen}


def gruppe(e):
    return "ab 3-5 km/h" if e["erf"] <= 5 else "ab 7 km/h" if e["erf"] <= 7 else "ab 9-10 km/h"


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--auswertung", default=os.path.join(WURZEL, "_vorschau", "auswertung.json"))
    ap.add_argument("--jobs", type=int, default=8)
    a = ap.parse_args()
    aus = json.load(open(a.auswertung, encoding="utf-8"))["standorte"]
    with multiprocessing.Pool(a.jobs) as pool:
        erg = [x for x in pool.map(eine, [(s["standort"], s["datei"]) for s in aus]) if x]
    namen = ("ab 3-5 km/h", "ab 7 km/h", "ab 9-10 km/h")
    print("1. Radar gegen Station (Stunden):")
    for g in namen:
        zs = [z for e in erg if gruppe(e) == g for z in e["zeilen"]]
        n5 = [z for z in zs if z["st05"]]
        nt = [z for z in zs if z["sicher"]]
        print("  Erfassung %-12s %3d Dateien  ab 0,5 mm an Station bis 5 km: %5.1f %% gemeldet (%d Stunden)  sicher trocken: %4.2f %% gemeldet (%d Stunden)" % (
            g, sum(1 for e in erg if gruppe(e) == g), 100 * sum(z["radar"] for z in n5) / max(1, len(n5)), len(n5),
            100 * sum(z["radar"] for z in nt) / max(1, len(nt)), len(nt)))

    def summe(zs):
        if not zs:
            return "-"
        pe = sum(z["ph_e"] for z in zs)
        return "%6d Stunden  Phantome x%s  Fahrzeuge x%.3f" % (len(zs), "%.2f" % (sum(z["ph"] for z in zs) / pe) if pe else " -  ",
                                                               sum(z["fz"] for z in zs) / sum(z["fz_e"] for z in zs))
    print("\n2. Behaltene Stunden (gegen sicher trockene Stunden derselben Zelle):")
    for g in namen:
        zs = [z for e in erg if gruppe(e) == g for z in e["zeilen"]]
        print("  Erfassung %s: alle %s" % (g, summe(zs)))
        print("    frühere Regel behält   %s" % summe([z for z in zs if z["alt"]]))
        print("    jetzige Regel behält   %s" % summe([z for z in zs if z["neu"]]))
        print("    nur die frühere        %s" % summe([z for z in zs if z["alt"] and not z["neu"]]))
        print("    nur die jetzige        %s" % summe([z for z in zs if z["neu"] and not z["alt"]]))

    def summe_f(zs):
        h = sum(z["n_f"] for z in zs) / 6
        pe = sum(z["ph_e"] * z["n_f"] / 6 for z in zs)
        return "%8.0f Stunden  Phantome x%s  Fahrzeuge x%.3f" % (h, "%.2f" % (sum(z["ph_f"] for z in zs) / pe) if pe else " -  ",
                                                                 sum(z["fz_f"] for z in zs) / sum(z["fz_e"] * z["n_f"] / 6 for z in zs))
    print("\n3. Ganze Stunden gegen 10-Minuten-Fenster (nur Stunden mit 10-Minuten-Werten):")
    for g in namen:
        zs = [z for e in erg if gruppe(e) == g for z in e["zeilen"] if z["mit10"]]
        if not zs:
            continue
        print("  Erfassung %s: %d Stunden" % (g, len(zs)))
        print("    Stundenregel behält  %s" % summe([z for z in zs if z["neu"]]))
        print("    Fensterregel behält  %s" % summe_f(zs))
        print("    ohne Radar je Stunde %s" % summe_f([dict(z, n_f=z["n_f2"], ph_f=z["ph_f2"], fz_f=z["fz_f2"]) for z in zs]))
        for tag in ("regen", "mittel", "trocken"):
            zt = [z for z in zs if z["tag"] == tag]
            if zt:
                print("    %-8s Tage: %6d Stunden, Stundenregel behält %5.1f %%, Fensterregel %5.1f %%" % (
                    tag, len(zt), 100 * sum(z["neu"] for z in zt) / len(zt), 100 * sum(z["n_f"] for z in zt) / 6 / len(zt)))


if __name__ == "__main__":
    main()
