#!/usr/bin/env python3
# SPDX-License-Identifier: MIT
# Copyright (c) 2026 Fabian Grewing
"""Störungen des freien Verkehrsflusses nahe am Display (docs/verkehrsfluss.md).

Ampeln, Wartepflicht und Einmündungen bremsen den Verkehr. Nahe daran gemessen, sehen mittleres Tempo und Einhaltung günstiger aus als bei freier
Fahrt. Die Stufe beschreibt nur das Umfeld (belege/osm-umfeld.json, belege/vorfahrt.json), nicht die Größe des Fehlers, und schließt nichts aus:

  stark      Ampel auf der Messstraße, oder die Messstraße hat an einer Kreuzung keine Vorfahrt (Schild, rechts vor links)
  mehrere    Kreuzungen und Einmündungen mit zusammen mindestens PUNKTE_MEHRERE Punkten (punkte())
  gering     weniger
  unbekannt  Lage des Displays zu ungenau oder Messstraße in OpenStreetMap nicht gefunden

Aufruf: python3 -I verkehrsfluss.py  (Stufe und Gründe je Ordner, zum Prüfen von Hand)
"""
import functools
import json
import os

HIER = os.path.dirname(os.path.abspath(__file__))
REICHWEITE_M = 100  # wie limitwechsel.py: typische Reichweite des Radars
NAH_M = 50  # bis hier zählt eine Kreuzung doppelt
PUNKTE_MEHRERE = 3
MIN_FAHRZEUGE = 200  # Vergleich mit der Grünphase nur ab so vielen Fahrzeugen
STUFEN = ("gering", "mehrere", "stark", "unbekannt")
FOLGE = "Fahrzeuge bremsen dort oder fahren gerade an. Mittleres Tempo und Einhaltung können deshalb günstiger aussehen als bei freier Fahrt."


def _lies(name):
    with open(os.path.join(HIER, "belege", name), encoding="utf-8") as fh:
        return json.load(fh)["standorte"]


@functools.lru_cache(maxsize=None)
def eintraege():
    """{Ordner: Eintrag aus belege/osm-umfeld.json, dazu blick_grad und vorfahrt (belege/vorfahrt.json)}."""
    meta, vorfahrt = _lies("metadaten.json"), _lies("vorfahrt.json")
    return {x["standort"]: dict(x, vorfahrt=vorfahrt.get(x["standort"]) or [],
                                blick_grad=(((meta.get(x["standort"]) or {}).get("standort") or {}).get("ausrichtung") or {}).get("blick_grad"))
            for x in _lies("osm-umfeld.json")}


def regel(k, x):
    """Vorfahrt an der Kreuzung k: "wartet" (Messstraße ohne Vorfahrt), "vorfahrt" (nur die Querstraße wartet) oder None (nicht bekannt)."""
    eigene = [v for v in x.get("vorfahrt") or () if v["quer"] in k["quer"]]
    schilder = list(k.get("wartepflicht") or ()) + [v["wartet"] for v in eigene if v.get("wartet")]
    if x["strasse"] in schilder or any(v["regel"] == "rechts_vor_links" for v in eigene):
        return "wartet"
    return "vorfahrt" if schilder else None


def punkte(k, x):
    """Gewicht einer Kreuzung: 1 bis REICHWEITE_M, 2 bis NAH_M, die Hälfte, wo nachweislich nur die Querstraße wartet."""
    if k["entfernung_m"] > REICHWEITE_M:
        return 0
    return (2 if k["entfernung_m"] <= NAH_M else 1) * (0.5 if regel(k, x) == "vorfahrt" else 1)


def _wo(s, x):
    lage = ""
    if x.get("blick_grad") is not None and s.get("peilung_grad") is not None:
        lage = " vor dem Display" if abs((s["peilung_grad"] - x["blick_grad"] + 180) % 360 - 180) <= 90 else " hinter dem Display"
    return f'{s["entfernung_m"]} m{lage}, ±{x["unsicherheit_m"]} m'


def _starke(x):
    """Ampeln und Kreuzungen ohne Vorfahrt der Messstraße, die nach der Unsicherheit der Lage in Reichweite liegen können."""
    nah = lambda s: s["entfernung_m"] - x["unsicherheit_m"] <= REICHWEITE_M  # noqa: E731
    out, ampeln = [], set()
    for k in sorted(filter(nah, x["kreuzungen"]), key=lambda k: k["entfernung_m"]):
        quer = " / ".join(q for q in k["quer"] if not q.startswith("(")) or "Kreuzung"
        if k.get("ampel"):
            if quer not in ampeln:  # getrennte Fahrbahnen: eine Ampel
                out.append(f"Ampel {quer} ({_wo(k, x)})")
            ampeln.add(quer)
        elif regel(k, x) == "wartet":
            out.append(f"keine Vorfahrt an der Einmündung oder Kreuzung {quer} ({_wo(k, x)})")
    for a in filter(nah, x.get("ampeln_ohne_kreuzung") or ()):
        out.append(f'{"Fußgängerampel" if a.get("fussgaenger") else "Ampel"} ({_wo(a, x)})')
    return out


def _direkt(s, x):
    """Sicher höchstens NAH_M entfernt, auch bei ungünstigster Lage."""
    return s["entfernung_m"] + x["unsicherheit_m"] <= NAH_M


def _form(k):
    return "Einmündung" if k.get("form") == "T" else "Kreuzung"


