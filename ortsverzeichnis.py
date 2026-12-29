# SPDX-License-Identifier: MIT
# Copyright (c) 2026 Fabian Grewing
"""Verzeichnis aller Neusser Straßen, Stadtteile und Ortslagen für die Suche (suche.json), auch dort, wo nie gemessen wurde.

Aufruf (nach stadtzahlen.py; startseite_bauen.py ruft bauen() selbst auf):
  python3 -I ortsverzeichnis.py --start _site/start.json --ziel _site/suche.json

Zu jeder Straße ohne Messung stehen die nächsten Messstellen und der Stadtbezirk dabei. Quellen (docs/ortsverzeichnis.md):
  belege/neuss-adressen.csv        Hauskoordinaten (Geobasis NRW)
  belege/neuss-stadtteile.json     Flächen der 28 Stadtteile (Rhein-Kreis Neuss)
  belege/neuss-stadtbezirke.json   acht Stadtbezirke der Bezirksausschüsse, aus der Gebietskarte zur Hauptsatzung nachgezeichnet
  belege/osm-orte.json             kleine Ortslagen (OpenStreetMap, ODbL)
"""
import argparse
import collections
import csv
import json
import os
import re
import sys

HIER = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HIER)  # python -I nimmt das Skriptverzeichnis nicht auf
import ohne_daten  # noqa: E402
from standorte import wgs84_zu_utm32  # noqa: E402

NAH = 3  # so viele Messstellen nennt die Suche zu einer Straße ohne Messung
ANTEIL = 0.1  # ab diesem Anteil ihrer Adressen gehört eine Straße auch zu einem weiteren Stadtteil oder Stadtbezirk
UMKREIS = {"neighbourhood": 600, "quarter": 600}  # m um den Punkt einer Ortslage; sonst UMKREIS_ORT
UMKREIS_ORT = 1000
WEITERE_NAMEN = {"Innenstadt": ("Stadtmitte", "Zentrum"), "Hafengebiet": ("Hafen",), "Furth-Nord": ("Neusserfurth",), "Furth-Mitte": ("Neusserfurth",),
                 "Furth-Süd": ("Neusserfurth",)}
BEZIRK_ALS_ORT = ("II",)  # „Nordstadt“ ist kein Stadtteil, aber ein gebräuchlicher Name; die übrigen Bezirke heißen wie ihre Stadtteile


def norm(name):
    """Straßennamen vergleichbar machen, wie site/start.js, aber auch ohne Leerzeichen."""
    s = name.lower()
    for a, b in (("ß", "ss"), ("ä", "ae"), ("ö", "oe"), ("ü", "ue")):
        s = s.replace(a, b)
    s = re.sub(r"\bsankt\b", "st", re.sub(r"str(\.|(?=\s|$))", "strasse", s))
    return re.sub(r"[^a-z0-9]+", "", s)


def im_ring(p, ring):
    x, y = p
    drin, (ax, ay) = False, ring[-1]
    for bx, by in ring:
        if (ay > y) != (by > y) and x < (bx - ax) * (y - ay) / (by - ay) + ax:
            drin = not drin
        ax, ay = bx, by
    return drin


class Gebiete:
    """Benannte Flächen; ringe: außen und Löcher zusammen (gerade-ungerade)."""

    def __init__(self, flaechen):
        self.liste = [(name, ringe, min(p[0] for r in ringe for p in r), max(p[0] for r in ringe for p in r), min(p[1] for r in ringe for p in r), max(p[1] for r in ringe for p in r))
                      for name, ringe in flaechen]

    def von(self, p):
        for name, ringe, w, o, s, n in self.liste:
            if w <= p[0] <= o and s <= p[1] <= n and sum(im_ring(p, r) for r in ringe) % 2:
                return name
        return None

    def anteile(self, punkte):
        """Gebiete der Punkte, die häufigsten zuerst, ohne solche unter ANTEIL."""
        z = collections.Counter(g for g in map(self.von, punkte) if g)
        n = sum(z.values())
        return [g for g, k in sorted(z.items(), key=lambda x: (-x[1], x[0])) if k >= ANTEIL * n]


