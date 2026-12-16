# SPDX-License-Identifier: MIT
"""Gesamtstrom je Geraet, Bewegungen (Umhaengen, Inbetriebnahme) und Aufenthalte (docs/auswertungen.md).

Gesamtstrom: Je Geraet werden alle Dateien zu einem Strom von Einzelfahrzeugen in Ortszeit zusammengesetzt. Dateigrenzen spielen keine Rolle:
Oft wurde an einem Tag ausgelesen (neue Datei) und an einem anderen umgehaengt. Verwendet werden
  - Uhr-Segmente mit gueltiger Uhr (dsd2csv.bewerte_segmente) mit mindestens MIN_GUELTIG Fahrzeugen und Zeiten zwischen FRUEHESTENS und
    heute (kleinere "gueltige" Segmente sind meist Uhr-Muell);
  - Segmente mit zurueckgesetzter Uhr, deren Lage uhr_rekonstruktion.py belegt oder wahrscheinlich macht.
Doppelte Fahrzeuge (gleiche Zeit und Geschwindigkeit aus ueberlappenden Dateien) zaehlen einmal.

Bewegung: eine Unterbrechung mit minutengenauem Beginn und Ende, nach der sich der Verkehr aendert. Kandidaten:
  Pause   keine Fahrzeuge ueber mindestens PAUSE_H Stunden, davon mindestens eine Stunde im FENSTER eines Werktags (oder laenger als
          PAUSE_LANG_H; nachts ist an ruhigen Strassen oft stundenlang nichts los)
  Luecke  an einem Werktag die laengste Luecke im FENSTER, laenger als an jedem anderen Werktag im Umkreis von UMKREIS_TAGE Tagen und
          mindestens MIN_LUECKE_H; oder eine Luecke ab MIN_STELLE_MIN Minuten im FENSTER eines Werktags, in der nach dem Verkehr der
          Stunde davor oder danach (UMGEBUNG) mindestens E_MIN Fahrzeuge zu erwarten waren (beim Wechsel von einer lauten an eine ruhige
          Strasse sind die natuerlichen Luecken am neuen Ort laenger als die Transportluecke)
Kandidaten weniger als ZUSAMMEN_TAGE auseinander ohne Verkehr dazwischen (hoechstens ZUSAMMEN_MAX_FZ Fahrzeuge) sind ein Umbau.
Aenderung ueber den Kandidaten: bis zu TAGE_VERGLEICH Werktage davor gegen danach (FENSTER, gleicher Ferienstatus, hoechstens SUCHE_TAGE
weit, nicht ueber andere Montagen hinweg): Tempoverteilung (TVD ab KMIN km/h) und Verkehrsmenge (|ln| des Verhaeltnisses der Fahrzeuge je Stunde). z = robuster z-Wert (Median, MAD) gegen dieselben Groessen an den
Tagesgrenzen im Umkreis von NULL_TAGE Tagen (ohne die Naehe von Kandidaten), der groessere von beiden.

Einstufung:
  umhaengen                   Luecke oder Pause bis PAUSE_LANG_H mit z >= Z_STARK, oder z >= Z_SICHER an einem Aktionstag (+-1 Tag)
  inbetriebnahme              Pause ueber PAUSE_LANG_H mit z >= Z_MOEGLICH; montiert spaetestens beim ersten Fahrzeug danach
  inbetriebnahme_ungeprueft   Pause ueber PAUSE_LANG_H ohne Vergleich (zu wenig Werktage davor oder danach)
  aktionstag                  an einem Aktionstag (Werktag mit einem Umhaengen oder einer Inbetriebnahme mit z >= Z_STARK an einem anderen
                              Geraet) aendert sich der Verkehr ueber den Tag (z >= Z_MOEGLICH), mit einer Luecke ab MIN_STELLE_MIN Minuten
  eingriff                    Luecke am Tag mit Aenderung, aber ohne stimmige Tagesprobe (Wartung, Neuausrichtung?); trennt nichts
Foto-Beleg (belege/fotos.json): Ein Foto der Verwaltung belegt, dass das Geraet zur Aufnahmezeit an einem Standort hing und lief. Eine Luecke
(oder Pause) am selben Tag, die hoechstens FOTO_NACH_MIN Minuten nach der Aufnahme und hoechstens FOTO_VOR_H Stunden davor endet und nach der
sich der Verkehr aendert (z >= Z_MOEGLICH), ist dann ein Umhaengen (Pause ueber PAUSE_LANG_H: Inbetriebnahme), auch ohne stimmige
Tagesprobe und ohne Aktionstag; die Bruchsuche mit ihrer Ausnahme der Ferientage kommt erst danach. Ein Beweis geht der Erkennung vor.
  pause_gleicher_ort, moeglich, besuch, wochenmuster, unklar: trennen nichts
Tagesprobe (fuer umhaengen und aktionstag am selben Tag): Wechselpunkt im Tag aus Tempoverteilung und Verkehrsmenge (Poisson mit dem
Tagesgang der Tage davor und danach), PERMUTATIONEN Vertauschungen, p <= P_TAG, Richtung passend, hoechstens NAEHE_MIN Minuten neben der Luecke.

Bewegungen (umhaengen, inbetriebnahme, inbetriebnahme_ungeprueft, aktionstag) trennen Aufenthalte. Je Aufenthalt: Brueche (bruch.erkenne,
wie je Messung), Teile zwischen den Bruechen mit Merkmalen fuer die Zuordnung (einsaetze.py), Stunden (Format des Rohaggregats) und die
Tage je Datei.
Verfeinerung der Brueche: Die Bruchsuche liefert nur den Tag und braucht auf jeder Seite bruch.MIN_ABSCHNITT_TAGE volle Tage; ein Wechsel
in den ersten Tagen eines Aufenthalts landet deshalb einige Tage zu spaet. Der Zeitpunkt wird je Fahrzeug gesucht, zwischen VERFEINERN_VOR
Tagen vor und VERFEINERN_NACH Tagen nach dem Bruchtag: Wechselpunkt der Log-Likelihood aus Tempoverteilung und Verkehrsmenge (Poisson mit
dem Tagesgang je Werktag, Samstag, Sonntag) der Seiten davor und danach; die Seiten werden einmal mit dem neuen Zeitpunkt neu geschaetzt.
Die Teile werden am verfeinerten Zeitpunkt getrennt. Ist die Bruchsuche nicht moeglich (zu wenige vollstaendig aufgezeichnete Tage) oder sieht
sie den Verkehr am Tag nicht (weniger als MIN_TAGSUEBER der Werktagsstunden von 9 bis 17 Uhr mit Fahrzeugen, etwa weil ein Geraet tagsueber
nichts zaehlt, die Uhr aber weiterlaeuft), trennen die Dateigrenzen den Aufenthalt in Teile ("dateigrenze", ungeprueft): Dann ist die Angabe
der Verwaltung der einzige Hinweis.

Zweite Spur: Hat ein Geraet auch den Gegenverkehr aufgezeichnet (dsd2csv.gehend_einordnen), bekommt der Gesamtstrom eine zweite
Spur aus denselben Uhr-Segmenten (mit derselben Rekonstruktion), aber mit eigenen Spannen (die Gegenrichtung laesst sich ein- und
ausschalten). Erkannt wird nur in Richtung kommend; die Grenzen (Bewegungen, Brueche, Teile) gelten fuer beide. Je Aufenthalt stehen die
Stunden der Richtung gehend unter "gehend", je Bewegung die Zahl ihrer Fahrzeuge in der Luecke (gehend_in_luecke).

Ablauf: erster Lauf nur mit gueltigen Uhren -> Montagetage -> Uhr-Rekonstruktion -> zweiter Lauf mit den rekonstruierten Segmenten.
Reines Python. Aufruf ueber einsaetze.py."""
import bisect
import collections
import datetime as dt
import functools
import hashlib
import json
import math
import os
import random

