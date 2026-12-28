# SPDX-License-Identifier: MIT
"""Zeitscheiben nach dem Ampeltakt für die Auswahl „Ampelphase“ der Detailseite (docs/kreuzungen.md, Abschnitt „Verkehrstaktung“).

Zuerst sucht dieser Schritt in jedem Abschnitt jeder eigenen Auswertung den Takt fester Ampelprogramme (tools/verhalten/ampeltakt.py) und
schreibt ihn nach ampeltakt.json neben die auswertung.json (Abschnitt „Verkehrstaktung“, seiten_bauen.py). Mit --cache kommt das Ergebnis
eines Abschnitts aus dem Zwischenspeicher, solange seine Fahrzeuge, Dateien, sein Tempolimit und tools/verhalten/ampeltakt.py gleich sind.

Für jede eigene Auswertung, deren Ordner laut belege/osm-umfeld.json eine Kreuzung mit Ampel (Signalanlage auf einem Arm der Messstraße)
bis zum Radius des Umfelds hat und für die der Takt ein Zeitfenster des schnellen Verkehrs in einer Richtung kennt,
teilt dieser Schritt die Fahrzeuge dieser Richtung nach ihrer Lage im Umlauf (Phase je Tag aus dem Takt):

  gruen     geschätzte Grünphase (tools/verhalten/ampeltakt.py: Stufenmodell der schnellen Ankünfte)
  kern      dieselbe ohne die ersten 10 und die letzten 5 Sekunden (Anfahren, Bremsen, Abbieger am Ende)
  rot       außerhalb der geschätzten Grünphase
  takt      alle Phasen (Grün und Rot zusammen)

Es zählen nur vollständig aufgezeichnete Stunden der Auswertung (Aggregat aus einsaetze.py), die Programmstunden des Takts sind und deren
Tag eine Phase hat. Jede Scheibe zählt von einer Stunde nur ihren Anteil am Umlauf (tage): Raten je Stunde
gelten je Stunde dieser Phase und sind zwischen den Scheiben vergleichbar. Die Scheiben brauchen die einzelnen Fahrzeuge, der Rauschboden ist aber eine Schätzung je Stunde und km/h (Fahrzeuge
der Stunde weniger die bereinigten des Aggregats). Phantome folgen keiner Ampel: Jede Scheibe verliert davon ihren Anteil am Umlauf
(Grünphase: ihre Länge / Umlauf, ohne Ränder: (Länge - 15 s) / Umlauf, Rotphase: der Rest), höchstens so viel, wie sie hat. Die Zellen (Tagschlüssel|Stunde wie gruppen.zellen_json, auch nur trockene Stunden) kommen unter "ampel" in
einsaetze-zellen.json, je Abschnitt und für die Richtung gehend getrennt.

Weil hier die einzelnen Fahrzeuge jeder eigenen Auswertung vorliegen, schätzt der Schritt auch, wie viele Fahrzeuge bei dichtem Verkehr fehlen
(saettigung.py, saettigung.json).

  python3 -I ampelphasen.py --auswertung _site/auswertung.json --aggregat _aggregat [--cache .zwischenspeicher]
"""
import argparse
import collections
import datetime as dt
import json
import os
import sys

HIER = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HIER, "tools", "verhalten"))
import ampeltakt as A  # noqa: E402
import gruppen  # noqa: E402
import rauschen  # noqa: E402
import saettigung  # noqa: E402

np = A.np
SCHEIBEN = ("gruen", "kern", "rot")  # geschätzte Grünphase, dieselbe ohne die Ränder (ampeltakt.RAND_VORN, RAND_HINTEN), außerhalb
ZU_SCHEIBEN = {"gruen_kern": ("gruen", "kern", "takt"), "gruen_rand": ("gruen", "takt"), "rot": ("rot", "takt")}


def ampel_in_der_naehe(umfeld):
    """{Ordner} mit mindestens einer Kreuzung mit Ampel auf einem Arm der Messstraße im Umfeld."""
    return {x["standort"] for x in umfeld.get("standorte") or () if any(k.get("ampel") for k in x.get("kreuzungen") or ())}