def _json(name):
    with open(os.path.join(HIER, "belege", name), encoding="utf-8") as fh:
        return json.load(fh)


def bezirke():
    return _json("neuss-stadtbezirke.json")["bezirke"]


def stadtteile():
    return _json("neuss-stadtteile.json")["stadtteile"]


def adressen():
    """{Straße: [(Ost, Nord)]}"""
    je = collections.defaultdict(list)
    with open(os.path.join(HIER, "belege", "neuss-adressen.csv"), encoding="utf-8", newline="") as fh:
        for r in csv.DictReader(fh, delimiter=";"):
            je[r["strasse"]].append((float(r["ost"]), float(r["nord"])))
    return je


class Verzeichnis:
    def __init__(self):
        self.bezirke, self.teile = bezirke(), stadtteile()
        self.gb = Gebiete([(b["nr"], [b["flaeche"]]) for b in self.bezirke])
        self.gt = Gebiete([(t["name"], t["ringe"]) for t in self.teile])
        self.strassen = {s: {"punkte": p, "teile": self.gt.anteile(p), "bezirke": self.gb.anteile(p)} for s, p in adressen().items()}
        self.nach_norm = {norm(s): s for s in self.strassen}
        self.orte = _json("osm-orte.json")["orte"]

    def teile_je_bezirk(self):
        """{Bezirk: [Stadtteile]} nach der Lage ihrer Adressen; ein Stadtteil kann in zwei Bezirken liegen."""
        z = collections.defaultdict(collections.Counter)
        for s in self.strassen.values():
            for p in s["punkte"]:
                z[self.gt.von(p)][self.gb.von(p)] += 1
        out = {b["nr"]: [] for b in self.bezirke}
        for t in sorted(t["name"] for t in self.teile):
            for nr, n in z[t].items():
                if nr and n >= 0.03 * sum(z[t].values()):
                    out[nr].append(t)
        return out

    def lage(self, m):
        """Stadtteile, Stadtbezirke und Ortslagen einer Messung: aus der Straße, wo sie nur in einem Gebiet liegt, sonst aus dem geschätzten Punkt."""
        if not m["breite"]:
            return [], [], []
        p = wgs84_zu_utm32(m["breite"], m["laenge"])
        s = self.strassen.get(self.nach_norm.get(norm(grundname(m["name"]))), {"teile": [], "bezirke": []})
        t = s["teile"] if len(s["teile"]) == 1 else [x for x in [self.gt.von(p)] if x]
        b = s["bezirke"] if len(s["bezirke"]) == 1 else [x for x in [self.gb.von(p)] if x]
        return t, b, [o["name"] for o in self.orte if weit(p, o["punkt"]) <= UMKREIS.get(o["art"], UMKREIS_ORT)]


def grundname(name):
    """Bonner Straße (Höhe Nr. 239–241) -> Bonner Straße"""
    return name.split(" (")[0]


def weit(p, q):
    return ((p[0] - q[0]) ** 2 + (p[1] - q[1]) ** 2) ** 0.5


def suchorte(verz, m):
    """Alle Namen, unter denen die Karte eine Messung außer unter ihrer Straße findet."""
    t, b, o = verz.lage(m)
    namen = t + [n for x in t for n in WEITERE_NAMEN.get(x, ())] + o + [x["name"] for x in verz.bezirke if x["nr"] in b and x["nr"] in BEZIRK_ALS_ORT]
    return sorted(set(namen))


def naechste(punkte, stellen, n=NAH, ohne=()):
    """[[Nummer der Messstelle, Abstand in 100 m]] ab der nächstgelegenen Adresse. ohne: laufende Messungen, ebenso [(Nummer, Punkt)]; sie
    verdrängen keine Messstelle, sondern kommen dazu, wenn sie näher liegen als die n-te."""
    def weiten(liste):
        return sorted((min((x - a) * (x - a) + (y - b) * (y - b) for a, b in punkte) ** 0.5, i) for i, (x, y) in liste)
    d = weiten(stellen)[:n]
    d += [w for w in weiten(ohne) if len(d) < n or w[0] < d[-1][0]]
    return [[i, max(1, int(round(w / 100)))] for w, i in sorted(d)]