import bruch
import dsd2csv
import kalender
import seiten_bauen
import uhr_belege
import uhr_rekonstruktion
import zwischenspeicher

HIER = os.path.dirname(os.path.abspath(__file__))
MIN_GUELTIG = 200
FRUEHESTENS = dt.datetime(2019, 1, 1)  # aeltere oder kuenftige "gueltige" Zeiten sind Uhr-Muell
REKONSTRUIERT = ("belegt", "wahrscheinlich")
PAUSE_H, PAUSE_LANG_H = 3.0, 48.0
FENSTER = (7, 19)
UMKREIS_TAGE = 21
MIN_LUECKE_H = 0.25
TAGE_VERGLEICH = 7
Z_SICHER, Z_MOEGLICH, Z_STARK = 4.0, 2.5, 8.0
PERMUTATIONEN, P_TAG, NAEHE_MIN = 300, 0.01, 30
# die Luecke endet hoechstens so lange vor / so viele Minuten nach der Aufnahme des Fotos; die Uhrzeit auf dem Foto ist ein Richtwert
# (Beschriftung von Hand, am 13.08.2026 auf volle Stunden gerundet), darum eine halbe Stunde Spielraum
FOTO_VOR_H, FOTO_NACH_MIN = 6, 30
TRENNEN = ("umhaengen", "inbetriebnahme", "inbetriebnahme_ungeprueft", "aktionstag")
ZUSAMMEN_TAGE, ZUSAMMEN_MAX_FZ = 2, 50
SUCHE_TAGE = 21
MIN_STELLE_MIN = 10
E_MIN, UMGEBUNG = 20.0, dt.timedelta(hours=1)
VERFEINERN_VOR, VERFEINERN_NACH = bruch.MIN_ABSCHNITT_TAGE + 2, 2
MIN_TAGSUEBER = 0.5
NULL_TAGE, NULL_MIN, NULL_ABSTAND = 45, 15, 10
KMIN, KBIN, KMAX = 15, 2, 80
TAG = dt.timedelta(days=1)
STUNDE = dt.timedelta(hours=1)
CODE_DATEIEN = ("bewegungen.py", "uhr_rekonstruktion.py", "dsd2csv.py", "bruch.py", "kalender.py", "uhr_belege.py", "rauschen.py")


@functools.lru_cache(maxsize=None)
def werktag(tag):
    return tag.weekday() < 5 and not kalender.feiertag(tag)


@functools.lru_cache(maxsize=None)
def ferien(tag):
    return kalender.besonderer_tag(tag) == "ferien"


# ------------------------------------------------------------------ Gesamtstrom

def fahrzeuge_der_datei(rel, datei, veh, segs, entscheidungen, jetzt):
    """(Fahrzeuge [(Ortszeit, v)], Spannen [(von, bis)], rekonstruierte Spannen [(von, bis, Stufe)]) einer Datei."""
    out, spannen, rekon = [], [], []
    for nr, s in enumerate(segs):
        if not s["idx"]:
            continue
        if s.get("bewertung") == "gueltig" and len(s["idx"]) >= MIN_GUELTIG:
            teil = [(t, veh[i][1]) for t, i in zip(s["ortszeit"], s["idx"]) if FRUEHESTENS <= t <= jetzt]
        elif s.get("bewertung") == "werksdatum" and (rel, datei, nr) in entscheidungen:
            delta, stufe = entscheidungen[(rel, datei, nr)]
            teil = [(uhr_rekonstruktion.lokal(veh[i][0] + delta), veh[i][1]) for i in s["idx"]]
            rekon.append((min(t for t, _ in teil), max(t for t, _ in teil), stufe))
        else:
            continue
        if teil:
            out += teil
            spannen.append((min(t for t, _ in teil), max(t for t, _ in teil)))
    return out, spannen, rekon


def gehend_der_datei(rel, datei, segs, gehend, entscheidungen, jetzt):
    """(Fahrzeuge der Richtung gehend [(Ortszeit, v)], Spannen [(von, bis)]) einer Datei: dieselben Uhr-Segmente wie fahrzeuge_der_datei (gueltig
    mit genug Fahrzeugen der Richtung kommend oder rekonstruiert), die Fahrzeuge ueber dsd2csv.gehend_einordnen. Die Spannen kommen aus den
    Fahrzeugen der Richtung gehend selbst (dsd2csv.spannen_aus_zeiten): Die Gegenrichtung laesst sich ein- und ausschalten."""
    out, spannen = [], []
    for nr, s in enumerate(segs):
        if not s["idx"] or not s.get("g_idx"):
            continue
        if s.get("bewertung") == "gueltig" and len(s["idx"]) >= MIN_GUELTIG:
            teil = [(t, gehend[j][1]) for t, j in zip(s["g_ortszeit"], s["g_idx"]) if FRUEHESTENS <= t <= jetzt]
        elif s.get("bewertung") == "werksdatum" and (rel, datei, nr) in entscheidungen:
            delta, _stufe = entscheidungen[(rel, datei, nr)]
            teil = [(uhr_rekonstruktion.lokal(gehend[j][0] + delta), gehend[j][1]) for j in s["g_idx"]]
        else:
            continue
        out += teil
        spannen += dsd2csv.spannen_aus_zeiten(sorted(t for t, _ in teil))
    return out, spannen


def strom_gehend(dateien, gelesen, gehend, entscheidungen, jetzt):
    """Zweite Spur des Gesamtstroms: die Richtung gehend ([(Ortszeit, v, Datei-Index)] sortiert, doppelte nur einmal; Spannen [(von, bis)])."""
    alle, spannen = [], []
    for i, m in enumerate(dateien):
        k = (m["rel"], m["datei"])
        if k not in gelesen or not gehend.get(k):
            continue
        fz, sp = gehend_der_datei(m["rel"], m["datei"], gelesen[k][1], gehend[k], entscheidungen, jetzt)
        alle += [(t, v, i) for t, v in fz]
        spannen += sp
    alle.sort()
    out = []
    for x in alle:
        if out and out[-1][0] == x[0] and out[-1][1] == x[1]:
            continue
        out.append(x)
    return out, sorted(spannen)


def strom(dateien, gelesen, entscheidungen, jetzt):
    """Gesamtstrom eines Geraets: ([(Ortszeit, v, Datei-Index)] sortiert, doppelte nur einmal; Spannen [(von, bis)]; rekonstruierte Spannen
    [(von, bis, Stufe, Datei-Index)])."""
    alle, spannen, rekon = [], [], []
    for i, m in enumerate(dateien):
        if (m["rel"], m["datei"]) not in gelesen:
            continue
        veh, segs = gelesen[(m["rel"], m["datei"])]
        fz, sp, rk = fahrzeuge_der_datei(m["rel"], m["datei"], veh, segs, entscheidungen, jetzt)
        alle += [(t, v, i) for t, v in fz]
        spannen += sp
        rekon += [(a, b, st, i) for a, b, st in rk]
    alle.sort()
    out = []
    for x in alle:
        if out and out[-1][0] == x[0] and out[-1][1] == x[1]:
            continue
        out.append(x)
    return out, sorted(spannen), rekon


# ------------------------------------------------------------------ Kandidaten und Aenderung

def _beschnitten(a, b, tag):
    """Laenge (h) des Teils der Luecke (a, b), der im FENSTER des Tages liegt."""
    fa, fb = dt.datetime.combine(tag, dt.time(FENSTER[0])), dt.datetime.combine(tag, dt.time(FENSTER[1]))
    return max(0.0, (min(b, fb) - max(a, fa)).total_seconds() / 3600)


