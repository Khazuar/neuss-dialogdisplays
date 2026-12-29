# SPDX-License-Identifier: MIT
# Copyright (c) 2026 Fabian Grewing
"""Karten der Seite: Messstellen auf dem eigenen Kartengrund (site/karte/, tools/kartengrund.py), ohne Abruf von fremden Servern.

Die Punkte der Stadtkarte sind Links zu den Straßenseiten; Stadtkarte und Lagekarten sind ohne JavaScript lesbar. site/karte.js macht sie zum
Verschieben und Vergrößern, site/start.js wählt in der Stadtkarte Messstellen aus.
"""
import functools
import html
import json
import math
import os

from uhr_belege import schluessel

HIER = os.path.dirname(os.path.abspath(__file__))
UNGENAU_M = 100  # ab dieser Unsicherheit steht ein offener Punkt auf der Karte
SICHT = (265, 30, 800, 990)  # Ausschnitt mit ganz Neuss (Einheiten des Kartengrunds)
QUELLE = '<p class="karte-quelle">© <a href="https://www.openstreetmap.org/copyright">OpenStreetMap-Mitwirkende</a></p>'


KNOEPFE = ('<div class="zoom" hidden><button type="button" data-zoom="1" aria-label="Karte vergrößern">+</button>'
           '<button type="button" data-zoom="-1" aria-label="Karte verkleinern">−</button></div>')
NAH = 300  # bis zu dieser Breite des Ausschnitts (Einheiten) zeigen Kacheln alle Straßen, darüber genügen die Hauptstraßen


def e(x):
    return html.escape(str(x), quote=True)


@functools.lru_cache(maxsize=None)
def angaben():
    with open(os.path.join(HIER, "site", "karte", "karte.json"), encoding="utf-8") as fh:
        return json.load(fh)


def punkt(breite, laenge, stellen=1):
    """Grad -> Einheiten des Kartengrunds, auf 0,1 gerundet (rund 1,4 m)."""
    k = angaben()
    return round((laenge - k["west"]) * k["je_grad_laenge"], stellen), round((k["nord"] - breite) * k["je_grad_breite"], stellen)


def einheiten(meter):
    return round(meter / angaben()["meter_je_einheit"], 1)


@functools.lru_cache(maxsize=None)
def _strassennamen():
    with open(os.path.join(HIER, "site", "karte", "namen.json"), encoding="utf-8") as fh:
        d = json.load(fh)
    return [(d["n"][q[0]],) + tuple(q[1:]) for q in d["l"]]


def _bild(tiefe, name, x=0, y=0, breite=None, hoehe=None, klasse=""):
    k = angaben()
    return (f'<image{klasse} href="{tiefe}karte/{name}.svg"' + (f' x="{x}" y="{y}"' if x or y else "")
            + f' width="{breite or k["breite"]}" height="{hoehe or k["hoehe"]}"/>')


def _grund(tiefe, hauptstrassen=True):
    return _bild(tiefe, "grund") + (_bild(tiefe, "strassen", klasse=' class="hauptstrassen"') if hauptstrassen else "")


def _werte():
    """Angaben für site/karte.js am SVG."""
    k = angaben()
    return (f'data-meter="{k["meter_je_einheit"]}" data-kachel="{k["kachel"]}" data-kacheln="{" ".join(f"{x}-{y}" for x, y in k["kacheln"])}" '
            f'data-grenze="{" ".join(str(v) for v in SICHT)}"')


def _schild(x, y, grad, massstab):
    return f'transform="translate({x} {y}) rotate({grad}) scale({1 / massstab:.4f})"'


def _namen(x0, y0, w, h, faktor=1.0):
    """Ortsnamen im Ausschnitt; die Schrift ist faktor-mal so groß wie auf der ganzen Karte."""
    return '<g class="namen" aria-hidden="true">' + "".join(
        f'<text x="{x}" y="{y}" font-size="{g * faktor:.1f}" data-groesse="{g}">{e(n)}</text>' for n, x, y, g in angaben()["orte"] if x0 < x < x0 + w and y0 < y < y0 + h) + "</g>"


def stadtkarte(punkte, tiefe=""):
    """Karte aller Messstellen. punkte: [{"x", "y", "stufe" oder None, "ungenau", "adresse", "text", "nr"}], die wichtigsten zuletzt (oben)."""
    s = [f'<svg class="stadtkarte" viewBox="{" ".join(str(v) for v in SICHT)}" {_werte()} role="group" aria-label="Karte der Messstellen in Neuss">',
         _grund(tiefe), '<g class="kacheln"></g><g class="strassennamen" aria-hidden="true"></g>', _namen(0, 0, angaben()["breite"], angaben()["hoehe"]), '<circle class="ort-kreis" r="0"/><g class="orte">']
    for p in punkte:
        klasse = "ort " + (p["stufe"] or "ohne") + (" ungenau" if p["ungenau"] else "")
        s.append(f'<a href="{e(p["adresse"])}" data-nr="{p["nr"]}" class="{klasse}"><title>{e(p["text"])}</title>'
                 f'<circle cx="{p["x"]}" cy="{p["y"]}" r="12"/></a>')
    return "".join(s) + "</g></svg>"


