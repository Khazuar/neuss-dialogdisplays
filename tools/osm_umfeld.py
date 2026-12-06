# SPDX-License-Identifier: MIT
"""Kreuzungen und Einmündungen um jedes Display aus OpenStreetMap: belege/osm-umfeld.json (ODbL).

Für jeden Standortordner, dessen Lage auf höchstens MAX_UNSICHERHEIT_M bekannt ist (belege/metadaten.json, docs/standorte.md), sucht
tools/osm_kreuzungen.py die Kreuzungen und Einmündungen der Messstraße bis RADIUS_M vom geschätzten Standort. Abgefragt wird der heutige
Stand von OpenStreetMap (Kreuzungen und Ampeln ändern sich selten; die Datei nennt je Ordner den Stand), mit --zur-messzeit der Stand am
letzten Tag der Messzeit (Ende der jüngsten eigenen Auswertung des Ordners; Overpass-Abfrage mit Datum, deutlich langsamer). Liegt eine
Rohantwort des Ordners im Zwischenspeicher (--roh), wird die jüngste genommen und nichts abgefragt. Je Kreuzung:

  entfernung_m      vom geschätzten Standort; nur so gut wie dieser (Unsicherheit steht dabei)
  ampel             Signalanlage bis 60 m auf einem Arm der Messstraße
  ampel_quer        Signalanlage nur auf einem Querarm (oft eine Fußgängerampel über die Querstraße)
  wartepflicht      Arme mit Stopp- oder Vorfahrt-gewähren-Schild bis 40 m
  abknickend        die Messstraße knickt ab, geradeaus geht es in eine andere Straße

Einmündungen, deren Querarme nur unbenannte Zufahrten sind (highway=service: Parkplatz, Hof), fehlen.
Signalanlagen auf der Messstraße, die zu keiner Kreuzung gehören (meist Fußgängerampeln), stehen unter ampeln_ohne_kreuzung.

Das sind Angaben aus OpenStreetMap, keine Beobachtung vor Ort; fehlt dort eine Ampel oder ein Schild, fehlt es auch hier. Ordner mit
ungenauerer Lage stehen mit lage_zu_ungenau in der Datei. Rohantworten von Overpass werden in --roh zwischengespeichert.

  python3 -I tools/osm_umfeld.py --eigen _vorschau/daten/auswertungen-eigen.csv [--roh .zwischenspeicher/osm-umfeld] [--nur ORDNER-TEIL]

Daten: © OpenStreetMap-Mitwirkende, ODbL (https://www.openstreetmap.org/copyright).
"""
import argparse
import csv
import datetime as dt
import json
import math
import os
import re
import sys

HIER = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, HIER)
sys.path.insert(0, os.path.join(HIER, "tools"))
import osm_kreuzungen as ok  # noqa: E402

RADIUS_M = 150            # Kreuzungen, die den Verkehr am Display plausibel beeinflussen (Bremsen, Anfahren, Abbiegen)
MAX_UNSICHERHEIT_M = 100  # ungenauere Lage: keine Aussage über Kreuzungen in der Nähe
RAND_M = 150             # Rand des Ausschnitts über den Radius hinaus
BUENDEL_M = 30            # Signale ohne Kreuzung, die so nah beieinander liegen, sind eine Anlage (ein Signal je Fahrtrichtung)
DATEI = os.path.join(HIER, "belege", "osm-umfeld.json")


def messzeit_je_ordner(eigen_csv, metadaten):
    """{Ordner: (von, bis)} aus auswertungen-eigen.csv: frühester Beginn und spätestes Ende der eigenen Auswertungen des Ordners."""
    import seiten_bauen
    ordner = {}
    for rel, s in metadaten["standorte"].items():
        for m in s.get("messungen") or ():
            ordner[seiten_bauen.messung_id(rel, m["datei"])] = rel
    out = {}
    with open(eigen_csv, encoding="utf-8") as fh:
        for r in csv.DictReader(fh):
            rel = ordner.get(r["auslesung_id"])
            if not rel or not r["von"] or not r["bis"]:
                continue
            von, bis = r["von"][:10], r["bis"][:10]
            alt = out.get(rel)
            out[rel] = (min(von, alt[0]), max(bis, alt[1])) if alt else (von, bis)
    return out


def fussgaengerampel(ids, knoten):
    """Alle Signalanlagen ids sind in OpenStreetMap ausdrücklich Fußgängerampeln (traffic_signals=pedestrian_crossing)."""
    tags = {n["id"]: n.get("tags") or {} for n in knoten}
    return bool(ids) and all(tags.get(i, {}).get("traffic_signals") == "pedestrian_crossing" for i in ids)


