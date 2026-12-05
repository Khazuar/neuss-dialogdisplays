"""Menschlicher Kalender: Folgt ein Signal der Uhr (Ortszeit) oder dem Sonnenstand (UTC)? Test an der Zeitumstellung
(docs/verhalten.md, Menschlicher Kalender).

Fuer jeden Abschnitt (Vorder- und Rueckseite), der eine Zeitumstellung mit genug Tagen davor und danach enthaelt, und jeden Tempobereich:
Tagesgang in trockenen Stunden als Zwei-Wege-Modell Tag x Stunde (Poisson, je Tagtyp Werktag und Wochenende/Feiertag eine Form), einmal
nach Ortszeit, einmal nach UTC-Stunde. Menschengemachter Verkehr (Kategorie 2) behaelt seine Form in Ortszeit; was am Sonnenstand
haengt, behaelt sie in UTC; gleichmaessiges Rauschen (Kategorie 0) bevorzugt keine.

Ergebnis je Bereich: Delta = logL(Ortszeit) - logL(UTC) in nats. Beide Modelle haben gleich viele Parameter; Delta > 0 spricht fuer
Ortszeit. Massstab: dieselbe Rechnung an einem Scheindatum vier Wochen vor der Umstellung, an dem keine Uhr springt. Dort verliert jede
ausgedachte Verschiebung um eine Stunde; Delta(Massstab) zeigt, wie deutlich die Form des Bereichs eine Stunde Versatz ueberhaupt
erkennen laesst. Kennzahl `ortszeit` = Delta / Delta(Massstab): 1 = folgt ganz der Uhr, -1 = ganz dem Sonnenstand, 0 = keine
Tagesform oder beides gemischt. Tagtypen: Werktag, Werktag in Schulferien, Wochenende und Feiertag.

  NUMPY_PFAD=... python3 -I tools/verhalten/zeitumstellung.py --auswertung _vorschau/auswertung.json [--cache ZWISCHENSPEICHER] [--json z.json]
"""
import argparse
import datetime as dt
import json
import os
import sys

HIER = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
sys.path.insert(0, HIER)
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import dsd2csv  # noqa: E402
import verhalten  # noqa: E402

np = verhalten.np
FENSTER = 28          # Tage vor und nach der Umstellung
MIN_TAGE = 10         # je Seite mindestens so viele Tage mit Stunden
BEREICHE = ((0, 8), (8, 14), (14, None))
MASSSTAB = 28         # Scheindatum so viele Tage vor der echten Umstellung
MIN_MASSSTAB = 10     # darunter laesst die Form keine Stunde Versatz erkennen (nats)


def umstellungen(jahre):
    """Ortsdaten der Umstellungen (letzter Sonntag im Maerz und im Oktober)."""
    out = []
    for j in jahre:
        b, e = dsd2csv._sommerzeit_utc(j)
        out += [b.date(), e.date()]
    return out


def sommerzeit(tag):
    """Ganzer Ortstag in Sommerzeit (die Umstellungstage selbst werden nicht verwendet)."""
    b, e = dsd2csv._sommerzeit_utc(tag.year)
    return b.date() < tag < e.date()


def _zwei_wege(Y, W, runden=60):
    """Poisson Y ~ r_tag * s_stunde auf den Zellen mit W; gibt logL (ohne Konstante)."""
    r = np.maximum((Y * W).sum(1), 1e-9) / np.maximum(W.sum(1), 1)
    s = np.ones(Y.shape[1])
    for _ in range(runden):
        s = (Y * W).sum(0) / np.maximum((W * r[:, None]).sum(0), 1e-12)
        s = np.maximum(s, 1e-12)
        r = (Y * W).sum(1) / np.maximum((W * s[None, :]).sum(1), 1e-12)
        r = np.maximum(r, 1e-12)
    mu = r[:, None] * s[None, :]
    return float((W * (Y * np.log(mu) - mu)).sum())


def logl(tage, stunden, y, typ):
    """Summe der Zwei-Wege-logL je Tagtyp; tage/stunden/y/typ je Zeile."""
    ll = 0.0
    for t in np.unique(typ):
        m = typ == t
        dn = {d: i for i, d in enumerate(np.unique(tage[m]))}
        Y, W = np.zeros((len(dn), 24)), np.zeros((len(dn), 24))
        for d, h, v in zip(tage[m], stunden[m], y[m]):
            i = dn[d]
            Y[i, h] += v
            W[i, h] = 1
        ll += _zwei_wege(Y, W)
    return ll


