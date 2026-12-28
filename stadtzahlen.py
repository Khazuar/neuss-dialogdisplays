#!/usr/bin/env python3
# SPDX-License-Identifier: MIT
# Copyright (c) 2026 Fabian Grewing
"""Rechnet die Zahlen über alle Messstellen für Startseite, Karte und Befunde (start.json).

Aufruf (nach daten_bauen.py und seiten_bauen.py):
  python3 -I stadtzahlen.py --daten _site/daten --ziel _site/start.json

Liest nur die veröffentlichten Dateien unter daten/ (auswertungen-eigen.csv, kennzahlen.csv, auslesungen.csv,
auswertungen-eigen-stunden.csv.gz); jede Zahl lässt sich damit nachrechnen. Regeln und Grenzen: docs/stadtzahlen.md.
"""
import argparse
import collections
import csv
import datetime
import gzip
import json
import os
import re
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))  # python -I nimmt das Skriptverzeichnis nicht auf
from einhaltung import GRENZE_ABSTAND, unbekannt  # noqa: E402
from limitwechsel import GRUND as GRUND_LIMITWECHSEL  # noqa: E402
from stufen import STUFEN, stufe  # noqa: E402

MIN_TAGE = 7  # kürzere Messungen zählen nicht mit
MIN_STUNDEN = 120  # so viele vollständig aufgezeichnete Stunden gehören dazu; ein Gerät kann in Monaten nur wenige Tage aufzeichnen
V95_ABSTAND = 60  # ab so viel km/h über dem Limit gelten die Geschwindigkeiten als unplausibel (wie in site/tabelle.html)
MIN_FAHRZEUGE_STUNDE = 20  # so viele Fahrzeuge braucht eine Messung in einer Tagesstunde, damit sie dort mitzählt
SCHNELL = (30, 50)  # Tempolimit und Geschwindigkeit der Aussage „jedes n-te Fahrzeug bei Tempo 30 schneller als 50“
VERDECKT_SEITE = "villestrasse"  # einzige Messstelle, an der ein Display auch verdeckt (ohne Anzeige) gemessen hat, docs/verdeckt.md
VERDECKT_RICHTUNG = {"Norf": "Norf", "Grevenbroich": "Grevenbroich", "Speck": "Grevenbroich"}  # „FR Speck“ ist dieselbe Fahrtrichtung
MIN_FAHRZEUGE_MONAT = 5000  # angebrochene Monate am Rand einer Messung fehlen im Verlauf
ZEITRAEUME = ("alle", "nacht", "vormittag", "nachmittag", "abend", "schulweg")


def median(werte):
    w = sorted(werte)
    if not w:
        return None
    m = len(w) // 2
    return w[m] if len(w) % 2 else (w[m - 1] + w[m]) / 2


def tage(von, bis):
    """Dauer in ganzen Tagen, gerundet."""
    f = "%Y-%m-%dT%H:%M:%S"
    return int(round((datetime.datetime.strptime(bis, f) - datetime.datetime.strptime(von, f)).total_seconds() / 86400))


def _zahl(s, art=float):
    return art(float(s)) if s not in ("", None) else None


def lies(pfad):
    with open(pfad, encoding="utf-8", newline="") as fh:
        return list(csv.DictReader(fh))


def aufgezeichnet(fahrzeuge, je_stunde):
    """Vollständig aufgezeichnete Stunden aus Zahl und Rate der Fahrzeuge (kennzahlen.csv); None ohne Rate."""
    return fahrzeuge / je_stunde if je_stunde else None


def ausschluss(m):
    """Warum eine Messung in den Stadtzahlen nicht mitzählt; None, wenn sie zählt."""
    alle = m["zeiten"].get("alle")
    if not alle or not m["limit"]:
        return "keine Fahrzeuge oder kein Tempolimit"
    if m["status"] == "unsicher":
        return "Ort oder Zeitraum unsicher"
    if m.get("limitwechsel") == "belegt":
        return GRUND_LIMITWECHSEL
    if alle["v95"] - m["limit"] >= V95_ABSTAND:
        return "Geschwindigkeiten nicht plausibel"
    if m["tage"] < MIN_TAGE:
        return f"kürzer als {MIN_TAGE} Tage"
    stunden = aufgezeichnet(alle["fahrzeuge"], alle["je_stunde"])
    if stunden is not None and stunden < MIN_STUNDEN:
        return f"nur {int(round(stunden))} Stunden aufgezeichnet"
    return None