def bauen(start, verz=None, ohne=()):
    """Inhalt von suche.json. seiten: Adressen der Messstellen, auf die sich nah bezieht, dahinter die IDs der laufenden Messungen (ohne);
    strassen: nur solche ohne eigene Messung. Die Zahl der Messstellen je Ort zählt nur Messungen mit Daten; gibt es dort nur laufende, steht
    ihr Status als siebte Angabe dabei."""
    verz = verz or Verzeichnis()
    je = {}
    for m in start["messungen"]:
        if m["breite"]:
            je.setdefault(m["seite"], wgs84_zu_utm32(m["breite"], m["laenge"]))
    seiten = sorted(je)
    stellen = [(i, je[s]) for i, s in enumerate(seiten)]
    laufend = [(i, wgs84_zu_utm32(x["breite"], x["laenge"])) for i, x in enumerate(ohne, len(seiten))]
    gemessen = {norm(grundname(m["name"])) for m in list(start["messungen"]) + list(ohne)}
    strassen = [[s, d["teile"], d["bezirke"], naechste(d["punkte"], stellen, ohne=laufend)] for s, d in sorted(verz.strassen.items()) if norm(s) not in gemessen]
    zahl = collections.Counter()
    for s, orte in {(m["seite"], o) for m in start["messungen"] for o in suchorte(verz, m)}:
        zahl[orte] += 1
    status = {}  # Orte, an denen nur Messungen ohne Daten laufen; „Messung läuft“ geht vor „Daten stehen aus“
    for x in sorted(ohne, key=lambda x: x["laeuft"]):
        status.update({o: x["status"] for o in suchorte(verz, x) if not zahl[o]})

    def eintrag(name, art, bezirke_, punkte_, namen):
        z = [name, art, bezirke_, zahl[name], [] if zahl[name] or name in status or not punkte_ else naechste(punkte_, stellen, ohne=laufend), namen]
        return z + ([status[name]] if name in status else [])
    je_teil = collections.defaultdict(list)
    for d in verz.strassen.values():
        for p in d["punkte"]:
            je_teil[verz.gt.von(p)].append(p)
    orte = []
    for t in verz.teile:
        p = je_teil[t["name"]] or t["ringe"][0]
        orte.append(eintrag(t["name"], "Stadtteil", verz.gb.anteile(p), p, list(WEITERE_NAMEN.get(t["name"], ()))))
    for o in verz.orte:
        if o["name"] not in {n for x in WEITERE_NAMEN.values() for n in x}:
            orte.append(eintrag(o["name"], "in " + (verz.gt.von(o["punkt"]) or "Neuss"), [verz.gb.von(o["punkt"])], [o["punkt"]], []))
    for b in verz.bezirke:
        if b["nr"] in BEZIRK_ALS_ORT:
            orte.append(eintrag(b["name"], "Stadtbezirk " + b["nr"], [b["nr"]], None, []))
    return {"quelle": "Straßen: Geobasis NRW; Stadtteile: Rhein-Kreis Neuss (beide dl-de/zero-2-0); kleine Ortslagen: © OpenStreetMap-Mitwirkende (ODbL)",
            "bezirke": {b["nr"]: b["name"] for b in verz.bezirke}, "seiten": seiten + [x["id"] for x in ohne], "orte": sorted(orte, key=lambda o: o[0]), "strassen": strassen}


def schreibe(daten, pfad):
    with open(pfad, "w", encoding="utf-8", newline="\n") as fh:
        json.dump(daten, fh, ensure_ascii=False, separators=(",", ":"))


def main():
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--start", required=True, help="start.json (stadtzahlen.py)")
    ap.add_argument("--ziel", required=True, help="zu schreibende Datei (_site/suche.json)")
    a = ap.parse_args()
    with open(a.start, encoding="utf-8") as fh:
        start = json.load(fh)
    d = bauen(start, ohne=ohne_daten.eintraege(start))
    schreibe(d, a.ziel)
    print(f'{len(d["strassen"])} Straßen ohne Messung, {len(d["orte"])} Orte', file=sys.stderr)


if __name__ == "__main__":
    main()
