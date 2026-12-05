"""Fremdsignal: sehr langsame Messwerte mit eigenem Tagesgang, die nicht vom Verkehr der gemessenen Strasse stammen (docs/verhalten.md,
Fremdsignale). Prueft je Abschnitt einer eigenen Auswertung (Vorder- und Rueckseite) die Bedingungen einer Fundstelle (zur Stufe "Hypothese" fehlt dann noch die benannte Quelle):

  1. messbar: das Geraet speichert Werte unter GRENZE km/h, im Mittel mindestens 1 je trockener Tagesstunde (10-18 Uhr);
  2. Tagesgang: in trockenen Stunden Nacht (0-4 Uhr) zu Tag (10-18 Uhr) unter 0,5 (ein gleichmaessiger Rauschboden laege nahe 1);
  3. anderes Wochenmuster als der eigene Verkehr (ab VERKEHR_AB km/h): Sonntag zu Werktag weicht um mindestens den Faktor 1,25 ab;
  4. nicht an den eigenen Verkehr gekoppelt: Faktor auf log(eigener Verkehr ab VERKEHR_AB km/h) derselben Stunde, gegeben Tagesgang und
     Wetter, hoechstens 0,3 (Gegenprobe: Verkehr um eine Woche verschoben).

Misst ein Geraet erst ab V(min) >= GRENZE (etwa 8 km/h, docs/dsd-format.md), verschiebt sich der Bereich: langsam = V(min) bis
V(min) + BAND, eigener Verkehr ab V(min) + 2 * BAND (Martinstrasse 2026: 8-12 und ab 16 km/h).

Die Index-Grenze VERKEHR_AB liegt bewusst ueber dem Auslaeufer des langsamen Signals: Zaehlt der Ausläufer im Index mit, entsteht eine
Scheinkopplung (Bauerbahn: 0,79 mit Index ab 8 km/h, -0,07 ab 14 km/h).

Daten: dieselben Stundentabellen wie verhalten.py (alle gespeicherten Werte vor dem Rauschabzug), aufgebaut wie in einsaetze.py.
Langsam (mehrere Minuten; mit --cache wie einsaetze.py schneller).

  NUMPY_PFAD=... python3 -I tools/verhalten/fremdsignal.py --auswertung _vorschau/auswertung.json [--cache ZWISCHENSPEICHER] [--json fremd.json]
"""
import argparse
import datetime as dt
import json
import math
import os
import sys

HIER = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
sys.path.insert(0, HIER)
import bewegungen  # noqa: E402
import dsd2csv  # noqa: E402
import einsaetze  # noqa: E402
import verhalten  # noqa: E402

np = verhalten.np
GRENZE = 8
VERKEHR_AB = 14
BAND = 4
DICHTE = 72 + verhalten.KOV.index("dichte_log")


def tabellen(auftrag):
    """{Seite: (M, c, lim)} eines Auftrags (einsaetze._auftrag), wie _einsatz_seite sie an verhalten.auswerten gibt."""
    lim, ort = auftrag["limit"], tuple(auftrag["ort"])
    regen = dsd2csv.regenfunktion(ort=ort)
    out = {}
    for seite, abschnitte in (("vorne", auftrag["abschnitte"]), ("hinten", auftrag.get("rueckseite"))):
        if not abschnitte or not lim or regen is None:
            continue
        roh, stunden, grenzen = [], [], []
        for i, a in enumerate(abschnitte):
            roh += einsaetze._fahrzeuge_aus(a["zeilen"])
            stunden += [(dt.date.fromisoformat(d), h) for d, h in a["voll"]]
            if i:
                grenzen.append(dt.date.fromisoformat(a["von"][:10]))
        if not roh:
            continue
        _, M, c = verhalten.stundentabelle(roh, einsaetze._spannen(stunden), ort, regen, dsd2csv._wetter(dsd2csv.WETTER)["tage"],
                                           dsd2csv.utc_versatz_h, grenzen)
        out[seite] = (M, c, lim)
    return out


def _typ(c):
    return np.where(c[:, 12] > 0, 2, np.where(c[:, 8] <= 4, 0, np.where(c[:, 8] == 5, 1, 2)))


def bereiche(M):
    """(von, bis, Verkehr ab) in km/h: unter GRENZE, bei einem Geraet mit V(min) >= GRENZE ab V(min)."""
    belegt = np.nonzero(M.sum(0))[0]
    u = int(belegt[0]) * verhalten.BREITE if len(belegt) else 0
    if u < GRENZE:
        return 0, GRENZE, VERKEHR_AB
    return u, u + BAND, u + 2 * BAND


