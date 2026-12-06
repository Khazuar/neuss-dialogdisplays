# SPDX-License-Identifier: MIT
"""Kreuzungen einer Messstraße aus OpenStreetMap (Overpass API): je Kreuzung die Arme mit Richtung, Seite und Einbahnregel, die
Entfernung vom Standort des Displays und die möglichen Ströme nach docs/kreuzungen.md (G, L+, L-, R+, R-, Q je Richtung).

Getrennte Richtungsfahrbahnen (zwei Knoten, durch die Querstraße verbunden) ergeben eine Kreuzung mit gebündelten Armen; Ampeln und
Vorfahrtschilder an den Armen stehen dabei (ampel, wartepflicht), ebenso eine abknickende Messstraße (abknickend).

Ergebnisse werden von Hand nach belege/osm.json übernommen (ODbL, getrennt von den übrigen Belegen); --json gibt dafür einen fertigen
Eintrag aus, mit Version und Zeitstempel der verwendeten OSM-Elemente. Die Entfernung ist nur so gut wie der Standort: bei "Mitte der
Straße" (docs/standorte.md) sagt sie nichts über das Display.

  python3 -I tools/osm_kreuzungen.py --punkt 51.1622501,6.6703125 --strasse Martinstraße [--radius 200] [--blick 51]
  python3 -I tools/osm_kreuzungen.py ... --json KNOTEN     # Eintrag für belege/osm.json zu dieser Kreuzung

Daten: © OpenStreetMap-Mitwirkende, ODbL (https://www.openstreetmap.org/copyright).
"""
import argparse
import datetime as dt
import json
import math
import time
import urllib.error
import urllib.parse
import urllib.request

OVERPASS = "https://overpass-api.de/api/interpreter"
UA = "datenauswertung/1.0"
FAHRSTRASSEN = {"motorway", "trunk", "primary", "secondary", "tertiary", "unclassified", "residential", "living_street",
                "motorway_link", "trunk_link", "primary_link", "secondary_link", "tertiary_link", "service"}
ARM_M = 15        # Richtung eines Arms: Peilung zum ersten Knoten mindestens so weit von der Kreuzung
GERADEAUS = 30   # Arm unter anderem Namen gilt als Fortsetzung der Messstraße, wenn er höchstens so weit von der Geraden abweicht
BLICKFELD = 45    # Kreuzung im Blickfeld, wenn ihre Peilung höchstens so weit von der Blickrichtung abweicht (Grad)
ZUSAMMEN_M = 40   # Knoten so nah beieinander, durch eine Querstraße verbunden: eine Kreuzung (getrennte Richtungsfahrbahnen)
BUENDEL_GRAD = 35 # gleichnamige Arme, die höchstens so weit auseinander zeigen, sind ein Arm (zwei Einbahn-Fahrbahnen)
AMPEL_M = 60      # Signalanlage höchstens so weit von der Kreuzung, auf einem ihrer Arme: Kreuzung mit Ampel
SCHILD_M = 40     # Stopp- oder Vorfahrt-gewähren-Schild höchstens so weit von der Kreuzung, auf einem Arm: dieser Arm wartet


def meter(a, b):
    """(Ost, Nord) in Metern von a nach b, (Breite, Länge) in Grad, lokal eben."""
    return ((b[1] - a[1]) * 111320 * math.cos(math.radians(a[0])), (b[0] - a[0]) * 110540)


def peilung(a, b):
    x, y = meter(a, b)
    return math.degrees(math.atan2(x, y)) % 360


def _post(q):
    req = urllib.request.Request(OVERPASS, data=urllib.parse.urlencode({"data": q}).encode(), headers={"User-Agent": UA})
    for versuch in range(4):  # der öffentliche Server ist oft ausgelastet (429, 502, 504)
        try:
            with urllib.request.urlopen(req, timeout=90) as r:
                return json.load(r)["elements"]
        except urllib.error.HTTPError as e:
            if e.code not in (429, 502, 503, 504) or versuch == 3:
                raise
            time.sleep(20 * (versuch + 1))
        except OSError:  # Verbindung abgebrochen oder Lesezeit überschritten (kommt beim öffentlichen Server vor)
            if versuch == 3:
                raise
            time.sleep(20 * (versuch + 1))


