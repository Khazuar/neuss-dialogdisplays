"""Verhalten der Reihen (Radzaehlstellen, belege/zaehlstellen.json) im Modell der Verhaltensgruppen (docs/verhalten.md, Reihen).

Eine Zaehlstelle hat keine Geschwindigkeit: ihre Zaehlungen bilden eine einzige Gruppe. Das Modell ist das von verhalten.py (72 Zellen
Stunde x Tagtyp, Wetter, Licht, Ferien, Feiertag, langsamer Trend), aber ohne Verkehrsdichte: Die Effekte sind absolut ("so viel weniger
Raeder bei Regen"), nicht relativ zum uebrigen Verkehr. Wetter: naechste DWD-Station zum Ort der Zaehlstelle (ohne Ort: Neuss).

Ohne --einsaetze je Reihe und Kalenderjahr; mit --einsaetze je eigener Auswertung, die sich mindestens 14 Tage mit der Reihe ueberschneidet,
im Zeitfenster dieser Auswertung (Vergleich im selben Zeitraum).

  python3 -I tools/verhalten/reihen.py [--einsaetze _vorschau/einsaetze.json] [--json reihen.json]
"""
import argparse
import datetime as dt
import json
import math
import os
import sys

HIER = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
sys.path.insert(0, HIER)
import dsd2csv  # noqa: E402
import verhalten  # noqa: E402

np = verhalten.np
DICHTE = 72 + verhalten.KOV.index("dichte_log")
FACH = 10  # alle Zaehlungen in ein Tempo-Fach (20-22 km/h); das Profil spielt fuer eine einzige Gruppe keine Rolle
MIN_TAGE = 14
ZEIG = ("regen_0_1", "regen_0_5", "regen_2", "nach_regen", "temp_10c", "nacht", "daemmerung", "ferien", "feiertag")


def tabelle(tage, ort, von, bis):
    """(M, c) wie verhalten.stundentabelle fuer die Stunden mit Zaehlwert zwischen von und bis (Ortszeit)."""
    fz, sp = [], []
    for d, werte in tage.items():
        tag = dt.date.fromisoformat(d)
        if werte is None or not von <= tag <= bis:
            continue
        for h, n in enumerate(werte):
            if n is None:
                continue
            t = dt.datetime(tag.year, tag.month, tag.day, h)
            fz.extend([(t + dt.timedelta(minutes=30), 2 * FACH)] * n)
            sp.append((t, t + dt.timedelta(hours=1)))
    ort = tuple(ort) if ort else dsd2csv.ORT_NEUSS
    regen = dsd2csv.regenfunktion(ort=ort)
    _, M, c = verhalten.stundentabelle(fz, sp, ort, regen, dsd2csv._wetter(dsd2csv.WETTER)["tage"], dsd2csv.utc_versatz_h, [])
    return M, c


def ohne_dichte(M, c, lim, profile):
    """(beta, se) der Gruppen mit festen Profilen, Dichte-Spalte auf 0 (absolutes Verhalten)."""
    X = verhalten.entwurf(c, M, lim)
    X[:, DICHTE] = 0.0
    beta, H = verhalten.anpassen(M, X, len(profile), fest={k: np.asarray(p, float) for k, p in enumerate(profile)})
    return beta, verhalten.standardfehler(M, X, beta, H)


def _exp(x):
    return round(math.exp(max(-50.0, min(50.0, float(x)))), 3)


def verhalten_reihe(tage, ort, von, bis):
    M, c = tabelle(tage, ort, von, bis)
    if len(np.unique(c[:, 10])) < MIN_TAGE if len(c) else True:
        return None
    prof = np.zeros(verhalten.NBIN)
    prof[FACH] = 1.0
    beta, se = ohne_dichte(M, c, 30, [prof])
    zellen = np.exp(beta[0, :72])
    zellen = zellen / zellen.sum()
    return {"von": von.isoformat(), "bis": bis.isoformat(), "stunden": int(len(M)), "raeder": int(M.sum()),
            "effekte": {n: {"faktor": _exp(beta[0, 72 + j]), "von": _exp(beta[0, 72 + j] - 1.96 * se[0, 72 + j]),
                            "bis": _exp(beta[0, 72 + j] + 1.96 * se[0, 72 + j])}
                        for j, n in enumerate(verhalten.KOV) if n in ZEIG},
            "werktag_zu_sonntag": round(float(zellen[:24].sum() / zellen[48:].sum()), 2),
            "tagesgang_werktag": [round(float(x / zellen[:24].max()), 3) for x in zellen[:24]]}


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--zaehlstellen", default=os.path.join(HIER, "belege", "zaehlstellen.json"))
    ap.add_argument("--einsaetze", help="einsaetze.json: je eigener Auswertung das Verhalten der Reihen im selben Zeitfenster")
    ap.add_argument("--json", help="Ergebnis als JSON")
    a = ap.parse_args()
    with open(a.zaehlstellen, encoding="utf-8") as fh:
        reihen = json.load(fh)["reihen"]
    fenster = []
    if a.einsaetze:
        with open(a.einsaetze, encoding="utf-8") as fh:
            for e in json.load(fh)["einsaetze"]:
                fenster.append((e["id"], dt.date.fromisoformat(e["von"][:10]), dt.date.fromisoformat(e["bis"][:10])))
    else:
        jahre = sorted({int(d[:4]) for r in reihen.values() for d in r["tage"]})
        fenster = [(str(j), dt.date(j, 1, 1), dt.date(j, 12, 31)) for j in jahre]
    erg = {}
    for rid, r in reihen.items():
        r_von, r_bis = dt.date.fromisoformat(r["von"]), dt.date.fromisoformat(r["bis"])
        for name, von, bis in fenster:
            v, b = max(von, r_von), min(bis, r_bis)
            if (b - v).days + 1 < MIN_TAGE:
                continue
            x = verhalten_reihe(r["tage"], r.get("ort"), v, b)
            if x is None:
                continue
            erg.setdefault(rid, {})[name] = x
            e = x["effekte"]
            print(f'{rid} {name[:44]:44} {x["von"]}..{x["bis"]} {x["raeder"]:7} Räder  Regen 0,5-2 mm x{e["regen_0_5"]["faktor"]:.2f}'
                  f' ({e["regen_0_5"]["von"]:.2f}-{e["regen_0_5"]["bis"]:.2f})  Nacht x{e["nacht"]["faktor"]:.2f}  Ferien x{e["ferien"]["faktor"]:.2f}'
                  f'  Werktag/Sonntag {x["werktag_zu_sonntag"]}')
    if a.json:
        with open(a.json, "w", encoding="utf-8", newline="\n") as fh:
            json.dump(erg, fh, ensure_ascii=False, indent=1)


if __name__ == "__main__":
    main()
