# SPDX-License-Identifier: MIT
"""Prüft die Einträge in belege/osm.json (ODbL) gegen die Versionsgeschichte von OpenStreetMap, wie eine Paketsperre (lock file).

Jeder Eintrag nennt die OSM-Elemente, aus denen seine Angabe stammt, und die Messzeit des Standorts. Für jedes Element holt das Skript die
Versionsgeschichte (OSM-API, /history) und hält fest:
  - version_zur_messung: die Version, die am Ende der Messzeit galt (bei einer Änderung während der Messung steht das unter `waehrend_messung`),
  - version_aktuell: die heutige Version,
  - geaendert: Merkmale (Tags) der Verkehrsführung, die sich zwischen beiden unterscheiden; ergaenzt: solche, die damals nicht erfasst
    waren (OSM wurde genauer; vor Ort muss sich nichts geändert haben). Alte und neue Schreibweise derselben Regel zählen nicht.
Die Angabe eines Eintrags soll den Stand zur Messzeit beschreiben. Ändert sich danach etwas (etwa eine neue Einbahnregel oder ein anderes
Tempolimit), übernimmt man das nicht, sondern prüft, ob der Text noch zur Messzeit passt.

  python3 -I tools/osm_belege.py                 # prüfen und berichten
  python3 -I tools/osm_belege.py --schreiben     # Versionen in belege/osm.json eintragen (stand_geprueft = heute)

Daten: © OpenStreetMap-Mitwirkende, ODbL (https://www.openstreetmap.org/copyright).
"""
import argparse
import datetime as dt
import json
import os
import time
import urllib.error
import urllib.request

HIER = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DATEI = os.path.join(HIER, "belege", "osm.json")
API = "https://api.openstreetmap.org/api/0.6"
UA = "datenauswertung/1.0"
# Merkmale, die die Verkehrsführung betreffen; andere Änderungen (Oberfläche, Beleuchtung, ...) zählen nicht
MERKMALE = ("highway", "name", "oneway", "oneway:bicycle", "oneway:conditional", "junction", "maxspeed", "maxspeed:conditional",
            "bicycle", "bicycle_road", "cyclestreet", "motor_vehicle", "access", "lanes", "lanes:forward", "lanes:backward", "dual_carriageway",
            "cycleway", "cycleway:left", "cycleway:right", "cycleway:both", "cycleway:left:oneway", "cycleway:right:oneway", "traffic_signals",
            "crossing", "highway:traffic_signals")


def geschichte(typ, i):
    """Alle Versionen eines Elements [{version, timestamp, tags, ...}] in Reihenfolge."""
    req = urllib.request.Request(f"{API}/{typ}/{i}/history.json", headers={"User-Agent": UA})
    for versuch in range(4):
        try:
            with urllib.request.urlopen(req, timeout=60) as r:
                return sorted(json.load(r)["elements"], key=lambda e: e["version"])
        except urllib.error.HTTPError as e:
            if e.code not in (429, 502, 503, 504) or versuch == 3:
                raise
            time.sleep(10 * (versuch + 1))


def _zeit(s):
    return dt.datetime.fromisoformat(s.replace("Z", "+00:00"))


def zur_zeit(versionen, zeitpunkt):
    """Die Version, die zum Zeitpunkt (aware datetime) galt, oder None, wenn das Element damals noch nicht bestand."""
    gueltig = [v for v in versionen if _zeit(v["timestamp"]) <= zeitpunkt]
    return gueltig[-1] if gueltig else None


def _normal(tags):
    """Gleiche Regel, andere Schreibweise: cycleway=opposite* (alt) ist oneway:bicycle=no; cycleway*=no heißt dasselbe wie fehlend."""
    t = dict(tags or {})
    if (t.get("cycleway") or "").startswith("opposite"):
        t.setdefault("oneway:bicycle", "no")
        del t["cycleway"]
    for k in [k for k in t if k.startswith("cycleway") and t[k] == "no"]:
        del t[k]
    return t


