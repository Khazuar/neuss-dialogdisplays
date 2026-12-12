# SPDX-License-Identifier: MIT
"""Ampeltakt und Gang der Geräteuhr (docs/uhr-bewertung.md, Abschnitt "Gang der Uhr"; docs/kreuzungen.md, Abschnitt "Zeitliche Muster").

Viele Ampeln fahren feste Signalprogramme mit ganzzahligem Umlauf (in Neuss oft 85 s und 95 s), ausgerichtet nach der Tageszeit: Der
Pulk kommt jeden Tag zur selben Phase, gerechnet in Sekunden ab Mitternacht modulo Umlauf. Wo ein Abschnitt einer eigenen Auswertung
diesen Takt zeigt, wandert seine Phase von Tag zu Tag nur um den Gang der Geräteuhr. Das Werkzeug

  sucht je Richtung, Tagestyp (werktags, samstags) und Stunde den ganzzahligen Umlauf von UMLAEUFE mit dem stärksten Takt: Rayleigh-Maß
           Z = |Σ exp(2πi·t/C)|² / n der Fahrzeuge ab SCHNELL km/h, je Tag und Stunde, gemittelt über die Tage. Ohne Takt liegt Z um 1 (etwas
           darunter, weil zwei Fahrzeuge nie weniger als 5 s auseinander liegen). Ein Treffer braucht Z > TREFFER_FAKTOR · Median über alle
           Umläufe + TREFFER_PLUS;
  schätzt je DSD-Datei im Abschnitt den Gang der Uhr (Sekunden je Tag) und die Phase: Phase(Tag) = Phase0 + Gang · Tage, kohärent über
           alle Programmstunden des häufigsten Umlaufs. Negativ: Die Uhr geht nach (verliert Zeit). Streuung = Standardabweichung der
           Tagesphasen um die Gerade;
  misst an jeder Dateigrenze innerhalb eines Abschnitts (das Gerät misst nach der Auslesung am selben Ort weiter) den Sprung der Phase
           und vergleicht ihn mit dem Fehler, den die alte Uhr seit ihrem Stellen (erster Eintrag ihrer Datei) aufgesammelt hat. Ein Sprung
           ist nur modulo Umlauf bestimmt.

Zeiten sind Ortszeit der Pipeline (uhr_belege.sammle, bewegungen.strom mit rekonstruierten Uhren), Abschnitte aus einsaetze.bilden.

In der Pipeline rechnet ampelphasen.py den Takt (abschnitte_rechnen) und schreibt ampeltakt.json neben die auswertung.json; der
Zwischenspeicher (Ebene "ampeltakt") hält das Ergebnis je Abschnitt, mit Schlüssel aus seinen Fahrzeugen, Dateien, Tempolimit und diesem
Skript. Für sich allein, etwa für einzelne Auswertungen:

  NUMPY_PFAD=... python3 -I tools/verhalten/ampeltakt.py --auswertung _vorschau/auswertung.json --json AUSGABE.json
      [--cache ZWISCHENSPEICHER] [--nur ID-TEIL[,ID-TEIL...]]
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

UMLAEUFE = (50, 150)       # ganzzahlige Umläufe in Sekunden
STUNDEN = (6, 21)          # gesuchte Stunden (Ortszeit), Ende ausschließlich
SCHNELL = 20               # km/h; langsamer Verkehr (Einbieger, Räder, Fußgänger) folgt eigenen Phasen
MIN_JE_STUNDE = 15         # Fahrzeuge je Tag und Stunde
MIN_TAGE = 4               # Tage je Stunde und Tagestyp
TREFFER_FAKTOR = 2.0
TREFFER_PLUS = 1.0
MIN_TREFFER = 3            # Stunden mit demselben Umlauf, damit er als Takt des Abschnitts gilt
GANG_BEREICH = (-6.0, 6.0, 0.02)   # s/Tag
MIN_GANG_FAHRZEUGE = 300
MIN_GANG_TAGE = 7
MIN_SPRUNG_TAGE = 4
TAG_FENSTER = 3            # Phase eines Tages: kohärent aus diesem Tag und bis zu so vielen Tagen davor und danach (mit Gang)
MIN_TAG_FAHRZEUGE = 20     # schnelle Fahrzeuge der Bezugsrichtung je Tag in den Programmstunden, sonst keine Phase für den Tag
PROFIL_S = 5               # Breite der Phasenklassen im Phasenbild
BAENDER = (0, 10, 15, 20, 25, 30, 35, 40, 45, 50)   # km/h, letztes Band offen
FENSTER_KONTRAST = 1.5     # Ankunftsrate des schnellen Verkehrs in der Grünphase / außerhalb, sonst keine Grünphase
FENSTER_ANTEIL = (0.15, 0.85)  # Länge der Grünphase als Anteil des Umlaufs
BOOTSTRAP = 100            # Ziehungen der Tage für die Unsicherheit der Grünphase
RAND_VORN, RAND_HINTEN = 10, 5  # Sekunden, die "Grünphase ohne Ränder" am Anfang (Anfahren) und Ende (Bremsen, Abbieger) weglässt
MIN_RICHTUNG_Z = 2.0       # Median-Z je Tag, ab dem eine Richtung den Takt selbst zeigt (sonst kein Zeitfenster für sie)
EPOCHE = dt.datetime(2020, 1, 1)   # ein Mittwoch


def sekunden(zeit):
    return (zeit - EPOCHE).total_seconds()


def zeitpunkt(s):
    return EPOCHE + dt.timedelta(seconds=float(s))


def rayleigh(x, umlaeufe):
    """Z je Umlauf für die Zeiten x (Sekunden): |Σ exp(2πi·x/C)|² / n."""
    x = np.asarray(x, dtype=float)
    if not len(x):
        return np.zeros(len(umlaeufe))
    e = np.exp(2j * np.pi * np.outer(1.0 / np.asarray(umlaeufe, dtype=float), x)).sum(1)
    return np.abs(e) ** 2 / len(x)


def zerlegen(s):
    """Sekunden seit EPOCHE -> (Tag, Sekunde des Tages, Stunde, Wochentag 0=Mo)."""
    tag = np.floor(np.asarray(s) / 86400.0).astype(int)
    sod = np.asarray(s) - tag * 86400.0
    return tag, sod, (sod // 3600).astype(int), (tag + 2) % 7


def tagestyp(wochentag):
    return np.where(wochentag < 5, "werktags", np.where(wochentag == 5, "samstags", "sonntags"))


def programme(b, schnell=SCHNELL):
    """b: Array (Sekunden, v, Datei, kommend 1/0). {(richtung, tagestyp, stunde): (umlauf, z, median, tage)}."""
    C = np.arange(UMLAEUFE[0], UMLAEUFE[1] + 1, dtype=float)
    tag, sod, h, wd = zerlegen(b[:, 0])
    typ = tagestyp(wd)
    out = {}
    for rk, rn in ((1, "kommend"), (0, "gehend")):
        for ty in ("werktags", "samstags"):
            for hh in range(*STUNDEN):
                m = (b[:, 3] == rk) & (typ == ty) & (h == hh) & (b[:, 1] >= schnell)
                zs = []
                for d in np.unique(tag[m]):
                    x = sod[m & (tag == d)]
                    if len(x) >= MIN_JE_STUNDE:
                        zs.append(rayleigh(x, C))
                if len(zs) < MIN_TAGE:
                    continue
                zm = np.mean(zs, 0)
                i = int(np.argmax(zm))
                out[(rn, ty, hh)] = (int(C[i]), float(zm[i]), float(np.median(zm)), len(zs))
    return out


def treffer(prog):
    return {k: v for k, v in prog.items() if v[1] > TREFFER_FAKTOR * v[2] + TREFFER_PLUS}


def hauptumlauf(prog):
    """Häufigster Umlauf der Treffer -> (umlauf, richtung, {(tagestyp, stunde)}) oder None."""
    tr = treffer(prog)
    if not tr:
        return None
    umlauf, n = collections.Counter(v[0] for v in tr.values()).most_common(1)[0]
    if n < MIN_TREFFER:
        return None
    richtung = collections.Counter(k[0] for k, v in tr.items() if v[0] == umlauf).most_common(1)[0][0]
    stunden = {(k[1], k[2]) for k, v in tr.items() if v[0] == umlauf and k[0] == richtung}
    return umlauf, richtung, stunden


def gang(sod, tag, umlauf):
    """Kohärente Schätzung Phase(Tag) = phase0 + gang·(Tag - tag0). Gibt dict oder None."""
    if len(sod) < MIN_GANG_FAHRZEUGE:
        return None
    t0 = int(tag.min())
    dd = (tag - t0).astype(float)
    G = np.arange(GANG_BEREICH[0], GANG_BEREICH[1] + 1e-9, GANG_BEREICH[2])
    best = None
    for g in G:  # Schleife statt Matrix: Speicher bleibt klein
        e = np.exp(2j * np.pi * (sod - g * dd) / umlauf).sum()
        if best is None or abs(e) > abs(best[1]):
            best = (g, e)
    g, e = best
    abw = []
    for d in np.unique(dd):
        y = sod[dd == d]
        if len(y) >= 20:
            ed = np.exp(2j * np.pi * (y - g * d) / umlauf).sum()
            abw.append(np.angle(ed / e) / (2 * np.pi) * umlauf)
    return {"gang_s_je_tag": round(float(g), 2), "phase0_s": round(float((np.angle(e) / (2 * np.pi) * umlauf) % umlauf), 1),
            "tag0": t0, "tage": len(abw), "streuung_s": round(float(np.std(abw)), 1) if abw else None,
            "z": round(float(abs(e) ** 2 / len(sod)), 1), "fahrzeuge": int(len(sod))}


def schnell_ab(limit):
    """Schneller Verkehr für die Zeitfenster: ab max(SCHNELL, 0,6 * Tempolimit) km/h (wie tools/verhalten/takt.py)."""
    return max(SCHNELL, 0.6 * limit) if limit else SCHNELL


def plan(prog):
    """{(tagestyp, stunde): umlauf} aus den Treffern: je Stunde der Umlauf mit dem größten Z, nur Umläufe mit mindestens MIN_TREFFER Stunden."""
    tr = treffer(prog)
    oft = {c for c, n in collections.Counter(v[0] for v in tr.values()).items() if n >= MIN_TREFFER}
    best = {}
    for (rn, ty, hh), v in tr.items():
        if v[0] in oft and ((ty, hh) not in best or v[1] > best[(ty, hh)][1]):
            best[(ty, hh)] = (v[0], v[1], rn)
    return {k: v[0] for k, v in best.items()}, {k: v[2] for k, v in best.items()}


def phasen_je_tag(sod, tag, umlauf, w=TAG_FENSTER):
    """{Tag: Phase (s)} für die Zeiten sod (Sekunden des Tages) der Bezugsrichtung: kohärent über den Tag und bis zu w Tage davor und danach,
    mit linearem Gang im Fenster. Phase = Lage der Pulkmitte (s ab Mitternacht, modulo Umlauf)."""
    G = np.arange(GANG_BEREICH[0], GANG_BEREICH[1] + 1e-9, 0.05)
    tage = [int(d) for d in np.unique(tag)]
    je = {d: sod[tag == d] for d in tage}
    out = {}
    for d in tage:
        if len(je[d]) < MIN_TAG_FAHRZEUGE:
            continue
        nb = [x for x in tage if abs(x - d) <= w]
        x = np.concatenate([je[n] for n in nb])
        dd = np.concatenate([np.full(len(je[n]), n - d, dtype=float) for n in nb])
        e = np.exp(2j * np.pi * (x[None, :] - G[:, None] * dd[None, :]) / umlauf).sum(1)
        i = int(np.argmax(np.abs(e)))
        out[d] = float((np.angle(e[i]) / (2 * np.pi) * umlauf) % umlauf)
    return out


def phase_der_fahrzeuge(sod, tag, phasen, umlauf):
    """Phase jedes Fahrzeugs (s nach der Pulkmitte, 0 bis Umlauf) oder nan ohne Phase für den Tag."""
    p = np.array([phasen.get(int(d), np.nan) for d in tag])
    return (sod - p) % umlauf


def profil(ph, v, umlauf, tage):
    """Phasenbild: Fahrzeuge je Tag in PROFIL_S-Klassen der Phase (Zeilen) und Tempobändern (Spalten)."""
    nz = int(math.ceil(umlauf / PROFIL_S))
    out = np.zeros((nz, len(BAENDER)))
    ok = np.isfinite(ph)
    zi = np.minimum((ph[ok] // PROFIL_S).astype(int), nz - 1)
    bi = np.searchsorted(BAENDER, v[ok], side="right") - 1
    np.add.at(out, (zi, bi), 1)
    return (out / max(tage, 1)).round(2).tolist()


def _stufe(h, umlauf):
    """Stufenmodell auf dem Histogramm h (Ankünfte je ganzer Sekunde im Umlauf): Block (Beginn a, Länge L) mit konstanter hoher Rate, außen
    konstante niedrige Rate; maximale Poisson-Likelihood unter FENSTER_ANTEIL. (a, L, Rate innen, Rate außen) oder None."""
    n = int(umlauf)
    c = np.concatenate([[0.0], np.cumsum(np.r_[h, h])])
    N = h.sum()
    Ls = np.arange(int(math.ceil(FENSTER_ANTEIL[0] * n)), int(FENSTER_ANTEIL[1] * n) + 1)
    a = np.arange(n)
    n1 = c[a[:, None] + Ls[None, :]] - c[a][:, None]
    n2 = N - n1
    with np.errstate(divide="ignore", invalid="ignore"):
        ll = np.where(n1 > 0, n1 * np.log(n1 / Ls), 0) + np.where(n2 > 0, n2 * np.log(n2 / (n - Ls)), 0)
    ll = np.where(n1 / Ls > n2 / (n - Ls), ll, -np.inf)  # innen die hohe Rate
    if not np.isfinite(ll).any():
        return None
    i, j = np.unravel_index(int(np.argmax(ll)), ll.shape)
    return int(i), int(Ls[j]), float(n1[i, j] / Ls[j]), float(n2[i, j] / (n - Ls[j]))


def zeitfenster(ph, umlauf, tage=None, rng=None):
    """Geschätzte Grünphase am Display aus den Phasen ph der schnellen Fahrzeuge: Stufenmodell (_stufe), ein Block mit hoher und der Rest mit
    niedriger Ankunftsrate. Keine Grünphase unter MIN_GANG_FAHRZEUGE Fahrzeugen oder mit Raten-Verhältnis unter FENSTER_KONTRAST. Mit tage
    (Tag je Fahrzeug): Unsicherheit von Beginn und Länge als Standardabweichung über BOOTSTRAP Ziehungen der Tage.
    {von_s, bis_s, laenge_s, kontrast[, von_unsicher_s, laenge_unsicher_s]} oder None."""
    n = int(umlauf)
    ok = np.isfinite(ph)
    ph = ph[ok]
    if len(ph) < MIN_GANG_FAHRZEUGE:
        return None
    s = _stufe(np.bincount(ph.astype(int) % n, minlength=n).astype(float), umlauf)
    if not s or s[2] < FENSTER_KONTRAST * s[3]:
        return None
    von, L, r1, r2 = s
    out = {"von_s": von, "bis_s": (von + L) % n, "laenge_s": L, "kontrast": round(r1 / r2, 2) if r2 > 0 else None}
    if tage is not None:
        tg = np.asarray(tage)[ok]
        ds = np.unique(tg)
        H = np.zeros((len(ds), n))
        np.add.at(H, (np.searchsorted(ds, tg), ph.astype(int) % n), 1)
        rng = rng or np.random.RandomState(0)
        vs, ls = [], []
        for _ in range(BOOTSTRAP):
            x = _stufe(H[rng.randint(0, len(ds), len(ds))].sum(0), umlauf)
            if x:
                vs.append(wickeln(x[0] - von, umlauf))
                ls.append(x[1] - L)
        if vs:
            out["von_unsicher_s"] = round(float(np.std(vs)), 1)
            out["laenge_unsicher_s"] = round(float(np.std(ls)), 1)
    return out


def scheibe(ph, fenster, umlauf):
    """Zeitscheibe je Fahrzeug: 'gruen' (in der geschätzten Grünphase), dazu 'kern' (True: ohne die ersten RAND_VORN und letzten RAND_HINTEN
    Sekunden), 'rot' (außerhalb), None ohne Phase. Gibt (Scheibe, Kern) zurück."""
    out = np.full(len(ph), None, dtype=object)
    ok = np.isfinite(ph)
    rel = (ph - fenster["von_s"]) % umlauf
    L = fenster["laenge_s"]
    out[ok] = "rot"
    out[ok & (rel < L)] = "gruen"
    kern = ok & (rel >= RAND_VORN) & (rel < L - RAND_HINTEN)
    return out, kern


def richtung_z(sod, tag, m, umlauf):
    """Median über die Tage des Rayleigh-Maßes Z der Fahrzeuge m beim Umlauf (je Tag mit mindestens MIN_TAG_FAHRZEUGE), sonst None.
    Ohne Takt liegt Z um 1; unabhängig von der Phase."""
    zs = [rayleigh(sod[m & (tag == d)], np.array([float(umlauf)]))[0] for d in np.unique(tag[m]) if (m & (tag == d)).sum() >= MIN_TAG_FAHRZEUGE]
    return float(np.median(zs)) if zs else None


def takte(b, prog, limit):
    """Je Umlauf des Programmplans: Stunden, Bezugsrichtung, Phase je Tag, Phasenbild und Zeitfenster je Richtung."""
    pl, richt = plan(prog)
    tag, sod, h, wd = zerlegen(b[:, 0])
    typ = tagestyp(wd)
    out = []
    for umlauf in sorted(set(pl.values())):
        stunden = sorted(k for k, c in pl.items() if c == umlauf)
        rn = collections.Counter(richt[k] for k in stunden).most_common(1)[0][0]
        im = np.array([(t, x) in set(stunden) for t, x in zip(typ, h)], dtype=bool)
        ref = im & (b[:, 3] == (1 if rn == "kommend" else 0)) & (b[:, 1] >= SCHNELL)
        ph_tag = phasen_je_tag(sod[ref], tag[ref], float(umlauf))
        if not ph_tag:
            continue
        ph = np.where(im, phase_der_fahrzeuge(sod, tag, ph_tag, float(umlauf)), np.nan)
        n_tage = len(ph_tag)
        x = {"umlauf_s": umlauf, "bezug": rn, "stunden": [{"tagestyp": t, "stunde": s_} for t, s_ in stunden],
             "tage": {zeitpunkt(d * 86400).date().isoformat(): round(p, 1) for d, p in sorted(ph_tag.items())},
             "profil": {}, "fenster": {}, "profil_klasse_s": PROFIL_S, "baender_kmh": list(BAENDER)}
        x["takt_z"], x["profil_null_s"], eigene = {}, {}, {}
        for rk, r in ((1, "kommend"), (0, "gehend")):
            m = b[:, 3] == rk
            z = richtung_z(sod, tag, im & m & (b[:, 1] >= SCHNELL), umlauf)
            x["takt_z"][r] = None if z is None else round(z, 1)
            eigen = z is not None and z >= MIN_RICHTUNG_Z  # die Richtung zeigt den Takt selbst, nicht nur über die Phase der anderen
            ms = m & (b[:, 1] >= schnell_ab(limit))
            x["fenster"][r] = zeitfenster(ph[ms], umlauf, tag[ms]) if eigen else None
            if eigen:
                mr = im & m & (b[:, 1] >= SCHNELL)
                eigene[r] = phasen_je_tag(sod[mr], tag[mr], float(umlauf))
        for rk, r in ((1, "kommend"), (0, "gehend")):  # Phasenbild: Klassen ab dem Beginn der geschätzten Grünphase (der Richtung, sonst der Bezugsrichtung)
            f = x["fenster"][r] or x["fenster"][rn]
            null = f["von_s"] if f else 0
            m = b[:, 3] == rk
            x["profil_null_s"][r] = null
            x["profil"][r] = profil((ph[m] - null) % umlauf, b[m, 1], umlauf, n_tage)
        if len(eigene) == 2:  # beide Richtungen getaktet: Versatz der Pulks (gehend - kommend), an Tagen mit beiden Phasen
            gem = sorted(set(eigene["kommend"]) & set(eigene["gehend"]))
            if gem:
                d = np.array([wickeln(eigene["gehend"][k] - eigene["kommend"][k], umlauf) for k in gem])
                q1, q3 = np.percentile(d, [25, 75])
                x["versatz_gehend_s"] = {"median": round(float(np.median(d)), 1), "iqr": round(float(q3 - q1), 1), "tage": len(gem)}
        out.append(x)
    return out


def phase_am(gg, tag, umlauf):
    """Phase (s, mod Umlauf) der Geraden am Tag (Bruchteile erlaubt)."""
    return (gg["phase0_s"] + gg["gang_s_je_tag"] * (tag - gg["tag0"])) % umlauf


def wickeln(x, umlauf):
    return (x + umlauf / 2.0) % umlauf - umlauf / 2.0


def sprung(alt, neu, grenze_tag, alt_gestellt_tag, umlauf):
    """Phasensprung an einer Dateigrenze und der Sprung, den das Stellen der alten Uhr auf richtige Zeit ergäbe (beides mod Umlauf)."""
    gemessen = wickeln(phase_am(neu, grenze_tag, umlauf) - phase_am(alt, grenze_tag, umlauf), umlauf)
    erwartet = wickeln(-alt["gang_s_je_tag"] * (grenze_tag - alt_gestellt_tag), umlauf)
    return {"sprung_s": round(float(gemessen), 1), "erwartet_s": round(float(erwartet), 1),
            "abweichung_s": round(float(wickeln(gemessen - erwartet, umlauf)), 1)}


def abschnitt_auswerten(b, dateien, datei_start, limit=None):
    """b: Array eines Abschnitts. dateien: Namen je Datei-Index; datei_start: erster Eintrag je Datei-Index (Sekunden)."""
    prog = programme(b)
    haupt = hauptumlauf(prog)
    out = {"programme": [{"richtung": k[0], "tagestyp": k[1], "stunde": k[2], "umlauf_s": v[0], "z": round(v[1], 2),
                          "z_median": round(v[2], 2), "tage": v[3]} for k, v in sorted(treffer(prog).items())]}
    if not haupt:
        return out
    umlauf, richtung, stunden = haupt
    out.update({"umlauf_s": umlauf, "richtung": richtung,
                "stunden": [{"tagestyp": t, "stunde": h} for t, h in sorted(stunden)]})
    tag, sod, h, wd = zerlegen(b[:, 0])
    typ = tagestyp(wd)
    im = np.array([(t, x) in stunden for t, x in zip(typ, h)], dtype=bool)
    ref = im & (b[:, 3] == (1 if richtung == "kommend" else 0)) & (b[:, 1] >= SCHNELL)
    gaenge = []
    for fi in sorted(np.unique(b[:, 2]).astype(int)):
        q = ref & (b[:, 2] == fi)
        gg = gang(sod[q], tag[q], umlauf)
        if not gg:
            continue
        gg.update({"datei": dateien[fi], "datei_index": fi, "von": zeitpunkt(b[q][0, 0]).isoformat(timespec="seconds"),
                   "bis": zeitpunkt(b[q][-1, 0]).isoformat(timespec="seconds")})
        gaenge.append(gg)
    gaenge.sort(key=lambda g: g["von"])  # Dateien nach Zeit, nicht nach Index (Index folgt der Ordnerliste)
    out["gang"] = [g for g in gaenge if g["tage"] >= MIN_GANG_TAGE]
    grenzen = []
    fuer_sprung = [g for g in gaenge if g["tage"] >= MIN_SPRUNG_TAGE]
    for alt, neu in zip(fuer_sprung, fuer_sprung[1:]):
        grenze = datei_start[neu["datei_index"]] / 86400.0
        gestellt = datei_start[alt["datei_index"]] / 86400.0
        x = sprung(alt, neu, grenze, gestellt, umlauf)
        x.update({"alte_datei": alt["datei"], "neue_datei": neu["datei"], "grenze": zeitpunkt(grenze * 86400).isoformat(timespec="seconds"),
                  "alte_uhr_gestellt": zeitpunkt(gestellt * 86400).isoformat(timespec="seconds"),
                  "tage_seit_stellen": round(grenze - gestellt, 1), "tage_alt": alt["tage"], "tage_neu": neu["tage"]})
        grenzen.append(x)
    out["grenzen"] = grenzen
    out["takte"] = takte(b, prog, limit)
    for g in gaenge:
        del g["datei_index"], g["tag0"], g["phase0_s"]
    return out


def geraete_stroeme(auswertung, wurzel, bew):
    """{Gerät: (Array (Sekunden, v, Datei-Index, kommend), [Dateiname rel/datei], {Index: erster Eintrag})}."""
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
        a = np.array([(sekunden(t), v, i, 1) for t, v, i in s] + [(sekunden(t), v, i, 0) for t, v, i in r], dtype=float).reshape(-1, 4)
        a = a[np.argsort(a[:, 0], kind="stable")]
        start = {int(i): float(a[a[:, 2] == i, 0].min()) for i in np.unique(a[:, 2])}
        out[g] = (a, ["%s/%s" % (d["rel"], d["datei"]) for d in dateien], start)
    return out


CODE = None


def code():
    """Hash dieses Skripts: Ändert sich das Verfahren, rechnet der Zwischenspeicher jeden Abschnitt neu."""
    global CODE
    if CODE is None:
        import zwischenspeicher
        CODE = zwischenspeicher.code_hash(os.path.abspath(__file__))
    return CODE


def cache_schluessel(b, dateien, datei_start, limit):
    """Schlüssel eines Abschnitts aus seinen Eingaben: Fahrzeuge (Sekunden, v, Datei, Richtung), Name und erster Eintrag der beteiligten
    Dateien, Tempolimit und Code. Gleicher Schlüssel, gleiches Ergebnis."""
    import zwischenspeicher
    idx = sorted(int(i) for i in np.unique(b[:, 2]))
    zusatz = [(dateien[i], datei_start[i]) for i in idx]
    return zwischenspeicher.inhalts_hash(np.ascontiguousarray(b, dtype=float).tobytes(), zusatz, limit, code())


def abschnitte_rechnen(einsaetze, stroeme, cache=None, nur=None, ausgabe=sys.stderr):
    """Takt je Abschnitt aller eigenen Auswertungen einsaetze (einsaetze.json oder einsaetze.bilden) aus den Strömen (geraete_stroeme).
    Mit cache (Ordner) kommen Abschnitte mit unveränderten Eingaben aus der Ebene "ampeltakt" des Zwischenspeichers, auch solche ohne
    Takt. Gibt (Abschnitte mit Takt, benutzte Einträge des Zwischenspeichers, Zahl gerechnet, Zahl aus dem Zwischenspeicher) zurück."""
    import zwischenspeicher
    sp = zwischenspeicher.Zwischenspeicher(cache) if cache else None
    abschnitte, gerechnet, gespeichert = [], 0, 0
    for e in einsaetze:
        if nur and not nur(e["id"]):
            continue
        if e["geraet"] not in stroeme:
            continue
        arr, dateien, start = stroeme[e["geraet"]]
        for ab in e["abschnitte"]:
            von, bis = sekunden(dt.datetime.fromisoformat(ab["von"])), sekunden(dt.datetime.fromisoformat(ab["bis"]))
            b = arr[(arr[:, 0] >= von) & (arr[:, 0] < bis)]
            if len(b) < 1000:
                continue
            x = None
            if sp:
                schl = cache_schluessel(b, dateien, start, e["limit"])
                x = sp.holen("ampeltakt", schl)
            if x is None:
                x = json.loads(json.dumps(abschnitt_auswerten(b, dateien, start, e["limit"])))
                gerechnet += 1
                if sp:
                    sp.speichern("ampeltakt", schl, x)
            else:
                gespeichert += 1
            if not x.get("umlauf_s"):
                continue
            x = dict({"eigen_id": e["id"], "abschnitt": ab["nr"], "geraet": e["geraet"], "limit": e["limit"], "von": ab["von"], "bis": ab["bis"]}, **x)
            abschnitte.append(x)
            print("%s|%d  Umlauf %d s (%s), Gang: %s" % (e["id"], ab["nr"], x["umlauf_s"], x["richtung"],
                  ", ".join("%+.2f" % g["gang_s_je_tag"] for g in x["gang"])), file=ausgabe)
    return abschnitte, (sp.benutzt if sp else set()), gerechnet, gespeichert


def ergebnis(abschnitte):
    """Inhalt von ampeltakt.json."""
    return {"erzeugt_von": "tools/verhalten/ampeltakt.py",
            "hinweis": "Eigene Berechnung, nicht amtlich. Takt fester Ampelprogramme je Abschnitt einer eigenen Auswertung (Programmplan, Phase je "
                       "Tag, Phasenbild, Zeitfenster des schnellen Verkehrs) und Gang der Geräteuhr; Zeiten in Ortszeit.",
            "verfahren": {"umlaeufe_s": list(UMLAEUFE), "stunden": list(STUNDEN), "schnell_ab_kmh": SCHNELL,
                          "treffer": "Z > %g * Median + %g, mindestens %d Tage" % (TREFFER_FAKTOR, TREFFER_PLUS, MIN_TAGE),
                          "min_treffer": MIN_TREFFER, "min_gang_tage": MIN_GANG_TAGE, "min_sprung_tage": MIN_SPRUNG_TAGE},
            "abschnitte": abschnitte}


def schreiben(pfad, erg):
    with open(pfad, "w", encoding="utf-8", newline="\n") as fh:
        json.dump(erg, fh, ensure_ascii=False, indent=1)
        fh.write("\n")


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--auswertung", required=True)
    ap.add_argument("--metadaten", default=os.path.join(HIER, "belege", "metadaten.json"))
    ap.add_argument("--daten", default=HIER)
    ap.add_argument("--cache")
    ap.add_argument("--json", required=True, help="Ausgabe, z. B. _vorschau/ampeltakt.json")
    ap.add_argument("--nur", help="nur eigene Auswertungen, deren ID dies enthält (mehrere durch Komma getrennt)")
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
    nur = None
    if a.nur:
        teile = [t for t in a.nur.split(",") if t]
        nur = lambda i: any(t in i for t in teile)  # noqa: E731
    abschnitte, _, _, _ = abschnitte_rechnen(out["einsaetze"], geraete_stroeme(auswertung, a.daten, bew), a.cache, nur)
    schreiben(a.json, ergebnis(abschnitte))


if __name__ == "__main__":
    main()
