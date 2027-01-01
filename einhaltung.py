# SPDX-License-Identifier: MIT
# Copyright (c) 2026 Fabian Grewing
"""Wo sich die Einhaltung des Tempolimits nicht bestimmen lässt (docs/stadtzahlen.md).

Zeichnet ein Gerät erst ab dem Tempolimit auf (in Neuss bei Tempo 10), stehen die langsameren Fahrzeuge nicht in den Daten, und fast alle
aufgezeichneten wären „zu schnell“. Dann bleiben die beiden Quoten in kennzahlen.csv, tage.csv, den Tabellen und auf den Straßenseiten leer.
Die YAML-Dateien und summary.csv (dsd2csv.py) zeigen dagegen, was in der einzelnen Datei steht.
"""
GRENZE_ABSTAND = 1  # beginnt die Aufzeichnung erst bei Limit - 1 km/h oder darüber, gibt es keine Aussage zur Einhaltung
MIN_FAHRZEUGE = 100  # mit weniger Fahrzeugen kann das Langsame auch zufällig fehlen: kein Urteil, ein Abschnitt folgt dann der ganzen Messung
QUOTEN = ("qualifizierte_einhaltungsquote_prozent", "einhaltungsquote_ohne_toleranz_prozent")


def erfasst_ab(histogramm):
    """Kleinste aufgezeichnete Geschwindigkeit eines Histogramms (dsd2csv.histogramm) oder None."""
    h = histogramm or {}
    return next((h["ab_kmh"] + i for i, n in enumerate(h["anzahl"]) if n), None) if h.get("anzahl") else None


def unbekannt(ab, limit):
    return bool(limit and ab is not None and ab >= limit - GRENZE_ABSTAND)


def _ohne(block):
    if block.get("einhaltung"):
        block["einhaltung"] = dict(block["einhaltung"], **{q: None for q in QUOTEN})


def _zeile(r, limit):
    """Eine Zeile mit "bereinigt", "teilzeitraeume" und "abschnitte": Auslesung, ihre Richtung gehend oder die Kennzahlen einer Auswertung."""
    ganz = r.get("bereinigt") if (r.get("bereinigt") or {}).get("anzahl_fahrzeuge") else r
    ab = erfasst_ab(ganz.get("histogramm")) if (ganz.get("anzahl_fahrzeuge") or 0) >= MIN_FAHRZEUGE else None
    if unbekannt(ab, limit):
        r["einhaltung_erst_ab_kmh"] = ab
        for b in [r, ganz] + list((r.get("teilzeitraeume") or {}).values()):
            _ohne(b)
    for a in (r.get("abschnitte") or {}).get("liste") or []:
        eigen = erfasst_ab(a.get("histogramm")) if (a.get("anzahl_fahrzeuge") or 0) >= MIN_FAHRZEUGE else ab
        if unbekannt(eigen, limit):
            a["einhaltung_erst_ab_kmh"] = eigen
            for b in [a] + list((a.get("teilzeitraeume") or {}).values()):
                _ohne(b)


def streiche_auslesungen(auswertung):
    """Leert die Quoten in der geladenen auswertung.json, wo sie nichts aussagen, und merkt die Erfassungsgrenze (einhaltung_erst_ab_kmh)."""
    for r in auswertung["standorte"]:
        for x in (r, r.get("gehend")):
            if x:
                _zeile(x, r.get("tempolimit_kmh"))
    return auswertung


def streiche_auswertungen(einsaetze):
    """Dasselbe für die eigenen und städtischen Auswertungen (einsaetze.json)."""
    for e in ((einsaetze or {}).get("einsaetze") or []) + ((einsaetze or {}).get("staedtische") or []):
        for k in (e.get("kennzahlen"), (e.get("gehend") or {}).get("kennzahlen")):
            if k:
                _zeile(k, e.get("limit"))
    return einsaetze
