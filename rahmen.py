#!/usr/bin/env python3
# SPDX-License-Identifier: MIT
# Copyright (c) 2026 Fabian Grewing
"""Gemeinsamer Rahmen aller Seiten: Angaben im <head>, Kopfzeile mit Navigation, Fuß.

Die erzeugten Seiten (seiten_bauen.py) rufen anfang() und ende() auf. Die festen Seiten in site/ enthalten Marken, die dieses Skript beim
Kopieren ersetzt:
  <!--RAHMEN:HEAD-->   Symbole, Vorschaubild, Stylesheet
  <!--RAHMEN:KOPF-->   Sprunglink und Kopfzeile
  <!--RAHMEN:FUSS-->   Fuß
  <!--FARBBALKEN-->    Legende der Farbskala (nur wo sie gebraucht wird)

Aufruf (pages.yml; lokal_bauen.py ruft statisch() direkt auf):
  python3 -I rahmen.py --ziel _site
"""
import argparse
import html
import json
import os
import shutil
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))  # python -I nimmt das Skriptverzeichnis nicht auf
import farbskala  # noqa: E402

HIER = os.path.dirname(os.path.abspath(__file__))
BASIS = "https://neuss.verkehrsmessungen.de/"
REPO = "https://github.com/Khazuar/neuss-verkehrsmessungen"
NAME = "Verkehrsmessungen in Neuss"
PRIVAT = "Private Auswertung, kein Angebot der Stadt Neuss."
VORWEG = "Private Auswertung: "  # am Anfang jeder Beschreibung für Suchmaschinen und geteilte Links
HINWEIS = ("Eigene Berechnungen aus den Rohdaten, nicht amtlich. Fehler in der Auswertung (Skripte, Annahmen, Zuordnung der "
           "Angaben) können nicht ausgeschlossen werden; alle Angaben ohne Gewähr. Gefährdung, Lärm und Ereignisse sind "
           "Schätzungen und kein Gutachten.")

SEITEN = ("tabelle.html", "lizenzen.html", "datenschutz.html", "impressum.html")  # mit Marken, die übrigen baut startseite_bauen.py; die Anschrift setzt site/impressum_bauen.py ein
DATEIEN = ("style.css", "filter.js", "seite.js", "start.js", "karte.js", "labor.js", "llms.txt")
ORDNER = ("bild", "schrift", "karte", "foto")

NAVIGATION = (("Karte und Liste", "karte.html"), ("Befunde", "befunde/index.html"), ("Daten", "daten.html"))


def e(x):
    return html.escape(str(x), quote=True)


def _adresse(ziel, tiefe):
    return ziel if ziel.startswith("https://") else tiefe + ziel


def head(tiefe=""):
    """Symbole, Vorschaubild für geteilte Links und Stylesheet; tiefe: Weg zur Startseite („../“ auf den Standortseiten)."""
    return f"""<meta name="theme-color" content="#11161b">
<meta property="og:site_name" content="{NAME}">
<meta property="og:image" content="{BASIS}bild/vorschau.png">
<meta property="og:image:width" content="1200">
<meta property="og:image:height" content="630">
<meta property="og:image:alt" content="Logo: Dialogdisplay mit einem N aus Leuchtpunkten, daneben die Frage: Wie schnell fährt Neuss?">
<meta name="twitter:card" content="summary_large_image">
<link rel="icon" href="{tiefe}bild/favicon.svg" type="image/svg+xml">
<link rel="icon" href="{tiefe}bild/favicon-32.png" sizes="32x32" type="image/png">
<link rel="apple-touch-icon" href="{tiefe}bild/icon-180.png">
<link rel="stylesheet" href="{tiefe}style.css">"""


def kopf(tiefe="", aktiv=None):
    """Sprunglink und Kopfzeile; aktiv: Ziel des Navigationspunkts dieser Seite."""
    punkte = "".join(f'<a href="{e(_adresse(ziel, tiefe))}"' + (' aria-current="page"' if ziel == aktiv else "") + f">{e(text)}</a>"
                     for text, ziel in NAVIGATION)
    return f"""<a class="sprung" href="#inhalt">Zum Inhalt springen</a>
<header class="kopf"><div class="innen">
<a class="marke" href="{tiefe}index.html"><img src="{tiefe}bild/logo.svg" width="33" height="40" alt=""><span>{NAME}</span></a>
<nav aria-label="Hauptmenü">{punkte}</nav>
</div></header>"""


def fuss(tiefe="", verweise=()):
    """Fuß aller Seiten; verweise: weitere Links dieser Seite als (Text, Adresse).

    Die Lizenzen stehen auf lizenzen.html. Quellen, die unmittelbar an der Angabe stehen müssen, nennt der Fuß nicht: OpenStreetMap steht an jeder Karte
    (karten.py), der Deutsche Wetterdienst überall, wo eine Seite Wetterangaben verwendet (docs/wetter.md)."""
    links = (("Startseite", "index.html"), ("Alle Tabellen", "tabelle.html"), ("Rohdaten und Skripte auf GitHub", REPO)) + tuple(verweise) + (("Lizenzen und Quellen", "lizenzen.html"), ("Impressum", "impressum.html"), ("Datenschutz", "datenschutz.html"))
    return f"""<footer class="fuss"><div class="innen">
<p><strong>{e(PRIVAT)}</strong> Eigene Berechnungen, nicht amtlich. Fehler in der Auswertung sind möglich, alle Angaben ohne Gewähr.</p>
<p>Fehler gefunden, oder etwas zu einer Straße zu ergänzen? <a href="{e(_adresse("impressum.html", tiefe))}#kontakt">Hinweis geben</a></p>
<p class="verweise">{"".join(f'<a href="{e(_adresse(ziel, tiefe))}">{e(text)}</a>' for text, ziel in links)}</p>
</div></footer>"""


