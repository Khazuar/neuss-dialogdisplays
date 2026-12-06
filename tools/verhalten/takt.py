# SPDX-License-Identifier: MIT
"""Takt und Lücken: Wie liegen die Messwerte eines Abschnitts zeitlich zueinander, auf die Sekunde (docs/kreuzungen.md, Abschnitt "Zeitliche
Muster")? Die übrigen Werkzeuge rechnen mit Stunden; dieses liest die DSD-Dateien selbst und ordnet jedes Fahrzeug mit der Ortszeit der
Pipeline (uhr_belege.sammle, bewegungen.strom, auch rekonstruierte Uhren) den Abschnitten der eigenen Auswertungen zu (einsaetze.bilden).

Je Abschnitt und Richtung, nur werktags 7-19 Uhr (Verkehr mit Ampeln und Lücken, ohne Nacht):

  takt     Autokorrelation des Verkehrs ab SCHNELL km/h: Paare je 5-s-Klasse von 10 bis 180 s, relativ zum Mittel. Eine Ampel im Zufluss
           bündelt die Fahrzeuge zu Pulks; dann gibt es eine Spitze beim Umlauf (60-150 s) und eine Senke bei seiner Hälfte. Angegeben sind
           Umlauf (Lage der Spitze) und Kontrast (Spitze / Senke); ohne Ampel liegt der Kontrast nahe 1.
  baender  je 5-km/h-Band: wie dicht die Werte des Bandes nahe an schnellen Fahrzeugen liegen (Abstand 10-25 s, NAH) im Vergleich zu
           weiter entfernt (35-55 s, FERN), je Sekunde der Fenster; einmal gegen die schnellen Fahrzeuge derselben, einmal gegen die der
           anderen Richtung. 1 = kein Zusammenhang; unter 1 = das Band meidet den schnellen Verkehr (Lücken suchen, Gegenphase einer
           Ampel), über 1 = es fährt mit ihm (Phase einer Ampel, Pulk). Die Sperrzeit von etwa 5 s liegt nicht in den Fenstern.
           Standardfehler aus der Streuung der Tage (Delta-Methode über Tagessummen). Ohne Kreuzung liegt das Verhältnis meist etwas
           unter 1 (Median der Abschnitte um 0,94): Ein Fahrzeug ist einige Sekunden im Feld und verdeckt in dieser Zeit langsame Ziele.
           Auffällig ist ein Abschnitt erst deutlich darunter.

Das Maß beschreibt die zeitliche Lage, nicht die Quelle: Einbieger, Querverkehr, querende Fußgänger und Räder brauchen alle eine Lücke,
und vor einer roten Ampel wird auch der Verkehr der Messstraße langsam. Die Zuordnung zu Strömen ist eine Deutung (docs/verhalten.md).

  NUMPY_PFAD=... python3 -I tools/verhalten/takt.py --auswertung _vorschau/auswertung.json [--cache ZWISCHENSPEICHER] [--json takt.json] [--nur ID-TEIL]
"""
import argparse
import collections
import datetime as dt
import json
import math
import os
import sys

HIER = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
sys.path.insert(0, HIER)
import verhalten  # noqa: E402  (numpy)

np = verhalten.np

SCHNELL_MIN = 20          # schneller Verkehr: ab max(SCHNELL_MIN, SCHNELL_ANTEIL * Tempolimit) km/h
SCHNELL_ANTEIL = 0.6
NAH = (10, 25)            # Sekunden
FERN = (35, 55)
TAKT_BIS = 180
UMLAUF = (60, 150)
BAND = 5
MIN_BAND = 200            # Werte je Band (werktags 7-19 Uhr), darunter keine Angabe
MIN_SCHNELL = 500
MIN_PAARE = 50           # Paare je 5-s-Klasse im Mittel, darunter kein Takt
STUNDEN = (7, 19)


def schnell_ab(limit):
    return max(SCHNELL_MIN, int(round(SCHNELL_ANTEIL * (limit or 0))))


def tagsueber(zeiten):
    """Maske: Werktag (Mo-Fr) und STUNDEN[0] <= Stunde < STUNDEN[1]."""
    return np.array([z.weekday() < 5 and STUNDEN[0] <= z.hour < STUNDEN[1] for z in zeiten], dtype=bool)


def _sekunden(zeiten):
    return np.array([z.timestamp() if hasattr(z, "timestamp") else float(z) for z in zeiten], dtype=float)