def _kopf(datum=None):
    """Kopf einer Overpass-Abfrage; mit datum (JJJJ-MM-TT) der Stand von OpenStreetMap an diesem Tag."""
    return '[out:json][timeout:90]' + (f'[date:"{datum}T00:00:00Z"]' if datum else '') + ';'


def abfragen(punkt, radius, datum=None):
    d_b, d_l = (radius + 300) / 110540, (radius + 300) / (111320 * math.cos(math.radians(punkt[0])))
    return _post(f'{_kopf(datum)}way({punkt[0] - d_b},{punkt[1] - d_l},{punkt[0] + d_b},{punkt[1] + d_l})["highway"];out meta geom;')


def knoten_abfragen(punkt, radius, datum=None):
    """Ampeln und Vorfahrtschilder im selben Ausschnitt wie abfragen()."""
    d_b, d_l = (radius + 300) / 110540, (radius + 300) / (111320 * math.cos(math.radians(punkt[0])))
    bb = f'{punkt[0] - d_b},{punkt[1] - d_l},{punkt[0] + d_b},{punkt[1] + d_l}'
    return _post(f'{_kopf(datum)}(node({bb})["highway"~"^(traffic_signals|stop|give_way)$"];node({bb})["crossing"="traffic_signals"];);out meta;')


def knoten_meta(ids):
    return {e["id"]: e for e in _post(f'[out:json][timeout:60];node(id:{",".join(str(i) for i in ids)});out meta;')} if ids else {}


def _darf(weg, vorwaerts):
    """Dürfen Kraftfahrzeuge den Weg in dieser Richtung befahren (vorwaerts = in Richtung der Knotenfolge)?"""
    o = (weg.get("tags") or {}).get("oneway")
    if weg.get("tags", {}).get("junction") == "roundabout" and o is None:
        o = "yes"
    if o in ("yes", "true", "1"):
        return vorwaerts
    if o == "-1":
        return not vorwaerts
    return True


def arme(wege, knoten):
    """Arme einer Kreuzung: je Weg durch den Knoten einer je Richtung, mit Name, Art, Peilung, Zufluss (in die Kreuzung) und Abfluss."""
    out = []
    for w in wege:
        if w.get("tags", {}).get("highway") not in FAHRSTRASSEN or knoten not in w["nodes"]:
            continue
        i = w["nodes"].index(knoten)
        g = w["geometry"]
        k = (g[i]["lat"], g[i]["lon"])
        for schritt in (-1, 1):
            j = i + schritt
            if not 0 <= j < len(g):
                continue
            while 0 <= j + schritt < len(g) and math.hypot(*meter(k, (g[j]["lat"], g[j]["lon"]))) < ARM_M:
                j += schritt
            vorwaerts = schritt == 1
            out.append({"weg": w["id"], "version": w.get("version"), "zeitstempel": w.get("timestamp"),
                        "name": w["tags"].get("name") or f'(ohne Namen, {w["tags"]["highway"]})', "art": w["tags"]["highway"],
                        **({"maxspeed": w["tags"]["maxspeed"]} if w["tags"].get("maxspeed") else {}),
                        "peilung_grad": round(peilung(k, (g[j]["lat"], g[j]["lon"]))),
                        "zufluss": _darf(w, not vorwaerts), "abfluss": _darf(w, vorwaerts)})
    return out


def _seite(peil, blick):
    rel = (peil - blick) % 360
    return "R" if 0 < rel < 180 else "L"


def _abw(a, b):
    return abs((a - b + 180) % 360 - 180)