def _titel_stark(x):
    nah = [k for k in x["kreuzungen"] if k["entfernung_m"] - x["unsicherheit_m"] <= REICHWEITE_M]
    ampeln = [k for k in nah if k.get("ampel")] + [a for a in x.get("ampeln_ohne_kreuzung") or () if a["entfernung_m"] - x["unsicherheit_m"] <= REICHWEITE_M]
    ohne = [k for k in nah if not k.get("ampel") and regel(k, x) == "wartet"]
    rechts = {v["quer"] for v in x.get("vorfahrt") or () if v["regel"] == "rechts_vor_links"}
    t = [("Direkt an einer Ampel" if any(_direkt(a, x) for a in ampeln) else "In der Nähe einer Ampel")] if ampeln else []
    if any(rechts & set(k["quer"]) for k in ohne):
        t.append("Rechts vor links")
    if any(not rechts & set(k["quer"]) for k in ohne):
        t.append("Kreuzung ohne Vorfahrt in der Nähe")
    return ", ".join([t[0]] + [s[0].lower() + s[1:] if s.startswith("Rechts") else s for s in t[1:]])


def _titel_kreuzungen(ks, x):
    """„Direkt an einer Einmündung“, „In der Nähe mehrerer Kreuzungen und Einmündungen“; ks nicht leer."""
    direkt = [k for k in ks if _direkt(k, x)]
    ks = direkt or ks
    formen = sorted({_form(k) for k in ks}, reverse=True)
    if len(ks) == 1:
        return ("Direkt an einer " if direkt else "In der Nähe einer ") + formen[0]
    return ("Direkt an mehreren " if direkt else "In der Nähe mehrerer ") + " und ".join(f + "en" for f in formen)


def pruefe(ordner, umfeld=None):
    """{"stufe", "gruende": [...], "text": Satz für die Seite, "titel": eine Zeile dazu oder None}. ordner: Standortordner."""
    x = (eintraege() if umfeld is None else umfeld).get(ordner)
    if not x or "kreuzungen" not in x or not x.get("messstrasse_gefunden", True):
        return {"stufe": "unbekannt", "gruende": [], "titel": None, "text": "Freier Verkehrsfluss: nicht beurteilt, die genaue Lage des Displays ist nicht bekannt."}
    stark = _starke(x)
    if stark:
        return {"stufe": "stark", "gruende": stark, "titel": _titel_stark(x), "text": f'Der Verkehr fließt hier vermutlich nicht frei. Nahe am Display: {"; ".join(stark)}. {FOLGE}'}
    ks = sorted((k for k in x["kreuzungen"] if k["entfernung_m"] <= REICHWEITE_M), key=lambda k: k["entfernung_m"])
    n = len(ks)
    namen = ": " + ", ".join(f'{" / ".join(q for q in k["quer"] if not q.startswith("(")) or "ohne Namen"} ({k["entfernung_m"]} m)' for k in ks) if ks else ""
    zahl = f'{n or "keine"} {"Kreuzung oder Einmündung" if n < 2 else "Kreuzungen oder Einmündungen"} bis {REICHWEITE_M} m'
    if sum(punkte(k, x) for k in x["kreuzungen"]) >= PUNKTE_MEHRERE:
        return {"stufe": "mehrere", "gruende": [zahl], "titel": _titel_kreuzungen(ks, x),
                "text": f"Freier Verkehrsfluss: mehrere mögliche Störungen, {zahl} vom geschätzten Standort (±{x['unsicherheit_m']} m){namen}. "
                        "Wer dort abbiegt, einbiegt oder Vorfahrt gewährt, fährt langsamer."}
    return {"stufe": "gering", "gruende": [zahl],
            "titel": _titel_kreuzungen(ks, x) if any(_direkt(k, x) for k in ks) else None,
            "text": f"Freier Verkehrsfluss: geringe Störung zu erwarten, {zahl} vom geschätzten Standort (±{x['unsicherheit_m']} m){namen}."}


# ------------------------------------------------------------------ Vergleich mit der Grünphase

def _werte(scheibe, limit):
    """(Fahrzeuge, V85, Einhaltung in %) einer Zeitscheibe, gerechnet wie in site/filter.js."""
    hist = {}
    for z in ((scheibe or {}).get("z") or {}).values():
        for v, n in zip(z[::2], z[1::2]):
            hist[v] = hist.get(v, 0) + n
    summe, kum, v85 = sum(hist.values()), 0, None
    for v in sorted(hist):
        kum += hist[v]
        if kum >= 0.85 * summe - 1e-9:
            v85 = v
            break
    return summe, v85, 100 * sum(n for v, n in hist.items() if v <= limit) / summe if summe and limit else None


def gruenphase(zellen, limit):
    """Vergleich „Grünphase ohne Anfang und Ende“ gegen alle Phasen derselben Stunden (ampelphasen.py) für eine Richtung; None, wo er fehlt."""
    a = (zellen or {}).get("ampel") or {}
    (nk, vk, ek), (nt, vt, et) = _werte(a.get("kern"), limit), _werte(a.get("takt"), limit)
    if nk < MIN_FAHRZEUGE or not nt:
        return None
    return {"n": nk, "v85": vk, "v85_alle": vt, "einhaltung": ek, "einhaltung_alle": et}


def gruenphase_text(g, wer="", mit_einhaltung=True):
    p = lambda q: f"{q:.1f}".replace(".", ",")  # noqa: E731
    z = f'In der geschätzten Grünphase, ohne ihren Anfang und ihr Ende, liegt die V85{wer} bei {g["v85"]} km/h (alle Phasen: {g["v85_alle"]})'
    if mit_einhaltung and g["einhaltung"] is not None:
        z += f' und die Einhaltung bei {p(g["einhaltung"])} % (alle Phasen: {p(g["einhaltung_alle"])} %)'
    return z + "."


def main():
    for ordner in sorted(eintraege()):
        p = pruefe(ordner)
        print(f'{p["stufe"]:9} {ordner}: {p["titel"] or "–"} [{"; ".join(p["gruende"])}]')


if __name__ == "__main__":
    main()