def paare_im_fenster(a, b, lo, hi):
    """Je Element von a: Anzahl der b mit lo <= |b - a| < hi (b sortiert), beide Seiten."""
    rechts = np.searchsorted(b, a + hi, "left") - np.searchsorted(b, a + lo, "left")
    links = np.searchsorted(b, a - lo, "right") - np.searchsorted(b, a - hi, "right")
    return rechts + links


def takt(t, klassen=5, bis=TAKT_BIS):
    """Autokorrelation der Zeiten t (Sekunden, sortiert): Paare je Klasse von 10 bis bis s relativ zum Mittel; dazu Umlauf und Kontrast."""
    kanten = np.arange(10, bis + 1, klassen)
    n = np.array([(np.searchsorted(t, t + kanten[i + 1], "left") - np.searchsorted(t, t + kanten[i], "left")).sum()
                  for i in range(len(kanten) - 1)], dtype=float)
    if n.mean() < MIN_PAARE:  # zu wenig schneller Verkehr: die Senke wäre leer, der Kontrast unbestimmt
        return None
    prof = n / n.mean()
    mitte = kanten[:-1] + klassen / 2
    im = (mitte >= UMLAUF[0]) & (mitte <= UMLAUF[1])
    j = int(np.argmax(np.where(im, prof, -1)))
    umlauf = float(mitte[j])
    senke = (mitte >= umlauf / 2 - 15) & (mitte <= umlauf / 2 + 15)
    kontrast = float(prof[j] / max(prof[senke].min(), 1e-9)) if senke.any() else None
    return {"profil": [round(float(x), 2) for x in prof], "umlauf_s": umlauf, "kontrast": round(kontrast, 2) if kontrast else None}


def naehe(a, b, tage_a):
    """Verhältnis der Dichte von b nahe an a (NAH) zu weiter weg (FERN), je Sekunde; mit Standardfehler über Tage (tage_a: Tag je a)."""
    n = paare_im_fenster(a, b, *NAH) / (2.0 * (NAH[1] - NAH[0]))
    f = paare_im_fenster(a, b, *FERN) / (2.0 * (FERN[1] - FERN[0]))
    if f.sum() <= 0:
        return None, None
    r = float(n.sum() / f.sum())
    tage = sorted(set(tage_a))
    if len(tage) < 3:
        return r, None
    idx = {d: i for i, d in enumerate(tage)}
    k = np.array([idx[d] for d in tage_a])
    N, F = np.bincount(k, n, len(tage)), np.bincount(k, f, len(tage))
    # Delta-Methode für ein Verhältnis von Summen über unabhängige Tage
    se = math.sqrt(float(((N - r * F) ** 2).sum())) / float(F.sum())
    return r, se


def auswerten(spuren, limit, vmax=60):
    """spuren: {"kommend": [(Ortszeit, v)], "gehend": [...]} eines Abschnitts. Ergebnis je Richtung: Anzahl, Takt, Bänder."""
    ab = schnell_ab(limit)
    d = {}
    for r, fz in spuren.items():
        if not fz:
            continue
        fz = sorted(fz)
        z = [x[0] for x in fz]
        m = tagsueber(z)
        t = _sekunden(z)[m]
        v = np.array([x[1] for x in fz])[m]
        tag = np.array([x.date().toordinal() for x, ok in zip(z, m) if ok])
        d[r] = (t, v, tag)
    erg = {"schnell_ab_kmh": ab}
    for r, (t, v, tag) in d.items():
        s = t[v >= ab]
        e = {"werte": int(len(t)), "schnell": int(len(s))}
        if len(s) >= MIN_SCHNELL:
            e["takt"] = takt(s)
        andere = {o: d[o][0][d[o][1] >= ab] for o in d if o != r}
        baender = []
        for lo in range(0, vmax, BAND):
            sel = (v >= lo) & (v < lo + BAND)
            if sel.sum() < MIN_BAND:
                continue
            b = {"von_kmh": lo, "bis_kmh": lo + BAND, "werte": int(sel.sum())}
            if len(s) >= MIN_SCHNELL:
                b["gleich"], b["gleich_se"] = _runden(naehe(t[sel], s, tag[sel]))
            for o, so in andere.items():
                if len(so) >= MIN_SCHNELL:
                    b["andere"], b["andere_se"] = _runden(naehe(t[sel], so, tag[sel]))
            baender.append(b)
        e["baender"] = baender
        erg[r] = e
    return erg


def _runden(x):
    return tuple(None if y is None else round(y, 3) for y in x)


