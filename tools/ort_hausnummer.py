# SPDX-License-Identifier: MIT
"""Ortsangaben ohne Hausnummer ("Höhe Kita Kückennest", "Ortseinfahrt", "Höhe Sportanlage") auf die Hausnummern einer Straße abbilden.

Sucht den Ort in OpenStreetMap (Overpass API) im Umkreis der Häuser der Straße und nennt je Treffer das nächste Haus der Straße
(belege/neuss-adressen.csv) mit Abstand; bei einer Fläche (Schulgelände, Sportplatz) zählt ihr Rand, nicht die Mitte. Ausgegeben wird ein fertiger Hinweis der Art `adresse` für belege/standort-hinweise.json:
Hausnummer(n) und ein Satz in `ort`, der OpenStreetMap als Quelle der Zuordnung nennt. Die Koordinaten aus OpenStreetMap werden nicht
gespeichert; Lage und Unsicherheit rechnet standorte.py wie bei jeder Hausnummer aus den Hauskoordinaten der Stadt (dl-de/zero).

Welcher Treffer gemeint ist, entscheidet der Mensch: Ein Ortsname kann mehrfach vorkommen, und eine Schule kann an zwei Straßen liegen.

  python3 -I tools/ort_hausnummer.py --strasse Konradstraße --tag amenity=school
  python3 -I tools/ort_hausnummer.py --strasse Rheinfährstraße --name "Kückennest|Kita"
  python3 -I tools/ort_hausnummer.py --strasse "Bonner Straße" --tag traffic_sign=city_limit     # Ortstafel ("Ortseinfahrt")

Daten: © OpenStreetMap-Mitwirkende, ODbL (https://www.openstreetmap.org/copyright).
"""
import argparse
import json
import os
import sys

HIER = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, HIER)
sys.path.insert(0, os.path.join(HIER, "tools"))
import standorte  # noqa: E402
from osm_kreuzungen import _post  # noqa: E402

RAND_M = 300       # so weit um die Häuser der Straße wird gesucht
GLEICH_M = 15      # Häuser, die höchstens so viel weiter entfernt sind als das nächste, zählen mit ("Höhe Nr. 34/36")


def filter_text(namen=(), tags=()):
    """Overpass-Filter: je Name ein regulärer Ausdruck auf name (ohne Groß/Klein), je Tag "k=v" oder "k"."""
    f = ['["name"~%s,i]' % json.dumps(n) for n in namen]
    for t in tags:
        k, _, v = t.partition("=")
        f.append('[%s=%s]' % (json.dumps(k), json.dumps(v)) if v else '[%s]' % json.dumps(k))
    return f


def abfrage(adr, filter_):
    breiten, laengen = zip(*(standorte.utm32_zu_wgs84(a.ost, a.nord) for a in adr))
    d_b, d_l = RAND_M / 110540, RAND_M / 70000
    bbox = "%f,%f,%f,%f" % (min(breiten) - d_b, min(laengen) - d_l, max(breiten) + d_b, max(laengen) + d_l)
    teile = "".join("nwr(%s)%s;" % (bbox, f) for f in filter_)
    return "[out:json][timeout:60];(%s);out tags geom;" % teile


def lage(el):
    """Punkte (Breite, Länge) eines Overpass-Elements: ein Knoten, die Umrisspunkte eines Wegs, die Punkte aller Glieder einer Relation."""
    if "lat" in el:
        return [(el["lat"], el["lon"])]
    pkt = [(g["lat"], g["lon"]) for g in el.get("geometry") or [] if g]
    for m in el.get("members") or []:
        pkt += [(g["lat"], g["lon"]) for g in m.get("geometry") or [] if g]
        if "lat" in m:  # Knoten als Glied
            pkt.append((m["lat"], m["lon"]))
    return pkt


def naechste_haeuser(punkte, adr):
    """Die Häuser der Straße, die den Punkten (UTM ost, nord) am nächsten liegen: das nächste und alle bis GLEICH_M weiter.
    [(Abstand, Adresse)]; Abstand eines Hauses = zum nächsten der Punkte."""
    d = sorted(((min(standorte.abstand(xy, (a.ost, a.nord)) for xy in punkte), a) for a in adr), key=lambda x: (x[0], x[1].nr))
    return [x for x in d if x[0] <= d[0][0] + GLEICH_M] if d else []


def hinweis(strasse, ortname, haeuser, text=None):
    """Hinweis der Art adresse fuer belege/standort-hinweise.json (ohne stufe und quelle, die gibt der Mensch dazu)."""
    nrs = sorted({h.nr for _, h in haeuser})
    nr_text = "Nr. %d" % nrs[0] if len(nrs) == 1 else "Nr. %d–%d" % (nrs[0], nrs[-1])
    h = {"art": "adresse", "strasse": strasse, "nr": str(nrs[0])}
    if len(nrs) > 1:
        h["bis"] = str(nrs[-1])
    h["rolle"] = "hoehe"
    h["text"] = text or ""
    h["ort"] = "%s (OpenStreetMap): nächstes Haus der %s bei %s, %d m" % (ortname, strasse, nr_text, round(haeuser[0][0]))
    return h


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--strasse", required=True)
    ap.add_argument("--name", action="append", default=[], help="regulärer Ausdruck auf den Namen (mehrfach möglich)")
    ap.add_argument("--tag", action="append", default=[], help="k=v oder k (mehrfach möglich), z. B. amenity=school")
    ap.add_argument("--adressen", default=os.path.join(HIER, "belege", "neuss-adressen.csv"))
    a = ap.parse_args()
    if not a.name and not a.tag:
        ap.error("--name oder --tag angeben")
    verz = standorte.Verzeichnis.laden(a.adressen)
    adr, name, _ = verz.strasse(a.strasse)
    if not adr:
        sys.exit("Straße nicht im Adressverzeichnis: " + a.strasse)
    treffer = []
    for el in _post(abfrage(adr, filter_text(a.name, a.tag))):
        p = lage(el)
        if not p:
            continue
        haeuser = naechste_haeuser([standorte.wgs84_zu_utm32(*x) for x in p], adr)
        treffer.append((haeuser[0][0], el, haeuser))
    if not treffer:
        print("keine Treffer")
    for d, el, haeuser in sorted(treffer, key=lambda x: x[0]):
        t = el.get("tags", {})
        ortname = t.get("name") or ", ".join("%s=%s" % kv for kv in sorted(t.items()) if kv[0] in ("amenity", "leisure", "traffic_sign", "highway"))
        print("%s/%d  %s  -> %s %s, %d m" % (el["type"], el["id"], ortname, name, "/".join(str(h.nr) + h.zusatz for _, h in haeuser), round(d)))
        print("   " + json.dumps(hinweis(name, ortname, haeuser), ensure_ascii=False))
    print("Daten: © OpenStreetMap-Mitwirkende, ODbL")


if __name__ == "__main__":
    main()
