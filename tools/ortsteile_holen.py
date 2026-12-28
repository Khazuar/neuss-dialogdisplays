# SPDX-License-Identifier: MIT
"""Holt Stadtteile und Ortslagen von Neuss für die Suche (ortsverzeichnis.py) und schreibt sie nach belege/:

  belege/neuss-stadtteile.json   Flächen der 28 Stadtteile (statistische Bezirke), Rhein-Kreis Neuss, Datenlizenz Deutschland – Zero – 2.0
  belege/osm-orte.json           Namen und Punkte kleiner Ortslagen (Derikum, Allerheiligen, Meertal …) aus OpenStreetMap, ODbL

  python3 -I tools/ortsteile_holen.py

Die Stadtbezirke der Bezirksausschüsse (belege/neuss-stadtbezirke.json) gibt es nicht als offene Daten; sie sind von Hand aus der Gebietskarte zur
Hauptsatzung nachgezeichnet. Koordinaten in allen drei Dateien: ETRS89 / UTM 32 in Metern.
"""
import json
import os
import sys
import urllib.parse
import urllib.request

HIER = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path[:0] = [HIER, os.path.join(HIER, "tools")]
from kartengrund import GRENZE_NEUSS, OVERPASS, UA, vereinfache  # noqa: E402
from standorte import wgs84_zu_utm32  # noqa: E402

STADTTEILE = "https://opendata.rhein-kreis-neuss.de/api/explore/v2.1/catalog/datasets/stadtteile_neuss/exports/geojson"
ARTEN = ("suburb", "quarter", "neighbourhood", "village", "hamlet")  # ohne locality: das sind Flurnamen
TOLERANZ = 5  # m; so weit dürfen vereinfachte Grenzen abweichen
# keine Ortslagen, oder derselbe Name wie eine Straße
WEG = {"Rheinpark-Center", "Minkel 1", "Minkel 2", "Brücke"}


def hole(adresse, daten=None):
    anfrage = urllib.request.Request(adresse, data=daten, headers={"User-Agent": UA})
    with urllib.request.urlopen(anfrage, timeout=120) as antwort:
        return json.loads(antwort.read().decode("utf-8"))


def punkt(breite, laenge):
    return [int(round(x)) for x in wgs84_zu_utm32(breite, laenge)]


def ring(r):
    """Geschlossener Ring, vereinfacht: in zwei Hälften, weil Anfang und Ende zusammenfallen."""
    p = [tuple(punkt(b, l)) for l, b in r]
    m = len(p) // 2
    return [list(x) for x in vereinfache(p[:m + 1], TOLERANZ)[:-1] + vereinfache(p[m:], TOLERANZ)]


def stadtteile(geo):
    out = []
    for f in geo["features"]:
        g = f["geometry"]
        flaechen = [g["coordinates"]] if g["type"] == "Polygon" else g["coordinates"]
        out.append({"nr": int(f["properties"]["stadtteil_nr"]), "name": f["properties"]["stadtteil"], "ringe": [ring(r) for fl in flaechen for r in fl]})
    return sorted(out, key=lambda t: t["nr"])


def orte(antwort, schon):
    """Ortslagen, die nicht schon als Stadtteil vorkommen; je Name eine, Knoten vor Fläche (der Knoten sitzt in der Ortsmitte)."""
    je = {}
    for x in sorted(antwort["elements"], key=lambda x: (x["type"] != "node", x["id"])):
        name = x["tags"].get("name", "")
        lage = x if x["type"] == "node" else x["center"]
        if len(name) > 1 and name not in WEG and name not in schon and name not in je:
            je[name] = {"name": name, "art": x["tags"]["place"], "punkt": punkt(lage["lat"], lage["lon"])}
    return [je[n] for n in sorted(je)]


def schreibe(name, kopf, schluessel, liste):
    zeilen = ",\n".join("  " + json.dumps(x, ensure_ascii=False) for x in liste)
    kopf = json.dumps(kopf, ensure_ascii=False, indent=1)[:-2]
    with open(os.path.join(HIER, "belege", name), "w", encoding="utf-8", newline="\n") as fh:
        fh.write(f'{kopf},\n "{schluessel}": [\n{zeilen}\n ]\n}}\n')
    print(f"{name}: {len(liste)}", file=sys.stderr)


def main():
    teile = stadtteile(hole(STADTTEILE))
    schreibe("neuss-stadtteile.json", {"quelle": "Rhein-Kreis Neuss, Open Data: „Neuss: Stadtteile“", "adresse": "https://opendata.rhein-kreis-neuss.de/explore/assets/stadtteile_neuss/",
                                       "lizenz": "Datenlizenz Deutschland – Zero – Version 2.0"}, "stadtteile", teile)
    schon = {n.strip() for t in teile for n in [t["name"]] + t["name"].split("/")}
    abfrage = f'[out:json][timeout:60];area({3600000000 + GRENZE_NEUSS})->.n;(nwr["place"~"^({"|".join(ARTEN)})$"](area.n););out tags center;'
    antwort = hole(OVERPASS, urllib.parse.urlencode({"data": abfrage}).encode())
    schreibe("osm-orte.json", {"quelle": "© OpenStreetMap-Mitwirkende, https://www.openstreetmap.org/copyright", "lizenz": "ODbL 1.0", "stand": antwort["osm3s"]["timestamp_osm_base"][:10]},
             "orte", orte(antwort, schon))


if __name__ == "__main__":
    main()
