#!/usr/bin/env python3
# SPDX-License-Identifier: MIT
# Copyright (c) 2026 Fabian Grewing
"""Messungen an der Grenze zweier Tempolimits (docs/limitwechsel.md).

Hängt ein Display nahe an einem Limitwechsel, bremsen oder beschleunigen die Fahrzeuge gerade, während das Radar sie misst (typische Reichweite
100 m, docs/dsd-format.md). Je Fahrzeug steht nur ein Tempo in der Datei, Eintritts- und Austrittsgeschwindigkeit sind nicht getrennt. Die Messung
beschreibt dann weder den Bereich vor noch den hinter der Grenze.

  belegt    von Hand in belege/limitwechsel.json (Foto, Ortskenntnis): zählt in den Stadtzahlen nicht mit, Hinweis auf der Straßenseite
  moeglich  ebenda, oder OpenStreetMap nennt nahe am Display verschiedene Limits auf der Messstraße (belege/osm-limitwechsel.json,
            tools/osm_limitwechsel.py): nur Hinweis

Aufruf: python3 -I limitwechsel.py  (alle Fälle, zum Prüfen von Hand)
"""
import functools
import json
import os

HIER = os.path.dirname(os.path.abspath(__file__))
REICHWEITE_M = 100  # typische Reichweite des Radars laut Hersteller
GRUND = "an der Grenze zweier Tempolimits gemessen"  # stadtzahlen.ausschluss
FOLGE = ("Die Fahrzeuge bremsen oder beschleunigen dort gerade, und das Gerät speichert je Fahrzeug nur ein Tempo. V85 und Einhaltung sagen deshalb wenig "
         "über das Tempo in einem der beiden Bereiche.")


@functools.lru_cache(maxsize=None)
def belege():
    with open(os.path.join(HIER, "belege", "limitwechsel.json"), encoding="utf-8") as fh:
        return json.load(fh)["standorte"]


@functools.lru_cache(maxsize=None)
def osm_eintraege():
    """{Ordner: Eintrag aus belege/osm-limitwechsel.json, dazu stand, blick_grad und messende}; {} ohne Datei."""
    pfad = os.path.join(HIER, "belege", "osm-limitwechsel.json")
    if not os.path.exists(pfad):
        return {}
    with open(pfad, encoding="utf-8") as fh:
        d = json.load(fh)
    with open(os.path.join(HIER, "belege", "metadaten.json"), encoding="utf-8") as fh:
        meta = json.load(fh)["standorte"]
    with open(os.path.join(HIER, "belege", "osm-umfeld.json"), encoding="utf-8") as fh:
        ende = {x["standort"]: (x.get("messzeit") or [None, None])[1] for x in json.load(fh)["standorte"]}
    return {x["standort"]: dict(x, stand=d["stand_osm"], messende=ende.get(x["standort"]),
                                blick_grad=(((meta.get(x["standort"]) or {}).get("standort") or {}).get("ausrichtung") or {}).get("blick_grad"))
            for x in d["standorte"]}


def osm_wechsel(x):
    """Nächster Limitwechsel auf der Messstraße, der unter Berücksichtigung der Unsicherheit der Lage in Reichweite des Radars liegen kann, sonst
    None. Ist die Blickrichtung bekannt, zählt nur ein Wechsel vor dem Display (dort misst das Radar) oder innerhalb der Unsicherheit der Lage."""
    for w in (x or {}).get("wechsel") or ():
        if w["entfernung_m"] - x["unsicherheit_m"] > REICHWEITE_M:
            continue
        vorne = None
        if x.get("blick_grad") is not None:
            vorne = abs((w["peilung_grad"] - x["blick_grad"] + 180) % 360 - 180) <= 90
            if not vorne and w["entfernung_m"] > x["unsicherheit_m"]:
                continue
        return dict(w, vorne=vorne, unsicherheit_m=x["unsicherheit_m"], stand=x["stand"],
                    spaeter=bool(x.get("messende")) and any(g["zeitstempel"][:10] > x["messende"] for g in w["wege"]))
    return None


def titel(p):
    """Eine Zeile für den zusammengeklappten Hinweis auf der Straßenseite."""
    return "Am Übergang zweier Tempolimits, zählt nicht mit" if p["stufe"] == "belegt" else "Möglicherweise am Übergang zweier Tempolimits"


def osm_text(w):
    namen = ["verkehrsberuhigtem Bereich" if s == "verkehrsberuhigt" else f"Tempo {s}" for s in w["limits"]]
    wo = f' an der Kreuzung oder Einmündung {" / ".join(w["quer"])}' if w["quer"] else ""
    return (f'Laut OpenStreetMap (Stand {w["stand"][8:10]}.{w["stand"][5:7]}.{w["stand"][:4]}) wechselt das Limit{wo} zwischen {" und ".join(namen)}, etwa '
            f'{w["entfernung_m"]} m {"vor dem Display" if w["vorne"] else "vom geschätzten Standort"} (±{w["unsicherheit_m"]} m).'
            + (" Die Angabe wurde dort nach der Messung bearbeitet." if w["spaeter"] else ""))


def pruefe(ordner, eintraege=None, osm=None):
    """{"stufe": "belegt" | "moeglich", "text": Hinweis für die Seite} oder None. ordner: Standortordner."""
    b = (belege() if eintraege is None else eintraege).get(ordner)
    w = osm_wechsel((osm_eintraege() if osm is None else osm).get(ordner))
    if not b and not w:
        return None
    saetze = ([b["text"]] if b else []) + ([osm_text(w)] if w else [])
    if b and b["stufe"] == "belegt":
        return {"stufe": "belegt", "text": " ".join(["Gemessen an der Grenze zweier Tempolimits."] + saetze + [FOLGE])}
    return {"stufe": "moeglich", "text": " ".join(["Möglicherweise nahe an der Grenze zweier Tempolimits gemessen."] + saetze
                                                  + ["Ob das die Messung verfälscht, ist nicht geklärt."])}


def main():
    for ordner in sorted(set(belege()) | set(osm_eintraege())):
        p = pruefe(ordner)
        if p:
            print(f'{p["stufe"]:9} {ordner}\n          {p["text"]}')


if __name__ == "__main__":
    main()