def messarme(armliste, strasse, punkt, kreuzung):
    """(nah, fern, Querarme): nah = Arm der Messstraße zum Display; fern = Arm der Messstraße auf der anderen Seite, oder, wenn die Straße
    dort den Namen wechselt, der Arm, der höchstens GERADEAUS Grad von der Geraden abweicht."""
    zum_display = peilung(kreuzung, punkt)
    mess = [a for a in armliste if a["name"] == strasse]
    if not mess:
        return None, None, armliste
    nah = min(mess, key=lambda a: _abw(a["peilung_grad"], zum_display))
    gerade = (nah["peilung_grad"] + 180) % 360
    rest = [a for a in mess if a is not nah]
    fern = min(rest, key=lambda a: _abw(a["peilung_grad"], gerade)) if rest else None
    if fern is None:
        kand = [a for a in armliste if a is not nah and _abw(a["peilung_grad"], gerade) <= GERADEAUS]
        fern = min(kand, key=lambda a: _abw(a["peilung_grad"], gerade)) if kand else None
    return nah, fern, [a for a in armliste if a is not nah and a is not fern]


def _paare(n, f, seiten, seite_von, kommend):
    """Ströme einer Richtung als Paare (Zufluss, Abfluss); n, f: Arme der Messstraße, seiten: Querarme. kommend gibt an, ob die Richtung
    in den Arm n hinein (Fall 1 kommend, Fall 2 gehend) oder aus ihm heraus führt."""
    s = []
    def paar(name, a, b):
        if a and b and a["zufluss"] and b["abfluss"]:
            s.append({"strom": name, "von": a["name"], "nach": b["name"], "weg": (b if a is n or a is f else a)["weg"]})
    if kommend:
        paar("G", f, n)
        for q in seiten:
            paar(seite_von(q) + "+", q, n)
    else:
        paar("G", n, f)
        for q in seiten:
            paar(seite_von(q) + "-", n, q)
    return s


def stroeme(armliste, strasse, punkt, kreuzung):
    """Ströme je Richtung nach docs/kreuzungen.md, für Fall 1 (Display blickt auf die Kreuzung) und Fall 2 (blickt von ihr weg).
    nah = Arm der Messstraße zum Display, fern = Arm der Messstraße jenseits der Kreuzung. L und R: links und rechts in Blickrichtung
    des Displays, für beide Richtungen gleich. Jeder Strom ist ein Paar (Zufluss, Abfluss)."""
    nah, fern, seiten = messarme(armliste, strasse, punkt, kreuzung)
    if nah is None:
        return None
    erg = {"form": "Ende" if not fern and len(seiten) <= 1 else ("T" if len(seiten) == 1 or not fern else "X" if len(seiten) == 2 else f"{len(seiten) + 2} Arme")}
    for fall, blick in (("auf_die_kreuzung", (nah["peilung_grad"] + 180) % 360), ("von_der_kreuzung_weg", nah["peilung_grad"])):
        sv = lambda q, blick=blick: _seite(q["peilung_grad"], blick)  # noqa: E731
        if fall == "auf_die_kreuzung":
            # kommend: in N hinein (G, L+, R+) und von F in die Querarme (L-, R-); gehend: aus N heraus (G, L-, R-) und in F hinein (L+, R+)
            kommend = _paare(nah, fern, seiten, sv, True) + [x for x in _paare(fern, None, seiten, sv, False) if x["strom"] != "G"]
            gehend = _paare(nah, fern, seiten, sv, False) + [x for x in _paare(fern, None, seiten, sv, True) if x["strom"] != "G"]
            quer = [{"strom": "Q_" + sv(a) + sv(b), "von": a["name"], "nach": b["name"], "weg": a["weg"]}
                    for a in seiten for b in seiten if a is not b and a["zufluss"] and b["abfluss"] and sv(a) != sv(b)]
            erg[fall] = {"kommend": kommend + quer, "gehend": gehend + quer}
        else:
            # die Kreuzung liegt hinter dem Display: kommend fährt aus N heraus in die Kreuzung, gehend kommt aus ihr in N hinein
            erg[fall] = {"kommend": _paare(nah, fern, seiten, sv, False), "gehend": _paare(nah, fern, seiten, sv, True)}
    return erg


def buendeln(armliste):
    """Gleichnamige Arme, die höchstens BUENDEL_GRAD auseinander zeigen, zu einem Arm zusammenfassen (die beiden Einbahn-Fahrbahnen einer
    Straße mit getrennten Richtungsfahrbahnen): Zufluss und Abfluss, wenn eine der Fahrbahnen ihn erlaubt; "wege" nennt alle Wege."""
    out = []
    for a in armliste:
        for b in out:
            if b["name"] == a["name"] and _abw(a["peilung_grad"], b["peilung_grad"]) <= BUENDEL_GRAD:
                b["zufluss"], b["abfluss"] = b["zufluss"] or a["zufluss"], b["abfluss"] or a["abfluss"]
                b["wege"].append(a["weg"])
                break
        else:
            out.append(dict(a, wege=[a["weg"]]))
    return out


