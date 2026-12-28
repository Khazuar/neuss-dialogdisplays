# SPDX-License-Identifier: MIT
"""Ergaenzt die gebaute Seite um das, was Suchmaschinen und KI-Abrufer ohne JavaScript brauchen.

Aufruf (nach dem Kopieren von site/* nach _site):
  python3 -I seo_bauen.py --ziel _site

Schreibt:
  robots.txt    alles erlaubt, mit Verweis auf die Sitemap
  sitemap.xml   Startseite, Karte, Befunde, Datenseite, was nicht mitzählt, Messung vorschlagen, Standortseiten (ohne Weiterleitungen), Datenwoerterbuch, llms.txt, CSV-Dateien
  404.html      Seite fuer Adressen, die es nicht gibt (GitHub Pages liefert sie dann aus)
Ersetzt in tabelle.html die Marke <!--STATISCH--> durch eine feste Tabelle (eine Zeile je Auslesung, DSD-Datei) aus summary.csv. Die interaktive
Tabelle blendet sie aus, sobald sie geladen ist; ohne JavaScript bleibt sie sichtbar.
Kuerzt in allen Seiten Verweise auf index.html auf den Ordner ("../" statt "../index.html"), damit jede Seite nur eine Adresse hat.
"""
import argparse
import csv
import html
import json
import os
import re
import sys
import urllib.parse

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))  # python -I nimmt das Skriptverzeichnis nicht auf
import rahmen  # noqa: E402
from rahmen import BASIS  # noqa: E402

MARKE = "<!--STATISCH-->"
DATEIEN = ("DATEN.md", "llms.txt", "daten/auslesungen.csv", "daten/auswertungen-eigen.csv", "daten/auswertungen-stadt.csv", "daten/kennzahlen.csv", "daten/abschnitte.csv", "daten/tage.csv",
           "daten/luecken.csv", "summary.csv", "start.json")


def e(x):
    return html.escape(str(x), quote=True)


def zahl(s, stellen=0):
    try:
        return f"{float(s):.{stellen}f}".replace(".", ",")
    except (TypeError, ValueError):
        return "–"


def datum(s):
    m = re.match(r"(\d{4})-(\d{2})-(\d{2})", s or "")
    return f"{m.group(3)}.{m.group(2)}.{m.group(1)}" if m else "–"


def statische_tabelle(ziel):
    """Feste Tabelle der Auslesungen (bereinigte Werte aus summary.csv); None, wenn summary.csv fehlt."""
    pfad = os.path.join(ziel, "summary.csv")
    if not os.path.exists(pfad):
        return None
    seiten = {}
    if os.path.exists(os.path.join(ziel, "uebersicht.json")):
        with open(os.path.join(ziel, "uebersicht.json"), encoding="utf-8") as f:
            seiten = json.load(f)
    zeilen = []
    with open(pfad, encoding="utf-8", newline="") as f:
        for r in csv.DictReader(f):
            # bereinigte Werte: Ortszeit, nur Fahrzeuge mit nutzbarer Uhrzeit, Rauschboden und Regen abgezogen (wie daten/kennzahlen.csv)
            p = "bereinigt."
            n = int(float(r.get(p + "anzahl_fahrzeuge") or 0))
            if not n:
                continue
            s = seiten.get(f'{r["standort"]}/{r["datei"]}') or {}
            name = s.get("standort") or r["standort"]
            ort = f'<a href="{e(s["seite"])}">{e(name)}</a>' if s.get("seite") else e(name)
            hinweis = "" if r.get("uhr.nutzbarkeit") == "nutzbar" else "Uhr nur teilweise oder nicht nutzbar, wenige Fahrzeuge"
            quote = zahl(r[p + "einhaltung.einhaltungsquote_prozent"], 1)
            if s.get("ohne_einhaltung"):  # einhaltung.py
                quote, hinweis = "–", "; ".join(x for x in (hinweis, "Gerät zeichnete erst ab dem Tempolimit auf") if x)
            if s.get("limitwechsel"):  # limitwechsel.py
                hinweis = "; ".join(x for x in (hinweis, s["limitwechsel"].split(". ")[0].rstrip(".")) if x)
            if s.get("verkehrsfluss"):  # verkehrsfluss.py
                hinweis = "; ".join(x for x in (hinweis, "nahe an Ampel oder Kreuzung ohne Vorfahrt") if x)
            zeilen.append((name.lower(), r[p + "messzeitraum.start"],
                           f'<tr><td>{ort}</td><td>{e(r["tempolimit_kmh"] or "–")}</td>'
                           f'<td>{datum(r[p + "messzeitraum.start"])} bis {datum(r[p + "messzeitraum.ende"])}</td><td>{n}</td>'
                           f'<td>{zahl(r[p + "geschwindigkeit_kmh.v85"])}</td>'
                           f'<td>{quote}</td><td>{e(hinweis)}</td></tr>'))
    zeilen.sort(key=lambda z: (z[0], z[1]))
    return ('<section id="statisch"><h2>Auslesungen im Überblick</h2>'
            '<p class="muted">Feste Fassung der Übersicht ohne JavaScript: eine Zeile je Auslesung (DSD-Datei), '
            f'{len(zeilen)} Auslesungen mit Fahrzeugen. Die Werte sind bereinigt wie in den CSV-Dateien unter /daten/: Ortszeit, nur Fahrzeuge '
            'mit nutzbarer Uhrzeit, Rauschboden und Regenanteil abgezogen (<a href="DATEN.md">Datenwörterbuch</a>). V85 in km/h, Einhaltung '
            'in Prozent der Fahrzeuge bis zum Tempolimit. Die interaktive Tabelle zeigt zusätzlich die eigenen und städtischen Auswertungen, teilt an erkannten Brüchen, zeigt Tageszeiten und '
            'färbt nach dem Abstand zum Tempolimit; Auslesungen mit unplausiblen Geschwindigkeiten sind hier nicht ausgesondert.</p>'
            '<div class="statisch-wrap" style="overflow-x:auto"><table><thead><tr><th>Messstelle</th><th>Tempolimit km/h</th><th>Zeitraum</th>'
            '<th>Fahrzeuge</th><th>V85 km/h</th><th>Einhaltung %</th><th>Hinweis</th></tr></thead><tbody>' +
            "".join(z[2] for z in zeilen) + '</tbody></table></div></section>')