def stunden_der_zeilen(zeilen):
    """Aus Aggregatzeilen [Datum, Stunde, Versatz, Abschnitt, voll, Regenklasse, flach, Fenster ohne Regen, ...] (einsaetze.py):
    {Abschnitt: {(Datum, Stunde): Bitmaske der 10-Minuten-Fenster ohne Regen}}, nur volle Stunden. Ohne Maske (aeltere Zeilen) aus der Regenklasse."""
    import dsd2csv
    out = collections.defaultdict(dict)
    for z in zeilen or ():
        if z[4]:
            m = z[7] if len(z) > 7 and z[7] is not None else dsd2csv.maske_aus_klasse(z[5])
            out[z[3]][(dt.date.fromisoformat(z[0]), z[1])] = m
    return out


def anteile(laenge, umlauf):
    """Anteil jeder Scheibe am Umlauf: so viel einer Stunde zählt für sie, und so viel vom Rauschboden fällt in sie (Phantome folgen keiner
    Ampel)."""
    kern = max(laenge - A.RAND_VORN - A.RAND_HINTEN, 0)
    return {"gruen": laenge / umlauf, "kern": kern / umlauf, "rot": (umlauf - laenge) / umlauf, "takt": 1.0}


def scheiben_je_fahrzeug(s, takte, richtung):
    """Scheibe jedes Fahrzeugs (Sekunden s) nach den Takten eines Abschnitts (None außerhalb der Programmstunden, ohne Phase oder geschätzte Grünphase)
    und {(Datum, Stunde): Anteile der Scheiben am Umlauf} der Stunden, in denen ein Fahrzeug eine Scheibe hat."""
    tag, sod, h, wd = A.zerlegen(s)
    typ = A.tagestyp(wd)
    out = np.full(len(s), None, dtype=object)
    stunden_anteile = {}
    for t in takte:
        f = (t.get("fenster") or {}).get(richtung)
        if not f:
            continue
        umlauf = float(t["umlauf_s"])
        stunden = {(x["tagestyp"], x["stunde"]) for x in t["stunden"]}
        phasen = {int(A.sekunden(dt.datetime.fromisoformat(d)) // 86400): p for d, p in t["tage"].items()}
        im = np.array([(a, b) in stunden for a, b in zip(typ, h)], dtype=bool)
        if not im.any():
            continue
        ph = np.where(im, A.phase_der_fahrzeuge(sod, tag, phasen, umlauf), np.nan)
        sc, kern = A.scheibe(ph, f, umlauf)
        gr = np.array([x == "gruen" for x in sc], dtype=bool)
        sc[gr & kern] = "gruen_kern"
        sc[gr & ~kern] = "gruen_rand"
        out[im] = sc[im]
        ant = anteile(f["laenge_s"], umlauf)
        for d, x in {(int(d), int(x)) for d, x, ok in zip(tag, h, im & np.isfinite(ph)) if ok}:
            stunden_anteile[(A.zeitpunkt(d * 86400).date(), x)] = ant
    return out, stunden_anteile


def rauschen_je_stunde(s, v, zeilen):
    """{(Datum, Stunde): {km/h: herausgerechnet}}: Fahrzeuge der Richtung (s, v) je Stunde und km/h weniger die bereinigten des Aggregats."""
    roh = collections.defaultdict(collections.Counter)
    for x, w in zip(s, v):
        t = A.zeitpunkt(x)
        roh[(t.date(), t.hour)][int(w)] += 1
    out = {}
    for z in zeilen or ():
        k = (dt.date.fromisoformat(z[0]), z[1])
        sauber = dict(zip(z[6][0::2], z[6][1::2]))
        weg = {w: n - sauber.get(w, 0) for w, n in roh.get(k, {}).items() if n > sauber.get(w, 0)}
        if weg:
            out[k] = weg
    return out


def zellen(s, v, sc, stunden, filter_=None, stunden_anteile=None, rausch=None):
    """{Scheibe: {tage, z, r}} wie gruppen.zellen_json: Fahrzeuge (Sekunden s, km/h v, Scheibe sc) in den Stunden 'stunden' (Datum, Stunde),
    die eine Scheibe haben; abgedeckte Stunden = Stunden, in denen mindestens ein Fahrzeug eine Scheibe hat (Programmstunde mit Phase).
    rausch: der Rauschboden je Stunde und km/h (rauschen_je_stunde); jede Scheibe verliert davon ihren Anteil am Umlauf (stunden_anteile),
    höchstens so viel, wie sie in der Zelle hat. Der Abzug steht unter r. filter_: nur die 10-Minuten-Fenster (Datum, Stunde, Fenster), für
    die er True liefert (dsd2csv.wetter_filter); eine Stunde zählt dann mit ihrem Teil, ihr Rauschboden ebenso."""
    zeiten = [A.zeitpunkt(x) for x in s]
    D_stunden = {(t.date(), t.hour): 1.0 for t, x in zip(zeiten, sc) if x is not None and (t.date(), t.hour) in stunden}
    if filter_ is not None:  # 10-Minuten-Fenster (Datum, Stunde, Fenster): die Stunde zaehlt mit ihrem Teil
        D_stunden = {k: n / rauschen.FENSTER_JE_STUNDE for k, n in
                     ((k, sum(1 for f in range(rauschen.FENSTER_JE_STUNDE) if filter_(k + (f,)))) for k in D_stunden) if n}
    if not D_stunden:
        return None
    ts = {}
    namen = SCHEIBEN + ("takt",)
    D = {k: collections.Counter() for k in namen}  # Stunden je Zelle, für jede Scheibe nur ihr Anteil am Umlauf: Raten je Stunde dieser Phase
    for (d, h), teil in D_stunden.items():
        if d not in ts:
            ts[d] = gruppen.tagschluessel(dt.datetime(d.year, d.month, d.day))
        ant = (stunden_anteile or {}).get((d, h))
        for k in namen:
            D[k][(ts[d], h)] += (ant[k] if ant else 1.0) * teil
    z = {k: collections.defaultdict(collections.Counter) for k in namen}
    for t, x, w in zip(zeiten, sc, v):
        if x is None or (t.date(), t.hour) not in D_stunden or (filter_ is not None and not filter_(rauschen.fenster_von(t))):
            continue
        zelle = (ts[t.date()], t.hour)
        for k in ZU_SCHEIBEN[x]:
            z[k][zelle][int(w)] += 1
    erwartet = {k: collections.defaultdict(collections.Counter) for k in namen}
    for (d, h), weg in (rausch or {}).items():
        if (d, h) not in D_stunden or (d, h) not in (stunden_anteile or {}):
            continue
        for k, anteil in stunden_anteile[(d, h)].items():
            for w, n in weg.items():
                erwartet[k][(ts[d], h)][w] += n * anteil * D_stunden[(d, h)]
    out = {}
    for k in namen:
        r = collections.defaultdict(collections.Counter)
        for zelle, c in erwartet[k].items():
            for w, n in c.items():
                ab = min(int(round(n)), z[k][zelle].get(w, 0))
                if ab:
                    r[zelle][w] = ab
                    z[k][zelle][w] -= ab
                    if not z[k][zelle][w]:
                        del z[k][zelle][w]
        out[k] = gruppen.zellen_json({"D": {x: n * rauschen.FENSTER_JE_STUNDE for x, n in D[k].items()}, "z": z[k], "r": r})
    return out


def einfuegen(daten, x):
    """Scheiben x (aus seite_aus_scheiben) in die Datentabelle daten (einsaetze-zellen.json) unter "ampel", im Ganzen und je Abschnitt."""
    daten["ampel"] = x["ganz"]
    for a in daten.get("abschnitte") or ():
        if a["nr"] in x:
            a["ampel"] = x[a["nr"]]


def takt_rechnen(einsaetze, stroeme, pfad, cache=None):
    """Takt je Abschnitt aller eigenen Auswertungen (tools/verhalten/ampeltakt.py), nach pfad geschrieben. Mit cache rechnet er nur
    Abschnitte neu, deren Fahrzeuge, Dateien, Tempolimit oder Verfahren sich geändert haben, und räumt die übrigen Einträge der Ebene
    "ampeltakt" weg. Gibt den Inhalt der Datei zurück."""
    liste, benutzt, neu, alt = A.abschnitte_rechnen(einsaetze, stroeme, cache)
    erg = A.ergebnis(liste)
    A.schreiben(pfad, erg)
    weg = 0
    if cache:
        import zwischenspeicher
        weg = zwischenspeicher.Zwischenspeicher(cache).aufraeumen(benutzt, nur=("ampeltakt",))
    print(f"ampeltakt: {len(liste)} Abschnitte mit Takt; {neu} Abschnitte gerechnet, {alt} aus dem Zwischenspeicher, {weg} veraltete "
          f"entfernt", file=sys.stderr)
    return erg


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--auswertung", required=True)
    ap.add_argument("--aggregat", required=True, help="Ordner mit einsaetze.aggregat.json und einsaetze-gehend.aggregat.json")
    ap.add_argument("--zellen", help="einsaetze-zellen.json (Standard: neben der auswertung.json); wird ergänzt")
    ap.add_argument("--einsaetze", help="einsaetze.json (Standard: neben der auswertung.json)")
    ap.add_argument("--metadaten", default=os.path.join(HIER, "belege", "metadaten.json"))
    ap.add_argument("--takt", help="Ausgabe des Takts je Abschnitt (Standard: ampeltakt.json neben der auswertung.json)")
    ap.add_argument("--saettigung", help="Ausgabe der Sättigung (Standard: saettigung.json neben der auswertung.json)")
    ap.add_argument("--umfeld", default=os.path.join(HIER, "belege", "osm-umfeld.json"))
    ap.add_argument("--daten", default=HIER)
    ap.add_argument("--cache")
    a = ap.parse_args()
    import bewegungen
    import seiten_bauen
    ordner_der_auswertung = os.path.dirname(a.auswertung)
    zellen_pfad = a.zellen or os.path.join(ordner_der_auswertung, "einsaetze-zellen.json")
    lies = lambda p: json.load(open(p, encoding="utf-8"))  # noqa: E731
    if np is None:
        print("ampelphasen: ohne numpy kein Takt und keine Ampelphasen", file=sys.stderr)
        return
    umfeld, metadaten = lies(a.umfeld), lies(a.metadaten)
    einsaetze = lies(a.einsaetze or os.path.join(ordner_der_auswertung, "einsaetze.json"))["einsaetze"]
    auswertung = lies(a.auswertung)
    bew, _ = bewegungen.berechnen(auswertung, a.daten, a.cache)
    stroeme = A.geraete_stroeme(auswertung, a.daten, bew)
    takt = takt_rechnen(einsaetze, stroeme, a.takt or os.path.join(ordner_der_auswertung, "ampeltakt.json"), a.cache)
    zellen_alle = lies(zellen_pfad)
    agg = {"kommend": lies(os.path.join(a.aggregat, "einsaetze.aggregat.json")),
           "gehend": lies(os.path.join(a.aggregat, "einsaetze-gehend.aggregat.json"))}
    satt = saettigung.rechnen(einsaetze, stroeme, agg, A.zeitpunkt(0))
    saettigung.schreiben(a.saettigung or os.path.join(ordner_der_auswertung, "saettigung.json"), satt)
    print(f"saettigung: {len(satt)} Auswertungen geschätzt, {sum(any(map(saettigung.gesaettigt, x.values())) for x in satt.values())} mit Hinweis", file=sys.stderr)
    mit_ampel = ampel_in_der_naehe(umfeld)
    ordner = {seiten_bauen.messung_id(rel, m["datei"]): rel for rel, s_ in metadaten["standorte"].items() for m in s_.get("messungen") or ()}
    abschnitte = collections.defaultdict(list)
    for x in takt["abschnitte"]:
        abschnitte[x["eigen_id"]].append(x)
    auftraege = [e for e in einsaetze if e["id"] in abschnitte and ordner.get(e["messung"]) in mit_ampel and zellen_alle.get(e["id"])]
    if not auftraege:
        print("ampelphasen: keine eigene Auswertung mit Ampel in der Nähe und Takt", file=sys.stderr)
        return
    for e in auftraege:
        if e["geraet"] not in stroeme:
            continue
        arr = stroeme[e["geraet"]][0]
        for richtung, rk in (("kommend", 1), ("gehend", 0)):
            daten = zellen_alle[e["id"]] if richtung == "kommend" else zellen_alle[e["id"]].get("gehend")
            if not daten:
                continue
            stunden_je = stunden_der_zeilen(agg[richtung].get(e["id"]))
            teile_s, teile_v, takte = [], [], []
            for x in abschnitte[e["id"]]:
                von, bis = A.sekunden(dt.datetime.fromisoformat(x["von"])), A.sekunden(dt.datetime.fromisoformat(x["bis"]))
                m = (arr[:, 0] >= von) & (arr[:, 0] < bis) & (arr[:, 3] == rk)
                teile_s.append(arr[m, 0])
                teile_v.append(arr[m, 1])
                takte.append((von, bis, x.get("takte") or []))
            s = np.concatenate(teile_s) if teile_s else np.zeros(0)
            v = np.concatenate(teile_v) if teile_v else np.zeros(0)
            sc = np.full(len(s), None, dtype=object)
            stunden_anteile = {}
            for von, bis, tk in takte:  # die Takte gelten je Abschnitt des Belegs
                m = (s >= von) & (s < bis)
                if m.any():
                    sc[m], ant = scheiben_je_fahrzeug(s[m], tk, richtung)
                    stunden_anteile.update(ant)
            import dsd2csv
            x = seite_aus_scheiben(s, v, sc, stunden_je, stunden_anteile, rauschen_je_stunde(s, v, agg[richtung].get(e["id"])),
                                   dsd2csv.tagesregen(ort=dsd2csv.koordinaten(ordner.get(e["messung"]))))
            if x:
                einfuegen(daten, x)
                n = sum(sum(c[1::2]) for c in x["ganz"]["kern"]["z"].values())
                print(f"{e['id']} {richtung}: Grünphase ohne Ränder {n} Fahrzeuge", file=sys.stderr)
    with open(zellen_pfad, "w", encoding="utf-8", newline="\n") as fh:
        json.dump(zellen_alle, fh, ensure_ascii=False, separators=(",", ":"))


def seite_aus_scheiben(s, v, sc, stunden_je, stunden_anteile=None, rausch=None, tagesregen=None):
    """Zellen der Scheiben einer Richtung (Scheibe sc je Fahrzeug): {"ganz": {...}, Abschnittsnummer: {...}} oder None ohne Stunde mit Scheibe.

    Je Scheibe dazu die Varianten der Auswahl "Wetter" (dsd2csv.WETTER_VARIANTEN: Stunden ohne Regen an allen Tagen, an Regentagen, an trockenen
    Tagen; tagesregen: Datum -> mm des Tages am Standort, ohne nur die erste)."""
    import dsd2csv
    alle = {k: x for d in stunden_je.values() for k, x in d.items()}
    varianten = dsd2csv.wetter_filter(alle.get, tagesregen)
    if not tagesregen:
        varianten = {"trocken": varianten["trocken"]}

    def mit_trocken(stunden):
        x = zellen(s, v, sc, stunden, None, stunden_anteile, rausch)
        if x:
            for name, f in varianten.items():
                tr = zellen(s, v, sc, stunden, f, stunden_anteile, rausch)
                for k in x:
                    if tr and tr.get(k) and tr[k]["z"]:
                        x[k][name] = tr[k]
        return x
    ganz = mit_trocken(alle)
    if not ganz:
        return None
    out = {"ganz": ganz}
    if len(stunden_je) > 1:
        for nr, st in stunden_je.items():
            x = mit_trocken(st)
            if x:
                out[nr] = x
    return out


if __name__ == "__main__":
    main()
