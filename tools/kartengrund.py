# SPDX-License-Identifier: MIT
"""Kartengrund von Neuss aus OpenStreetMap als SVG: site/karte/ (ODbL).

Die Seite lädt nichts von fremden Servern (site/datenschutz.html), auch keine Kartenkacheln. Darum liegt der Kartengrund im Repository:

  site/karte/grund.svg       Flächen, Wasser und Stadtgrenze
  site/karte/strassen.svg    Hauptstraßen, kräftig gezeichnet, für die Ansicht der ganzen Stadt
  site/karte/k-<x>-<y>.svg   alle Straßen in Kacheln, etwa in ihrer wirklichen Breite; ersetzen strassen.svg in vergrößerten Ausschnitten
  site/karte/namen.json      Straßennamen: {"n": [Name], "l": [[Nummer des Namens, x, y, Winkel in Grad, ab]]}; ab: Bildpunkte je Einheit, ab denen
                             der Name Platz hat, ohne einen anderen zu überdecken (Schrift SCHRIFT Bildpunkte hoch)
  site/karte/karte.json      Ausschnitt und Maßstab, Ortsnamen, vorhandene Kacheln, Datenstand

Nebenstraßen und ihre Namen gibt es nur innerhalb von Neuss.

Die Bilder enthalten keine Messstellen; die zeichnen startseite_bauen.py und seiten_bauen.py darüber. In der dunklen Ansicht des Browsers
wechseln die Farben von selbst.

  python3 -I tools/kartengrund.py --holen     fragt OpenStreetMap neu ab (Overpass), dann bauen
  python3 -I tools/kartengrund.py             baut aus den gespeicherten Antworten (--roh, Standard .zwischenspeicher/kartengrund)

Daten: © OpenStreetMap-Mitwirkende, ODbL (https://www.openstreetmap.org/copyright).
"""
import argparse
import bisect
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
# Kacheln: Strichbreite in Einheiten, also grob die Straße mit Geh- und Radwegen; auch hier unten zuerst
BREITEN = (("fussgaenger", 0.7), ("klein", 0.8), ("rampe", 0.9), ("tertiary", 1.1), ("secondary", 1.3), ("primary", 1.5), ("trunk", 1.5), ("motorway", 1.5))
SCHRIFT = 12  # Höhe der Straßennamen in Bildpunkten, wie in site/style.css (.strassennamen)
ZEICHEN = 6.7  # mittlere Breite eines Buchstabens dabei
MASSSTAEBE = (2, 3, 4.5, 6.5, 9, 13, 18, 24)  # Bildpunkte je Einheit; Stufen, für die Platz für Namen gesucht wird
ORTE_GROSS = {"Neuss": 22, "Düsseldorf": 22, "Kaarst": 17}
ORTE = {"Weckhoven", "Norf", "Holzheim", "Grimlinghausen", "Uedesheim", "Rosellerheide", "Allerheiligen", "Furth-Mitte", "Reuschenberg", "Grefrath",
        "Hoisten", "Gnadental", "Erfttal", "Rosellen", "Weißenberg", "Speck", "Büttgen", "Vogelsang", "Dormagen", "Meerbusch", "Helpenstein",
        "Lanzerath"}
STIL = ("<style>.f{fill:#dfe5e8}.s{fill:#eef1f2}.w{fill:#b9d3e0}.l{stroke:#b9d3e0}.r{stroke:#fff}.t{stroke:#d3dade}.m{stroke:#c5ced4}.g{stroke:#8b98a1}"
        ".k{stroke:#fff}.u{stroke:#b4c0c7}path,use{stroke-linejoin:round;stroke-linecap:round}"
        "@media(prefers-color-scheme:dark){.f{fill:#12181d}.s{fill:#1b232a}.w{fill:#1d3a4a}.l{stroke:#1d3a4a}.r{stroke:#36424b}.t{stroke:#3f4c56}.m{stroke:#4a5863}"
        ".g{stroke:#71808b}.k{stroke:#3a4751}.u{stroke:#0d1216}}</style>")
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
    s.append(f'<path class="g" fill="none" stroke-width="1.6" stroke-dasharray="7 5" d="{grenze}"/>')
    return "".join(s) + "</svg>\n"