def _gruppen(kand, wege, strasse):
    """Knoten der Messstraße zu Kreuzungen gruppieren: höchstens ZUSAMMEN_M auseinander und durch einen Weg einer anderen Straße verbunden."""
    eltern = {n: n for n in kand}

    def wurzel(n):
        while eltern[n] != n:
            n = eltern[n]
        return n
    ids = list(kand)
    for a_i, a in enumerate(ids):
        for b in ids[a_i + 1:]:
            if math.hypot(*meter(kand[a][0], kand[b][0])) > ZUSAMMEN_M:
                continue
            if any(a in w["nodes"] and b in w["nodes"] and (w.get("tags") or {}).get("name") != strasse
                   and (w.get("tags") or {}).get("highway") in FAHRSTRASSEN for w in wege):
                eltern[wurzel(b)] = wurzel(a)
    g = {}
    for n in ids:
        g.setdefault(wurzel(n), []).append(n)
    return list(g.values())


def _arme_der_gruppe(knoten, kand):
    """Arme einer Kreuzung aus mehreren Knoten: alle Arme der Knoten ohne die Verbindungsstücke zwischen ihnen, gebündelt."""
    al = []
    for n in knoten:
        k = kand[n][0]
        for a in kand[n][1]:
            innen = any(m != n and _abw(a["peilung_grad"], peilung(k, kand[m][0])) <= 30 and a["weg"] in kand[m][2] for m in knoten)
            if not innen:
                al.append(a)
    return buendeln(al) if len(knoten) > 1 else [dict(a, wege=[a["weg"]]) for a in al]


def regelung(k, arme_, knoten, wege):
    """Ampel und Vorfahrtschilder einer Kreuzung (k: Mitte) aus den Knoten von knoten_abfragen() (nur die, die dieser Kreuzung am nächsten
    liegen): je Arm "ampel" (Knoten der Signalanlagen auf dem Arm, höchstens AMPEL_M) und "wartet" (Stopp- oder Vorfahrt-gewähren-Schild,
    höchstens SCHILD_M). Gibt alle Knoten der Signalanlagen zurück."""
    wege_von = {}
    for w in wege:
        for n in w["nodes"]:
            wege_von.setdefault(n, set()).add(w["id"])
    signale = []
    for n in knoten:
        p = (n["lat"], n["lon"])
        d = math.hypot(*meter(k, p))
        t = n.get("tags") or {}
        ampel = t.get("highway") == "traffic_signals" or t.get("crossing") == "traffic_signals"
        schild = t.get("highway") in ("stop", "give_way")
        if not (ampel and d <= AMPEL_M or schild and d <= SCHILD_M):
            continue
        for a in arme_:
            if not wege_von.get(n["id"], set()) & set(a["wege"]) or (d > 5 and _abw(peilung(k, p), a["peilung_grad"]) > 45):
                continue
            if ampel:
                a["ampel"] = sorted(set(a.get("ampel") or []) | {n["id"]})
                signale.append(n["id"])
            if schild:
                a["wartet"] = t["highway"]
    return sorted(set(signale))


def nur_zufahrt(arme_, strasse):
    """Alle Arme außer der Messstraße sind unbenannte Zufahrten (highway=service: Parkplatz, Hof, Tankstelle)."""
    quer = [a for a in arme_ if a["name"] != strasse]
    return bool(quer) and all(a["art"] == "service" and a["name"].startswith("(ohne Namen") for a in quer)


