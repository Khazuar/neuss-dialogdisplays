# SPDX-License-Identifier: MIT
# Copyright (c) 2026 Fabian Grewing
"""Karten der Seite: Messstellen auf dem eigenen Kartengrund (site/karte/, tools/kartengrund.py), ohne Abruf von fremden Servern.

Die Punkte sind Links zu den Straßenseiten und funktionieren ohne JavaScript; site/start.js macht daraus eine Karte zum Auswählen,
Verschieben und Vergrößern.
"""
import functools
import html
import json
import math
import os

HIER = os.path.dirname(os.path.abspath(__file__))
UNGENAU_M = 100  # ab dieser Unsicherheit steht ein offener Punkt auf der Karte
SICHT = (265, 30, 800, 990)  # Ausschnitt mit ganz Neuss (Einheiten des Kartengrunds)
QUELLE = '<p class="karte-quelle">© <a href="https://www.openstreetmap.org/copyright">OpenStreetMap-Mitwirkende</a></p>'


def e(x):
    return html.escape(str(x), quote=True)


@functools.lru_cache(maxsize=None)
def angaben():
    with open(os.path.join(HIER, "site", "karte", "karte.json"), encoding="utf-8") as fh:
        return json.load(fh)


def punkt(breite, laenge):
    """Grad -> Einheiten des Kartengrunds, auf 0,1 gerundet (rund 1,4 m)."""
    k = angaben()
    return round((laenge - k["west"]) * k["je_grad_laenge"], 1), round((k["nord"] - breite) * k["je_grad_breite"], 1)


def einheiten(meter):
    return round(meter / angaben()["meter_je_einheit"], 1)


def _grund(tiefe):
    k = angaben()
    return f'<image href="{tiefe}karte/grund.svg" width="{k["breite"]}" height="{k["hoehe"]}"/>'


def _namen(x0, y0, w, h, faktor=1.0):
    """Ortsnamen im Ausschnitt; die Schrift ist faktor-mal so groß wie auf der ganzen Karte."""
    return '<g class="namen" aria-hidden="true">' + "".join(
        f'<text x="{x}" y="{y}" font-size="{g * faktor:.1f}" data-groesse="{g}">{e(n)}</text>' for n, x, y, g in angaben()["orte"] if x0 < x < x0 + w and y0 < y < y0 + h) + "</g>"


def stadtkarte(punkte, tiefe=""):
    """Karte aller Messstellen. punkte: [{"x", "y", "stufe" oder None, "ungenau", "adresse", "text", "nr"}], die wichtigsten zuletzt (oben)."""
    s = [f'<svg class="stadtkarte" viewBox="{" ".join(str(v) for v in SICHT)}" role="group" aria-label="Karte der Messstellen in Neuss">',
         _grund(tiefe), '<g class="kacheln"></g>', _namen(0, 0, angaben()["breite"], angaben()["hoehe"]), '<circle class="ort-kreis" r="0"/><g class="orte">']
    for p in punkte:
        klasse = "ort " + (p["stufe"] or "ohne") + (" ungenau" if p["ungenau"] else "")
        s.append(f'<a href="{e(p["adresse"])}" data-nr="{p["nr"]}" class="{klasse}"><title>{e(p["text"])}</title>'
                 f'<circle cx="{p["x"]}" cy="{p["y"]}" r="12"/></a>')
    return "".join(s) + "</g></svg>"


def ausschnitt(breite, laenge, unsicherheit_m, stufe, tiefe="../", hoch=0.72):
    """Kleine Karte um eine Messstelle: Kartengrund, Nebenstraßen, Punkt und Kreis der Unsicherheit; None außerhalb des Kartengrunds."""
    k = angaben()
    x, y = punkt(breite, laenge)
    if not (0 < x < k["breite"] and 0 < y < k["hoehe"]):
        return None
    r = einheiten(unsicherheit_m or 0)
    w = max(160.0, 3.2 * r)
    h = w * hoch
    x0, y0, g = x - w / 2, y - h / 2, k["kachel"]
    da = {tuple(q) for q in k["kacheln"]}
    bilder = "".join(f'<image href="{tiefe}karte/k-{sp}-{ze}.svg" x="{sp * g}" y="{ze * g}" width="{g}" height="{g}"/>'
                     for sp in range(int(math.floor(x0 / g)), int(math.floor((x0 + w) / g)) + 1)
                     for ze in range(int(math.floor(y0 / g)), int(math.floor((y0 + h) / g)) + 1) if (sp, ze) in da) if w <= 300 else ""
    kreis = f'<circle class="ort-kreis" cx="{x}" cy="{y}" r="{r}"/>' if (unsicherheit_m or 0) > 30 else ""
    return (f'<svg class="stadtkarte klein" viewBox="{x0:.1f} {y0:.1f} {w:.1f} {h:.1f}" role="img" aria-label="Lage der Messstelle, auf etwa '
            f'{int(unsicherheit_m or 0)} m genau">{_grund(tiefe)}{bilder}{_namen(x0, y0, w, h, w / 560)}{kreis}<g class="ort {stufe or "ohne"}'
            f'{" ungenau" if (unsicherheit_m or 0) > UNGENAU_M else ""}"><circle cx="{x}" cy="{y}" r="{w * 0.026:.1f}" style="stroke-width:{w * 0.009:.2f}"/></g></svg>')