def kreuzung_eintrag(k, knoten=()):
    """Die Angaben einer Kreuzung aus osm_kreuzungen.kreuzungen() für die Datei (ohne Benutzerangaben der Mapper)."""
    return dict({"quer": k["quer"], "form": (k.get("stroeme") or {}).get("form"), "entfernung_m": k["entfernung_m"],
                 "peilung_grad": k["peilung_grad"], "winkel_grad": k["winkel_grad"], "knoten": k["knoten_alle"],
                 "ampel": k.get("ampel") or [], "ampel_quer": k.get("ampel_quer") or [], "wartepflicht": k.get("wartepflicht") or []},
                **{x: k[x] for x in ("fortsetzung", "abknickend") if k.get(x)},
                **({"fussgaengerampel": True} if fussgaengerampel(k.get("ampel"), knoten) else {}),
                arme=[dict({x: a.get(x) for x in ("name", "art", "weg", "version", "zeitstempel", "zufluss", "abfluss")},
                           **{x: a[x] for x in ("maxspeed", "ampel", "wartet") if a.get(x)}) for a in k["arme"]])


def zufahrt(k):
    """Nur unbenannte Zufahrten (highway=service: Parkplatz, Hof, Tankstelle) als Querarme und keine Ampel."""
    return not k.get("ampel") and bool(k["quer"]) and all(q == "(ohne Namen, service)" for q in k["quer"])


def ampeln_ohne_kreuzung(wege, knoten, punkt, strasse, kreuzungen, radius=RADIUS_M):
    """Signalanlagen auf der Messstraße bis radius, die zu keiner Kreuzung gehören (weiter als ok.AMPEL_M von jedem Knoten, an dem eine
    andere benannte Straße die Messstraße trifft): meist Fußgängerampeln. Knoten bis BUENDEL_M auseinander (je Fahrtrichtung ein Signal)
    sind eine Anlage. [{entfernung_m, knoten, fussgaenger}] nach Entfernung."""
    haupt = [w for w in wege if (w.get("tags") or {}).get("name") == strasse]
    auf_haupt = {n for w in haupt for n in w["nodes"]}
    lage = {n: (g["lat"], g["lon"]) for w in haupt for n, g in zip(w["nodes"], w.get("geometry") or ())}
    andere = {n for w in wege if (w.get("tags") or {}).get("name") not in (None, strasse) for n in w["nodes"]}
    kreuzknoten = [lage[n] for n in auf_haupt & andere if n in lage]
    schon = {n for k in kreuzungen for n in (k.get("ampel") or []) + (k.get("ampel_quer") or [])}
    kand = []
    for n in knoten:
        tg = n.get("tags") or {}
        if not (tg.get("highway") == "traffic_signals" or tg.get("crossing") == "traffic_signals"):
            continue
        p = (n["lat"], n["lon"])
        if n["id"] in schon or n["id"] not in auf_haupt or math.hypot(*ok.meter(punkt, p)) > radius:
            continue
        if any(math.hypot(*ok.meter(k, p)) <= ok.AMPEL_M for k in kreuzknoten):
            continue
        kand.append((n, p, tg.get("traffic_signals") == "pedestrian_crossing" or tg.get("highway") == "crossing" or tg.get("crossing") == "traffic_signals"))
    out = []
    for n, p, fuss in sorted(kand, key=lambda x: math.hypot(*ok.meter(punkt, x[1]))):
        for a in out:
            if math.hypot(*ok.meter(a["_p"], p)) <= BUENDEL_M:
                a["knoten"].append(n["id"])
                a["fussgaenger"] = a["fussgaenger"] or fuss
                break
        else:
            out.append({"_p": p, "entfernung_m": round(math.hypot(*ok.meter(punkt, p))), "knoten": [n["id"]], "fussgaenger": fuss})
    return [{k: v for k, v in a.items() if k != "_p"} for a in out]


def gespeichert(roh, rel):
    """(Stand, Pfad) der zwischengespeicherten Rohantwort eines Ordners (jüngster Stand) oder None."""
    if not roh or not os.path.isdir(roh):
        return None
    muster = re.compile(re.escape(rel.replace("/", "_")) + r"_(\d{4}-\d\d-\d\d)\.json$")
    treffer = sorted((m.group(1), os.path.join(roh, f)) for f in os.listdir(roh) for m in [muster.match(f)] if m)
    return treffer[-1] if treffer else None


def abfragen(punkt, radius, datum=None):
    """Straßen, Ampeln und Vorfahrtschilder in einer Overpass-Abfrage: Ausschnitt radius + RAND_M (Arme und Signale der Kreuzungen am Rand)."""
    d_b, d_l = (radius + RAND_M) / 110540, (radius + RAND_M) / (111320 * math.cos(math.radians(punkt[0])))
    bb = f'{punkt[0] - d_b},{punkt[1] - d_l},{punkt[0] + d_b},{punkt[1] + d_l}'
    el = ok._post(f'{ok._kopf(datum)}(way({bb})["highway"];node({bb})["highway"~"^(traffic_signals|stop|give_way)$"];'
                  f'node({bb})["crossing"="traffic_signals"];);out meta geom;')
    return [e for e in el if e["type"] == "way"], [e for e in el if e["type"] == "node"]