def kreuzungen(wege, punkt, strasse, radius, blick=None, knoten=()):
    """Kreuzungen der Messstraße im Umkreis radius um den Standort; knoten: Ampeln und Schilder aus knoten_abfragen() (sonst ohne Regelung)."""
    haupt = [w for w in wege if w.get("tags", {}).get("name") == strasse]
    kand = {}
    for h in haupt:
        for i, n in enumerate(h["nodes"]):
            if n in kand:
                continue
            al = arme(wege, n)
            if not any(a["name"] != strasse for a in al):
                continue
            g = h["geometry"][i]
            k = (g["lat"], g["lon"])
            if math.hypot(*meter(punkt, k)) > radius + ZUSAMMEN_M + AMPEL_M:  # auch Nachbarn, die Ampeln und Schilder für sich beanspruchen
                continue
            kand[n] = (k, al, {w["id"] for w in wege if n in w["nodes"]})
    out = []
    gruppen = [(g, (sum(kand[n][0][0] for n in g) / len(g), sum(kand[n][0][1] for n in g) / len(g))) for g in _gruppen(kand, wege, strasse)]
    eigene = {}  # Ampeln und Schilder: jeweils nur für die nächste Kreuzung mit einer Querstraße (nicht für reine Zufahrten)
    echte = [i for i, (g, _k) in enumerate(gruppen) if not nur_zufahrt(_arme_der_gruppe(g, kand), strasse)]
    for n in knoten:
        if echte:
            g = min(echte, key=lambda i: math.hypot(*meter(gruppen[i][1], (n["lat"], n["lon"]))))
            eigene.setdefault(g, []).append(n)
    for gi, (gruppe, k) in enumerate(gruppen):
        dist = math.hypot(*meter(punkt, k))
        if dist > radius:
            continue
        al = _arme_der_gruppe(gruppe, kand)
        p = round(peilung(punkt, k))
        nah, fern, quer = messarme(al, strasse, punkt, k)
        for arm_ in al:  # Winkel alpha zu N (docs/kreuzungen.md, Vorzeichen und Winkel)
            arm_["alpha_grad"] = round(_abw(arm_["peilung_grad"], nah["peilung_grad"])) if nah else None
        mess = [a for a in (nah, fern) if a]
        if not quer:  # nur Namenswechsel der Messstraße
            continue
        # spitzer Winkel zwischen Querarm und Messstraße (90 = rechtwinklig); bei mehreren Querarmen der spitzeste
        winkel = min(min(abs((a["peilung_grad"] - m["peilung_grad"] + 90) % 180 - 90) for m in mess) for a in quer) if mess and quer else None
        e = {"knoten": gruppe[0], "knoten_alle": sorted(gruppe), "breite": k[0], "laenge": k[1], "entfernung_m": round(dist), "peilung_grad": p,
             "winkel_grad": None if winkel is None else round(winkel),
             "quer": sorted({a["name"] for a in quer}), "fortsetzung": fern["name"] if fern and fern["name"] != strasse else None, "arme": al,
             "stroeme": stroeme(al, strasse, punkt, k)}
        if nah and fern and fern["name"] == strasse:
            gerade = (nah["peilung_grad"] + 180) % 360
            if _abw(fern["peilung_grad"], gerade) > GERADEAUS:
                weiter = [a for a in quer if _abw(a["peilung_grad"], gerade) <= GERADEAUS]
                if weiter:  # die Messstraße knickt ab, geradeaus geht es in eine andere Straße (abknickende Vorfahrt, wenn sie Vorfahrt hat)
                    e["abknickend"] = {"geradeaus": weiter[0]["name"], "messstrasse_grad": round(_abw(fern["peilung_grad"], gerade))}
        if knoten:
            regelung(k, al, eigene.get(gi, []), wege)
            # Ampel der Kreuzung: Signal an einem Arm der Messstraße; nur an Querarmen (oft eine Fußgängerampel) getrennt
            e["ampel"] = sorted({i for a in mess for i in a.get("ampel") or ()})
            e["ampel_quer"] = sorted({i for a in quer for i in a.get("ampel") or ()} - set(e["ampel"]))
            e["wartepflicht"] = sorted({a["name"] for a in al if a.get("wartet")})
        if blick is not None:
            abw = abs((p - blick + 180) % 360 - 180)
            e["im_blickfeld"] = abw <= BLICKFELD
            e["fall"] = "auf_die_kreuzung" if abw <= 90 else "von_der_kreuzung_weg"
        out.append(e)
    return sorted(out, key=lambda k: k["entfernung_m"])


