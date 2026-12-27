# SPDX-License-Identifier: MIT
"""Wechsel des Tempolimits auf der Messstraße nahe an jedem Display aus OpenStreetMap: belege/osm-limitwechsel.json (ODbL).

Für jeden Ordner, dessen Lage auf höchstens MAX_UNSICHERHEIT_M bekannt ist (belege/metadaten.json), holt das Skript den heutigen Ausschnitt über die
OSM-API und sucht Knoten, an denen Wege mit dem Namen der Messstraße verschiedene Limits tragen (maxspeed; verkehrsberuhigter Bereich =
highway=living_street), auch auf freier Strecke. Wo die Straße am Wechsel den Namen ändert, fällt er nicht auf. Auswertung: limitwechsel.py.

  python3 -I tools/osm_limitwechsel.py

Daten: © OpenStreetMap-Mitwirkende, ODbL (https://www.openstreetmap.org/copyright).
"""
import collections
import datetime as dt
import json
import math
import os
import sys
import time
import urllib.request
from concurrent.futures import ThreadPoolExecutor

HIER = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
RADIUS_M = 170            # größte Entfernung vom geschätzten Standort
MAX_UNSICHERHEIT_M = 100  # wie tools/osm_umfeld.py
ARTEN = ("motorway", "trunk", "primary", "secondary", "tertiary", "unclassified", "residential", "living_street")
DATEI = os.path.join(HIER, "belege", "osm-limitwechsel.json")


def meter(p, n):
    return (n["lon"] - p[1]) * 111320 * math.cos(math.radians(p[0])), (n["lat"] - p[0]) * 110540


def limit(tags):
    return "verkehrsberuhigt" if tags.get("highway") == "living_street" else tags.get("maxspeed")


def wechsel(elemente, punkt, strasse, radius=RADIUS_M):
    """[{entfernung_m, peilung_grad, limits, quer, knoten, wege}] nach Entfernung; Wege ohne Angabe zählen nicht."""
    knoten = {x["id"]: x for x in elemente if x["type"] == "node"}
    an = collections.defaultdict(dict)
    for w in elemente:
        if w["type"] == "way" and (w.get("tags") or {}).get("highway") in ARTEN:
            for n in w["nodes"]:
                an[n][w["id"]] = w
    out = []
    for n, wege in an.items():
        if n not in knoten:
            continue
        haupt = [w for w in wege.values() if w["tags"].get("name") == strasse and limit(w["tags"])]
        limits = {limit(w["tags"]) for w in haupt}
        ost, nord = meter(punkt, knoten[n])
        if len(limits) < 2 or math.hypot(ost, nord) > radius:
            continue
        out.append({"entfernung_m": round(math.hypot(ost, nord)), "peilung_grad": round(math.degrees(math.atan2(ost, nord))) % 360,
                    "limits": sorted(limits, key=lambda s: (not s.isdigit(), int(s) if s.isdigit() else 0, s)),
                    "quer": sorted({w["tags"]["name"] for w in wege.values() if w["tags"].get("name") not in (None, strasse)}), "knoten": n,
                    "wege": [{"id": w["id"], "version": w["version"], "zeitstempel": w["timestamp"], "limit": limit(w["tags"])}
                             for w in sorted(haupt, key=lambda w: w["id"])]})
    return sorted(out, key=lambda x: (x["entfernung_m"], x["knoten"]))


def hole(punkt, radius=RADIUS_M):
    dy, dx = radius / 110540, radius / (111320 * math.cos(math.radians(punkt[0])))
    url = (f"https://api.openstreetmap.org/api/0.6/map.json?bbox={punkt[1] - dx:.5f},{punkt[0] - dy:.5f},{punkt[1] + dx:.5f},{punkt[0] + dy:.5f}")
    for versuch in range(3):
        try:
            with urllib.request.urlopen(urllib.request.Request(url, headers={"User-Agent": "osm_limitwechsel.py"}), timeout=30) as r:
                return json.load(r)["elements"]
        except OSError:
            if versuch == 2:
                raise
            time.sleep(3)


def main():
    with open(os.path.join(HIER, "belege", "metadaten.json"), encoding="utf-8") as fh:
        orte = {rel: s["standort"] for rel, s in json.load(fh)["standorte"].items() if s.get("standort")}
    orte = {rel: s for rel, s in sorted(orte.items()) if s.get("strasse") and s["unsicherheit_m"] <= MAX_UNSICHERHEIT_M}

    def eintrag(rel):
        s = orte[rel]
        p = (s["breite"], s["laenge"])
        return {"standort": rel, "strasse": s["strasse"], "punkt": list(p), "unsicherheit_m": s["unsicherheit_m"], "wechsel": wechsel(hole(p), p, s["strasse"])}
    with ThreadPoolExecutor(2) as ex:  # die OSM-API erlaubt nur wenige gleichzeitige Abfragen
        liste = list(ex.map(eintrag, orte))
    erg = {"lizenz": "© OpenStreetMap-Mitwirkende, ODbL 1.0 (https://www.openstreetmap.org/copyright). Diese Datei ist eine aus OpenStreetMap "
                     "abgeleitete Datenbank und steht unter der ODbL, nicht unter der Lizenz der übrigen Daten.",
           "erzeugt_von": "tools/osm_limitwechsel.py", "stand_osm": dt.date.today().isoformat(),
           "hinweis": f"Wechsel des Tempolimits auf der Messstraße bis {RADIUS_M} m vom geschätzten Standort, nur Ordner mit Lage bis ±{MAX_UNSICHERHEIT_M} m. "
                      "Angaben aus OpenStreetMap, keine Beobachtung vor Ort.", "standorte": liste}
    with open(DATEI, "w", encoding="utf-8", newline="\n") as fh:
        json.dump(erg, fh, ensure_ascii=False, indent=1)
        fh.write("\n")
    print(f'{len(liste)} Ordner geprüft, {sum(bool(x["wechsel"]) for x in liste)} mit Wechsel', file=sys.stderr)


if __name__ == "__main__":
    main()
