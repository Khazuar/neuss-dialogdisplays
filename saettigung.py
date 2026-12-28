#!/usr/bin/env python3
# SPDX-License-Identifier: MIT
# Copyright (c) 2026 Fabian Grewing
"""Sättigung des Geräts: Wie viele Fahrzeuge fehlen bei dichtem Verkehr? (docs/totzeit.md, „Sättigung“)

Nach jeder Messung nimmt ein Gerät einige Sekunden lang keine oder nur wenige neue Fahrzeuge derselben Richtung auf. Die Blindzeit T misst, wie lange das
wirkt: Wie oft folgt s Sekunden nach einer Messung die nächste, geteilt durch die Häufigkeit nach einer bis zwei Minuten (g(s))? Ohne Blindzeit wäre
g(s) bei freiem Verkehr etwa 1. T ist die Summe der Lücke 1 - g(s), bis g(s) wieder etwa 1 erreicht. Dichter folgende Gruppen (g > 1) verkleinern T nicht.

Bei c Messungen je Stunde ist das Gerät den Anteil c * T / 3600 der Zeit blind. Kommen die Fahrzeuge unabhängig davon an, fehlt genau dieser Anteil.
Fahren sie in Kolonnen, fehlen eher mehr.

Je eigener Auswertung und Richtung (getrennt, die Richtungen sperren einander nicht), nur aus vollständig aufgezeichneten Stunden ohne Regen. Aufgerufen
von ampelphasen.py, das die einzelnen Fahrzeuge ohnehin liest; Ergebnis: saettigung.json neben der auswertung.json und saettigung.csv unter /daten/.
"""
import collections
import datetime as dt
import json
import os

try:
    import numpy as np
except ImportError:  # ohne numpy keine Schätzung und kein Hinweis
    np = None

FERN = (60, 120)  # Abstände (s), deren Häufigkeit als ungestört gilt
BIS = 20  # so weit (s) reicht die Suche nach der Lücke
WIEDER = 0.95  # ab hier (Mittel zweier Sekunden) gilt das Gerät als wieder aufnahmebereit
MIN_PAARE = 20  # so viele Paare je Sekunde Abstand braucht der Vergleich mindestens
MIN_TAGE = 5  # so viele Werktage muss eine Stunde aufgezeichnet sein, um Spitzenstunde zu sein
MAX_BLIND = 0.9  # Rechengrenze
SCHWELLE = 25  # % fehlender Fahrzeuge in der Spitzenstunde (gerundet): ab hier steht der Hinweis auf der Seite
TITEL = "Viele Fahrzeuge vermutlich nicht erfasst"
DOKU = "https://github.com/Khazuar/neuss-dialogdisplays/blob/main/docs/totzeit.md#sättigung"
SPALTEN = ("blindzeit_s", "verpasst_prozent", "spitzenstunde", "messungen_spitzenstunde", "verpasst_spitzenstunde_prozent", "stunden")


# ------------------------------------------------------------------ Schätzung

def abstaende(t, zaehlt=None):
    """Zahl der Paare von Messungen je Abstand (0 bis FERN[1] Sekunden), nicht nur aufeinanderfolgender. t: sortierte Sekunden; zaehlt: welche Messungen
    als erste eines Paares zählen."""
    h = np.zeros(FERN[1] + 1)
    for k in range(1, len(t)):
        d = t[k:] - t[:-k]
        nah = d <= FERN[1]
        if not nah.any():
            break
        h += np.bincount(d[nah if zaehlt is None else nah & zaehlt[:-k]], minlength=len(h))
    return h


def blindzeit(t, zaehlt=None):
    """Wirksame Blindzeit in Sekunden nach einer Messung; None bei zu wenigen Messungen."""
    h = abstaende(t, zaehlt)
    fern = h[FERN[0]:].mean()
    if fern < MIN_PAARE:
        return None
    g = h / fern
    T = 0.5 * max(0.0, 1 - g[0])  # gleiche Sekunde: nur die spätere Hälfte
    for s in range(1, BIS + 1):
        T += max(0.0, 1 - g[s])
        if (g[s] + g[s + 1]) / 2 >= WIEDER:  # zwei Sekunden: manche Uhren zählen vor allem gerade
            break
    return T


def verpasst(messungen, T):
    """Geschätzter Anteil (%) der fehlenden an allen Fahrzeugen in Stunden mit so vielen Messungen."""
    c = np.asarray(messungen, dtype=float)
    return 100 * (1 - c.sum() / (c / (1 - np.minimum(c * T / 3600, MAX_BLIND))).sum())


