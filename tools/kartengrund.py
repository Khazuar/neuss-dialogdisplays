# SPDX-License-Identifier: MIT
"""Kartengrund von Neuss aus OpenStreetMap als SVG: site/karte/ (ODbL).

Die Seite lädt nichts von fremden Servern (site/datenschutz.html), auch keine Kartenkacheln. Darum liegt der Kartengrund im Repository:

  site/karte/grund.svg       Hauptstraßen, Wasser, Stadtgrenze und Ortsnamen
  site/karte/k-<x>-<y>.svg   Nebenstraßen von Neuss in Kacheln, nur für vergrößerte Ausschnitte
  site/karte/karte.json      Ausschnitt und Maßstab, vorhandene Kacheln, Datenstand

Die Bilder enthalten keine Messstellen; die zeichnen startseite_bauen.py und seiten_bauen.py darüber. In der dunklen Ansicht des Browsers
wechseln die Farben von selbst.

  python3 -I tools/kartengrund.py --holen     fragt OpenStreetMap neu ab (Overpass), dann bauen
  python3 -I tools/kartengrund.py             baut aus den gespeicherten Antworten (--roh, Standard .zwischenspeicher/kartengrund)

Daten: © OpenStreetMap-Mitwirkende, ODbL (https://www.openstreetmap.org/copyright).
"""
import argparse
import json
import math
import os
import sys
import time
import urllib.parse
import urllib.request

HIER = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
OVERPASS = "https://overpass-api.de/api/interpreter"
UA = "datenauswertung/1.0"

WEST, OST, SUED, NORD = 6.56, 6.84, 51.114, 51.243  # Ausschnitt in Grad
BREITE = 1400  # Breite des Bildes in Einheiten; 1 Einheit sind rund 14 m
KX = math.cos(math.radians(51.18))  # Längengrade sind hier um diesen Faktor kürzer als Breitengrade
MASS = BREITE / ((OST - WEST) * KX)  # Einheiten je Grad Breite
HOEHE = int(round((NORD - SUED) * MASS))
METER = 111320 / MASS  # Meter je Einheit
KACHEL = 100  # Kantenlänge einer Kachel in Einheiten (rund 1,4 km)
GRENZE_NEUSS = 163307  # Relation der Stadt Neuss

BOX = f"{SUED},{WEST},{NORD},{OST}"
ABFRAGEN = {
    "strassen": f'way["highway"~"^(motorway|trunk|primary|secondary|tertiary)$"]({BOX});out tags geom;',
    "grenze": f"relation({GRENZE_NEUSS});out geom;",
    "wasser": f'(way["natural"="water"]({BOX});relation["natural"="water"]({BOX});way["waterway"="river"]({BOX}););out geom;',
    "orte": f'node["place"~"^(city|town|suburb|village|quarter)$"]({BOX});out;',
    "klein": f'area({3600000000 + GRENZE_NEUSS})->.n;way["highway"~"^(residential|living_street|unclassified|pedestrian|motorway_link|trunk_link|primary_link|'
             'secondary_link)$"](area.n);out tags geom;',
}
# Klasse in OpenStreetMap, Strichbreite, CSS-Klasse; die Reihenfolge ist die Zeichenreihenfolge (unten zuerst)
KLASSEN = (("tertiary", 2.2, "r"), ("secondary", 3.4, "r"), ("primary", 4.4, "r"), ("trunk", 4.4, "t"), ("motorway", 5.5, "m"))
ORTE_GROSS = {"Neuss": (22, 600), "Düsseldorf": (22, 600), "Kaarst": (17, 500)}
ORTE = {"Weckhoven", "Norf", "Holzheim", "Grimlinghausen", "Uedesheim", "Rosellerheide", "Allerheiligen", "Furth-Mitte", "Reuschenberg", "Grefrath",
        "Hoisten", "Gnadental", "Erfttal", "Rosellen", "Weißenberg", "Speck", "Derikum", "Büttgen", "Vogelsang", "Dormagen", "Meerbusch", "Helpenstein",
        "Lanzerath"}
