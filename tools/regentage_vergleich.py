# SPDX-License-Identifier: MIT
"""Regentage gegen trockene Tage je eigener Auswertung, nur Stunden ohne Regen am Standort (docs/wetter.md, Regen am Standort).

Liest die bereinigten Stundendaten (DATEN.md): volle Stunden mit regenklasse 0 oder leer. Regentag / trockener Tag wie die Auswahl der Detailseite
(dsd2csv.tagesregen an der Lage der Auslesung: ab 2 mm / unter 0,1 mm). Je Auswertung mit mindestens 8 Regentagen und 15 trockenen Tagen:
V85, Einhaltung und Fahrzeuge je Stunde, die trockenen Tage je Zelle (Tagtyp x Stunde) auf die Stundenzahl der Regentage gewichtet.
Gegenprobe: die trockenen Tage zufällig geteilt (so viele wie Regentage gegen den Rest), fünfmal je Auswertung.
Aufruf: python3 -I tools/regentage_vergleich.py [_vorschau/daten]"""
import collections
import csv
import datetime as dt
import gzip
import os
import random
import statistics
import sys

WURZEL = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, WURZEL)


def v85(h):
    n = sum(h.values())
    k, kum = 0.85 * n, 0
    for v in sorted(h):
        kum += h[v]
        if kum >= k:
            return v


def einhaltung(h, lim):
    return 100 * sum(c for v, c in h.items() if v <= lim) / sum(h.values())


def vert(xs, f="%.1f"):
    xs = sorted(xs)
    q = lambda p: xs[min(len(xs) - 1, int(p * len(xs)))]  # noqa: E731
    return ("Median " + f + ", 10 %% " + f + ", 90 %% " + f) % (statistics.median(xs), q(0.1), q(0.9))


def main():
    import dsd2csv
    ordner = sys.argv[1] if len(sys.argv) > 1 else os.path.join(WURZEL, "_vorschau", "daten")
    with open(os.path.join(ordner, "auslesungen.csv"), encoding="utf-8", newline="") as fh:
        lage = {r["auslesung_id"]: (float(r["lage_breite"]), float(r["lage_laenge"])) for r in csv.DictReader(fh) if r["lage_breite"]}
    limits, tagreg = {}, {}
    with open(os.path.join(ordner, "auswertungen-eigen.csv"), encoding="utf-8", newline="") as fh:
        for r in csv.DictReader(fh):
            if r["tempolimit_kmh"]:
                limits[r["eigen_id"]] = int(r["tempolimit_kmh"])
                tagreg[r["eigen_id"]] = dsd2csv.tagesregen(ort=lage.get(r["auslesung_id"]))
    je = collections.defaultdict(lambda: {"regen": collections.defaultdict(lambda: [collections.Counter(), set()]),
                                          "trocken": collections.defaultdict(lambda: [collections.Counter(), set()]),
                                          "tag": collections.defaultdict(collections.Counter)})
    art_cache = {}
    with gzip.open(os.path.join(ordner, "auswertungen-eigen-stunden.csv.gz"), "rt", encoding="utf-8", newline="") as fh:
        for r in csv.DictReader(fh):
            if r["voll"] != "1" or r["regenklasse"] not in ("", "0") or r["eigen_id"] not in limits:
                continue
            key = (r["eigen_id"], r["datum"])
            if key not in art_cache:
                mm = tagreg[r["eigen_id"]](dt.date.fromisoformat(r["datum"]))
                art_cache[key] = None if mm is None else "regen" if mm >= dsd2csv.REGENTAG_MM else "trocken" if mm < dsd2csv.TROCKENTAG_MM else None
            a = art_cache[key]
            if not a:
                continue
            e = je[r["eigen_id"]]
            typ = "so" if r["feiertag"] == "1" or r["wochentag"] == "7" else "sa" if r["wochentag"] == "6" else "wt"
            v, n = int(r["kmh"]), int(r["anzahl"])
            z = e[a][(typ, r["stunde"])]
            z[0][v] += n
            z[1].add((r["datum"], r["stunde"], r["utc_versatz_h"]))
            if a == "trocken":
                e["tag"][r["datum"]][v] += n
    zeilen, dv, de = [], [], []
    rnd = random.Random(1)
    for eid, e in je.items():
        lim = limits[eid]
        tage_r = {s[0] for z in e["regen"].values() for s in z[1]}
        tage_t = sorted(e["tag"])
        if len(tage_r) < 8 or len(tage_t) < 15:
            continue
        hr, ht = collections.Counter(), collections.Counter()
        nr = nt = 0.0
        for c, (h, st) in e["regen"].items():
            if c in e["trocken"] and e["trocken"][c][1]:
                th, tst = e["trocken"][c]
                hr.update(h)
                nr += len(st)
                for v, x in th.items():
                    ht[v] += x * len(st) / len(tst)
                nt += len(st)
        if not hr or not ht:
            continue
        zeilen.append((eid, len(tage_r), v85(hr) - v85(ht), einhaltung(hr, lim) - einhaltung(ht, lim), 100 * (sum(hr.values()) / nr / (sum(ht.values()) / nt) - 1)))
        for _ in range(5):
            teil = set(rnd.sample(tage_t, min(len(tage_r), len(tage_t) // 2)))
            ha, hb = collections.Counter(), collections.Counter()
            for d in tage_t:
                (ha if d in teil else hb).update(e["tag"][d])
            dv.append(v85(ha) - v85(hb))
            de.append(einhaltung(ha, lim) - einhaltung(hb, lim))
    print("%d eigene Auswertungen (mindestens 8 Regentage und 15 trockene Tage), nur Stunden ohne Regen am Standort" % len(zeilen))
    print("Regentage je Auswertung: " + vert([z[1] for z in zeilen], "%d"))
    d = [z[2] for z in zeilen]
    print("V85 Regentag - trockener Tag [km/h]: %s; gleich in %d, |d| >= 2 in %d" % (vert(d, "%d"), sum(1 for x in d if x == 0), sum(1 for x in d if abs(x) >= 2)))
    print("Einhaltung [Prozentpunkte]: " + vert([z[3] for z in zeilen]))
    print("Fahrzeuge je Stunde [%]: " + vert([z[4] for z in zeilen]))
    print("Gegenprobe (trockene Tage zufällig geteilt): V85 %s; gleich in %.0f %%; Einhaltung %s" % (
        vert(dv, "%d"), 100 * sum(1 for x in dv if x == 0) / len(dv), vert(de)))


if __name__ == "__main__":
    main()