def richtung(t, stunden, werktag):
    """Kennzahlen (SPALTEN) einer Richtung oder None. t: sortierte Sekunden (ganzzahlig, Ortszeit); stunden: Stunden seit 1970 (t // 3600), die zählen;
    werktag: Funktion (Tage seit 1970) -> bool."""
    std = t // 3600
    zaehlt = np.isin(std, np.fromiter(stunden, dtype=np.int64, count=len(stunden)))
    if not zaehlt.any():
        return None
    T = blindzeit(t, zaehlt)
    if T is None:
        return None
    u, c = np.unique(std[zaehlt], return_counts=True)
    je = collections.defaultdict(list)
    for h, n in zip(u, c):
        if werktag(int(h) // 24):
            je[int(h) % 24].append(int(n))
    je = {h: n for h, n in je.items() if len(n) >= MIN_TAGE}
    if not je:
        return None
    spitze = max(je, key=lambda h: (sum(je[h]) / len(je[h]), -h))
    return {"blindzeit_s": round(float(T), 1), "verpasst_prozent": round(float(verpasst(c, T)), 1), "spitzenstunde": spitze,
            "messungen_spitzenstunde": round(sum(je[spitze]) / len(je[spitze]), 1),
            "verpasst_spitzenstunde_prozent": round(float(verpasst(je[spitze], T)), 1), "stunden": len(u)}


NULL = dt.datetime(1970, 1, 1)


def _werktag(tag):
    import kalender
    d = (NULL + dt.timedelta(days=tag)).date()
    return d.weekday() < 5 and not kalender.feiertag(d)


def rechnen(einsaetze, stroeme, aggregate, null=NULL):
    """{eigen_id: {"kommend": {...}, "gehend": {...}}}. stroeme: tools/verhalten/ampeltakt.geraete_stroeme (Sekunden seit null, Ortszeit); aggregate:
    {Richtung: {eigen_id: Zeilen}} aus einsaetze.py. Stunden zählen, wenn sie vollständig aufgezeichnet und in allen sechs 10-Minuten-Fenstern trocken sind."""
    import dsd2csv
    versatz = int((null - NULL).total_seconds())
    out = {}
    for e in einsaetze:
        if e["geraet"] not in stroeme:
            continue
        arr = stroeme[e["geraet"]][0]
        von, bis = ((dt.datetime.fromisoformat(e[k]) - null).total_seconds() for k in ("von_zeit", "bis_zeit"))
        im = arr[(arr[:, 0] >= von) & (arr[:, 0] <= bis)]
        for name, kennung in (("kommend", 1), ("gehend", 0)):
            stunden = set()
            for z in aggregate[name].get(e["id"]) or ():
                maske = z[7] if len(z) > 7 and z[7] is not None else dsd2csv.maske_aus_klasse(z[5])
                if z[4] and maske == dsd2csv.rauschen.ALLE_FENSTER:
                    stunden.add((dt.date.fromisoformat(z[0]) - NULL.date()).days * 24 + z[1])
            t = np.sort(im[im[:, 3] == kennung, 0].astype(np.int64)) + versatz
            x = richtung(t, stunden, _werktag) if len(t) and stunden else None
            if x:
                out.setdefault(e["id"], {})[name] = x
    return out


def schreiben(pfad, erg):
    with open(pfad, "w", encoding="utf-8", newline="\n") as fh:
        json.dump({"schwelle_prozent": SCHWELLE, "auswertungen": erg}, fh, ensure_ascii=False, sort_keys=True, separators=(",", ":"))


def lesen(pfad):
    """{eigen_id: {Richtung: Kennzahlen}}; {} ohne Datei."""
    if not pfad or not os.path.exists(pfad):
        return {}
    with open(pfad, encoding="utf-8") as fh:
        return json.load(fh)["auswertungen"]


# ------------------------------------------------------------------ Texte

def gesaettigt(x):
    return bool(x) and round(x["verpasst_spitzenstunde_prozent"]) >= SCHWELLE


def _mindestens(p):
    """Auf 5 % gerundet, genauer ist die Schätzung nicht. In Kolonnen fehlt mehr, darum „mindestens“ (docs/totzeit.md, Probe auf echtem Verkehr)."""
    return f"mindestens etwa {int(5 * round(p / 5.0)) or max(1, round(p))} %"


def text(x):
    """Was die Schätzung sagt, in Sätzen für die Seite (Hinweis und Datenqualität)."""
    return (f'Nach jeder Messung nimmt das Gerät einige Sekunden lang kaum neue Fahrzeuge auf, hier wirkt das wie eine Pause von etwa {max(1, round(x["blindzeit_s"]))} Sekunden. '
            f'In der verkehrsreichsten Stunde (werktags {x["spitzenstunde"]} bis {x["spitzenstunde"] + 1} Uhr, im Mittel {round(x["messungen_spitzenstunde"])} Messungen) fehlen nach '
            f'unserer Schätzung {_mindestens(x["verpasst_spitzenstunde_prozent"])} der Fahrzeuge, im Ganzen {_mindestens(x["verpasst_prozent"])}.')


FOLGE = ("Es fuhren also vermutlich mehr Fahrzeuge, auch mehr zu schnelle, als hier stehen. Wo viele fehlten, lag die V85 in unseren Versuchen "
         "um etwa 1 km/h zu hoch und die Einhaltung um bis zu 5 Prozentpunkte zu niedrig.")