STIL = ("<style>.f{fill:#dfe5e8}.s{fill:#eef1f2}.w{fill:#b9d3e0}.l{stroke:#b9d3e0}.r{stroke:#fff}.t{stroke:#d3dade}.m{stroke:#c5ced4}.g{stroke:#8b98a1}"
        ".o{fill:#4f5b64;stroke:#eef1f2;font-family:Arial,sans-serif}.k{stroke:#fff}path{stroke-linejoin:round;stroke-linecap:round}"
        "@media(prefers-color-scheme:dark){.f{fill:#12181d}.s{fill:#1b232a}.w{fill:#1d3a4a}.l{stroke:#1d3a4a}.r{stroke:#36424b}.t{stroke:#3f4c56}.m{stroke:#4a5863}"
        ".g{stroke:#71808b}.o{fill:#b3bfc7;stroke:#1b232a}.k{stroke:#2c373f}}</style>")
QUELLE = "Kartendaten: © OpenStreetMap-Mitwirkende, ODbL, https://www.openstreetmap.org/copyright"


def punkt(breite, laenge):
    """Grad -> Einheiten des Bildes (x nach rechts, y nach unten)."""
    return ((laenge - WEST) * KX * MASS, (NORD - breite) * MASS)


def vereinfache(p, toleranz):
    """Douglas-Peucker: lässt Punkte weg, die höchstens toleranz neben der Verbindung liegen."""
    if len(p) < 3:
        return p
    behalten, stapel = {0, len(p) - 1}, [(0, len(p) - 1)]
    while stapel:
        i, j = stapel.pop()
        (ax, ay), (bx, by) = p[i], p[j]
        dx, dy = bx - ax, by - ay
        laenge = math.hypot(dx, dy)
        weit, k = 0, None
        for n in range(i + 1, j):
            x, y = p[n]
            d = abs(dy * (x - ax) - dx * (y - ay)) / laenge if laenge else math.hypot(x - ax, y - ay)
            if d > weit:
                weit, k = d, n
        if weit > toleranz:
            behalten.add(k)
            stapel += [(i, k), (k, j)]
    return [q for n, q in enumerate(p) if n in behalten]


def _schluessel(q):
    return (round(q[0], 2), round(q[1], 2))


def ketten(wege):
    """Verbindet Wege, deren Enden aneinanderstoßen, zu längeren Linien (kleinere Datei, saubere Ecken)."""
    anfang = {}
    for i, w in enumerate(wege):
        anfang.setdefault(_schluessel(w[0]), []).append(i)
    benutzt, out = set(), []
    for i, w in enumerate(wege):
        if i in benutzt:
            continue
        benutzt.add(i)
        c = list(w)
        while True:
            n = next((j for j in anfang.get(_schluessel(c[-1]), ()) if j not in benutzt), None)
            if n is None:
                break
            benutzt.add(n)
            c += wege[n][1:]
        out.append(c)
    return out


def ringe(wege):
    """Setzt die Stücke einer Fläche zu geschlossenen Ringen zusammen, auch rückwärts; gibt (Ringe, offene Reste) zurück."""
    wege, fertig, offen = [list(w) for w in wege if len(w) > 1], [], []
    while wege:
        r = wege.pop(0)
        while _schluessel(r[0]) != _schluessel(r[-1]) or len(r) < 4:
            i = next((n for n, w in enumerate(wege) if _schluessel(r[-1]) in (_schluessel(w[0]), _schluessel(w[-1]))), None)
            if i is None:
                break
            w = wege.pop(i)
            r += (w if _schluessel(w[0]) == _schluessel(r[-1]) else w[::-1])[1:]
        (fertig if _schluessel(r[0]) == _schluessel(r[-1]) else offen).append(r)
    return fertig, offen


def flaeche(p):
    return abs(sum(a[0] * b[1] - b[0] * a[1] for a, b in zip(p, p[1:] + p[:1]))) / 2


def im_bild(p, rand=20):
    return any(-rand < x < BREITE + rand and -rand < y < HOEHE + rand for x, y in p)