TEIL = re.compile(r"\S+#\d+ (\S+?)\.\.(\S+) \((\w+), (sicher|unsicher)\)")
ABGEGEBEN = re.compile(r"(\S+?)\.\.(\S+) -> (\S+)")


def _tag(s):
    return f"{int(s[8:10])}.{int(s[5:7])}.{s[:4]}"


def unsicher_warum(a, namen):
    """Woran es liegt, dass Ort oder Zeitraum einer eigenen Auswertung unsicher sind, aus den Spalten teile und abgegeben (auswertungen-eigen.csv).

    namen: {eigen_id: (Seite, Name)}. Unsicher ist entweder ein Teil der Messung selbst oder, ob abgegebene Daten desselben Geräts nicht doch hierher gehören."""
    teile = TEIL.findall(a.get("teile") or "")
    offen = [(von, bis, herkunft) for von, bis, herkunft, s in teile if s == "unsicher"]
    if offen and len(offen) == len(teile):
        return "Das Display wurde umgehängt. Wann es hier hing, lässt sich aus den Daten nur ungefähr bestimmen, für den ganzen Zeitraum ist der Ort deshalb nicht gesichert."
    if offen:
        return (f"Für die Zeit vom {_tag(offen[0][0])} bis {_tag(offen[-1][1])} ist nicht gesichert, dass das Display hier hing."
                + (" Die Daten stehen in der Datei einer anderen Messung und sind nur nach dem Verkehrsmuster zugeordnet." if offen[0][2] == "andere_messung" else ""))
    fremd = ABGEGEBEN.findall(a.get("abgegeben") or "")
    if fremd:
        von, bis, ziel = fremd[0]
        seite, name = namen.get(ziel, (None, None))
        wo = "einer anderen Messung derselben Straße" if seite == a["standort_seite"] else f"der Messstelle {name}" if name else "einer anderen Messstelle"
        vorher = von < a["von"]
        return (f'Die Datei enthält auch Daten {"von vorher" if vorher else "von danach"} ({_tag(von)} bis {_tag(bis)}). Sie sind {wo} zugeordnet, das ist aber nicht gesichert. '
                f'Der {"Anfang" if vorher else "Schluss"} dieser Messung könnte deshalb falsch liegen.')
    return "Das Display wurde umgehängt, und der Wechsel lässt sich in den Daten nicht sicher bestimmen."


def begruendung(m, a, namen):
    """Der Grund des Ausschlusses in ganzen Sätzen, für nicht-gezaehlt.html und die Straßenseite; None, wenn die Messung zählt."""
    grund, alle = m["ausschluss"], m["zeiten"].get("alle")
    if not grund:
        return None
    if not alle:
        return "Die Messung enthält keine auswertbaren Fahrzeuge."
    if not m["limit"]:
        return "Das Tempolimit ist nicht bekannt."
    if m["status"] == "unsicher":
        return unsicher_warum(a, namen)
    if m.get("limitwechsel") == "belegt":
        return ("Das Display hing an der Grenze zweier Tempolimits. Dort bremsen oder beschleunigen die Fahrzeuge gerade, und kein Limit gilt für die ganze Messung.")
    if alle["v95"] - m["limit"] >= V95_ABSTAND:
        return "Die Geschwindigkeiten sind nicht plausibel, vermutlich hat das Gerät falsch gemessen."
    if m["tage"] < MIN_TAGE:
        return (f'Das Gerät hat hier nur {m["tage"]} {"Tag" if m["tage"] == 1 else "Tage"} gemessen' if m["tage"] else "Das Gerät hat hier weniger als einen Tag gemessen") + \
            f", nötig sind {MIN_TAGE} Tage: Sonst bestimmen einzelne Tage das Ergebnis."
    stunden = int(round(aufgezeichnet(alle["fahrzeuge"], alle["je_stunde"])))
    return f'Das Gerät hat in {m["tage"]} Tagen nur etwa {stunden} Stunden vollständig aufgezeichnet, nötig sind {MIN_STUNDEN}.'