def weiterleitung(pfad):
    """True fuer die alten Adressen je Ordner (seiten_bauen.weiterleitung): Suchmaschinen sollen nur die neuen aufnehmen."""
    with open(pfad, encoding="utf-8") as f:
        return 'http-equiv="refresh"' in f.read(1000)


INDEX = re.compile(r'((?:href|content|"item"): ?"|(?:href|content)=")((?:' + re.escape(BASIS) + r')?[^":?#]*?/|' + re.escape(BASIS) + r')?index\.html(?=["#?])')


def kurze_adressen(text):
    """Verweise auf index.html, auch in kanonischer Adresse und BreadcrumbList, als Ordner: "befunde/" statt "befunde/index.html"."""
    return INDEX.sub(lambda m: m.group(1) + (m.group(2) or "./"), text)


def kuerze_alle(ziel):
    for ordner, _, namen in os.walk(ziel):
        for name in namen:
            if name.endswith(".html"):
                pfad = os.path.join(ordner, name)
                with open(pfad, encoding="utf-8", newline="") as f:
                    alt = f.read()
                neu = kurze_adressen(alt) if "index.html" in alt else alt
                if neu != alt:
                    with open(pfad, "w", encoding="utf-8", newline="") as f:
                        f.write(neu)


def nicht_gefunden():
    """404.html; steht unter jeder Adresse, darum mit Verweisen ab der Wurzel des Servers."""
    tiefe = urllib.parse.urlsplit(BASIS).path
    return (rahmen.anfang("Seite nicht gefunden", "404.html", tiefe=tiefe, noindex=True)
            + f'<h1>Diese Seite gibt es nicht</h1>\n<p>Vielleicht hat sich die Adresse geändert. Alle Straßen mit Messungen stehen auf der <a href="{tiefe}karte.html">Karte</a>, '
              f'einen Überblick gibt die <a href="{tiefe}">Startseite</a>.</p>\n' + rahmen.ende(tiefe))


def sitemap(ziel):
    """Ohne <lastmod>: Wann sich der Inhalt einer Seite zuletzt geaendert hat, weiss der Build nicht, und ein falsches Datum ist schlechter als keins."""
    urls = [""]
    for name in ("karte.html", "befunde/index.html", "befunde/nacht.html", "befunde/abstand.html", "befunde/villestrasse.html", "daten.html", "tabelle.html", "nicht-gezaehlt.html", "messung-vorschlagen.html", "lizenzen.html"):
        if os.path.exists(os.path.join(ziel, name)):
            urls.append(re.sub(r"(^|/)index\.html$", r"\1", name))
    sdir = os.path.join(ziel, "standorte")
    if os.path.isdir(sdir):
        urls += ["standorte/" + n for n in sorted(os.listdir(sdir)) if n.endswith(".html") and not weiterleitung(os.path.join(sdir, n))]
    urls += [d for d in DATEIEN if os.path.exists(os.path.join(ziel, d))]
    eintraege = "".join(f"<url><loc>{e(BASIS + u)}</loc></url>\n" for u in urls)
    return ('<?xml version="1.0" encoding="UTF-8"?>\n<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">\n' + eintraege + "</urlset>\n")


def main():
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--ziel", required=True, help="gebauter Seitenordner (_site)")
    a = ap.parse_args()
    pfad = os.path.join(a.ziel, "tabelle.html")
    with open(pfad, encoding="utf-8") as f:
        seite = f.read()
    tabelle = statische_tabelle(a.ziel)
    if MARKE in seite:
        seite = seite.replace(MARKE, tabelle or "")
        with open(pfad, "w", encoding="utf-8", newline="") as f:
            f.write(seite)
    else:
        print(f"Warnung: Marke {MARKE} fehlt in tabelle.html", file=sys.stderr)
    with open(os.path.join(a.ziel, "robots.txt"), "w", encoding="utf-8", newline="\n") as f:
        f.write(f"User-agent: *\nAllow: /\n\nSitemap: {BASIS}sitemap.xml\n")
    with open(os.path.join(a.ziel, "sitemap.xml"), "w", encoding="utf-8", newline="\n") as f:
        f.write(sitemap(a.ziel))
    with open(os.path.join(a.ziel, "404.html"), "w", encoding="utf-8", newline="\n") as f:
        f.write(nicht_gefunden())
    kuerze_alle(a.ziel)


if __name__ == "__main__":
    main()
