# SPDX-License-Identifier: MIT
"""Regen an zwei Stationen gegen ihren Abstand, und wie gut Regeln für "trockene Stunde am Standort" sind (docs/wetter.md, Regen am Standort).

Nur aus belege/wetter.json (Reihen je Station, Stundenwerte in Ortszeit).
1. Je Stationspaar: Korrelation der Stundenmengen, Anteil der nassen Stunden (ab 0,1 mm) einer Station, in denen die andere auch nass ist, und
   der Anteil der Stunden mit mindestens 0,5 mm an der einen, in denen die andere nach der früheren Regel (diese Stunde, die drei davor und
   die danach unter 0,1 mm) trocken war; gemittelt nach Abstand.
2. Regeln, geprüft an den Neusser Stationen als Ersatz für einen Standort: Vorhersage aus den übrigen Stationen ("ab August 2024": alle;
   "vor August 2024": nur die Stationen außerhalb Neuss). Regel = die n nächsten Stationen mit Wert, alle trocken in h-vor..h+nach.
   Ausgabe: behaltene Stunden und verpasster Regen (die Ersatz-Station ist nass, obwohl die Regel trocken sagt).
Aufruf: python3 -I tools/regen_stationen.py [belege/wetter.json]"""
import datetime as dt
import itertools
import json
import math
import os
import sys

WURZEL = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
H = dt.timedelta(hours=1)


def km(a, b):
    la1, lo1, la2, lo2 = map(math.radians, (a["breite"], a["laenge"], b["breite"], b["laenge"]))
    return 6371 * math.hypot((lo2 - lo1) * math.cos((la1 + la2) / 2), la2 - la1)


def stunden(reihe):
    out = {}
    for d, t in reihe["tage"].items():
        d0 = dt.date.fromisoformat(d)
        std = t.get("std")
        for h in range(24):
            v = std[h] if std else (0.0 if t.get("mm") == 0 else None)
            if v is not None:
                out[dt.datetime(d0.year, d0.month, d0.day, h)] = v
    return out


def trocken(s, t, vor, nach):
    """s in t-vor..t+nach unter 0,1 mm (und mit Wert)."""
    for o in range(-vor, nach + 1):
        v = s.get(t + o * H)
        if v is None or v >= 0.1:
            return False
    return True


def paare(reihen, S):
    print("1. Stationspaare nach Abstand (gerichtete Paare, Mittel):")
    zeilen = []
    for a, b in itertools.permutations(reihen, 2):
        sa, sb = S[a], S[b]
        gem = [t for t in sa if t in sb]
        if len(gem) < 24 * 60:
            continue
        na = [t for t in gem if sa[t] >= 0.1]
        t0 = [t for t in gem if trocken(sa, t, 3, 1)]
        xa, xb = [sa[t] for t in gem], [sb[t] for t in gem]
        ma, mb = sum(xa) / len(xa), sum(xb) / len(xb)
        va, vb = sum((x - ma) ** 2 for x in xa), sum((y - mb) ** 2 for y in xb)
        r = sum((x - ma) * (y - mb) for x, y in zip(xa, xb)) / math.sqrt(va * vb) if va and vb else 0.0
        zeilen.append((km(reihen[a], reihen[b]), r, sum(1 for t in na if sb[t] >= 0.1) / len(na) if na else 0.0,
                       sum(1 for t in t0 if sb[t] >= 0.5) / len(t0)))
    for lo, hi in ((0, 4), (4, 6), (6, 8), (8, 12), (12, 20), (20, 40)):
        p = [z for z in zeilen if lo <= z[0] < hi]
        if p:
            m = [sum(z[i] for z in p) / len(p) for i in (1, 2, 3)]
            print("  %2d-%2d km: %3d Paare  Korrelation %.2f  beide nass %.0f %%  ab 0,5 mm trotz 'trocken' %.2f %%" % (lo, hi, len(p), m[0], 100 * m[1], 100 * m[2]))


def regeln(reihen, S):
    neuss = [k for k in reihen if k.startswith("198")]
    aussen = [k for k in reihen if not k.startswith("198")]
    print("\n2. Regeln an den Neusser Stationen als Ersatz-Standort:")
    for zeit, kandidaten in (("ab August 2024 (alle übrigen Stationen)", None), ("vor August 2024 (nur Stationen außerhalb Neuss)", aussen)):
        print("  " + zeit)
        for n, vor, nach, name in ((1, 3, 1, "nächste Station, 3 h davor, 1 h danach (frühere Regel)"), (1, 1, 1, "nächste Station, je 1 h"),
                                   (3, 3, 1, "3 nächste, 3 h davor, 1 h danach"), (3, 1, 1, "3 nächste, je 1 h (jetzige Regel)")):
            beh = tot = v1 = v5 = 0
            for b in neuss:
                andere = sorted((k for k in (kandidaten or reihen) if k != b), key=lambda k: km(reihen[b], reihen[k]))
                for t, y in S[b].items():
                    gew = []
                    for k in andere:
                        if all((t + o * H) in S[k] for o in range(-vor, nach + 1)):
                            gew.append(k)
                            if len(gew) == n:
                                break
                    if len(gew) < n:
                        continue
                    tot += 1
                    if all(trocken(S[k], t, vor, nach) for k in gew):
                        beh += 1
                        v1 += y >= 0.1
                        v5 += y >= 0.5
            print("    %-55s behalten %4.1f %%  verpasst ab 0,1 mm %.2f %%, ab 0,5 mm %.3f %% der behaltenen Stunden" % (
                name, 100 * beh / tot, 100 * v1 / beh, 100 * v5 / beh))


def main():
    pfad = sys.argv[1] if len(sys.argv) > 1 else os.path.join(WURZEL, "belege", "wetter.json")
    reihen = json.load(open(pfad, encoding="utf-8"))["reihen"]
    S = {k: stunden(r) for k, r in reihen.items()}
    paare(reihen, S)
    regeln(reihen, S)


if __name__ == "__main__":
    main()