def messungen(auswertungen, kennzahlen, auslesungen):
    """Je eigener Auswertung ein Eintrag mit Kennzahlen je Zeitraum, Lage und Grund des Ausschlusses."""
    kz = collections.defaultdict(dict)
    for r in kennzahlen:
        if r["bereich"] == "eigen" and int(float(r["fahrzeuge"] or 0)):
            kz[r["id"]][r["zeitraum"]] = {
                "fahrzeuge": _zahl(r["fahrzeuge"], int), "mittel": _zahl(r["mittel_kmh"]), "v85": _zahl(r["v85_kmh"], int),
                "v95": _zahl(r["v95_kmh"], int), "einhaltung": _zahl(r["einhaltung_prozent"]), "qualifiziert": _zahl(r["qualifiziert_prozent"]),
                "je_stunde": _zahl(r["fahrzeuge_je_stunde"]), "zu_schnell_je_stunde": _zahl(r["ueber_limit_plus_toleranz_je_stunde"])}
    lage = {r["auslesung_id"]: r for r in auslesungen}
    out = []
    namen = {a["eigen_id"]: (a["standort_seite"], a["standort_name"]) for a in auswertungen}
    for a in auswertungen:
        l = lage.get(a["auslesung_id"]) or {}
        m = {"id": a["eigen_id"], "seite": a["standort_seite"], "name": a["standort_name"], "limit": _zahl(a["tempolimit_kmh"], int),
             "richtung": a["fahrtrichtung"] or None, "von": a["von"], "bis": a["bis"], "tage": tage(a["von"], a["bis"]), "status": a["status"],
             "verdeckt": l.get("verdeckte_messung") == "1", "limitwechsel": l.get("limitwechsel") or None,
             "verkehrsfluss": l.get("verkehrsfluss") or "unbekannt",
             "breite": _zahl(l.get("lage_breite")), "laenge": _zahl(l.get("lage_laenge")),
             "unsicherheit_m": _zahl(l.get("lage_unsicherheit_m"), int), "lage": l.get("lage_sicherheit") or None,
             "zeiten": {z: kz[a["eigen_id"]][z] for z in ZEITRAEUME if z in kz.get(a["eigen_id"], {})}}
        m["ausschluss"] = ausschluss(m)
        m["begruendung"] = begruendung(m, a, namen)
        out.append(m)
    out.sort(key=lambda m: (m["name"].lower(), m["von"], m["id"]))
    return out


def stunden_summen(zeilen, limits, tage_von=()):
    """Aus der Stundendatei: {id: [[Fahrzeuge, davon bis zum Limit] je Tagesstunde]}, {id: Fahrzeuge schneller als SCHNELL[1]} und
    {id: kleinste aufgezeichnete Geschwindigkeit}. Für die Auswertungen in tage_von dazu {(id, Datum): {km/h: Fahrzeuge}} der Schultage.

    zeilen: Iterator über Listen, die erste mit den Spaltennamen. Gezählt wird wie in kennzahlen.csv: ohne Regen, wo es Wetterwerte gibt."""
    kopf = next(zeilen)
    i_id, i_std, i_kmh, i_n, i_ohne = (kopf.index(s) for s in ("eigen_id", "stunde", "kmh", "anzahl", "anzahl_ohne_regen"))
    i_tag, i_wt, i_ferien, i_feiertag, i_voll = (kopf.index(s) for s in ("datum", "wochentag", "ferien", "feiertag", "voll")) if tage_von else [None] * 5
    summen, schnell, kleinste, je_tag = {}, collections.Counter(), {}, {}
    for z in zeilen:
        mid = z[i_id]
        limit = limits.get(mid)
        if not limit:
            continue
        n = int(z[i_ohne] or z[i_n])
        if not n:
            continue
        if mid not in summen:
            summen[mid], kleinste[mid] = [[0, 0] for _ in range(24)], 999
        v, paar = int(z[i_kmh]), summen[mid][int(z[i_std])]
        paar[0] += n
        if v < kleinste[mid]:
            kleinste[mid] = v
        if v <= limit:
            paar[1] += n
        if v > SCHNELL[1]:
            schnell[mid] += n
        if mid in tage_von and z[i_voll] == "1" and z[i_ferien] == z[i_feiertag] == "0" and int(z[i_wt]) <= 5:
            h = je_tag.setdefault((mid, z[i_tag]), collections.Counter())
            h[v] += n
    return summen, schnell, kleinste, je_tag