def hauptstrassen(roh):
    s = [f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {BREITE} {HOEHE}" width="{BREITE}" height="{HOEHE}"><!-- {QUELLE} -->{STIL}']
    for klasse, breite, css in KLASSEN:
        wege = [p for p in (weg(x.get("geometry")) for x in roh["strassen"]["elements"] if x["tags"]["highway"] == klasse) if len(p) > 1 and im_bild(p)]
        d = "".join(pfad(vereinfache(p, 0.7)) for p in ketten(wege))
        s.append(f'<path class="{css}" fill="none" stroke-width="{breite}" d="{d}"/>')
    return "".join(s) + "</svg>\n"


def ortsnamen(roh):
    """[[Name, x, y, Schriftgröße]]; die Namen zeichnet karten.py über die Straßen, damit sie beim Vergrößern gleich groß bleiben."""
    da, out = set(), []
    for o in roh["orte"]["elements"]:
        name = o["tags"].get("name")
        x, y = punkt(o["lat"], o["lon"])
        if name in da or (name not in ORTE and name not in ORTE_GROSS) or not (40 < x < BREITE - 40 and 20 < y < HOEHE - 20):
            continue
        da.add(name)
        out.append([name, int(round(x)), int(round(y)), ORTE_GROSS.get(name, 14)])
    return sorted(out)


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


def art(tags):
    h = tags["highway"]
    return "rampe" if h.endswith("_link") else "fussgaenger" if h == "pedestrian" else "klein" if h in ("residential", "living_street", "unclassified") else h


def strassenzuege(roh, schluessel):
    """{schluessel(tags): [Linien]} aller Straßen, zusammengehängt; Straßen mit schluessel None fehlen."""
    je = {}
    for x in roh["klein"]["elements"] + roh["strassen"]["elements"]:
        k, p = schluessel(x["tags"]), weg(x.get("geometry"))
        if k is not None and len(p) > 1 and im_bild(p, 0):
            je.setdefault(k, []).append(p)
    return {k: ketten(w) for k, w in je.items()}


def kacheln(roh):
    """{(Spalte, Zeile): SVG} aller Straßen mit dunklerem Rand; Kacheln ohne Straße fehlen."""
    je = {k: [vereinfache(p, 0.08) for p in w] for k, w in strassenzuege(roh, art).items()}
    out = {}
    for sp in range(int(math.ceil(BREITE / KACHEL))):
        for ze in range(int(math.ceil(HOEHE / KACHEL))):
            x0, y0 = sp * KACHEL, ze * KACHEL
            linien, rand, fuellung = [], [], []
            for n, (k, breite) in enumerate(BREITEN):
                d = "".join(pfad(t, stellen=2) for p in je.get(k, ()) for t in schneide(p, x0 - 2, y0 - 2, x0 + KACHEL + 2, y0 + KACHEL + 2))
                if d:
                    linien.append(f'<path id="p{n}" d="{d}"/>')
                    rand.append(f'<use href="#p{n}" class="u" stroke-width="{breite + 0.22:.2f}"/>')
                    fuellung.append(f'<use href="#p{n}" class="k" stroke-width="{breite}"/>')
            if linien:
                out[sp, ze] = (f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="{x0} {y0} {KACHEL} {KACHEL}" width="{KACHEL}" height="{KACHEL}">'
                               f'<!-- {QUELLE} -->{STIL}<defs>{"".join(linien)}</defs><g fill="none">{"".join(rand)}{"".join(fuellung)}</g></svg>\n')
    return out


def _bei(p, laengen, t):
    """Punkt der Linie nach t Einheiten; jenseits der Enden geht es geradeaus weiter."""
    i = min(max(bisect.bisect_right(laengen, t) - 1, 0), len(p) - 2)
    f = (t - laengen[i]) / (laengen[i + 1] - laengen[i])
    return p[i][0] + f * (p[i + 1][0] - p[i][0]), p[i][1] + f * (p[i + 1][1] - p[i][1])


def stellen(p, schritt=3.0):
    """Mögliche Stellen für den Namen auf einer Linie, von der Mitte nach außen: [(x, y, Winkel, Abweichung)]. Abweichung(halb) sagt, wie weit
    sich die Straße auf halb Einheiten nach beiden Seiten von der Geraden durch die Stelle entfernt."""
    p = [q for n, q in enumerate(p) if not n or q != p[n - 1]]
    if len(p) < 2:
        return 0, []
    laengen = [0.0]
    for a, b in zip(p, p[1:]):
        laengen.append(laengen[-1] + math.hypot(b[0] - a[0], b[1] - a[1]))
    ganz, out = laengen[-1], []
    n = int(ganz / 2 / schritt)
    for t in sorted((ganz / 2 + i * schritt for i in range(-n, n + 1)), key=lambda t: abs(t - ganz / 2)):
        (ax, ay), (bx, by) = _bei(p, laengen, t - 1.2), _bei(p, laengen, t + 1.2)
        x, y = _bei(p, laengen, t)
        w = math.atan2(by - ay, bx - ax)

        def weicht_ab(halb, t=t, x=x, y=y, w=w):
            weit = 0
            for k in (-1, -0.66, -0.33, 0.33, 0.66, 1):
                qx, qy = _bei(p, laengen, min(max(t + k * halb, 0), ganz))
                weit = max(weit, abs((qx - x) * math.sin(w) - (qy - y) * math.cos(w)))
            return weit
        grad = math.degrees(w)
        out.append((x, y, grad - 180 if grad > 90 else grad + 180 if grad <= -90 else grad, weicht_ab))  # nie auf dem Kopf
    return ganz, out


class Platz:
    """Belegte Fläche bei einem Maßstab: jede Schrift als Reihe von Kreisen."""

    def __init__(self, massstab):
        self.m, self.r, self.feld = massstab, SCHRIFT * 0.72 / massstab, {}

    def kreise(self, x, y, grad, breite, hoch=SCHRIFT):
        halb, w = max(0, breite - hoch) / 2 / self.m, math.radians(grad)
        n = max(1, int(math.ceil(breite / hoch)))
        return [(x + math.cos(w) * halb * (2 * i / n - 1), y + math.sin(w) * halb * (2 * i / n - 1), hoch * 0.72 / self.m) for i in range(n + 1)]

    def _zelle(self, x, y):
        return int(x * self.m // 40), int(y * self.m // 40)

    def frei(self, kreise):
        for x, y, r in kreise:
            a, b = self._zelle(x, y)
            for i in (a - 1, a, a + 1):
                for j in (b - 1, b, b + 1):
                    if any((x - u) ** 2 + (y - v) ** 2 < (r + q) ** 2 for u, v, q in self.feld.get((i, j), ())):
                        return False
        return True

    def belege(self, kreise):
        for k in kreise:
            self.feld.setdefault(self._zelle(k[0], k[1]), []).append(k)


def strassennamen(roh, orte):
    """[[Name, x, y, Winkel, ab]]: wichtige und lange Straßen zuerst; wer bei einem Maßstab Platz hat, behält ihn beim Vergrößern."""
    rang = {k: -n for n, (k, _) in enumerate(BREITEN)}
    wichtig = {}
    for x in roh["klein"]["elements"] + roh["strassen"]["elements"]:
        n, k = x["tags"].get("name"), art(x["tags"])
        if n and k not in ("rampe", "motorway", "trunk"):
            wichtig[n] = min(wichtig.get(n, 0), rang[k])
    je = strassenzuege(roh, lambda t: t.get("name") if t.get("name") in wichtig and art(t) not in ("rampe", "motorway", "trunk") else None)
    zuege = {n: sorted((stellen(p) for p in w), key=lambda z: -z[0]) for n, w in je.items()}
    folge = sorted(je, key=lambda n: (wichtig[n], -sum(z[0] for z in zuege[n]), n))
    da = []
    for m in MASSSTAEBE:
        platz, je_name = Platz(m), {}
        for n, x, y, g in orte:
            platz.belege(platz.kreise(x, y - g * 0.4 / m, 0, len(n) * g * 0.75, g * 1.2))
        for n, x, y, grad, _ in da:
            platz.belege(platz.kreise(x, y, grad, len(n) * ZEICHEN))
            je_name.setdefault(n, []).append((x, y))
        for n in folge:
            breite = len(n) * ZEICHEN
            for ganz, plaetze in zuege[n]:
                if ganz * m < breite * (0.5 if m >= 13 else 1.0):  # kurze Straßen: erst nah, dann darf der Name überstehen
                    continue
                for x, y, grad, weicht_ab in plaetze:
                    if not im_bild([(x, y)], 0) or any(math.hypot(x - u, y - v) * m < 520 for u, v in je_name.get(n, ())) or weicht_ab(breite / 2 / m) * m > 4:
                        continue
                    k = platz.kreise(x, y, grad, breite)
                    if platz.frei(k):
                        platz.belege(k)
                        je_name.setdefault(n, []).append((x, y))
                        da.append([n, round(x, 1), round(y, 1), int(round(grad)), m])
    return da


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
    orte = ortsnamen(roh)
    namen = strassennamen(roh, orte)
    verz = sorted({n[0] for n in namen})
    nummer = {n: i for i, n in enumerate(verz)}
    dateien = {"grund.svg": bild, "strassen.svg": hauptstrassen(roh),
               "namen.json": json.dumps({"quelle": QUELLE, "n": verz, "l": [[nummer[n[0]]] + n[1:] for n in namen]}, ensure_ascii=False, separators=(",", ":")) + "\n"}
    dateien.update({f"k-{sp}-{ze}.svg": t for (sp, ze), t in teile.items()})
    dateien["karte.json"] = json.dumps(
        {"quelle": QUELLE, "stand": min(r["osm3s"]["timestamp_osm_base"] for r in roh.values())[:10], "west": WEST, "nord": NORD, "breite": BREITE, "hoehe": HOEHE,
         "je_grad_laenge": round(KX * MASS, 4), "je_grad_breite": round(MASS, 4), "meter_je_einheit": round(METER, 4), "kachel": KACHEL,
         "orte": orte, "kacheln": sorted([sp, ze] for sp, ze in teile)}, ensure_ascii=False, separators=(",", ":")) + "\n"
    for name, text in dateien.items():
        with open(os.path.join(a.ziel, name), "w", encoding="utf-8", newline="\n") as fh:
            fh.write(text)
    groessen = [len(t) for t in teile.values()]
    print(f"grund.svg {len(bild) // 1000} KB, strassen.svg {len(dateien['strassen.svg']) // 1000} KB, {len(namen)} Stellen für {len(verz)} Namen "
          f"({len(dateien['namen.json']) // 1000} KB), {len(teile)} Kacheln mit zusammen {sum(groessen) // 1000} KB, größte {max(groessen) // 1000} KB", file=sys.stderr)


if __name__ == "__main__":
    main()
