# SPDX-License-Identifier: MIT
# Copyright (c) 2026 Fabian Grewing
"""Eigene Stufen für V85 und Einhaltung (docs/stufen.md), gemeinsam für alle Skripte, die Seiten bauen.

site/filter.js und site/tabelle.html wenden dieselben Schwellen an.
"""

# (ab so viel km/h über dem Limit, Kennung, Punktfarbe auf Karte und in Listen, Beschriftung), von oben nach unten
STUFEN = ((10, "dunkelrot", "#6b0f2b", "ab 10 km/h darüber"), (7, "rot", "#c9302c", "7 bis 9 km/h darüber"),
          (4, "orange", "#ea7d20", "4 bis 6 km/h darüber"), (1, "gelb", "#f6cf4a", "1 bis 3 km/h darüber"),
          (None, "gruen", "#1d9a86", "höchstens am Limit"))
V85_STUFEN = tuple((ab, " v85-" + kennung) for ab, kennung, _, _ in STUFEN if ab is not None)


def _zahl(x):
    return isinstance(x, (int, float)) and not isinstance(x, bool)


def stufe(v85, limit):
    """Kennung der Stufe (gruen, gelb, orange, rot, dunkelrot) oder None ohne Wert oder Tempolimit."""
    if not _zahl(v85) or not limit:
        return None
    return next(k for ab, k, _, _ in STUFEN if ab is None or v85 - limit >= ab)


def klasse_v85(v85, limit):
    """CSS-Klasse eines V85-Werts nach dem Abstand zum Tempolimit, mit führendem Leerzeichen; leer ohne Wert oder Tempolimit."""
    s = stufe(v85, limit)
    return f" v85-{s}" if s else ""


def klasse_quote(x):
    """Färbung einer Einhaltungsquote: ab 85 % grün (entspricht V85 höchstens am Tempolimit), unter 50 % rot."""
    return "" if not _zahl(x) else (" bad" if x < 50 else " mid" if x < 85 else " ok")