def _gruppe(tage_, limit):
    """Kennzahlen mehrerer Tage zusammen: Fahrzeuge, V85, Anteil über Limit plus Toleranz (hier: unter 100 km/h immer 3 km/h)."""
    h = collections.Counter()
    for t in tage_:
        h.update(t)
    n, kum, v85 = sum(h.values()), 0, None
    for v in sorted(h):
        kum += h[v]
        if kum >= 0.85 * n:
            v85 = v
            break
    return {"tage": len(tage_), "fahrzeuge": n, "v85": v85, "zu_schnell_prozent": round(100 * sum(c for v, c in h.items() if v > limit + 3) / n, 1) if n else None}


def verdeckt_vergleich(liste, je_tag):
    """Villestraße: Verlauf je Monat und gleiche Kalendertage mit und ohne Anzeige, je Fahrtrichtung, nur Schultage (docs/verdeckt.md)."""
    out = {}
    for richtung in sorted(set(VERDECKT_RICHTUNG.values()), reverse=True):
        ms = {m["id"]: m for m in liste if m["seite"] == VERDECKT_SEITE and VERDECKT_RICHTUNG.get(m["richtung"]) == richtung}
        tage_ = {d: (h, ms[i]["verdeckt"]) for (i, d), h in je_tag.items() if i in ms}
        zu = sorted(d for d, (_, v) in tage_.items() if v)
        if not zu:
            continue
        limit = next(iter(ms.values()))["limit"]
        monate = collections.defaultdict(list)
        for d, (h, v) in tage_.items():
            monate[d[:7], v].append(h)
        verlauf = [dict(_gruppe(t, limit), monat=mo, verdeckt=v) for (mo, v), t in sorted(monate.items())]

        def fenster(von, bis, verdeckt):
            return [h for d, (h, v) in sorted(tage_.items()) if von <= d <= bis and v == verdeckt]

        def vorjahr(d):
            return f"{int(d[:4]) - 1}{d[4:]}"
        e = {"limit": limit, "verdeckt_von": zu[0], "verdeckt_bis": zu[-1], "monate": [m for m in verlauf if m["fahrzeuge"] >= MIN_FAHRZEUGE_MONAT],
             "offen": _gruppe(fenster(vorjahr(zu[0]), vorjahr(zu[-1]), False), limit), "verdeckt": _gruppe(fenster(zu[0], zu[-1], True), limit)}
        danach = sorted(d for d, (_, v) in tage_.items() if not v and zu[-1] < d < f"{int(zu[-1][:4]) + 1}{zu[-1][4:]}")
        if danach and sum(sum(tage_[d][0].values()) for d in danach) >= MIN_FAHRZEUGE_MONAT:  # Kontrolle: Winter davor gegen Winter danach, beide offen
            e["kontrolle"] = {"von": danach[0], "bis": danach[-1], "davor": _gruppe(fenster(vorjahr(danach[0]), vorjahr(danach[-1]), False), limit),
                              "danach": _gruppe(fenster(danach[0], danach[-1], False), limit)}
        out[richtung] = e
    return out


def grenze_eintragen(liste, kleinste):
    """Trägt die kleinste aufgezeichnete Geschwindigkeit ein und streicht die Einhaltung, wo das Gerät erst am Tempolimit zu messen beginnt."""
    for m in liste:
        m["erfasst_ab"] = kleinste.get(m["id"])
        m["einhaltung_unbekannt"] = unbekannt(m["erfasst_ab"], m["limit"])
        if m["einhaltung_unbekannt"]:
            for k in m["zeiten"].values():
                k["einhaltung"] = k["qualifiziert"] = None


def zeitraum_zahlen(gut, z):
    """Median der Einhaltung und Zahl der Messungen je Stufe für einen Zeitraum."""
    da = [m for m in gut if z in m["zeiten"]]
    quoten = [(m["zeiten"][z]["einhaltung"], m["zeiten"][z]["fahrzeuge"]) for m in da if m["zeiten"][z]["einhaltung"] is not None]
    n = sum(f for _, f in quoten)
    zaehl = collections.Counter(stufe(m["zeiten"][z]["v85"], m["limit"]) for m in da)
    return {"messungen": len(da), "einhaltung_messungen": len(quoten),
            "einhaltung_median": round(median(q for q, _ in quoten), 2) if quoten else None,
            "einhaltung_alle_fahrzeuge": round(sum(q * f for q, f in quoten) / n, 2) if n else None,
            "v85_ueber_limit": sum(m["zeiten"][z]["v85"] > m["limit"] for m in da), "stufen": {k: zaehl.get(k, 0) for _, k, _, _ in STUFEN}}