def unterschiede(a, b):
    """Merkmale der Verkehrsführung zwischen zwei Versionen: (geaendert, ergaenzt), je {Merkmal: [alt, neu]}. ergaenzt: vorher nicht
    erfasst (OSM wurde genauer, die Lage vor Ort muss sich nicht geändert haben). Ein Element, das es damals nicht gab, steht unter
    geaendert als 'vorhanden' (oft ein geteilter Weg)."""
    if a is None or b is None:
        return ({"vorhanden": [a is not None, b is not None]} if (a is None) != (b is None) else {}), {}
    ta, tb = _normal(a.get("tags")), _normal(b.get("tags"))
    geaendert, ergaenzt = {}, {}
    for k in MERKMALE:
        if ta.get(k) != tb.get(k):
            (ergaenzt if ta.get(k) is None else geaendert)[k] = [ta.get(k), tb.get(k)]
    if a.get("visible", True) != b.get("visible", True):
        geaendert["visible"] = [a.get("visible", True), b.get("visible", True)]
    if a.get("type") == "node" and (a.get("lat"), a.get("lon")) != (b.get("lat"), b.get("lon")):
        geaendert["lage"] = [[a.get("lat"), a.get("lon")], [b.get("lat"), b.get("lon")]]
    if a.get("type") == "way" and a.get("nodes") != b.get("nodes"):
        geaendert["knoten"] = "geändert"
    return geaendert, ergaenzt


def pruefen_eintrag(e, holen=geschichte):
    """Versionen je Element eines Eintrags: Liste der Elemente mit version_zur_messung, version_aktuell, geaendert, waehrend_messung."""
    von = _zeit(e["messzeit"][0] + "T00:00:00+00:00")
    bis = _zeit(e["messzeit"][1] + "T23:59:59+00:00")
    out = []
    for el in e.get("elemente") or []:
        vs = holen(el["typ"], el["id"])
        m, jetzt = zur_zeit(vs, bis), vs[-1]
        x = {"typ": el["typ"], "id": el["id"],
             "version_zur_messung": m["version"] if m else None, "zeitstempel_zur_messung": m["timestamp"] if m else None,
             "version_aktuell": jetzt["version"], "zeitstempel_aktuell": jetzt["timestamp"]}
        g, z = unterschiede(m, jetzt)
        if g:
            x["geaendert"] = g
        if z:
            x["ergaenzt"] = z
        anfang = zur_zeit(vs, von)
        w = dict(zip(("geaendert", "ergaenzt"), unterschiede(anfang, m))) if anfang is not m else {}
        w = {k: v for k, v in w.items() if v}
        if w:
            x["waehrend_messung"] = w
        out.append(x)
    return out


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--datei", default=DATEI)
    ap.add_argument("--schreiben", action="store_true")
    a = ap.parse_args()
    with open(a.datei, encoding="utf-8") as fh:
        d = json.load(fh)
    offen = 0
    for e in d["eintraege"]:
        els = pruefen_eintrag(e)
        for x in els:
            hinweis = ""
            if x.get("geaendert"):
                hinweis += f'  nach der Messung geändert: {json.dumps(x["geaendert"], ensure_ascii=False)}'
            if x.get("ergaenzt"):
                hinweis += f'  nach der Messung ergänzt: {json.dumps(x["ergaenzt"], ensure_ascii=False)}'
            if x.get("waehrend_messung"):
                hinweis += f'  während der Messung geändert: {json.dumps(x["waehrend_messung"], ensure_ascii=False)}'
            offen += bool(x.get("geaendert") or x.get("waehrend_messung"))
            print(f'{e["id"]:40} {x["typ"]} {x["id"]}: zur Messung v{x["version_zur_messung"]}, heute v{x["version_aktuell"]}{hinweis}')
        if a.schreiben:
            e["elemente"] = els
            e["stand_geprueft"] = dt.date.today().isoformat()
    print(f"{offen} Elemente mit Änderungen der Verkehrsführung seit oder während der Messung")
    if a.schreiben:
        with open(a.datei, "w", encoding="utf-8", newline="\n") as fh:
            json.dump(d, fh, ensure_ascii=False, indent=1)
            fh.write("\n")


if __name__ == "__main__":
    main()