def umfeld(rel, s, messzeit, roh, zur_messzeit=False):
    st = s["standort"]
    eintrag = {"standort": rel, "strasse": st.get("strasse"), "punkt": [st["breite"], st["laenge"]], "unsicherheit_m": st["unsicherheit_m"]}
    if st["unsicherheit_m"] > MAX_UNSICHERHEIT_M:
        return dict(eintrag, lage_zu_ungenau=True)
    if not st.get("strasse"):
        return dict(eintrag, ohne_strasse=True)
    p = (st["breite"], st["laenge"])
    alt = gespeichert(roh, rel)
    if alt:
        datum, pfad = alt
        with open(pfad, encoding="utf-8") as fh:
            wege, knoten = json.load(fh)
    else:
        datum = zur_messzeit and messzeit and messzeit[1] or dt.date.today().isoformat()
        wege, knoten = abfragen(p, RADIUS_M, datum if zur_messzeit else None)
        if roh:
            os.makedirs(roh, exist_ok=True)
            with open(os.path.join(roh, f"{rel.replace('/', '_')}_{datum}.json"), "w", encoding="utf-8") as fh:
                json.dump([wege, knoten], fh)
    ks = ok.kreuzungen(wege, p, st["strasse"], RADIUS_M, knoten=knoten)
    return dict(eintrag, radius_m=RADIUS_M, messzeit=list(messzeit) if messzeit else None, stand_osm=datum,
                messstrasse_gefunden=any(w.get("tags", {}).get("name") == st["strasse"] for w in wege),
                kreuzungen=[kreuzung_eintrag(k, knoten) for k in ks if not zufahrt(k)],
                ampeln_ohne_kreuzung=ampeln_ohne_kreuzung(wege, knoten, p, st["strasse"], ks))


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--eigen", required=True, help="auswertungen-eigen.csv der Pipeline (Messzeit je Ordner)")
    ap.add_argument("--metadaten", default=os.path.join(HIER, "belege", "metadaten.json"))
    ap.add_argument("--roh", default=os.path.join(HIER, ".zwischenspeicher", "osm-umfeld"))
    ap.add_argument("--json", default=DATEI)
    ap.add_argument("--nur")
    ap.add_argument("--zur-messzeit", action="store_true",
                    help="Stand von OpenStreetMap am letzten Tag der Messzeit abfragen (Overpass mit Datum, deutlich langsamer)")
    a = ap.parse_args()
    with open(a.metadaten, encoding="utf-8") as fh:
        metadaten = json.load(fh)
    messzeit = messzeit_je_ordner(a.eigen, metadaten)
    alt = {}
    if os.path.exists(a.json):
        with open(a.json, encoding="utf-8") as fh:
            alt = {x["standort"]: x for x in json.load(fh)["standorte"]}
    out = []
    for rel, s in sorted(metadaten["standorte"].items()):
        if a.nur and a.nur not in rel:
            if rel in alt:
                out.append(alt[rel])
            continue
        try:
            x = umfeld(rel, s, messzeit.get(rel), a.roh, a.zur_messzeit)
        except Exception as ex:  # Overpass ausgelastet: alten Eintrag behalten
            print(f"{rel}: FEHLER {ex}", file=sys.stderr)
            if rel in alt:
                out.append(alt[rel])
            continue
        out.append(x)
        print(f"{rel}: " + ("Lage zu ungenau" if x.get("lage_zu_ungenau") else
              ", ".join(f"{'/'.join(k['quer'])} {k['entfernung_m']} m{' Ampel' if k['ampel'] else ''}" for k in x.get("kreuzungen") or ()) or "keine"),
              file=sys.stderr)
    erg = {"lizenz": "© OpenStreetMap-Mitwirkende, ODbL 1.0 (https://www.openstreetmap.org/copyright). Diese Datei ist eine aus OpenStreetMap "
                     "abgeleitete Datenbank und steht unter der ODbL, nicht unter der Lizenz der übrigen Daten.",
           "erzeugt_von": "tools/osm_umfeld.py", "erzeugt": dt.date.today().isoformat(),
           "hinweis": f"Kreuzungen und Einmündungen der Messstraße bis {RADIUS_M} m vom geschätzten Standort, Stand von OpenStreetMap je Ordner "
                      f"unter stand_osm; nur Ordner mit Lage bis ±{MAX_UNSICHERHEIT_M} m. Angaben aus OpenStreetMap, keine Beobachtung vor Ort.",
           "standorte": out}
    with open(a.json, "w", encoding="utf-8", newline="\n") as fh:
        json.dump(erg, fh, ensure_ascii=False, indent=1)
        fh.write("\n")


if __name__ == "__main__":
    main()