def kurz(erg):
    """Eine Zeile je Richtung: Takt und die Bänder unter dem schnellen Verkehr."""
    out = []
    for r in ("kommend", "gehend"):
        e = erg.get(r)
        if not e:
            continue
        tk = e.get("takt")
        s = "%-7s %6d Werte  Takt %s" % (r, e["werte"], "%3.0f s x%.2f" % (tk["umlauf_s"], tk["kontrast"]) if tk and tk["kontrast"] else "  –     ")
        s += "  " + " ".join("%d-%d:%s/%s" % (b["von_kmh"], b["bis_kmh"] - 1, _f(b.get("gleich")), _f(b.get("andere")))
                             for b in e["baender"] if b["bis_kmh"] <= erg["schnell_ab_kmh"])
        out.append(s)
    return out


def _f(x):
    return "–" if x is None else "%.2f" % x


# ------------------------------------------------------------------ Fahrzeuge je Abschnitt (wie die Pipeline)

def stroeme(auswertung, wurzel, bew):
    """{Gerät: ({"kommend": [(Ortszeit, v)], "gehend": [...]})} mit den Uhren der Pipeline (bewegungen.strom, rekonstruierte Uhren)."""
    import bewegungen
    import uhr_belege
    gehend = {}
    gelesen = {(rel, f): (veh, segs) for rel, f, segs, veh, _hb in uhr_belege.sammle(wurzel, gehend)}
    entscheidungen = {(e["rel"], e["datei"], e["abschnitt"]): (dt.timedelta(seconds=e["delta_s"]), e["stufe"])
                      for g in bew["geraete"] for e in g.get("rekonstruktion") or () if e.get("stufe") in bewegungen.REKONSTRUIERT}
    jetzt = dt.datetime.now()
    out = {}
    for g, dateien in bewegungen._dateien_je_geraet(auswertung).items():
        s, _, _ = bewegungen.strom(dateien, gelesen, entscheidungen, jetzt)
        r, _ = bewegungen.strom_gehend(dateien, gelesen, gehend, entscheidungen, jetzt)
        out[g] = {"kommend": [(t, v) for t, v, _i in s], "gehend": [(t, v) for t, v, _i in r]}
    return out


def ausschnitt(fz, von, bis):
    """Fahrzeuge [(t, v)] (sortiert) mit von <= t <= bis."""
    import bisect
    i = bisect.bisect_left(fz, (von, -1))
    j = bisect.bisect_right(fz, (bis, 10 ** 6))
    return fz[i:j]


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--auswertung", required=True)
    ap.add_argument("--metadaten", default=os.path.join(HIER, "belege", "metadaten.json"))
    ap.add_argument("--daten", default=HIER)
    ap.add_argument("--cache")
    ap.add_argument("--json")
    ap.add_argument("--nur", help="nur eigene Auswertungen, deren ID dies enthält")
    a = ap.parse_args()
    import bewegungen
    import einsaetze
    with open(a.auswertung, encoding="utf-8") as fh:
        auswertung = json.load(fh)
    with open(a.metadaten, encoding="utf-8") as fh:
        metadaten = json.load(fh)
    bew, _ = bewegungen.berechnen(auswertung, a.daten, a.cache)
    B = os.path.join(HIER, "belege")
    pdf = einsaetze.pdf_laden(os.path.join(B, "auswertungen-pdf.json"))
    out, _teile, _m = einsaetze.bilden(auswertung, metadaten, bew, a.daten, einsaetze.ereignisse_laden(os.path.join(B, "ereignisse.json")),
                                       einsaetze.verwaltung_laden(os.path.join(B, "brueche-verwaltung.json")),
                                       einsaetze.zeitraeume_laden(os.path.join(B, "korrekturen.json"), pdf), pdf)
    fz = stroeme(auswertung, a.daten, bew)
    erg = collections.OrderedDict()
    for e in out["einsaetze"]:
        if a.nur and a.nur not in e["id"]:
            continue
        g = fz.get(e["geraet"])
        if not g:
            continue
        for ab in e["abschnitte"]:
            von, bis = dt.datetime.fromisoformat(ab["von"]), dt.datetime.fromisoformat(ab["bis"])
            spuren = {r: ausschnitt(g[r], von, bis) for r in ("kommend", "gehend")}
            if not spuren["kommend"]:
                continue
            x = auswerten(spuren, e["limit"])
            schl = "%s|%d" % (e["id"], ab["nr"])
            erg[schl] = x
            print(schl)
            for zeile in kurz(x):
                print("   " + zeile)
    if a.json:
        with open(a.json, "w", encoding="utf-8", newline="\n") as fh:
            json.dump(erg, fh, ensure_ascii=False, indent=1)


if __name__ == "__main__":
    main()