def pfad(p, zu=False, stellen=1):
    return "M" + "L".join(f"{round(x, stellen):g} {round(y, stellen):g}" for x, y in p) + ("Z" if zu else "")


def weg(geometrie):
    return [punkt(q["lat"], q["lon"]) for q in geometrie or () if q]


def grund(roh):
    s = [f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {BREITE} {HOEHE}" width="{BREITE}" height="{HOEHE}"><!-- {QUELLE} -->{STIL}'
         f'<rect class="f" width="{BREITE}" height="{HOEHE}"/>']
    fertig, offen = ringe([weg(m.get("geometry")) for m in roh["grenze"]["elements"][0]["members"] if m.get("role") == "outer"])
    if offen or not fertig:
        raise ValueError("Die Stadtgrenze ist nicht geschlossen")
    grenze = "".join(pfad(vereinfache(r, 0.8), True) for r in fertig)
    s.append(f'<path class="s" d="{grenze}"/>')
    flaechen, linien = [], []
    for x in roh["wasser"]["elements"]:
        if x["tags"].get("water") == "wastewater":  # Becken der Klärwerke
            continue
        if x["type"] == "relation":
            if not x.get("members"):
                raise ValueError(f'Gewässer {x["id"]} ohne Umriss, Abfrage unvollständig')
            for r in ringe([weg(m.get("geometry")) for m in x.get("members", ())])[0]:
                if im_bild(r) and flaeche(r) > 12:
                    flaechen.append(pfad(vereinfache(r, 0.6), True))
            continue
        p = weg(x.get("geometry"))
        if len(p) < 2 or not im_bild(p):
            continue
        if x["tags"].get("natural") == "water":
            if flaeche(p) > 25:
                flaechen.append(pfad(vereinfache(p, 0.6), True))
        else:
            linien.append(pfad(vereinfache(p, 0.7)))
    s.append(f'<path class="w" fill-rule="evenodd" d="{"".join(flaechen)}"/><path class="l" fill="none" stroke-width="3" d="{"".join(linien)}"/>')
    for klasse, breite, css in KLASSEN:
        wege = [p for p in (weg(x.get("geometry")) for x in roh["strassen"]["elements"] if x["tags"]["highway"] == klasse) if len(p) > 1 and im_bild(p)]
        d = "".join(pfad(vereinfache(p, 0.7)) for p in ketten(wege))
        s.append(f'<path class="{css}" fill="none" stroke-width="{breite}" d="{d}"/>')
    s.append(f'<path class="g" fill="none" stroke-width="1.6" stroke-dasharray="7 5" d="{grenze}"/>')
    da = set()
    for o in roh["orte"]["elements"]:
        name = o["tags"].get("name")
        x, y = punkt(o["lat"], o["lon"])
        if name in da or (name not in ORTE and name not in ORTE_GROSS) or not (40 < x < BREITE - 40 and 20 < y < HOEHE - 20):
            continue
        da.add(name)
        groesse, dicke = ORTE_GROSS.get(name, (14, 500))
        s.append(f'<text class="o" x="{x:.0f}" y="{y:.0f}" text-anchor="middle" font-size="{groesse}" font-weight="{dicke}" stroke-width="3" paint-order="stroke">{name}</text>')
    return "".join(s) + "</svg>\n"


def schneide(p, x0, y0, x1, y1):
    """Teile einer Linie, die ein Rechteck berühren (mit einem Punkt Überstand an beiden Enden)."""
    teile, c = [], []
    for a, b in zip(p, p[1:]):
        if max(a[0], b[0]) >= x0 and min(a[0], b[0]) <= x1 and max(a[1], b[1]) >= y0 and min(a[1], b[1]) <= y1:
            c = c or [a]
            c.append(b)
        elif c:
            teile.append(c)
            c = []
    return teile + ([c] if c else [])