def kopplung(M, c, lim, L, F, von=0, bis=GRENZE):
    """Faktor des langsamen Signals auf log(eigener Verkehr) und Gegenprobe (um eine Woche verschoben)."""
    X = verhalten.entwurf(c, M, lim)
    lf = np.log(F + 1.0)
    X[:, DICHTE] = lf - np.median(lf)
    Ml = np.zeros_like(M)
    Ml[:, von // verhalten.BREITE:bis // verhalten.BREITE] = M[:, von // verhalten.BREITE:bis // verhalten.BREITE]
    prof = Ml.sum(0) / Ml.sum()
    erg = []
    for XX in (X, np.c_[X[:, :DICHTE], np.roll(X[:, DICHTE], 24 * 7), X[:, DICHTE + 1:]]):
        b, H = verhalten.anpassen(Ml, XX, 1, fest={0: prof})
        se = verhalten.standardfehler(Ml, XX, b, H)
        erg.append((float(b[0, DICHTE]), float(se[0, DICHTE])))
    return erg


def pruefen(M, c, lim):
    von, bis, ab = bereiche(M)
    g0, g = von // verhalten.BREITE, bis // verhalten.BREITE
    trocken = (c[:, 0] + 0.5 * (c[:, 1] + c[:, 2])) < 0.1
    L, F = M[:, g0:g].sum(1), M[:, ab // verhalten.BREITE:].sum(1)
    tag = trocken & (c[:, 9] >= 10) & (c[:, 9] <= 18)
    nacht = trocken & (c[:, 9] <= 4)
    erg = {"stunden": int(len(M)), "langsam_je_tagstunde": round(float(L[tag].mean()), 2) if tag.any() else 0.0,
           "verkehr_je_tagstunde": round(float(F[tag].mean()), 2) if tag.any() else 0.0, "bereich_kmh": [von, bis], "verkehr_ab_kmh": ab}
    erg["messbar"] = bool(M[:, g0:g].sum() > 0 and erg["langsam_je_tagstunde"] >= 1)
    if not erg["messbar"] or not nacht.any():
        return erg
    erg["nacht_zu_tag"] = round(float(L[nacht].mean() / max(L[tag].mean(), 1e-9)), 3)
    typ = _typ(c)
    wt, so = trocken & (typ == 0) & (c[:, 9] >= 6) & (c[:, 9] <= 21), trocken & (typ == 2) & (c[:, 9] >= 6) & (c[:, 9] <= 21)
    if wt.any() and so.any() and F[wt].mean() > 0 and F[so].mean() > 0 and L[wt].mean() > 0:
        erg["sonntag_langsam"] = round(float(L[so].mean() / L[wt].mean()), 3)
        erg["sonntag_verkehr"] = round(float(F[so].mean() / F[wt].mean()), 3)
    (k, se), (kp, sep) = kopplung(M, c, lim, L, F, von, bis)
    erg["kopplung"], erg["kopplung_se"], erg["kopplung_gegenprobe"] = round(k, 3), round(se, 3), round(kp, 3)
    b = {"tagesgang": erg["nacht_zu_tag"] < 0.5,
         "wochenmuster": "sonntag_langsam" in erg and abs(math.log(erg["sonntag_langsam"] / erg["sonntag_verkehr"])) >= math.log(1.25),
         "ungekoppelt": k <= 0.3}
    erg["bedingungen"] = b
    erg["fundstelle"] = all(b.values())
    return erg


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--auswertung", required=True)
    ap.add_argument("--metadaten", default=os.path.join(HIER, "belege", "metadaten.json"))
    ap.add_argument("--daten", default=HIER)
    ap.add_argument("--cache")
    ap.add_argument("--json")
    a = ap.parse_args()
    with open(a.auswertung, encoding="utf-8") as fh:
        auswertung = json.load(fh)
    with open(a.metadaten, encoding="utf-8") as fh:
        metadaten = json.load(fh)
    bew, _ = bewegungen.berechnen(auswertung, a.daten, a.cache)
    B = os.path.join(HIER, "belege")
    pdf = einsaetze.pdf_laden(os.path.join(B, "auswertungen-pdf.json"))
    out, teile_von, messungen = einsaetze.bilden(auswertung, metadaten, bew, a.daten, einsaetze.ereignisse_laden(os.path.join(B, "ereignisse.json")),
                                                 einsaetze.verwaltung_laden(os.path.join(B, "brueche-verwaltung.json")),
                                                 einsaetze.zeitraeume_laden(os.path.join(B, "korrekturen.json"), pdf), pdf)
    nach_id = {m["id"]: m for m in messungen}
    erg = {}
    for e in out["einsaetze"]:
        auftrag = einsaetze._auftrag(e, teile_von[e["id"]], None, nach_id[e["messung"]]["ort"])
        for seite, (M, c, lim) in tabellen(auftrag).items():
            for nr in range(int(c[:, 13].max()) + 1 if len(c) else 0):
                m = c[:, 13] == nr
                if len(np.unique(c[m, 10])) < 14:
                    continue
                x = pruefen(M[m], c[m], lim)
                erg[f'{e["id"]}|{seite}|{nr + 1}'] = x
                if x.get("fundstelle"):
                    print(f'{e["id"][:48]:48} {seite:6} A{nr + 1} {x["bereich_kmh"][0]}-{x["bereich_kmh"][1]} km/h {x["langsam_je_tagstunde"]:6.1f}/h (Verkehr {x["verkehr_je_tagstunde"]:6.1f}/h) '
                          f'Nacht/Tag {x["nacht_zu_tag"]:.2f}  Sonntag {x["sonntag_langsam"]:.2f} gegen {x["sonntag_verkehr"]:.2f}  '
                          f'Kopplung {x["kopplung"]:.2f} (Gegenprobe {x["kopplung_gegenprobe"]:.2f})')
    n = len(erg)
    mb = [x for x in erg.values() if x["messbar"]]
    print(f'{n} Abschnitte, {len(mb)} mit messbarem Signal unter {GRENZE} km/h (bei V(min) ab {GRENZE} km/h: V(min) bis V(min) + {BAND}), davon Fundstellen: '
          f'{sum(1 for x in mb if x.get("fundstelle"))}; einzeln: '
          + ", ".join(f'{k} {sum(1 for x in mb if (x.get("bedingungen") or {}).get(k))}' for k in ("tagesgang", "wochenmuster", "ungekoppelt")))
    if a.json:
        with open(a.json, "w", encoding="utf-8", newline="\n") as fh:
            json.dump(erg, fh, ensure_ascii=False, indent=1)


if __name__ == "__main__":
    main()