def eintrag(k, strasse, punkt, meta):
    """Eintrag für belege/osm.json: Kreuzung mit Elementversionen (wie eine Paketsperre), ohne Benutzerangaben der Mapper."""
    m = meta.get(k["knoten"], {})
    return {"art": "kreuzung", "strasse": strasse, "stand": dt.date.today().isoformat(),
            "punkt": list(punkt), "knoten": {"id": k["knoten"], "version": m.get("version"), "zeitstempel": m.get("timestamp")},
            "entfernung_m": k["entfernung_m"], "peilung_grad": k["peilung_grad"], "winkel_grad": k["winkel_grad"],
            "form": (k["stroeme"] or {}).get("form"), "fall": k.get("fall"), "fortsetzung": k["fortsetzung"],
            **{x: k[x] for x in ("knoten_alle", "abknickend", "ampel", "ampel_quer", "wartepflicht") if k.get(x)},
            "arme": [dict({x: a[x] for x in ("weg", "version", "zeitstempel", "name", "art", "peilung_grad", "alpha_grad", "zufluss", "abfluss")},
                          **{x: a[x] for x in ("ampel", "wartet", "maxspeed") if a.get(x)}, **({"wege": a["wege"]} if len(a.get("wege") or ()) > 1 else {}))
                     for a in k["arme"]],
            "stroeme": {f: {r: [x["strom"] + ": " + x["von"] + " → " + x["nach"] for x in st[r]] for r in ("kommend", "gehend")}
                        for f, st in (k["stroeme"] or {}).items() if f != "form" and (not k.get("fall") or f == k["fall"])}}


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--punkt", required=True, help="Breite,Länge des Displays")
    ap.add_argument("--strasse", required=True, help="Name der Messstraße in OSM")
    ap.add_argument("--radius", type=float, default=200)
    ap.add_argument("--blick", type=float, help="Blickrichtung des Displays in Grad (0 = Nord), wenn bekannt")
    ap.add_argument("--json", type=int, metavar="KNOTEN", help="Eintrag für belege/osm.json zu dieser Kreuzung ausgeben")
    a = ap.parse_args()
    punkt = tuple(float(v) for v in a.punkt.split(","))
    ks = kreuzungen(abfragen(punkt, a.radius), punkt, a.strasse, a.radius, a.blick, knoten_abfragen(punkt, a.radius))
    if a.json:
        k = next(k for k in ks if a.json in k["knoten_alle"])
        print(json.dumps(eintrag(k, a.strasse, punkt, knoten_meta([k["knoten"]])), ensure_ascii=False))
        return
    for k in ks:
        bf = "" if "im_blickfeld" not in k else ("  im Blickfeld" if k["im_blickfeld"] else "  nicht im Blickfeld")
        print(f'{k["entfernung_m"]:5} m  Peilung {k["peilung_grad"]:3}°  Winkel {k["winkel_grad"]}°  {", ".join(k["quer"])}  '
              f'Form {(k["stroeme"] or {}).get("form")}  Knoten {"/".join(map(str, k["knoten_alle"]))}{bf}' + (f'  (geradeaus weiter als {k["fortsetzung"]})' if k["fortsetzung"] else "")
              + (f'  Ampel ({len(k["ampel"])} Signale)' if k.get("ampel") else "") + (f'  Wartepflicht: {", ".join(k["wartepflicht"])}' if k.get("wartepflicht") else "")
              + (f'  Messstraße knickt ab ({k["abknickend"]["messstrasse_grad"]}°), geradeaus {k["abknickend"]["geradeaus"]}' if k.get("abknickend") else ""))
        for f, st in (k["stroeme"] or {}).items():
            if f == "form" or (k.get("fall") and f != k["fall"]):
                continue
            print(f'        Fall {"1, Display blickt auf die Kreuzung" if f == "auf_die_kreuzung" else "2, Display blickt von ihr weg"}:')
            for r in ("kommend", "gehend"):
                print(f'          {r:8}: ' + "; ".join(f'{x["strom"]} ({x["von"]} → {x["nach"]})' for x in st[r]))


if __name__ == "__main__":
    main()
