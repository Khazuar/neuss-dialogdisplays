# SPDX-License-Identifier: MIT
# Copyright (c) 2026 Fabian Grewing
"""Farbskala der qualifizierten Einhaltung (docs/stufen.md): die einzige Definition für Karte, Listen und Tabellen.

Eingehalten heißt: höchstens Tempolimit + 3 km/h. Die Farbe wechselt stufenlos mit der Quote, gemischt in OKLab, damit gleiche Abstände gleich
groß aussehen und zwischen den Ankern keine schmutzigen Töne entstehen. rahmen.statisch() schreibt dieselben Farben als farbskala.js für die Skripte.
"""
import json

ANKER = ((0, "#000000"), (50, "#c9302c"), (75, "#f6cf4a"), (100, "#1a9a6c"))  # schwarz, rot, gelb, grün
GRAU = "#9aa1a9"  # ohne Quote, an der Grenze zweier Tempolimits und was nicht mitzählt
HELL, DUNKEL = "#ffffff", "#000000"  # Schrift auf der Farbe
JS = "farbskala.js"


def _linear(hexfarbe):
    return [x / 12.92 if x <= 0.04045 else ((x + 0.055) / 1.055) ** 2.4 for x in (int(hexfarbe[i:i + 2], 16) / 255 for i in (1, 3, 5))]


def oklab(hexfarbe):
    """Farbe (#rrggbb) als (L, a, b) in OKLab nach Björn Ottosson."""
    r, g, b = _linear(hexfarbe)
    l, m, s = (max(0.0, x) ** (1 / 3) for x in (0.4122214708 * r + 0.5363325363 * g + 0.0514459929 * b, 0.2119034982 * r + 0.6806995451 * g + 0.1073969566 * b,
                                                0.0883024619 * r + 0.2817188376 * g + 0.6299787005 * b))
    return (0.2104542553 * l + 0.7936177850 * m - 0.0040720468 * s, 1.9779984951 * l - 2.4285922050 * m + 0.4505937099 * s,
            0.0259040371 * l + 0.7827717662 * m - 0.8086757660 * s)


def _hex(L, a, b):
    l, m, s = ((L + 0.3963377774 * a + 0.2158037573 * b) ** 3, (L - 0.1055613458 * a - 0.0638541728 * b) ** 3, (L - 0.0894841775 * a - 1.2914855480 * b) ** 3)
    rgb = (4.0767416621 * l - 3.3077115913 * m + 0.2309699292 * s, -1.2684380046 * l + 2.6097574011 * m - 0.3413193965 * s,
           -0.0041960863 * l - 0.7034186147 * m + 1.7076147010 * s)
    werte = (12.92 * x if x <= 0.0031308 else 1.055 * x ** (1 / 2.4) - 0.055 for x in (min(1.0, max(0.0, x)) for x in rgb))
    return "#" + "".join(f"{int(round(255 * x)):02x}" for x in werte)


def kontrast(a, b):
    """Kontrastverhältnis zweier Farben nach WCAG."""
    x, y = sorted((0.2126 * r + 0.7152 * g + 0.0722 * bl for r, g, bl in (_linear(a), _linear(b))), reverse=True)
    return (x + 0.05) / (y + 0.05)


def _mische(quote):
    for (p, von), (q, bis) in zip(ANKER, ANKER[1:]):
        if quote <= q:
            t = (quote - p) / (q - p)
            return _hex(*(x + (y - x) * t for x, y in zip(oklab(von), oklab(bis))))


FARBEN = tuple(_mische(q) for q in range(101))
SCHRIFT = tuple(max((HELL, DUNKEL), key=lambda s, f=f: kontrast(s, f)) for f in FARBEN)


def _stelle(quote):
    """Platz in der Tabelle: auf ganze Prozent gerundet (0,5 aufwärts, wie Math.round in farbskala.js); None ohne Quote."""
    if quote is None or isinstance(quote, (bool, str)):
        return None
    return min(100, max(0, int(quote + 0.5)))


def farbe(quote):
    """Farbe zur qualifizierten Einhaltung in Prozent, grau ohne Quote."""
    i = _stelle(quote)
    return GRAU if i is None else FARBEN[i]


def schrift(quote):
    """Schriftfarbe, die auf farbe(quote) lesbar ist."""
    i = _stelle(quote)
    return DUNKEL if i is None else SCHRIFT[i]


def stil(quote):
    """style-Attribut für einen Punkt oder eine Zelle; leer ohne Quote, dann gilt das Grau aus style.css."""
    return "" if _stelle(quote) is None else f' style="--q:{farbe(quote)};--qs:{schrift(quote)}"'


def zelle(quote, text):
    """Tabellenzelle mit der Quote als Zahl auf ihrer Farbe."""
    return f'<td class="num quote"{stil(quote)}>{text}</td>' if _stelle(quote) is not None else f'<td class="num">{text}</td>'


def balken():
    """Farbbalken der Legende mit den Marken 100, 75, 50 und 0 %, links beginnend bei 100."""
    verlauf = ", ".join(f"{FARBEN[q]} {100 - q}%" for q in range(100, -1, -5))
    marken = "".join(f'<span style="left:{100 - q}%">{q}&nbsp;%</span>' for q in (100, 75, 50, 0))
    return f'<span class="farbbalken"><span class="band" style="background:linear-gradient(to right, {verlauf})"></span><span class="marken">{marken}</span></span>'


def js():
    """Inhalt von farbskala.js: dieselben Tabellen für Browser (window.Farbskala) und Node."""
    daten = json.dumps({"farben": FARBEN, "schriften": SCHRIFT, "grau": GRAU, "dunkel": DUNKEL})
    return f"""// Erzeugt aus farbskala.py (dort ändern): Farbe zur qualifizierten Einhaltung in Prozent
(function (w) {{
  "use strict";
  const d = {daten};
  const stelle = q => q == null || !isFinite(q) ? null : Math.min(100, Math.max(0, Math.round(q)));
  d.farbe = q => stelle(q) == null ? d.grau : d.farben[stelle(q)];
  d.schrift = q => stelle(q) == null ? d.dunkel : d.schriften[stelle(q)];
  d.stil = q => stelle(q) == null ? "" : ` style="--q:${{d.farbe(q)}};--qs:${{d.schrift(q)}}"`;
  d.setze = (el, q) => {{ for (const [k, v] of [["--q", d.farbe(q)], ["--qs", d.schrift(q)]]) stelle(q) == null ? el.style.removeProperty(k) : el.style.setProperty(k, v); }};
  if (typeof module !== "undefined") module.exports = d;
  w.Farbskala = d;
}})(typeof window !== "undefined" ? window : globalThis);
"""