def krumen(*stufen):
    """Weg zur Seite für Suchmaschinen (schema.org BreadcrumbList); stufen: (Name, Adresse unter BASIS), die Startseite kommt davor."""
    liste = [{"@type": "ListItem", "position": i, "name": name, "item": BASIS + pfad} for i, (name, pfad) in enumerate((("Startseite", ""),) + stufen, 1)]
    d = {"@context": "https://schema.org", "@type": "BreadcrumbList", "itemListElement": liste}
    return '<script type="application/ld+json">' + json.dumps(d, ensure_ascii=False, separators=(",", ":")).replace("</", "<\\/") + "</script>"


def anfang(titel, pfad, beschreibung=None, tiefe="", mehr_head="", noindex=False, aktiv=None, klasse="detail"):
    """Beginn einer erzeugten Seite bis einschließlich <main>. pfad: Adresse unter BASIS; mehr_head: weitere Zeilen im <head>; aktiv: Ziel des
    Navigationspunkts dieser Seite; klasse: CSS-Klasse von <main>. Vor der Beschreibung steht, dass die Auswertung privat ist: Name und Adresse der Seite
    könnten in Suchergebnissen amtlich wirken."""
    ganz = f"{titel} – {NAME}"
    beschreibung = beschreibung and VORWEG + beschreibung
    zeilen = ["<!doctype html>", "<!-- SPDX-License-Identifier: MIT -->", '<html lang="de">', "<head>", '<meta charset="utf-8">',
              '<meta name="viewport" content="width=device-width, initial-scale=1">', f"<title>{e(ganz)}</title>"]
    if beschreibung:
        zeilen.append(f'<meta name="description" content="{e(beschreibung)}">')
    if noindex:
        zeilen.append('<meta name="robots" content="noindex">')
    zeilen += [f'<link rel="canonical" href="{e(BASIS + pfad)}">', '<meta property="og:type" content="website">',
               f'<meta property="og:title" content="{e(ganz)}">']
    if beschreibung:
        zeilen.append(f'<meta property="og:description" content="{e(beschreibung)}">')
    zeilen += [f'<meta property="og:url" content="{e(BASIS + pfad)}">', '<meta property="og:locale" content="de_DE">', head(tiefe)]
    if mehr_head:
        zeilen.append(mehr_head)
    return "\n".join(zeilen + ["</head>", "<body>", kopf(tiefe, aktiv), f'<main class="{klasse}" id="inhalt">', ""])


def ende(tiefe="", verweise=(), skripte=""):
    """Schluss einer erzeugten Seite ab </main>; skripte: <script>-Zeilen am Ende."""
    return f"</main>\n{fuss(tiefe, verweise)}\n" + (skripte + "\n" if skripte else "") + "</body>\n</html>\n"


def fuelle(text, seite):
    """Ersetzt die Marken einer festen Seite; jede muss genau einmal vorkommen, sonst fehlte der Seite unbemerkt ein Teil."""
    for marke, inhalt in (("HEAD", head()), ("KOPF", kopf(aktiv=seite)), ("FUSS", fuss())):
        marke = f"<!--RAHMEN:{marke}-->"
        if text.count(marke) != 1:
            raise ValueError(f"{seite}: Marke {marke} kommt {text.count(marke)}-mal vor, erwartet genau einmal")
        text = text.replace(marke, inhalt)
    return text


def statisch(ziel):
    """Schreibt die festen Seiten und Dateien aus site/, die Farbskala (farbskala.py) und das Datenwörterbuch DATEN.md in den Seitenordner."""
    quelle = os.path.join(HIER, "site")
    os.makedirs(ziel, exist_ok=True)
    for name in SEITEN:
        with open(os.path.join(quelle, name), encoding="utf-8") as fh:
            text = fuelle(fh.read(), name).replace("<!--FARBBALKEN-->", farbskala.balken())
        with open(os.path.join(ziel, name), "w", encoding="utf-8", newline="\n") as fh:
            fh.write(text)
    for name in DATEIEN:
        shutil.copyfile(os.path.join(quelle, name), os.path.join(ziel, name))
    with open(os.path.join(ziel, farbskala.JS), "w", encoding="utf-8", newline="\n") as fh:
        fh.write(farbskala.js())
    for ordner in ORDNER:
        os.makedirs(os.path.join(ziel, ordner), exist_ok=True)
        for name in sorted(os.listdir(os.path.join(quelle, ordner))):
            shutil.copyfile(os.path.join(quelle, ordner, name), os.path.join(ziel, ordner, name))
    shutil.copyfile(os.path.join(HIER, "DATEN.md"), os.path.join(ziel, "DATEN.md"))


def main():
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--ziel", required=True, help="gebauter Seitenordner (_site)")
    statisch(ap.parse_args().ziel)


if __name__ == "__main__":
    main()