def kacheln(roh):
    """{(Spalte, Zeile): SVG} der Nebenstraßen; Kacheln ohne Straße fehlen."""
    wege = [vereinfache(p, 0.12) for p in ketten([p for p in (weg(x.get("geometry")) for x in roh["klein"]["elements"]) if len(p) > 1 and im_bild(p, 0)])]
    out = {}
    for sp in range(int(math.ceil(BREITE / KACHEL))):
        for ze in range(int(math.ceil(HOEHE / KACHEL))):
            x0, y0 = sp * KACHEL, ze * KACHEL
            d = "".join(pfad(t, stellen=2) for p in wege for t in schneide(p, x0, y0, x0 + KACHEL, y0 + KACHEL))
            if d:
                out[sp, ze] = (f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="{x0} {y0} {KACHEL} {KACHEL}" width="{KACHEL}" height="{KACHEL}">'
                               f'<!-- {QUELLE} -->{STIL}<path class="k" fill="none" stroke-width="0.9" d="{d}"/></svg>\n')
    return out


def hole(ordner, namen):
    os.makedirs(ordner, exist_ok=True)
    for name in namen:
        abfrage = ABFRAGEN[name]
        req = urllib.request.Request(OVERPASS, data=urllib.parse.urlencode({"data": "[out:json][timeout:120];" + abfrage}).encode(), headers={"User-Agent": UA})
        with urllib.request.urlopen(req, timeout=180) as fh:
            d = json.loads(fh.read().decode("utf-8"))
        if not d.get("elements") or d.get("remark"):
            raise ValueError(f"{name}: unvollständige Antwort ({d.get('remark')})")
        with open(os.path.join(ordner, name + ".json"), "w", encoding="utf-8") as fh:
            json.dump(d, fh, ensure_ascii=False)
        print(name, len(d["elements"]), file=sys.stderr)
        time.sleep(5)  # Rücksicht auf den gemeinsam genutzten Dienst


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--holen", nargs="*", choices=list(ABFRAGEN), help="OpenStreetMap neu abfragen: alles oder nur die genannten Teile")
    ap.add_argument("--roh", default=os.path.join(HIER, ".zwischenspeicher", "kartengrund"), help="Ordner der gespeicherten Antworten")
    ap.add_argument("--ziel", default=os.path.join(HIER, "site", "karte"))
    a = ap.parse_args()
    if a.holen is not None:
        hole(a.roh, a.holen or list(ABFRAGEN))
    roh = {}
    for name in ABFRAGEN:
        with open(os.path.join(a.roh, name + ".json"), encoding="utf-8") as fh:
            roh[name] = json.load(fh)
    bild, teile = grund(roh), kacheln(roh)
    os.makedirs(a.ziel, exist_ok=True)
    for alt in os.listdir(a.ziel):  # Kacheln eines früheren Laufs
        if alt.startswith("k-") and alt.endswith(".svg"):
            os.remove(os.path.join(a.ziel, alt))
    dateien = {"grund.svg": bild}
    dateien.update({f"k-{sp}-{ze}.svg": t for (sp, ze), t in teile.items()})
    dateien["karte.json"] = json.dumps(
        {"quelle": QUELLE, "stand": min(r["osm3s"]["timestamp_osm_base"] for r in roh.values())[:10], "west": WEST, "nord": NORD, "breite": BREITE, "hoehe": HOEHE,
         "je_grad_laenge": round(KX * MASS, 4), "je_grad_breite": round(MASS, 4), "meter_je_einheit": round(METER, 4), "kachel": KACHEL,
         "kacheln": sorted([sp, ze] for sp, ze in teile)}, ensure_ascii=False, separators=(",", ":")) + "\n"
    for name, text in dateien.items():
        with open(os.path.join(a.ziel, name), "w", encoding="utf-8", newline="\n") as fh:
            fh.write(text)
    groessen = [len(t) for t in teile.values()]
    print(f"grund.svg {len(bild) // 1000} KB, {len(teile)} Kacheln mit zusammen {sum(groessen) // 1000} KB, größte {max(groessen) // 1000} KB", file=sys.stderr)


if __name__ == "__main__":
    main()