def kandidaten(s):
    """Pausen und ungewoehnliche Werktags-Luecken: [dict(art, von, bis, stunden, ...)]."""
    zeiten = [x[0] for x in s]
    pausen, je_tag = [], {}
    for a, b in zip(zeiten, zeiten[1:]):
        h = (b - a).total_seconds() / 3600
        if h >= PAUSE_H:
            tags = sum(_beschnitten(a, b, a.date() + i * TAG) for i in range((b.date() - a.date()).days + 1) if werktag(a.date() + i * TAG))
            if tags >= 1.0 or h > PAUSE_LANG_H:
                pausen.append({"art": "pause", "von": a, "bis": b, "stunden": round(h, 1)})
        tag = a.date()
        if tag == b.date() and h <= je_tag.get(tag, (0,))[0]:
            continue  # der Teil im FENSTER ist nicht laenger als die ganze Luecke: kein neues Maximum des Tages
        while tag <= b.date():
            if werktag(tag):
                lb = _beschnitten(a, b, tag)
                if lb > je_tag.get(tag, (0,))[0]:
                    je_tag[tag] = (lb, a, b)
            tag += TAG
    tage = sorted(je_tag)
    out = list(pausen)
    pausen_tage = {p["von"].date() for p in pausen} | {p["bis"].date() for p in pausen}
    for tag in tage:
        lb, a, b = je_tag[tag]
        if lb < MIN_LUECKE_H or (b - a).total_seconds() / 3600 >= PAUSE_H:
            continue
        umkreis = [je_tag[t][0] for t in tage[bisect.bisect_left(tage, tag - UMKREIS_TAGE * TAG):bisect.bisect_right(tage, tag + UMKREIS_TAGE * TAG)]
                   if t != tag and t not in pausen_tage]
        if umkreis and lb > max(umkreis):
            out.append({"art": "luecke", "von": a, "bis": b, "stunden": round((b - a).total_seconds() / 3600, 2),
                        "vorsprung_h": round(lb - max(umkreis), 2)})
    # Luecken, in denen nach dem Verkehr davor oder danach viele Fahrzeuge zu erwarten waren
    schon = {(k["von"], k["bis"]) for k in out}
    for a, b in zip(zeiten, zeiten[1:]):
        if (a, b) in schon or not MIN_STELLE_MIN * 60 <= (b - a).total_seconds() < PAUSE_H * 3600:
            continue
        if not werktag(a.date()) or _beschnitten(a, b, a.date()) * 60 < MIN_STELLE_MIN:
            continue
        e = erwartet(zeiten, a, b)
        if e >= E_MIN:
            out.append({"art": "luecke", "von": a, "bis": b, "stunden": round((b - a).total_seconds() / 3600, 2), "erwartet": round(e)})
    return sorted(out, key=lambda k: k["von"])


def erwartet(zeiten, a, b):
    """Zahl der Fahrzeuge, die in der Luecke (a, b) zu erwarten waren: Fahrzeuge in der Stunde davor bzw. danach (der groessere Wert) mal
    Laenge der Luecke. Beim Umhaengen von einer lauten an eine ruhige Strasse ist die Stunde davor laut; eine natuerliche Luecke an einer
    ruhigen Strasse hat auf beiden Seiten wenig Verkehr."""
    vor = bisect.bisect_left(zeiten, a) - bisect.bisect_left(zeiten, a - UMGEBUNG)
    nach = bisect.bisect_right(zeiten, b + UMGEBUNG) - bisect.bisect_right(zeiten, b)
    return max(vor, nach) * (b - a).total_seconds() / UMGEBUNG.total_seconds()


def zusammenfassen(kand, zeiten):
    """Kandidaten, die weniger als ZUSAMMEN_TAGE auseinander liegen und zwischen denen hoechstens ZUSAMMEN_MAX_FZ Fahrzeuge liegen, sind ein
    Umbau (z.B. abends abgebaut, morgens aufgehaengt, dazwischen Eintraege der Arbeiter). Liegt dazwischen Verkehr, bleiben sie getrennt."""
    out = []
    for k in kand:
        zwischen = bisect.bisect_left(zeiten, k["von"]) - bisect.bisect_right(zeiten, out[-1]["bis"]) if out else 0
        if out and (k["von"] - out[-1]["bis"]).total_seconds() < ZUSAMMEN_TAGE * 86400 and zwischen <= ZUSAMMEN_MAX_FZ:
            v = out[-1]
            out[-1] = dict(v, bis=max(v["bis"], k["bis"]), art="pause" if "pause" in (v["art"], k["art"]) else "luecke",
                           stunden=round((max(v["bis"], k["bis"]) - v["von"]).total_seconds() / 3600, 1), teile=v.get("teile", 1) + 1)
        else:
            out.append(k)
    return out