def vergleich(M, c, wechsel, schein=None):
    """{Bereich: {...}} fuer die Umstellung am Ortsdatum wechsel. Mit schein: dieselbe Rechnung um ein Scheindatum, an dem die
    angenommene Verschiebung ausgedacht ist (Massstab)."""
    tag0 = verhalten.EPOCHE.date()
    tage = c[:, 10].astype(int)
    w = (wechsel - tag0).days
    mitte = w if schein is None else (schein - tag0).days
    m = (np.abs(tage - mitte) <= FENSTER) & (tage != mitte) & (tage != w)
    trocken = (c[:, 0] + 0.5 * (c[:, 1] + c[:, 2])) < 0.1
    m &= trocken
    vor, nach = np.unique(tage[m & (tage < mitte)]), np.unique(tage[m & (tage > mitte)])
    if len(vor) < MIN_TAGE or len(nach) < MIN_TAGE:
        return None
    h = c[m, 9].astype(int)
    if schein is None:
        off = np.array([2 if sommerzeit(tag0 + dt.timedelta(days=int(d))) else 1 for d in tage[m]])
    else:  # ausgedachte Umstellung: Versatz springt am Scheindatum in dieselbe Richtung wie bei der echten
        sz_echt = sommerzeit(wechsel + dt.timedelta(days=1))
        off = np.where(tage[m] > mitte, 2 if sz_echt else 1, 1 if sz_echt else 2)
    hu = (h - off) % 24
    typ = np.where((c[m, 12] > 0) | (c[m, 8] >= 5), 1, np.where(c[m, 11] > 0, 2, 0))
    out = {}
    B = verhalten.BREITE
    for von, bis in BEREICHE:
        y = M[m][:, von // B:(bis // B if bis else None)].sum(1)
        if y.sum() < 200:
            continue
        lo, lu = logl(tage[m], h, y, typ), logl(tage[m], hu, y, typ)
        out[f"{von}-{bis or ''}"] = {"werte": int(y.sum()), "delta": round(lo - lu, 1), "delta_je_1000": round(1000 * (lo - lu) / y.sum(), 2)}
    return {"tage_vor": int(len(vor)), "tage_nach": int(len(nach)), "bereiche": out}


def pruefen(M, c):
    tag0 = verhalten.EPOCHE.date()
    t = c[:, 10].astype(int)
    if not len(t):
        return []
    a, b = tag0 + dt.timedelta(days=int(t.min())), tag0 + dt.timedelta(days=int(t.max()))
    out = []
    for w in umstellungen(range(a.year, b.year + 1)):
        if not a <= w <= b:
            continue
        x = vergleich(M, c, w)
        if x is None:
            continue
        x["wechsel"] = w.isoformat()
        x["massstab"] = vergleich(M, c, w, schein=w - dt.timedelta(days=MASSSTAB))
        for k, v in x["bereiche"].items():
            g = ((x["massstab"] or {}).get("bereiche") or {}).get(k)
            v["ortszeit"] = round(v["delta"] / g["delta"], 2) if g and g["delta"] > MIN_MASSSTAB else None
        out.append(x)
    return out


def main():
    import fremdsignal  # Tabellen wie in einsaetze.py
    import bewegungen
    import einsaetze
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
        for seite, (M, c, _) in fremdsignal.tabellen(auftrag).items():
            x = pruefen(M, c)
            if x:
                erg[f'{e["id"]}|{seite}'] = x
    zusammenfassen(erg)
    if a.json:
        with open(a.json, "w", encoding="utf-8", newline="\n") as fh:
            json.dump(erg, fh, ensure_ascii=False, indent=1)


def zusammenfassen(erg):
    for bereich in (f"{v}-{b or ''}" for v, b in BEREICHE):
        d, q = [], []
        for liste in erg.values():
            for x in liste:
                v = (x.get("bereiche") or {}).get(bereich)
                if v:
                    d.append(v["delta"])
                    if v.get("ortszeit") is not None:
                        q.append(v["ortszeit"])
        if d:
            d, q = np.array(d), np.array(q)
            print(f"  {bereich:6} km/h: {len(d):3} Faelle, Ortszeit besser {int((d > 2).sum()):3}, UTC besser {int((d < -2).sum()):3}, "
                  f"unentschieden {int((np.abs(d) <= 2).sum()):3}; mit Massstab {len(q):3}, Kennzahl ortszeit Median {np.median(q):.2f} "
                  f"(Quartile {np.percentile(q, 25):.2f} bis {np.percentile(q, 75):.2f})")


if __name__ == "__main__":
    main()