def vergleich(gut, a, b):
    """Zeitraum a gegen b an denselben Messungen: wo ist die Einhaltung niedriger, wo sind je Stunde mehr zu schnell."""
    da = [m for m in gut if a in m["zeiten"] and b in m["zeiten"] and not m["einhaltung_unbekannt"]]
    return {"messungen": len(da), "einhaltung_niedriger": sum(m["zeiten"][a]["einhaltung"] < m["zeiten"][b]["einhaltung"] for m in da),
            "mehr_zu_schnell_je_stunde": sum((m["zeiten"][a]["zu_schnell_je_stunde"] or 0) > (m["zeiten"][b]["zu_schnell_je_stunde"] or 0) for m in da)}


def rekorde(gut):
    """Höchst- und Tiefstwerte; bei Gleichstand stehen alle Messungen da (nach Namen)."""
    regeln = (("einhaltung_hoch", "Höchste Einhaltung", "%", 1, max, lambda m: m["zeiten"]["alle"]["einhaltung"]),
              ("einhaltung_tief", "Niedrigste Einhaltung", "%", 1, min, lambda m: m["zeiten"]["alle"]["einhaltung"]),
              ("abstand_hoch", "V85 am weitesten über dem Limit", "km/h", 0, max, lambda m: m["zeiten"]["alle"]["v85"] - m["limit"]),
              ("abstand_tief", "V85 am weitesten unter dem Limit", "km/h", 0, min, lambda m: m["zeiten"]["alle"]["v85"] - m["limit"]),
              ("verkehr_hoch", "Meister Verkehr", "Fahrzeuge je Stunde", 0, max, lambda m: m["zeiten"]["alle"]["je_stunde"]),
              ("verkehr_tief", "Wenigster Verkehr", "Fahrzeuge je Stunde", 0, min, lambda m: m["zeiten"]["alle"]["je_stunde"]),
              ("dauer", "Längste Messung", "Tage", 0, max, lambda m: m["tage"]))
    alle, out = gut, []
    for art, titel, einheit, stellen, wahl, wert in regeln:
        gut = [m for m in alle if wert(m) is not None]
        bester = wahl(round(wert(m), stellen) for m in gut)
        out.append({"art": art, "titel": titel, "einheit": einheit, "wert": bester, "messungen": [m["id"] for m in gut if round(wert(m), stellen) == bester]})
    return out


