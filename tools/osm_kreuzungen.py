# SPDX-License-Identifier: MIT
"""Kreuzungen einer Messstraße aus OpenStreetMap (Overpass API): je Kreuzung die kreuzende Straße, die Entfernung vom Standort des
Displays und den Winkel zwischen den Straßen. Hilfe für Fremdsignale (docs/verhalten.md, Signalquellen und Fremdsignale) und für
Einträge mit art "verkehr" in belege/standort-hinweise.json; die Werte werden von Hand übernommen, mit Quelle osm und Tag der Abfrage.

Die Entfernung ist nur so gut wie der Standort: bei "Mitte der Straße" (docs/standorte.md) sagt sie nichts über das Display.

  python3 -I tools/osm_kreuzungen.py --punkt 51.1622501,6.6703125 --strasse Martinstraße [--radius 200]

Daten: © OpenStreetMap-Mitwirkende, ODbL (https://www.openstreetmap.org/copyright).
"""
import argparse
import json
import math
import time
import urllib.error
import urllib.parse
import urllib.request

OVERPASS = "https://overpass-api.de/api/interpreter"
UA = "datenauswertung/1.0"
FAHRSTRASSEN = {"motorway", "trunk", "primary", "secondary", "tertiary", "unclassified", "residential", "living_street",
                "motorway_link", "trunk_link", "primary_link", "secondary_link", "tertiary_link", "service"}


def meter(a, b):
    """(Ost, Nord) in Metern von a nach b, (Breite, Länge) in Grad, lokal eben."""
    return ((b[1] - a[1]) * 111320 * math.cos(math.radians(a[0])), (b[0] - a[0]) * 110540)


def abfragen(punkt, radius):
    d_b, d_l = (radius + 300) / 110540, (radius + 300) / (111320 * math.cos(math.radians(punkt[0])))
    q = (f'[out:json][timeout:60];way({punkt[0] - d_b},{punkt[1] - d_l},{punkt[0] + d_b},{punkt[1] + d_l})["highway"];out geom;')
    req = urllib.request.Request(OVERPASS, data=urllib.parse.urlencode({"data": q}).encode(), headers={"User-Agent": UA})
    for versuch in range(4):  # der oeffentliche Server ist oft ausgelastet (429, 502, 504)
        try:
            with urllib.request.urlopen(req, timeout=90) as r:
                return json.load(r)["elements"]
        except urllib.error.HTTPError as e:
            if e.code not in (429, 502, 503, 504) or versuch == 3:
                raise
            time.sleep(20 * (versuch + 1))


def richtung(weg, i):
    """Richtung (Einheitsvektor, Ost/Nord) des Wegs am Knoten i, aus den Nachbarknoten."""
    g = weg["geometry"]
    a, b = g[max(i - 1, 0)], g[min(i + 1, len(g) - 1)]
    x, y = meter((a["lat"], a["lon"]), (b["lat"], b["lon"]))
    n = math.hypot(x, y) or 1.0
    return x / n, y / n


def kreuzungen(wege, punkt, strasse, radius):
    haupt = [w for w in wege if w.get("tags", {}).get("name") == strasse]
    andere = [w for w in wege if w.get("tags", {}).get("name") != strasse and w.get("tags", {}).get("highway") in FAHRSTRASSEN]
    out = {}
    for h in haupt:
        for i, n in enumerate(h["nodes"]):
            for w in andere:
                if n not in w["nodes"]:
                    continue
                j = w["nodes"].index(n)
                g = h["geometry"][i]
                x, y = meter(punkt, (g["lat"], g["lon"]))
                dist = math.hypot(x, y)
                if dist > radius:
                    continue
                r1, r2 = richtung(h, i), richtung(w, j)
                winkel = math.degrees(math.acos(min(1.0, abs(r1[0] * r2[0] + r1[1] * r2[1]))))
                name = w["tags"].get("name") or f'(ohne Namen, {w["tags"]["highway"]})'
                k = (n, name)
                if k not in out:
                    out[k] = {"knoten": n, "strasse": name, "art": w["tags"]["highway"], "entfernung_m": round(dist),
                              "winkel_grad": round(winkel), "peilung_grad": round(math.degrees(math.atan2(x, y)) % 360),
                              "breite": g["lat"], "laenge": g["lon"], "wege": sorted({h["id"], w["id"]})}
    return sorted(out.values(), key=lambda k: k["entfernung_m"])


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--punkt", required=True, help="Breite,Länge des Displays")
    ap.add_argument("--strasse", required=True, help="Name der Messstraße in OSM")
    ap.add_argument("--radius", type=float, default=200)
    a = ap.parse_args()
    punkt = tuple(float(v) for v in a.punkt.split(","))
    for k in kreuzungen(abfragen(punkt, a.radius), punkt, a.strasse, a.radius):
        print(f'{k["entfernung_m"]:5} m  Peilung {k["peilung_grad"]:3}°  Winkel {k["winkel_grad"]:2}°  {k["strasse"]} ({k["art"]})  '
              f'Knoten {k["knoten"]}, Wege {k["wege"]}')


if __name__ == "__main__":
    main()
