#!/usr/bin/env python3
# SPDX-License-Identifier: MIT
# Copyright (c) 2026 Fabian Grewing
"""Probe der Sättigung auf echtem Verkehr mit Kolonnen (docs/totzeit.md, „Sättigung“): Ein Seitenradar SDR Traffic+ hat jedes Fahrzeug mit Sekunde und Tempo
aufgezeichnet. Darauf wird ein Display mit fester Sperre und allmählich wieder steigender Aufnahme simuliert. So ist bekannt, welche Fahrzeuge fehlen.

    python3 tools/totzeit_sdr.py <Datei.sdr>        (die Rohdatei liegt nicht im Repository)

Aufbau der Datei, aus den Bytes erschlossen: Sätze zu 11 Byte: 0x0b, Tempo, Jahr, Monat, Tag, Stunde, Minute, Sekunde, Richtung, Länge (vermutlich dm), Prüfbyte;
dazwischen Statussätze, die hier übersprungen werden.
"""
import datetime as dt
import os
import sys

import numpy as np

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))
import saettigung  # noqa: E402

VON, BIS = dt.datetime(2023, 9, 26, 3), dt.datetime(2023, 10, 9, 17)  # Zeitbereich des Berichts der Verwaltung
KLASSEN = ((25, 75), (75, 150), (150, 300), (300, 450), (450, 700))
GERAETE = ((2, 3), (5, 0), (5, 4), (5, 8), (8, 4))  # Sperre, Dauer des Anstiegs danach (s)


def lesen(pfad):
    """(Sekunden seit 1970, km/h) der Fahrzeuge der Hauptrichtung (0) im Zeitbereich, zeitlich sortiert."""
    with open(pfad, "rb") as fh:
        b = fh.read()
    out, i = [], 0
    while i + 11 <= len(b):
        r = b[i:i + 11]
        if r[0] == 11 and r[2] == 23 and 1 <= r[3] <= 12 and 1 <= r[4] <= 31 and r[5] < 24 and r[6] < 60 and r[7] < 60:
            z = dt.datetime(2023, r[3], r[4], r[5], r[6], r[7])
            if r[8] == 0 and VON <= z < BIS:
                out.append(((z - saettigung.NULL).total_seconds(), r[1]))
            i += 11
        else:
            i += 1
    a = np.array(sorted(out), dtype=np.int64)
    return a[:, 0], a[:, 1]


def geraet(t, sperre, anstieg, zufall):
    """Welche Fahrzeuge ein Display erfasst: während der Sperre keines, danach mit steigender Wahrscheinlichkeit."""
    k, frei = np.zeros(len(t), bool), -10 ** 18
    for i, y in enumerate(t.tolist()):
        d = y - frei
        if d >= sperre and (d >= sperre + anstieg or zufall.random() < (d - sperre + 0.5) / (anstieg + 0.5)):
            k[i], frei = True, y
    return k


def v85(v, gewicht=None):
    h = np.bincount(v, weights=gewicht, minlength=200)
    c = np.cumsum(h)
    j = int(np.searchsorted(c, 0.85 * c[-1]))
    return j + (0.85 * c[-1] - c[j - 1]) / h[j]


def main():
    t, v = lesen(sys.argv[1])
    _, inv = np.unique(t // 3600, return_inverse=True)
    m, zufall = np.bincount(inv), np.random.default_rng(1)
    print(f"{len(t)} Fahrzeuge, höchstens {m.max()} je Stunde, V85 {v85(v):.1f}, bis 50 km/h {100 * (v <= 50).mean():.1f} %, bis 60 km/h {100 * (v <= 60).mean():.1f} %")
    for sperre, anstieg in GERAETE:
        k = geraet(t, sperre, anstieg, zufall)
        n, T = np.bincount(inv, weights=k), saettigung.blindzeit(t[k])
        mittel = np.bincount(inv, weights=v * k) / np.maximum(n, 1)
        g = (1 / (1 - np.minimum(n * T / 3600, saettigung.MAX_BLIND)))[inv[k]]
        print(f"Sperre {sperre} s, Anstieg {anstieg} s: T = {T:.1f} s, es fehlen {100 * (~k).mean():.0f} %, geschätzt {saettigung.verpasst(n[n > 0], T):.0f} %")
        print("   Fahrzeuge je Stunde, wahr/geschätzt fehlend: " + "; ".join(
            f"{a}-{b}: {100 * (1 - n[q].sum() / m[q].sum()):.0f}/{saettigung.verpasst(n[q], T):.0f} %" for a, b in KLASSEN for q in [(m >= a) & (m < b)]))
        print(f"   V85 {v85(v[k]):.1f} (hochgerechnet {v85(v[k], g):.1f}), bis 50 km/h {100 * (v[k] <= 50).mean():.1f} % ({100 * np.average(v[k] <= 50, weights=g):.1f}), bis 60 km/h "
              f"{100 * (v[k] <= 60).mean():.1f} % ({100 * np.average(v[k] <= 60, weights=g):.1f}); verpasste gegen erfasste derselben Stunde {(v[~k] - mittel[inv[~k]]).mean():+.1f} km/h")


if __name__ == "__main__":
    main()