def pfeile(x, y, richtung, massstab, gehend=False):
    """Erfasster Verkehr vor dem Display, dort wo das Radar misst: Pfeil zum Punkt hin in Fahrtrichtung (Grad, Kompass), dazu links davon
    (Rechtsverkehr) ein kleinerer vom Punkt weg, wenn das Gerät auch den Gegenverkehr aufzeichnet."""
    weg = '<path class="gehend" d="M-17 24V47M-22 41.5L-17 48L-12 41.5"/>' if gehend else ""
    return f'<g class="pfeil" {_schild(x, y, round(richtung), massstab)}>{weg}<path d="M0 52V20M-8 28L0 18L8 28"/></g>'


def pfeil_legende(gehend=False):
    bild = '<svg viewBox="0 0 12 16" aria-hidden="true" class="pfeil"><path{} d="M6 14V3M2 7L6 2L10 7"/></svg>'
    return ('<p class="pfeil-legende"><span>' + bild.format("") + "Verkehr zum Display</span>"
            + ("<span>" + bild.format(' class="gehend"') + "Gegenverkehr</span>" if gehend else "") + "</p>")


def ausschnitt(breite, laenge, unsicherheit_m, stufe, tiefe="../", hoch=0.72, weite=110.0, bild=400, strasse=None, haeuser=(), richtung=None,
               gehend=False):
    """Karte um eine Messstelle: Straßen mit Namen, Punkt und Kreis der Unsicherheit; None außerhalb des Kartengrunds. hoch: Höhe je Breite;
    weite: Breite des Ausschnitts in Einheiten (bei ungenauer Lage mehr); bild: ungefähre Breite in Bildpunkten, für die Schriftgrößen ohne
    JavaScript; strasse: hervorgehobener Straßenname; haeuser: [(x, y, Hausnummer oder None)], mit Nummer an der eigenen Straße;
    richtung: Fahrtrichtung des Verkehrs zum Display in Grad (Kompass), gehend: Gegenverkehr ist auch erfasst (pfeile)."""
    k = angaben()
    x, y = punkt(breite, laenge)
    if not (0 < x < k["breite"] and 0 < y < k["hoehe"]):
        return None
    strasse = next((n[0] for n in _strassennamen() if strasse and schluessel(n[0]) == schluessel(strasse)), None)  # Schreibweise der Karte
    r = einheiten(unsicherheit_m or 0)
    w = max(weite, 2.8 * r / min(hoch, 1))
    h = w * hoch
    x0, y0, g, m = x - w / 2, y - h / 2, k["kachel"], bild / w
    nah, da = w <= NAH, {tuple(q) for q in k["kacheln"]}
    bilder = "".join(_bild(tiefe, f"k-{sp}-{ze}", sp * g, ze * g, g, g)
                     for sp in range(int(math.floor(x0 / g)), int(math.floor((x0 + w) / g)) + 1)
                     for ze in range(int(math.floor(y0 / g)), int(math.floor((y0 + h) / g)) + 1) if (sp, ze) in da) if nah else ""
    schilder = "".join(f'<text class="{"eigene" if n == strasse else "name"}" {_schild(u, v, grad, m)}>{e(n)}</text>'
                       for n, u, v, grad, ab in _strassennamen() if ab <= m and x0 < u < x0 + w and y0 < v < y0 + h)
    punkte = {eigen: "".join(f"M{u:g} {v:g}h0" for u, v, nr in haeuser if (nr is not None) == eigen) for eigen in (False, True)}
    haus = "".join(f'<path class="haeuser{" eigene" if eigen else ""}" d="{d}"/>' for eigen, d in punkte.items() if d)
    nummern = "".join(f'<text {_schild(f"{u:g}", f"{v:g}", 0, m)} style="display:none">{e(nr)}</text>' for u, v, nr in haeuser if nr is not None)
    kreis = f'<circle class="ort-kreis" cx="{x}" cy="{y}" r="{r}"/>' if (unsicherheit_m or 0) > 30 else ""
    pfeil = pfeile(x, y, richtung, m, gehend) if richtung is not None else ""
    ungenau = (unsicherheit_m or 0) > UNGENAU_M
    eigene = f' data-strasse="{e(strasse)}"' if strasse else ""
    return (f'<svg class="stadtkarte klein" viewBox="{x0:.1f} {y0:.1f} {w:.1f} {h:.1f}" {_werte()}{eigene} role="group" '
            f'aria-label="Karte: Lage der Messstelle, auf etwa {int(unsicherheit_m or 0)} m genau">{_grund(tiefe, not nah)}<g class="kacheln">{bilder}</g>{haus}'
            f'<g class="strassennamen" aria-hidden="true">{schilder}</g><g class="hausnummern" aria-hidden="true">{nummern}</g>{_namen(0, 0, k["breite"], k["hoehe"], w / 560)}{kreis}{pfeil}'
            f'<g class="ort {stufe or "ohne"}{" ungenau" if ungenau else ""}"><circle cx="{x}" cy="{y}" r="{9 / m:.2f}" style="stroke-width:{(4.5 if ungenau else 3) / m:.2f}"/></g></svg>')


def lagekarte(breite, laenge, unsicherheit_m, stufe, klasse="", **mehr):
    """ausschnitt mit Knöpfen, Maßstab, Erklärung der Pfeile und Quelle; leer außerhalb des Kartengrunds."""
    svg = ausschnitt(breite, laenge, unsicherheit_m, stufe, **mehr)
    legende = pfeil_legende(mehr.get("gehend")) if mehr.get("richtung") is not None else ""
    return f'<div class="lagekarte{klasse}" data-lagekarte>{svg}{legende}{KNOEPFE}<span class="massstab" aria-hidden="true"></span>{QUELLE}</div>' if svg else ""
