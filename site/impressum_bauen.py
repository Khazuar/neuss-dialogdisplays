#!/usr/bin/env python3
# SPDX-License-Identifier: MIT
# Copyright (c) 2026 Fabian Grewing
"""Setzt die Anschrift in das gebaute Impressum ein (nach rahmen.py).

Die Anschrift steht nicht im Repository, sondern in GitHub-Repository-Variablen (Settings -> Secrets and variables -> Actions -> Variables):

  IMPRESSUM_STRASSE   Strasse und Hausnummer
  IMPRESSUM_ORT       PLZ und Ort

Fehlt eine Angabe, bricht das Skript ab, damit die Seite nie mit einem unvollstaendigen Impressum veroeffentlicht wird. Mit --muster
(lokal_bauen.py) steht dann ein Platzhalter da.

Aufruf: python3 -I site/impressum_bauen.py --ziel _site
"""
import argparse
import html
import os
import sys

ANGABEN = {"{{STRASSE}}": ("IMPRESSUM_STRASSE", "[Straße und Hausnummer]"), "{{ORT}}": ("IMPRESSUM_ORT", "[PLZ und Ort]")}


def fuelle(text, umgebung, muster=False):
    fehlt = [name for name, _ in ANGABEN.values() if not umgebung.get(name, "").strip()]
    if fehlt and not muster:
        raise ValueError("Repository-Variable(n) nicht gesetzt: " + ", ".join(fehlt))
    for platzhalter, (name, ersatz) in ANGABEN.items():
        if text.count(platzhalter) != 1:
            raise ValueError(f"Platzhalter {platzhalter} kommt {text.count(platzhalter)}-mal vor, erwartet genau einmal")
        text = text.replace(platzhalter, html.escape(umgebung.get(name, "").strip() or ersatz))
    return text


def main():
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--ziel", required=True, help="gebauter Seitenordner (_site)")
    ap.add_argument("--muster", action="store_true", help="fehlende Angaben als Platzhalter zeigen (nur zum Ansehen)")
    a = ap.parse_args()
    pfad = os.path.join(a.ziel, "impressum.html")
    with open(pfad, encoding="utf-8") as f:
        text = f.read()
    try:
        text = fuelle(text, os.environ, a.muster)
    except ValueError as fehler:
        sys.exit(f"FEHLER: {fehler}")
    with open(pfad, "w", encoding="utf-8", newline="\n") as f:
        f.write(text)


if __name__ == "__main__":
    main()