def rechnen(liste, summen, schnell, je_tag=None):
    gut = [m for m in liste if not m["ausschluss"]]
    if not gut:  # etwa ein Probelauf mit einer Datei: startseite_bauen.py baut dann eine Seite ohne Zahlen
        return {"messungen_gesamt": len(liste), "messungen_gezaehlt": 0, "standorte_gesamt": len({m["seite"] for m in liste}), "messungen": liste}
    stunden = []
    for h in range(24):
        q = [100 * summen[m["id"]][h][1] / summen[m["id"]][h][0] for m in gut if m["id"] in summen and not m["einhaltung_unbekannt"] and summen[m["id"]][h][0] >= MIN_FAHRZEUGE_STUNDE]
        stunden.append({"stunde": h, "einhaltung_median": round(median(q), 1) if q else None, "messungen": len(q)})
    jung = {}
    for m in gut:  # je Standortseite die jüngste Messung: Punkt auf der Karte
        if m["seite"] not in jung or (m["bis"], m["id"]) > (jung[m["seite"]]["bis"], jung[m["seite"]]["id"]):
            jung[m["seite"]] = m
    t30 = [m for m in gut if m["limit"] == SCHNELL[0]]
    t30_n, t30_s = sum(m["zeiten"]["alle"]["fahrzeuge"] for m in t30), sum(schnell.get(m["id"], 0) for m in t30)
    limits = sorted({m["limit"] for m in gut})
    fz = sum(m["zeiten"]["alle"]["fahrzeuge"] for m in gut)
    je_seite = collections.Counter()
    for m in gut:
        je_seite[m["seite"]] += m["zeiten"]["alle"]["fahrzeuge"]
    groesste = je_seite.most_common(1)[0]
    return {
        "regel": {"min_tage": MIN_TAGE, "min_stunden": MIN_STUNDEN, "v95_abstand_kmh": V95_ABSTAND, "ohne_status": "unsicher", "ohne_limitwechsel": "belegt", "min_fahrzeuge_je_stunde": MIN_FAHRZEUGE_STUNDE, "grenze_abstand_kmh": GRENZE_ABSTAND},
        "verkehrsfluss": dict(collections.Counter(m.get("verkehrsfluss") or "unbekannt" for m in gut)),
        "einhaltung_unbekannt": [m["id"] for m in gut if m["einhaltung_unbekannt"]],
        "messungen_gesamt": len(liste), "messungen_gezaehlt": len(gut), "standorte_gesamt": len({m["seite"] for m in liste}),
        "standorte_gezaehlt": len(jung), "fahrzeuge": fz, "von": min(m["von"] for m in gut)[:10], "bis": max(m["bis"] for m in gut)[:10],
        "groesster_standort": {"seite": groesste[0], "anteil_prozent": round(100 * groesste[1] / fz, 1)},
        "zeitraeume": {z: zeitraum_zahlen(gut, z) for z in ZEITRAEUME},
        "nacht_gegen_vormittag": vergleich(gut, "nacht", "vormittag"),
        "stunden": stunden,
        "limits": [dict(zeitraum_zahlen([m for m in gut if m["limit"] == lim], "alle"), limit=lim) for lim in limits],
        "schneller": {"limit": SCHNELL[0], "kmh": SCHNELL[1], "messungen": len(t30), "fahrzeuge": t30_n, "schneller": t30_s,
                      "jedes": int(round(t30_n / t30_s)) if t30_s else None},
        "rekorde": rekorde(gut),
        "neueste": [m["id"] for m in sorted(gut, key=lambda m: (m["bis"], m["id"]), reverse=True)],
        "karte": {s: m["id"] for s, m in sorted(jung.items())},
        "verdeckt": verdeckt_vergleich(liste, je_tag or {}),
        "messungen": liste}


def lade(ordner):
    liste = messungen(lies(os.path.join(ordner, "auswertungen-eigen.csv")), lies(os.path.join(ordner, "kennzahlen.csv")),
                      lies(os.path.join(ordner, "auslesungen.csv")))
    with gzip.open(os.path.join(ordner, "auswertungen-eigen-stunden.csv.gz"), "rt", encoding="utf-8", newline="") as fh:
        summen, schnell, kleinste, je_tag = stunden_summen(csv.reader(fh), {m["id"]: m["limit"] for m in liste},
                                                           {m["id"] for m in liste if m["seite"] == VERDECKT_SEITE})
    for m in liste:  # Gegenprobe: Stundendatei und Kennzahlen zählen dieselben Fahrzeuge
        if m["id"] in summen and sum(p[0] for p in summen[m["id"]]) != m["zeiten"]["alle"]["fahrzeuge"]:
            raise ValueError(f'{m["id"]}: Stundendatei und kennzahlen.csv zählen verschieden viele Fahrzeuge')
    grenze_eintragen(liste, kleinste)
    return liste, summen, schnell, je_tag


def main():
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--daten", required=True, help="Ordner mit den CSV-Dateien (_site/daten)")
    ap.add_argument("--ziel", required=True, help="zu schreibende Datei (_site/start.json)")
    a = ap.parse_args()
    start = rechnen(*lade(a.daten))
    with open(a.ziel, "w", encoding="utf-8", newline="\n") as fh:
        json.dump(start, fh, ensure_ascii=False, separators=(",", ":"))
    print(f'{start["messungen_gezaehlt"]} von {start["messungen_gesamt"]} Messungen, {start.get("standorte_gezaehlt", 0)} von '
          f'{start["standorte_gesamt"]} Standorten, {start.get("fahrzeuge", 0)} Fahrzeuge', file=sys.stderr)


if __name__ == "__main__":
    main()