def tagesaggregate(s):
    """{Werktag: (Histogramm ab KMIN, Fahrzeuge, Stunden mit Fahrzeugen)} fuer FENSTER."""
    out = {}
    for t, v, _i in s:
        if not (FENSTER[0] <= t.hour < FENSTER[1]) or not werktag(t.date()):
            continue
        h, n, std = out.setdefault(t.date(), (collections.Counter(), [0], set()))
        n[0] += 1
        std.add(t.hour)
        if v >= KMIN:
            h[min(v, KMAX) // KBIN] += 1
    return {d: (h, n[0], len(std)) for d, (h, n, std) in out.items()}


def _tage(agg, start, schritt, status, stopp=None):
    """Bis zu TAGE_VERGLEICH Werktage ab start in Richtung schritt (+-1 Tag) mit Ferienstatus status, hoechstens SUCHE_TAGE weit und nicht
    bis zum Tag stopp (dort wurde das Geraet umgehaengt)."""
    out, d = [], start
    for _ in range(SUCHE_TAGE):
        if stopp is not None and (d - stopp).days * schritt >= 0:
            break
        if d in agg and ferien(d) == status and agg[d][2] >= 6:
            out.append(d)
            if len(out) == TAGE_VERGLEICH:
                break
        d += schritt * TAG
    return out


def _seiten(agg, letzter_vor, erster_nach, grenzen):
    """(Tage davor, Tage danach) gleichen Ferienstatus, der Status mit den meisten Tagen auf beiden Seiten; None bei weniger als 3."""
    i = bisect.bisect_right(grenzen, letzter_vor)
    stopp_vor = grenzen[i - 1] if i else None
    j = bisect.bisect_left(grenzen, erster_nach)
    stopp_nach = grenzen[j] if j < len(grenzen) else None
    best = None
    for status in (False, True):
        vor, nach = _tage(agg, letzter_vor, -1, status, stopp_vor), _tage(agg, erster_nach, 1, status, stopp_nach)
        if len(vor) >= 3 and len(nach) >= 3 and (best is None or min(len(vor), len(nach)) > min(len(best[0]), len(best[1]))):
            best = (vor, nach)
    return best


def aenderung(agg, letzter_vor, erster_nach, grenzen=()):
    """Vergleich der Werktage bis letzter_vor mit denen ab erster_nach (siehe Modulkopf). grenzen: sortierte Tage anderer Montagen."""
    best = _seiten(agg, letzter_vor, erster_nach, grenzen)
    if not best:
        return None
    seiten = []
    for tage in best:
        h, n, std = collections.Counter(), 0, 0
        for d in tage:
            h.update(agg[d][0])
            n += agg[d][1]
            std += agg[d][2]
        seiten.append((h, n, std))
    (h1, n1, s1), (h2, n2, s2) = seiten
    m1, m2 = sum(h1.values()), sum(h2.values())
    if m1 < 200 or m2 < 200:
        return None
    tvd = 0.5 * sum(abs(h1[k] / m1 - h2[k] / m2) for k in set(h1) | set(h2))
    mittel = (sum((k * KBIN + 1) * c for k, c in h2.items()) / m2) - (sum((k * KBIN + 1) * c for k, c in h1.items()) / m1)
    return {"tvd": round(tvd, 3), "menge_ln": round(abs(math.log((n2 / s2) / (n1 / s1))), 3),
            "fz_h": [round(n1 / s1), round(n2 / s2)], "tempo_diff": round(mittel, 1), "ferien": ferien(best[0][0])}


def nullverteilung(agg, kand, grenzen=()):
    """Aenderungen an jeder Tagesgrenze (Vortag gegen Tag), ohne Tage naeher als NULL_ABSTAND an einem Kandidaten."""
    nah = set()
    for k in kand:
        t = k["von"].date() - NULL_ABSTAND * TAG
        while t <= k["bis"].date() + NULL_ABSTAND * TAG:
            nah.add(t)
            t += TAG
    out = []
    for tag in sorted(agg):
        if tag not in nah:
            x = aenderung(agg, tag - TAG, tag, grenzen)
            if x:
                out.append((tag, x))
    return out


def _z(wert, werte):
    werte = sorted(werte)
    med = werte[len(werte) // 2]
    mad = sorted(abs(w - med) for w in werte)[len(werte) // 2] * 1.4826 or 1e-3
    return (wert - med) / mad


def bewerten(k, null):
    """Robuster z-Wert der Aenderung gegen die Tagesgrenzen im Umkreis von NULL_TAGE Tagen (mindestens NULL_MIN, sonst alle des Geraets)."""
    if not k.get("aenderung") or not null:
        return None
    lokal = [x for t, x in null if min(abs((t - k["von"].date()).days), abs((t - k["bis"].date()).days)) <= NULL_TAGE]
    if len(lokal) < NULL_MIN:
        lokal, k["null"] = [x for _t, x in null], "geraet"
    return round(max(_z(k["aenderung"][g], [x[g] for x in lokal]) for g in ("tvd", "menge_ln")), 1)


def wochenmuster(kand):
    """Pausen, die sich 7 Tage frueher oder spaeter fast gleich wiederholen (Zeitschaltung oder Uhrfehler, kein Umhaengen)."""
    pausen = [k for k in kand if k["art"] == "pause"]
    for k in pausen:
        for j in pausen:
            if j is not k and abs(abs((j["von"] - k["von"]).total_seconds()) - 7 * 86400) <= 3 * 3600 \
                    and abs(j["stunden"] - k["stunden"]) <= 0.1 * k["stunden"]:
                k["wochenmuster"] = True


def einstufen(k):
    if k.get("wochenmuster"):
        return "wochenmuster"
    if k["art"] == "pause" and k["stunden"] > PAUSE_LANG_H:
        if k.get("z") is None:
            return "inbetriebnahme_ungeprueft"
        return "inbetriebnahme" if k["z"] >= Z_MOEGLICH else "pause_gleicher_ort"
    if k.get("z") is None:
        return "unklar"
    return "umhaengen" if k["z"] >= Z_SICHER else "moeglich" if k["z"] >= Z_MOEGLICH else "besuch"


def foto_belege_anwenden(kand, fotos):
    """Hebt Kandidaten, zu denen ein Foto passt, zu Umhaengen oder Inbetriebnahmen (kand: Kandidaten eines Geraets, fotos: dessen Fotos aus
    belege/fotos.json mit "aufnahme" als ISO-Text). Passt: Luecke oder Pause am Tag der Aufnahme, die hoechstens FOTO_NACH_MIN Minuten nach
    ihr und hoechstens FOTO_VOR_H Stunden davor endet, mit Aenderung des Verkehrs (z >= Z_MOEGLICH) oder schon trennender Stufe. Setzt
    "beleg" (Ordner/Datei des Fotos) und die Stufe. Gibt je Foto zurueck, was daraus wurde: passt (der Kandidat trennte schon), hochgestuft,
    keine_bewegung (nichts passt: das Foto widerspricht der Erkennung nicht, belegt aber auch kein Umhaengen).
    passt: der Kandidat trennte schon (die Tagesprobe laeuft aber nicht mehr; ohne Foto haette sie ihn verwerfen koennen)."""
    out = []
    for f in fotos:
        if len(f["aufnahme"]) <= 10:  # nur ein Datum: belegt den Standort an dem Tag, aber keinen Zeitpunkt
            continue
        t = dt.datetime.fromisoformat(f["aufnahme"])
        passend = [k for k in kand if k["bis"].date() == t.date() and (k["von"].date() == t.date() or k["art"] == "pause")
                   and dt.timedelta(0) <= t - k["bis"] + dt.timedelta(minutes=FOTO_NACH_MIN) <= dt.timedelta(hours=FOTO_VOR_H, minutes=FOTO_NACH_MIN)
                   and (k["stufe"] in TRENNEN or ((k.get("z") or 0) >= Z_MOEGLICH and not k.get("wochenmuster")))]
        k = max(passend, key=lambda k: (k["stufe"] in TRENNEN, k.get("z") or 0), default=None)
        if k is None:
            out.append({"datei": f["datei"], "ordner": f["ordner"], "aufnahme": f["aufnahme"], "wirkung": "keine_bewegung"})
            continue
        wirkung = "passt" if k["stufe"] in TRENNEN else "hochgestuft"
        if k["stufe"] not in TRENNEN:
            k["stufe"] = "inbetriebnahme" if k["art"] == "pause" and k["stunden"] > PAUSE_LANG_H else "umhaengen"
        k.setdefault("beleg", "%s/%s" % (f["ordner"], f["datei"]))
        out.append({"datei": f["datei"], "ordner": f["ordner"], "aufnahme": f["aufnahme"], "wirkung": wirkung, "von": k["von"], "bis": k["bis"],
                    "stufe": k["stufe"]})
    return out


def montagetage(kand):
    """Sortierte Tage, an denen das Geraet (de)montiert wurde: Beginn und Ende jeder trennenden Bewegung."""
    return sorted({d for k in kand if k["stufe"] in TRENNEN for d in (k["von"].date(), k["bis"].date())})


def geraet_auswerten(x):
    """Kandidaten eines Geraets mit Aenderung, z und Stufe (x: dict mit s); ergaenzt x um agg, null, grenzen, kandidaten."""
    s = x["s"]
    kand = zusammenfassen(kandidaten(s), [x[0] for x in s])
    agg = tagesaggregate(s)
    wochenmuster(kand)
    grenzen, null = [], []
    for _durchgang in range(2):  # im zweiten Durchgang reichen die Vergleiche nicht ueber die Montagen des ersten hinweg
        for k in kand:  # der Tag (die Tage) des Kandidaten selbst bleiben aus dem Vergleich
            andere = [d for d in grenzen if not k["von"].date() <= d <= k["bis"].date()]
            neu = aenderung(agg, k["von"].date() - TAG, k["bis"].date() + TAG, andere)
            # liegen zwei Kandidaten so dicht, dass die begrenzten Fenster zu kurz werden, gilt der unbegrenzte Vergleich; nicht fuer Luecken,
            # die nur ueber die Verkehrsmenge Kandidat sind (sonst erbt eine natuerliche Luecke kurz nach einem Umhaengen dessen Aenderung)
            k["aenderung"] = neu if neu is not None or not grenzen or "erwartet" in k else k.get("aenderung")
        null = nullverteilung(agg, kand, grenzen)
        for k in kand:
            k.pop("null", None)
            k["z"] = bewerten(k, null)
            k["stufe"] = einstufen(k)
        x["fotos_wirkung"] = foto_belege_anwenden(kand, x.get("fotos") or [])
        grenzen = montagetage(kand)
    x.update(agg=agg, null=null, grenzen=grenzen, kandidaten=kand)


# ------------------------------------------------------------------ Aktionstage

def aktionstage(geraete):
    """{Tag: [Geraet, ...]}: Werktage mit einem Umhaengen oder einer Inbetriebnahme mit z >= Z_STARK (Ende der Luecke)."""
    out = collections.defaultdict(list)
    for x in geraete:
        for k in x["kandidaten"]:
            if k["stufe"] in ("umhaengen", "inbetriebnahme") and (k.get("z") or 0) >= Z_STARK and werktag(k["bis"].date()):
                out[k["bis"].date()].append(x["geraet"])
    return dict(out)


def schwache_pruefen(geraete, tage):
    """Umhaengen mit z unter Z_STARK gilt nur an einem Aktionstag (+-1 Tag), sonst ist es moeglich (Ferienbeginn, Feiertage und Wetter
    erreichen solche Werte auch)."""
    for x in geraete:
        for k in x["kandidaten"]:
            if k["stufe"] == "umhaengen" and k["z"] < Z_STARK and not k.get("beleg"):
                if any(abs((k["bis"].date() - d).days) <= 1 for d in tage):
                    k["am_aktionstag"] = True
                else:
                    k["stufe"] = "moeglich"


def laengste_luecke(x, tag):
    """(von, bis, Minuten) der laengsten Luecke im FENSTER eines Tages, wenn sie mindestens MIN_STELLE_MIN Minuten lang ist, sonst None."""
    a, b = dt.datetime.combine(tag, dt.time(FENSTER[0])), dt.datetime.combine(tag, dt.time(FENSTER[1]))
    if "zeiten" not in x:
        x["zeiten"] = [f[0] for f in x["s"]]
    zeiten = x["zeiten"]
    reihe = [a] + zeiten[bisect.bisect_left(zeiten, a):bisect.bisect_left(zeiten, b)] + [b]
    x, y = max(zip(reihe, reihe[1:]), key=lambda p: p[1] - p[0])
    minuten = (y - x).total_seconds() / 60
    return (x, y, round(minuten)) if minuten >= MIN_STELLE_MIN else None


def stufe2(geraete, tage):
    """Fuer jedes Geraet und jeden Aktionstag ohne eigenes sicheres Ereignis (+-1 Tag): aendert sich der Verkehr ueber den Tag hinweg?"""
    for x in geraete:
        eigene = {k["bis"].date() for k in x["kandidaten"] if k["stufe"] in TRENNEN}
        for tag in sorted(tage):
            if x["geraet"] in tage[tag] or any(abs((tag - d).days) <= 1 for d in eigene):
                continue
            if tag not in x["agg"] and tag - TAG not in x["agg"]:
                continue
            k = {"art": "aktionstag", "von": dt.datetime.combine(tag, dt.time(FENSTER[0])), "bis": dt.datetime.combine(tag, dt.time(FENSTER[1])),
                 "aenderung": aenderung(x["agg"], tag - TAG, tag + TAG, x["grenzen"])}
            k["z"] = bewerten(k, x["null"])
            if k["z"] is None or k["z"] < Z_MOEGLICH:
                continue
            lu = laengste_luecke(x, tag)
            if not lu:  # ohne Unterbrechung laesst sich kein Display umhaengen
                continue
            k.update(von=lu[0], bis=lu[1], stunden=round(lu[2] / 60, 2), stufe="aktionstag", mit=tage[tag])
            x["kandidaten"].append(k)
        x["kandidaten"].sort(key=lambda k: k["von"])


# ------------------------------------------------------------------ Tagesprobe

def _verteilung(agg, tage):
    h = collections.Counter()
    for d in tage:
        h.update(agg[d][0])
    n = sum(h.values())
    k = (KMAX // KBIN) + 1
    return {b: (h[b] + 0.5) / (n + 0.5 * k) for b in range(k)}


def _stundenprofil(x, tage):
    """{Stunde: Fahrzeuge (ab KMIN) je Minute} im Mittel der Tage."""
    if "je_stunde" not in x:  # Fahrzeuge ab KMIN je (Tag, Stunde) im FENSTER, einmal je Geraet
        x["je_stunde"] = collections.Counter((t.date(), t.hour) for t, v, _i in x["s"] if v >= KMIN and FENSTER[0] <= t.hour < FENSTER[1])
    c = x["je_stunde"]
    return {h: (sum(c[(d, h)] for d in tage) + 0.5) / (60.0 * len(tage)) for h in range(FENSTER[0], FENSTER[1])}


def _integral(lv, ln, a, b, luecke):
    """Integral von (lambda_vor - lambda_nach) ueber [a, b] ohne die Luecke (Minuten-Raster)."""
    out, t = 0.0, a
    while t < b:
        e = min(b, t.replace(minute=0, second=0, microsecond=0) + STUNDE)
        dauer = (e - t).total_seconds() / 60
        ueberlapp = max(0.0, (min(e, luecke[1]) - max(t, luecke[0])).total_seconds() / 60)
        out += (lv[t.hour] - ln[t.hour]) * (dauer - ueberlapp)
        t = e
    return out


def tagesprobe(x, k, rng):
    """Wechselpunkt im Tag. Je Fahrzeug d = log p_vor(v)/p_nach(v) plus sein Beitrag zum Poisson-Prozess der Fahrzeuge (log
    lambda_vor(t)/lambda_nach(t) und die erwartete Zahl seit dem vorigen Fahrzeug, ohne die Luecke)."""
    tag = k["bis"].date()
    if k["von"].date() != tag:
        return None
    seiten = _seiten(x["agg"], tag - TAG, tag + TAG, [d for d in x["grenzen"] if d != tag])
    if not seiten:
        return None
    pv, pn = _verteilung(x["agg"], seiten[0]), _verteilung(x["agg"], seiten[1])
    lv, ln = _stundenprofil(x, seiten[0]), _stundenprofil(x, seiten[1])
    a, b = dt.datetime.combine(tag, dt.time(FENSTER[0])), dt.datetime.combine(tag, dt.time(FENSTER[1]))
    luecke = (k["von"], k["bis"])
    fz, vorig = [], a
    if "zeiten" not in x:
        x["zeiten"] = [f[0] for f in x["s"]]
    for t, v, _i in x["s"][bisect.bisect_left(x["zeiten"], a):bisect.bisect_left(x["zeiten"], b)]:
        if not (a <= t < b and v >= KMIN):
            continue
        w = math.log(pv[min(v, KMAX) // KBIN] / pn[min(v, KMAX) // KBIN])
        w += math.log(lv[t.hour] / ln[t.hour]) - _integral(lv, ln, vorig, t, luecke)
        fz.append((t, w))
        vorig = t
    if len(fz) < 20:
        return None
    d = [w for _t, w in fz]
    rest = -_integral(lv, ln, vorig, b, luecke)  # gehoert immer zur Seite danach
    gesamt = sum(d) + rest

    def bester(werte):
        kum, best, bi = 0.0, -1e9, 0
        for i, w in enumerate(werte):
            kum += w
            s = 2 * kum - gesamt
            if s > best:
                best, bi = s, i + 1
        return best, bi

    s_max, i = bester(d)
    p = sum(1 for _ in range(PERMUTATIONEN) if bester(rng.sample(d, len(d)))[0] >= s_max) / PERMUTATIONEN
    schnitt = fz[i][0] if i < len(fz) else b
    vorher, nachher = d[:i], d[i:] + [rest]
    abstand = max(0.0, (k["von"] - schnitt).total_seconds(), (schnitt - k["bis"]).total_seconds()) / 60
    stimmig = (p <= P_TAG and vorher and nachher and sum(vorher) / len(vorher) > 0 and sum(nachher) / len(nachher) < 0
               and abstand <= NAEHE_MIN)
    return {"schnitt": schnitt, "p": p, "abstand_min": round(abstand), "stimmig": bool(stimmig)}


def tagesproben(geraete):
    """Tagesprobe fuer jedes Umhaengen und jeden Aktionstag mit Luecke am selben Tag. Nicht stimmig: der Aktionstag faellt weg, das Umhaengen
    wird zum Eingriff. Luecken ueber Nacht behalten ihre Einstufung."""
    rng = random.Random(1)
    for x in geraete:
        offen = [k for k in x["kandidaten"] if k["stufe"] in ("umhaengen", "aktionstag") and k["von"].date() == k["bis"].date()
                 and not k.get("beleg")]  # ein Foto-Beleg braucht keine Tagesprobe
        weg = []
        for _durchgang in range(3):  # wegfallende Kandidaten sind keine Grenzen der Vergleichsfenster mehr; die anderen werden neu geprueft
            for k in offen:
                k["tagesprobe"] = tagesprobe(x, k, rng)
            weg = [k for k in offen if not (k["tagesprobe"] and k["tagesprobe"]["stimmig"])]
            grenzen = montagetage([k for k in x["kandidaten"] if not any(k is w for w in weg)])
            if grenzen == x["grenzen"]:
                break
            x["grenzen"] = grenzen
        behalten = []
        for k in x["kandidaten"]:
            if any(k is w for w in weg):
                if k["stufe"] == "aktionstag":
                    continue
                k["stufe"] = "eingriff"
            behalten.append(k)
        x["kandidaten"] = behalten


def erkennen(geraete):
    """Bewegungen aller Geraete (x: dict mit geraet, s); gibt die Aktionstage zurueck."""
    for x in geraete:
        geraet_auswerten(x)
    tage = aktionstage(geraete)
    schwache_pruefen(geraete, tage)
    stufe2(geraete, tage)
    tagesproben(geraete)
    return tage


def konfidenz(k):
    """Wie genau ist der Beginn eines Aufenthalts bekannt?"""
    if not k:
        return "ungeprueft"
    if k["stufe"] == "umhaengen":
        return "transportluecke" if k["z"] >= Z_STARK or k.get("beleg") else "transportluecke_aktionstag"
    return {"aktionstag": "aktionstag", "inbetriebnahme": "inbetriebnahme"}.get(k["stufe"], "ungeprueft")


# ------------------------------------------------------------------ Aufenthalte

def merkmal(fz):
    """Merkmale fuer die Zuordnung (einsaetze.py): Werktage ausserhalb von Ferien und Feiertagen, FENSTER: Tempoverteilung (2-km/h-Klassen ab
    KMIN bis KMAX), Fahrzeuge je Stunde, V85, Zahl der Tage."""
    h, n, std, v = collections.Counter(), 0, set(), []
    for t, x in fz:
        if t.weekday() >= 5 or kalender.besonderer_tag(t.date()) or not FENSTER[0] <= t.hour < FENSTER[1]:
            continue
        n += 1
        std.add((t.date(), t.hour))
        if x >= KMIN:
            h[min(x, KMAX) // KBIN] += 1
            v.append(x)
    v.sort()
    return {"hist": {str(k): c for k, c in sorted(h.items())}, "fz_h": round(n / len(std), 2) if std else 0,
            "v85": v[int(0.85 * len(v))] if v else None, "n": len(v), "tage": len({d for d, _h in std})}


def stunden(fz, spannen, von, bis):
    """Stunden eines Zeitraums im Format des Rohaggregats: ([[Datum, Stunde, UTC-Versatz, voll, [km/h, Anzahl, ...], [Fenster, km/h, Anzahl, ...]]]
    mit Fahrzeugen, [[Datum, Stunde]] vollstaendig aufgezeichneter Stunden ohne Fahrzeug). voll: die Stunde liegt ganz in einer Spanne und in
    [von, bis]. Fenster: 10 Minuten der Stunde (0 bis 5), fuer die Regenfenster der Auswertungen (rauschen.fenster_ohne_regen)."""
    je = collections.defaultdict(collections.Counter)
    je_f = collections.defaultdict(collections.Counter)
    for t, v in fz:
        h = t.replace(minute=0, second=0, microsecond=0)
        je[h][v] += 1
        je_f[h][(t.minute // 10, v)] += 1
    voll = set()
    for a, b in spannen:
        a, b = max(a, von), min(b, bis)
        h = a.replace(minute=0, second=0, microsecond=0)
        if h < a:
            h += STUNDE
        while h + STUNDE <= b:
            voll.add(h)
            h += STUNDE
    zeilen = []
    for h in sorted(je):
        flach = []
        for v in sorted(je[h]):
            flach += [v, je[h][v]]
        fenster = [x for (f, v), n in sorted(je_f[h].items()) for x in (f, v, n)]
        zeilen.append([h.date().isoformat(), h.hour, dsd2csv.utc_versatz_h(dsd2csv.ortszeit_zu_utc(h)), 1 if h in voll else 0, flach, fenster])
    leer = [[h.date().isoformat(), h.hour] for h in sorted(voll - set(je))]
    return zeilen, leer


def aufenthalte(x, limits):
    """Aufenthalte zwischen trennenden Bewegungen, je mit Bruechen, Teilen, Stunden und Tagen je Datei. limits: Tempolimit je Datei-Index."""
    s, dateien = x["s"], x["dateien"]
    zeiten = [t for t, _v, _i in s]
    grenzen = [k for k in x["kandidaten"] if k["stufe"] in TRENNEN]
    starts = [(zeiten[0], None)] + [(k["bis"], k) for k in grenzen]
    enden = [(k["von"], k) for k in grenzen] + [(zeiten[-1], None)]
    out = []
    for (a, kb), (b, ke) in zip(starts, enden):
        teil = s[bisect.bisect_left(zeiten, a):bisect.bisect_right(zeiten, b)]
        if not teil:
            continue
        fz = [(t, v) for t, v, _i in teil]
        sp = [(max(p, a), min(q, b)) for p, q in x["spannen"] if q >= a and p <= b]
        je_datei = collections.Counter(i for _t, _v, i in teil)
        haupt = je_datei.most_common(1)[0][0]
        lim = limits.get(haupt)
        br = bruch.erkenne(fz, sp, max(10, int(round(0.5 * lim))) if lim else 15, lim, kalender.besonderer_tag)
        brueche = [{"datum": b_["datum"], "wahrscheinlichkeit": b_.get("wahrscheinlichkeit")} for b_ in br.get("brueche") or []] \
            if br.get("geprueft") else []
        # Teile zwischen den Bruechen, getrennt am verfeinerten Zeitpunkt
        tags = tagsueber(teil)
        if (not br.get("geprueft") or tags < MIN_TAGSUEBER) and len(je_datei) > 1:  # ohne Bruchsuche: Dateigrenzen (erstes Fahrzeug je Datei)
            anfang = sorted(min(t for t, _v, j in teil if j == i) for i in je_datei)[1:]
            grund = br.get("grund") if not br.get("geprueft") else "tagsüber kaum Daten (%d %% der Werktagsstunden 9 bis 17 Uhr)" % round(100 * tags)
            brueche = [{"datum": t.date().isoformat(), "zeit": t, "verfeinert": False, "art": "dateigrenze", "wahrscheinlichkeit": None,
                        "grund": grund} for t in anfang]
        tage = [dt.datetime.combine(dt.date.fromisoformat(b_["datum"]), dt.time()) for b_ in brueche]
        schnitte = []
        for k, (b_, mitternacht) in enumerate(zip(brueche, tage)):
            if b_.get("art") == "dateigrenze":
                schnitte.append(b_["zeit"])
                continue
            links = schnitte[-1] if schnitte else a
            rechts = tage[k + 1] if k + 1 < len(tage) else b
            fein = verfeinern(teil, mitternacht, links, rechts)
            b_["zeit"], b_["verfeinert"] = fein or mitternacht, fein is not None
            schnitte.append(b_["zeit"])
        teile = []
        for j, (p, q) in enumerate(zip([a] + schnitte, schnitte + [b])):
            tz = [(t, v, i) for t, v, i in teil if p <= t < q or (j == len(schnitte) and t == q)]
            if tz:  # von, bis: erstes und letztes Fahrzeug; grenze: Art der Grenze davor (bruch, dateigrenze; None am Beginn)
                teile.append({"von": tz[0][0], "bis": tz[-1][0], "tage": len({t.date() for t, _v, _i in tz}), "fahrzeuge": len(tz),
                              "grenze": (brueche[j - 1].get("art") or "bruch") if j else None,
                              "dateien": _je_datei(tz, dateien, x["rekon"]), "merkmal": merkmal([(t, v) for t, v, _i in tz])})
        zeilen, leer = stunden(fz, sp, a, b)
        out.append({"nr": len(out) + 1, "von": a, "bis": b, "beginn": _bewegung(kb), "ende": _bewegung(ke), "konfidenz": konfidenz(kb),
                    "tage": len({t.date() for t, _v, _i in teil}), "fahrzeuge": len(teil), "limit": lim, "dateien": _je_datei(teil, dateien, x["rekon"]),
                    "brueche": brueche, "teile": teile, "zeilen": zeilen, "voll_ohne_fahrzeuge": leer})
        r = gehend_im_aufenthalt(x, a, b)
        if r:
            out[-1]["gehend"] = r
    return out


def gehend_im_aufenthalt(x, a, b):
    """Zweite Spur eines Aufenthalts [a, b]: Stunden der Richtung gehend im Format des Rohaggregats (wie "zeilen" und "voll_ohne_fahrzeuge" der
    Richtung kommend), mit ihren eigenen Spannen; None ohne Fahrzeuge der Richtung gehend. Grenzen (Bewegungen, Brueche) kommen von der Richtung kommend."""
    r = x.get("r") or []
    zeiten = [t for t, _v, _i in r]
    teil = r[bisect.bisect_left(zeiten, a):bisect.bisect_right(zeiten, b)]
    if not teil:
        return None
    sp = [(max(p, a), min(q, b)) for p, q in x.get("spannen_r") or [] if q >= a and p <= b]
    zeilen, leer = stunden([(t, v) for t, v, _i in teil], sp, a, b)
    return {"fahrzeuge": len(teil), "zeilen": zeilen, "voll_ohne_fahrzeuge": leer}


def gehend_in_luecke(x, k):
    """Fahrzeuge der Richtung gehend in der Luecke einer Bewegung (zwischen letztem Fahrzeug der Richtung kommend davor und erstem danach); None, wenn
    die Richtung gehend in den Tagen um die Bewegung nicht aufgezeichnet hat. Ein Geraet, das umgehaengt wird, zaehlt in keine Richtung."""
    r = x.get("r") or []
    if not r:
        return None
    zeiten = [t for t, _v, _i in r]
    if not any(p - TAG <= k["bis"] and q + TAG >= k["von"] for p, q in x.get("spannen_r") or []):
        return None
    return bisect.bisect_left(zeiten, k["bis"]) - bisect.bisect_right(zeiten, k["von"])


def tagsueber(teil):
    """Anteil der Werktagsstunden von 9 bis 17 Uhr mit mindestens einem Fahrzeug (Werktage mit Daten)."""
    tage = {t.date() for t, _v, _i in teil if werktag(t.date())}
    stunden = {(t.date(), t.hour) for t, _v, _i in teil if 9 <= t.hour < 17 and werktag(t.date())}
    return len(stunden) / (8 * len(tage)) if tage else 0.0


def _profil(teil, von, bis):
    """(Tempoverteilung ab KMIN in KBIN-Klassen, Fahrzeuge je Stunde nach (Tagtyp, Stunde)) der Fahrzeuge in [von, bis)."""
    h, n, tage = collections.Counter(), collections.Counter(), collections.defaultdict(set)
    for t, v, _i in teil:
        if von <= t < bis and v >= KMIN:
            h[min(v, KMAX) // KBIN] += 1
            n[(bruch.TAGTYP(t.date()), t.hour)] += 1
            tage[bruch.TAGTYP(t.date())].add(t.date())
    m, k = sum(h.values()), KMAX // KBIN + 1
    p = {b: (h[b] + 0.5) / (m + 0.5 * k) for b in range(k)}
    lam = {(typ, std): (n[(typ, std)] + 0.5) / max(len(tage[typ]), 1) for typ in range(3) for std in range(24)}
    return p, lam, m


def _rate_integral(lv, ln, a, b):
    """Integral von (lambda_vor - lambda_nach) ueber [a, b] in Fahrzeugen (Stundenraster nach Tagtyp)."""
    out, t = 0.0, a
    while t < b:
        e = min(b, t.replace(minute=0, second=0, microsecond=0) + STUNDE)
        schl = (bruch.TAGTYP(t.date()), t.hour)
        out += (lv[schl] - ln[schl]) * (e - t).total_seconds() / 3600
        t = e
    return out


def verfeinern(teil, mitternacht, links, rechts):
    """Zeitpunkt des Wechsels nahe dem Bruchtag (siehe Modulkopf); None, wenn er am Rand des Suchfensters liegt oder die Daten nicht reichen.
    teil: [(Zeit, v, Datei-Index)] des Aufenthalts; links, rechts: Grenzen der beiden Teile um den Bruch."""
    w0, w1 = max(links, mitternacht - VERFEINERN_VOR * TAG), min(rechts, mitternacht + VERFEINERN_NACH * TAG)
    tau = mitternacht
    for _durchgang in range(2):
        pv, lv, mv = _profil(teil, links, tau)
        pn, ln, mn = _profil(teil, tau, rechts)
        if mv < 200 or mn < 200:
            return None
        kum, best, beste, vorig = 0.0, 0.0, None, w0
        for t, v, _i in teil:
            if not (w0 <= t < w1) or v < KMIN:
                continue
            schl = (bruch.TAGTYP(t.date()), t.hour)
            kum += (math.log(pv[min(v, KMAX) // KBIN] / pn[min(v, KMAX) // KBIN]) + math.log(lv[schl] / ln[schl])
                    - _rate_integral(lv, ln, vorig, t))
            vorig = t
            if kum > best:
                best, beste = kum, t
        if beste is None:
            return None
        nach = next((t for t, v, _i in teil if t > beste and v >= KMIN), None)
        if nach is None or nach >= w1 or beste <= w0:
            return None
        tau = nach
    return tau


def _je_datei(tz, dateien, rekon):
    """{Messung: dict(fahrzeuge, tage, von, bis, rekonstruiert)} der Fahrzeuge tz [(Zeit, v, Datei-Index)]."""
    out = {}
    for i in sorted({i for _t, _v, i in tz}):
        zeiten = [t for t, _v, j in tz if j == i]
        spannen = [(p, q) for p, q, _st, r in rekon if r == i]
        out[dateien[i]["id"]] = {"fahrzeuge": len(zeiten), "tage": len({t.date() for t in zeiten}), "von": zeiten[0], "bis": zeiten[-1],
                                 "rekonstruiert": sum(1 for t in zeiten if any(p <= t <= q for p, q in spannen))}
    return out


def _bewegung(k):
    """Kurzfassung einer Bewegung fuer einsaetze.json."""
    if not k:
        return None
    a = k.get("aenderung") or {}
    tp = k.get("tagesprobe") or {}
    return {"stufe": k["stufe"], "art": k["art"], "von": k["von"], "bis": k["bis"], "z": k.get("z"), "konfidenz": konfidenz(k),
            "fz_h": a.get("fz_h"), "tempo_diff": a.get("tempo_diff"), "tvd": a.get("tvd"),
            **({"tagesprobe": tp["schnitt"]} if tp.get("stimmig") else {}), **({"mit": k["mit"]} if k.get("mit") else {}),
            **({"beleg": k["beleg"]} if k.get("beleg") else {}),
            **({"gehend_in_luecke": k["gehend_in_luecke"]} if k.get("gehend_in_luecke") is not None else {})}


# ------------------------------------------------------------------ Ablauf

def _dateien_je_geraet(auswertung):
    je = collections.defaultdict(list)
    for r in auswertung["standorte"]:
        g = (r.get("geraet") or "").strip()
        if g:  # auch die stationaeren Geraete (Villestrasse: ein Geraet je Fahrtrichtung)
            je[g].append({"rel": r["standort"], "datei": r["datei"], "id": seiten_bauen.messung_id(r["standort"], r["datei"]),
                          "limit": r.get("tempolimit_kmh")})
    return je


def _laeufe(je_dateien, gelesen, entscheidungen, jetzt, gehend=None, fotos=()):
    geraete = []
    for g, dateien in sorted(je_dateien.items()):
        s, spannen, rekon = strom(dateien, gelesen, entscheidungen, jetzt)
        if s:
            x = {"geraet": g, "dateien": dateien, "s": s, "spannen": spannen, "rekon": rekon, "fotos": [f for f in fotos if f["geraet"] == g]}
            if gehend:  # zweite Spur: Richtung gehend (erkannt wird nur in Richtung kommend, die Grenzen gelten fuer beide)
                x["r"], x["spannen_r"] = strom_gehend(dateien, gelesen, gehend, entscheidungen, jetzt)
            geraete.append(x)
    return geraete, erkennen(geraete)


def rechnen(auswertung, gelesen, jetzt=None, gehend=None, fotos=()):
    """Bewegungen und Aufenthalte aller Geraete. gelesen: {(Ordner, Datei): (Fahrzeuge, Uhr-Segmente mit Bewertung)} aller DSD-Dateien,
    gehend: {(Ordner, Datei): Fahrzeuge der Richtung gehend} (die Segmente in gelesen dann mit dsd2csv.gehend_einordnen).
    Gibt ein JSON-faehiges dict zurueck (Zeiten als ISO-Text)."""
    jetzt = jetzt or dt.datetime.now()
    profile = [uhr_belege.merkmale(s, veh) for veh, segs in gelesen.values() for s in segs
               if s.get("bewertung") in ("gueltig", "auffaellig", "werksdatum") and s["idx"]]
    vorlage, referenz, _ = uhr_belege.referenzen(profile)
    je_dateien = _dateien_je_geraet(auswertung)
    # erster Lauf ohne rekonstruierte Uhren: Montagetage als Anker der Rekonstruktion
    geraete, _tage = _laeufe(je_dateien, gelesen, {}, jetzt, fotos=fotos)
    montage = {k["bis"].date() for x in geraete for k in x["kandidaten"] if k["stufe"] in ("umhaengen", "inbetriebnahme", "aktionstag")}
    segmente = collections.defaultdict(list)
    for g, dateien in je_dateien.items():
        for m in dateien:
            if (m["rel"], m["datei"]) in gelesen:
                veh, segs = gelesen[(m["rel"], m["datei"])]
                segmente[g] += [uhr_rekonstruktion.segment(m["rel"], m["datei"], nr, s, veh) for nr, s in enumerate(segs) if s["idx"]]
    rekon = uhr_rekonstruktion.rekonstruieren(segmente, vorlage, referenz, montage)
    entscheidungen = {(e["rel"], e["datei"], e["abschnitt"]): (dt.timedelta(seconds=e["delta_s"]), e["stufe"])
                      for e in rekon if e.get("stufe") in REKONSTRUIERT}
    geraete, tage = _laeufe(je_dateien, gelesen, entscheidungen, jetzt, gehend, fotos)
    return _json({"aktionstage": {d.isoformat(): g for d, g in sorted(tage.items())},
                  "fotos": [w for x in geraete for w in x.get("fotos_wirkung") or []],
                  "geraete": [geraet_ausgabe(x, [e for e in rekon if e["geraet"] == x["geraet"]]) for x in geraete]})


def geraet_ausgabe(x, rekon=()):
    """Ergebnis eines Geraets nach erkennen(): Bewegungen, Aufenthalte, Rekonstruktionen (Zeiten noch als datetime)."""
    for k in x["kandidaten"]:
        k["gehend_in_luecke"] = gehend_in_luecke(x, k)
    return {"geraet": x["geraet"], "dateien": [{k: m[k] for k in ("id", "rel", "datei")} for m in x["dateien"]], "fahrzeuge": len(x["s"]),
            **({"fahrzeuge_gehend": len(x["r"])} if x.get("r") else {}),
            "bewegungen": [_bewegung(k) for k in x["kandidaten"] if k["stufe"] in TRENNEN + ("eingriff", "pause_gleicher_ort", "moeglich")],
            "aufenthalte": aufenthalte(x, {i: m.get("limit") for i, m in enumerate(x["dateien"])}), "rekonstruktion": list(rekon)}


def _json(x):
    if isinstance(x, dict):
        return {k: _json(v) for k, v in x.items()}
    if isinstance(x, (list, tuple)):
        return [_json(v) for v in x]
    if isinstance(x, (dt.datetime, dt.date)):
        return x.isoformat()
    return x


def fotos_laden(pfad=None):
    """Fotos aus belege/fotos.json (leer ohne Datei)."""
    pfad = pfad or os.path.join(HIER, "belege", "fotos.json")
    if not os.path.exists(pfad):
        return []
    with open(pfad, encoding="utf-8") as fh:
        return json.load(fh)["fotos"]


def berechnen(auswertung, wurzel, cache=None, fotos_pfad=None):
    """rechnen() fuer alle DSD-Dateien unter wurzel, mit Zwischenspeicher (Ebene 'bewegungen', Schluessel aus Inhalt der Dateien, Geraeten
    und Tempolimits der Auswertung und Code; nicht aus dem Tag: Zeiten nach dem Tag der Rechnung sind Uhr-Muell und bleiben es). Gibt
    (Ergebnis, benutzte Eintraege des Zwischenspeichers) zurueck."""
    pfade = []
    for ordner, _, namen in sorted(os.walk(wurzel)):
        for f in sorted(namen):
            if f.lower().endswith(".dsd"):
                pfade.append(os.path.join(ordner, f))
    h = hashlib.sha256()
    for p in pfade:
        with open(p, "rb") as fh:
            h.update(os.path.relpath(p, wurzel).encode("utf-8") + hashlib.sha256(fh.read()).digest())
    for r in auswertung["standorte"]:
        h.update(f'{r["standort"]}/{r["datei"]}|{r.get("geraet")}|{r.get("tempolimit_kmh")}'.encode("utf-8"))
    fotos = fotos_laden(fotos_pfad)
    h.update(json.dumps(fotos, sort_keys=True, ensure_ascii=False).encode("utf-8"))
    sp = zwischenspeicher.Zwischenspeicher(cache) if cache else None
    schl = None
    if sp:
        code = zwischenspeicher.code_hash(*[os.path.join(HIER, f) for f in CODE_DATEIEN])
        schl = zwischenspeicher.inhalts_hash(h.digest(), code)
        erg = sp.holen("bewegungen", schl)
        if erg is not None:
            return erg, sp.benutzt
    gehend = {}
    gelesen = {(rel, f): (veh, segs) for rel, f, segs, veh, _hb in uhr_belege.sammle(wurzel, gehend)}
    erg = rechnen(auswertung, gelesen, gehend=gehend, fotos=fotos)
    if sp:
        sp.speichern("bewegungen", schl, erg)
    return erg, sp.benutzt if sp else set()
