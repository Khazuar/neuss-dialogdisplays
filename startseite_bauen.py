#!/usr/bin/env python3
# SPDX-License-Identifier: MIT
# Copyright (c) 2026 Fabian Grewing
"""Baut Startseite, Karte mit Liste, Befunde und Datenseite aus start.json (stadtzahlen.py).

Aufruf (nach stadtzahlen.py und seiten_bauen.py):
  python3 -I startseite_bauen.py --start _site/start.json --ziel _site

Die Seiten sind fertiges HTML und ohne JavaScript vollständig lesbar; site/start.js macht Regler, Suche, Karte und Liste bedienbar. Alle Zahlen
kommen aus start.json (docs/stadtzahlen.md), keine steht von Hand im Text. Laufende Messungen (ohne_daten.py) stehen in Suche, Karte und Liste
dabei, in keiner Zahl.
"""
import argparse
import html
import json
import math
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))  # python -I nimmt das Skriptverzeichnis nicht auf
import farbskala  # noqa: E402
import karten  # noqa: E402
import ohne_daten  # noqa: E402
import ortsverzeichnis  # noqa: E402
import rahmen  # noqa: E402
from rahmen import BASIS, NAME, REPO  # noqa: E402

DOKU = REPO + "/blob/main/docs/"
MONATE = ("Januar", "Februar", "März", "April", "Mai", "Juni", "Juli", "August", "September", "Oktober", "November", "Dezember")
ZEITEN = (("alle", "Ganzer Tag", "ganzer Tag"), ("nacht", "Nachts", "22 bis 6 Uhr"), ("vormittag", "Vormittags", "6 bis 12 Uhr"),
          ("nachmittag", "Nachmittags", "12 bis 19 Uhr"), ("abend", "Abends", "19 bis 22 Uhr"), ("schulweg", "Schulweg", "Montag bis Freitag, 7 bis 8 Uhr"))
ZEITEN_START = ("alle", "nacht", "schulweg")
MITTAG = 12  # Stunde auf dem Display ohne JavaScript; mit JavaScript die aktuelle
LED_BREITE, LED_HOEHE = 17, 7
# Leuchtziffern, 5 mal 7 Punkte, zeilenweise
LED = {
    "0": "01110100011000110001100011000101110",
    "1": "00100011000010000100001000010001110",
    "2": "01110100010000100110010001000011111",
    "3": "11111000100010000010000011000101110",
    "4": "00010001100101010010111110001000010",
    "5": "11111100001111000001000011000101110",
    "6": "00110010001000011110100011000101110",
    "7": "11111000010001000100010000100001000",
    "8": "01110100011000101110100011000101110",
    "9": "01110100011000101111000010001001100",
    "%": "11000110010001000100010001001100011",
}


# ------------------------------------------------------------------ Formatierung

def e(x):
    return html.escape("" if x is None else str(x), quote=True)


def ganz(n):
    return f"{int(round(n)):,}".replace(",", ".")


def dez(x, stellen=1):
    return f"{x:.{stellen}f}".replace(".", ",")


def prozent(x):
    """Anteil in ganzen Prozent; 99,7 wird nicht zu 100 und 0,3 nicht zu 0."""
    if x is None:
        return "–"
    r = int(round(x))
    return dez(x) if (r == 100 and x < 100) or (r == 0 and x > 0) else str(r)


def tag_de(s):
    return f"{int(s[8:10])}.{int(s[5:7])}.{s[:4]}"


def monat_de(s):
    return f"{MONATE[int(s[5:7]) - 1]} {s[:4]}"


def zeitraum_monate(von, bis):
    if von[:7] == bis[:7]:
        return monat_de(von)
    return (f"{MONATE[int(von[5:7]) - 1]} bis " if von[:4] == bis[:4] else f"{monat_de(von)} bis ") + monat_de(bis)


def millionen(n):
    return dez(n / 1e6) + "&nbsp;Mio." if n >= 1e6 else ganz(n)


# ------------------------------------------------------------------ Messungen

def adresse(m, tiefe=""):
    return f'{tiefe}standorte/{m["seite"]}.html#{m["id"]}'


def quote_von(m, z="alle"):
    """Qualifizierte Einhaltung in Prozent; None, wenn sie nicht bestimmbar ist oder kein Limit für die ganze Messung gilt."""
    k = m["zeiten"].get(z)
    return k["qualifiziert"] if k and m.get("limitwechsel") != "belegt" else None


def farbquote(m, z="alle"):
    """Quote, nach der ein Punkt oder eine Zelle gefärbt ist; None (grau) auch für alles, was nicht mitzählt."""
    return None if m["ausschluss"] else quote_von(m, z)


def punkt(quote):
    """Farbpunkt in Listen."""
    return f'<span class="punkt{" ohne" if quote is None else ""}"{farbskala.stil(quote)}></span>'


def quote_text(quote):
    return "–" if quote is None else prozent(quote) + "&nbsp;%"


def richtung_text(r):
    """Fahrtrichtung wie in den Dateien der Stadt, nur das Kürzel GV ausgeschrieben."""
    return "Grevenbroich" if r == "GV" else r


def titel(m):
    """Name der Messstelle, mit Fahrtrichtung, wo die Verwaltung eine nennt."""
    return m["name"] + (f' (Richtung {richtung_text(m["richtung"])})' if m["richtung"] else "")


def punkte(start, tiefe="", ohne=()):
    """Je Straßenseite ein Punkt: die jüngste Messung, die mitzählt, sonst die jüngste überhaupt (grau). Dazu jede laufende Messung (ohne) als
    eigenes Zeichen, auch wenn ihre Straße schon einen Punkt hat."""
    nr = {m["id"]: i for i, m in enumerate(start["messungen"])}
    je = {}
    for m in start["messungen"]:
        alt = je.get(m["seite"])
        if m["breite"] and (alt is None or (not m["ausschluss"], m["bis"]) > (not alt["ausschluss"], alt["bis"])):
            je[m["seite"]] = m
    out = []
    for m in je.values():
        x, y = karten.punkt(m["breite"], m["laenge"])
        q = quote_von(m)
        text = f'{m["name"]}, Tempo {m["limit"]}' + (f", {prozent(q)} % halten das Limit ein" if q is not None else "")
        out.append({"x": x, "y": y, "quote": farbquote(m), "ungenau": (m["unsicherheit_m"] or 0) > karten.UNGENAU_M, "adresse": adresse(m, tiefe), "text": text,
                    "nr": nr[m["id"]]})
    out.sort(key=lambda p: (p["quote"] is not None, -(p["quote"] or 0), p["nr"]))  # grau zuunterst, die niedrigste Quote zuoberst
    for i, x in enumerate(ohne, len(start["messungen"])):
        px, py = karten.punkt(x["breite"], x["laenge"])
        out.append({"x": px, "y": py, "quote": None, "klasse": klasse_ohne(x), "schild": True, "ungenau": x["unsicherheit_m"] > karten.UNGENAU_M, "adresse": ohne_daten.adresse(x, tiefe),
                    "text": f'{x["name"]}, {x["status"]}', "nr": i})
    return out


def klasse_ohne(x):
    """CSS-Klasse des Zeichens einer Messung ohne Daten."""
    return "laeuft" if x["laeuft"] else "steht-aus"


def kurzangabe(m):
    """Angabe zu einer Messung in den Suchtreffern der Startseite: Tempolimit, Richtung, abgeschaltete Anzeige."""
    return ", ".join(["Grenze zweier Limits" if m.get("limitwechsel") == "belegt" else f'Tempo {m["limit"]}'] + ([f'Richtung {richtung_text(m["richtung"])}'] if m["richtung"] else [])
                     + (["ohne Anzeige"] if m["verdeckt"] else []))


def daten_js(start, verz, ohne=()):
    """Kurzfassung für site/start.js: je Messung Name, Limit, Zeitraum, Lage, Orte (ortsverzeichnis.py) und je Zeitraum [qualifizierte Einhaltung, Fahrzeuge je Stunde].
    Laufende Messungen (ohne) stehen dahinter, mit „e“ (Status), „c“ (Klasse), „h“ (Adresse) und ohne Werte und Enddatum."""
    ms = []
    for m in start["messungen"]:
        x, y = karten.punkt(m["breite"], m["laenge"]) if m["breite"] else (None, None)
        ms.append({"i": m["id"], "s": m["seite"], "n": m["name"], "r": richtung_text(m["richtung"]), "l": m["limit"], "v": tag_de(m["von"]), "b": tag_de(m["bis"]), "d": m["bis"][:10],
                   "w": zeitraum_monate(m["von"], m["bis"]), "k": kurzangabe(m),
                   "x": x, "y": y, "u": m["unsicherheit_m"], "g": m["ausschluss"], "a": m["zeiten"]["alle"]["fahrzeuge"] if "alle" in m["zeiten"] else 0,
                   "q": int(m.get("einhaltung_unbekannt") or 0), "o": ortsverzeichnis.suchorte(verz, m),
                   "z": {z: [quote_von(m, z), round(k["je_stunde"], 1) if k["je_stunde"] is not None else None] for z, k in m["zeiten"].items()}})
    for x in ohne:
        px, py = karten.punkt(x["breite"], x["laenge"])
        ms.append({"i": x["id"], "s": x["seite"], "n": x["name"], "r": richtung_text(x["richtung"]), "l": x["limit"], "v": None, "b": None, "d": "", "w": ohne_daten.foto_vom(x),
                   "k": x["status"], "x": px, "y": py, "u": x["unsicherheit_m"], "g": None, "a": 0, "q": 0, "o": ortsverzeichnis.suchorte(verz, x), "z": {},
                   "e": x["status"], "c": klasse_ohne(x), "h": ohne_daten.adresse(x)})
    return {"m": ms, "std": [s["qualifiziert_median"] for s in start["stunden"]], "led": LED}


def json_script(obj, kennung):
    text = json.dumps(obj, ensure_ascii=False, separators=(",", ":")).replace("</", "<\\/").replace("<!--", "<\\!--")
    return f'<script type="application/json" id="{kennung}">{text}</script>'


# ------------------------------------------------------------------ Bausteine

def led_pfade(text):
    """Leuchtpunkte einer Anzeige als zwei SVG-Pfade (an, aus); site/start.js zeichnet nach demselben Muster."""
    an, start = set(), (LED_BREITE - (len(text) * 6 - 1)) // 2
    for i, c in enumerate(text):
        for k, b in enumerate(LED[c]):
            if b == "1":
                an.add((start + i * 6 + k % 5, k // 5))

    def pfad(da):
        return "".join(f"M{4 + x * 10} {7 + y * 10}a4 4 0 1 0 8 0a4 4 0 1 0 -8 0" for y in range(LED_HOEHE) for x in range(LED_BREITE) if ((x, y) in an) == da)
    return pfad(True), pfad(False)


def display(start):
    std = [s["qualifiziert_median"] for s in start["stunden"]]
    wert = str(int(round(std[MITTAG] or 0)))
    an, aus = led_pfade(wert + "%")
    balken = "".join(f'<span style="height:{v or 0:.0f}%"{" class=an" if h == MITTAG else ""}></span>' for h, v in enumerate(std))
    zeilen = "".join(f'<tr><th scope="row">{h}–{h + 1} Uhr</th><td class="num">{dez(s["qualifiziert_median"]) + "&nbsp;%" if s["qualifiziert_median"] is not None else "–"}</td>'
                     f'<td class="num">{s["messungen"]}</td></tr>' for h, s in enumerate(start["stunden"]))
    z, regel = start["zeitraeume"]["alle"], start["regel"]
    return f"""<div class="display" data-display>
<svg role="img" aria-label="{wert} Prozent" viewBox="0 0 176 74"><path class="led-aus" d="{aus}"/><path class="led-an" d="{an}"/></svg>
<p aria-live="polite">der Fahrzeuge halten <strong>zwischen {MITTAG} und {MITTAG + 1} Uhr</strong> das Tempolimit ein, mit 3&nbsp;km/h Toleranz</p>
<div class="stunden" aria-hidden="true">{balken}</div>
<input type="range" min="0" max="23" step="1" value="{MITTAG}" aria-label="Uhrzeit wählen" hidden>
<div class="achse" aria-hidden="true"><span>0 Uhr</span><span>6</span><span>12</span><span>18</span><span>24 Uhr</span></div>
</div>
<details class="frage"><summary>Wie ist das gerechnet?</summary>
<p>Eingehalten heißt: höchstens 3&nbsp;km/h über dem Tempolimit. Die Displays sind nicht geeicht, kleinere Überschreitungen sagen deshalb nichts aus (<a href="{DOKU}stufen.md">Begründung</a>).</p>
<p>Mittlere Messung (Median) aus {z["qualifiziert_messungen"]} Messungen von mindestens {regel["min_tage"]} Tagen: Bei der Hälfte halten mehr Fahrzeuge das Limit ein, bei der anderen
Hälfte weniger. So zählt jede Messung gleich viel, auch wenn auf einer Straße viel mehr Verkehr ist. Die Werte gelten für die gemessenen Straßen,
nicht für die ganze Stadt. <a href="nicht-gezaehlt.html">Was nicht mitzählt</a>, <a href="{DOKU}stadtzahlen.md">Rechenweg</a></p>
<div class="tablewrap"><table class="schmal"><thead><tr><th>Uhrzeit</th><th class="num">Einhaltung</th><th class="num">Messungen</th></tr></thead><tbody>{zeilen}</tbody></table></div>
</details>"""


def zeitknoepfe(namen):
    return ('<div class="knoepfe" role="group" aria-label="Tageszeit" data-zeiten hidden>' + "".join(
        f'<button type="button" data-zeit="{z}" aria-pressed="{"true" if z == "alle" else "false"}">{e(name)}</button>' for z, name, _ in ZEITEN if z in namen) + "</div>")


def legende(anzahl, tiefe=""):
    zeilen = [f'<li><span class="punkt ohne"></span><span>zählt nicht mit oder Anteil nicht bestimmbar (<a href="{tiefe}nicht-gezaehlt.html">warum?</a>)</span><span class="anzahl" data-anzahl="ohne">{anzahl.get("ohne", 0)}</span></li>']
    zeilen += [f'<li><span class="punkt {k}"></span>{text}<span class="anzahl" data-anzahl="{k}">{anzahl[k]}</span></li>'
               for k, text in (("laeuft", ohne_daten.LAEUFT), ("steht-aus", ohne_daten.STEHT_AUS)) if anzahl.get(k)]
    zeilen.append(f'<li><span class="punkt ungenau"></span>offener Punkt: Lage ungenau (über {karten.UNGENAU_M}&nbsp;m)</li>')
    return (f'<div class="legende-karte"><h3>So viele halten das Limit ein</h3>{farbskala.balken()}<ul>' + "".join(zeilen) + "</ul>"
            f'<p class="muted">Mit 3&nbsp;km/h Toleranz, weil die Displays nicht geeicht sind. <a href="{DOKU}stufen.md">Mehr dazu</a></p></div>')


def tafel(m, tiefe="", ohne=()):
    """Seitenfeld der Karte mit der gewählten Messung; site/start.js füllt es neu. Die Zeile für den Status gibt es nur, wenn es laufende Messungen gibt."""
    return f"""<div class="tafel" aria-live="polite" data-tafel>
<p class="muted" data-feld="zeitraum">{zeitraum_tage(m)}</p>
<h3 data-feld="name">{e(titel(m))}</h3>{'<p class="status" data-feld="status" hidden></p>' if ohne else ""}
<dl><dt>Tempolimit</dt><dd data-feld="limit">{m["limit"]} km/h</dd>
<dt>Halten das Limit ein<br><small>mit 3&nbsp;km/h Toleranz</small></dt><dd><span data-feld="quote" class="quote"{farbskala.stil(farbquote(m))}>{quote_text(quote_von(m))}</span></dd></dl>
<p class="muted" data-feld="hinweis"></p>
<a class="knopf" data-feld="link" href="{e(adresse(m, tiefe))}">Diagramme und Werte</a>
</div>"""


def karte(start, namen, tiefe="", ohne=()):
    pk = punkte(start, tiefe, ohne)
    anzahl = {}
    for p in pk:
        art = p.get("klasse") or ("ohne" if p["quote"] is None else "mit")
        anzahl[art] = anzahl.get(art, 0) + 1
    je = {m["id"]: m for m in start["messungen"]}
    return f"""<div class="kartenfeld" data-karte>
<div class="kartenbild">{karten.stadtkarte(pk, tiefe)}
{karten.KNOEPFE}
{karten.QUELLE}</div>
<div class="kartenseite">{tafel(je[start["neueste"][0]], tiefe, ohne)}{legende(anzahl, tiefe)}</div>
</div>"""


def zeile_messung(m, tiefe=""):
    return (f'<li><a href="{e(adresse(m, tiefe))}">{punkt(farbquote(m))}<span><strong>{e(titel(m))}</strong>'
            f'<small>bis {tag_de(m["bis"])} · Tempo {m["limit"]}</small></span><span class="wert"><strong>{quote_text(quote_von(m))}</strong></span></a></li>')


def laufende(ohne):
    """Kurzer Block für die Startseite mit den laufenden Messungen; leer, wenn keine läuft."""
    xs = [x for x in ohne if x["laeuft"]]
    return "" if not xs else ('<div class="laufende"><h3>Laufende Messungen</h3><ul>' + "".join(
        f'<li><a href="{e(ohne_daten.adresse(x))}"><span class="punkt laeuft"></span>{e(x["name"])}</a></li>' for x in xs) + "</ul></div>")


def rekord_wert(r):
    w = r["wert"]
    if r["einheit"] == "%":
        return f"{dez(w)}&nbsp;%"
    return f'{ganz(w)}&nbsp;{"pro Stunde" if r["art"].startswith("verkehr") else e(r["einheit"])}'


def rekordliste(start, tiefe=""):
    je = {m["id"]: m for m in start["messungen"]}
    out = []
    for r in start["rekorde"]:
        links = " und ".join(f'<a href="{e(adresse(je[i], tiefe))}">{e(titel(je[i]))}</a>' for i in r["messungen"][:3]) + (" und weitere" if len(r["messungen"]) > 3 else "")
        out.append(f'<div><dt>{e(r["titel"])}<br>{links}</dt><dd>{rekord_wert(r)}</dd></div>')
    return '<dl class="rekorde">' + "".join(out) + "</dl>"


def balken(zeilen, hoechstens=100):
    """Waagerechte Balken: [(Beschriftung, Wert in Prozent, CSS-Klasse)]."""
    return '<div class="balken">' + "".join(
        f'<span>{e(t)}</span><span class="bahn"><span class="{k}" style="width:{100 * w / hoechstens:.1f}%"></span></span><strong>{prozent(w)}&nbsp;%</strong>' for t, w, k in zeilen) + "</div>"


KLASSE = 5  # Prozentpunkte je Säule der Punktwolke


def punktwolke(start, gross=False, tiefe=""):
    """Jede zählende Messung ein Punkt, gestapelt nach der qualifizierten Einhaltung in Klassen von 5 Prozentpunkten."""
    gut = sorted((m for m in start["messungen"] if farbquote(m) is not None), key=lambda m: (farbquote(m), m["name"]))
    nr = lambda m: min(int(farbquote(m) // KLASSE), 100 // KLASSE - 1)  # noqa: E731
    von = KLASSE * min(nr(m) for m in gut) // 10 * 10
    hoch = {}
    for m in gut:
        hoch[nr(m)] = hoch.get(nr(m), 0) + 1
    b = 720 if gross else 340
    rand = 24
    sx = (b - 2 * rand) * KLASSE / (100 - von)
    r = min(sx * 0.44, 9.5 if gross else 5)
    h = max(hoch.values()) * 2.15 * r + 8
    unten = 38 if gross else 20
    x = lambda q: rand + (q - von) / KLASSE * sx  # noqa: E731
    s = [f'<svg class="wolke" viewBox="0 0 {b} {h + unten:.0f}" role="{"group" if gross else "img"}" aria-label="{len(gut)} Messungen, geordnet nach dem Anteil der Fahrzeuge, die das '
         f'Limit mit 3 km/h Toleranz einhalten, von {prozent(farbquote(gut[0]))} bis {prozent(farbquote(gut[-1]))} %"><line class="achse" x1="0" x2="{b}" y1="{h:.1f}" y2="{h:.1f}"/>']
    zahl = {}
    for m in gut:
        k, q = nr(m), farbquote(m)
        zahl[k] = zahl.get(k, 0) + 1
        kreis = f'<circle{farbskala.stil(q)} cx="{x(KLASSE * (k + 0.5)):.1f}" cy="{h - 2 - (zahl[k] - 0.5) * 2.15 * r:.1f}" r="{r:.1f}"/>'
        if gross:
            text = f'{titel(m)}, Tempo {m["limit"]}, bis {tag_de(m["bis"])}: {dez(q)} % halten das Limit ein'
            kreis = f'<a href="{e(adresse(m, tiefe))}" data-tipp="{e(text)}" aria-label="{e(text)}">{kreis}</a>'
        s.append(kreis)
    for p in range(von, 101, 10 if gross else 25) if gross or von % 25 == 0 else sorted({von, 50, 75, 100}):
        if p >= von:
            s.append(f'<text x="{x(p):.1f}" y="{h + 15:.0f}" text-anchor="middle">{p}&#8239;%</text>')
    if gross:
        s.append(f'<text x="{b / 2}" y="{h + 34:.0f}" text-anchor="middle">Anteil der Fahrzeuge, die das Limit mit 3 km/h Toleranz einhalten</text>')
    return "".join(s) + "</svg>"


# ------------------------------------------------------------------ Befunde als Karten

def befundkarten(start, tiefe="", ebene="h3"):
    z, v = start["zeitraeume"], start["nacht_gegen_vormittag"]
    alle = z["alle"]
    out = [f"""<article class="befund"><{ebene}>Nachts halten weniger das Limit ein</{ebene}>
{balken((("6–12 Uhr", z["vormittag"]["qualifiziert_median"], "hell"), ("22–6 Uhr", z["nacht"]["qualifiziert_median"], "dunkel")))}
<p>Anteil mit 3&nbsp;km/h Toleranz. An {v["qualifiziert_niedriger"]} von {v["messungen"]} Messungen war die Einhaltung nachts niedriger als am Vormittag.</p>
<a href="{tiefe}befunde/nacht.html">Tag und Nacht im Vergleich</a></article>""",
           f"""<article class="befund"><{ebene}>Wie viele halten das Limit ein?</{ebene}>
{punktwolke(start)}
<p>Jeder Punkt ist eine Messung. Je weiter rechts, desto mehr Fahrzeuge halten das Limit ein, mit 3&nbsp;km/h Toleranz. Bei {alle["unter_haelfte"]} von {alle["qualifiziert_messungen"]} Messungen ist es weniger als die Hälfte.</p>
<a href="{tiefe}befunde/einhaltung.html">Alle {alle["qualifiziert_messungen"]} Messungen im Vergleich</a></article>"""]
    n = start["verdeckt"].get("Norf")
    if n:
        out.append(f"""<article class="befund"><{ebene}>Villestraße: Das Display blieb dunkel</{ebene}>
{balken((("Anzeige an", n["offen"]["zu_schnell_prozent"], "hell"), ("Anzeige aus", n["verdeckt"]["zu_schnell_prozent"], "dunkel")), 50)}
<p>Anteil über {n["limit"] + 3}&nbsp;km/h Richtung Norf, gleiche Kalendertage {n["verdeckt_von"][:4] and int(n["verdeckt_von"][:4]) - 1} und {n["verdeckt_von"][:4]}. Ob die Anzeige der Grund war,
ist nicht belegt.</p>
<a href="{tiefe}befunde/villestrasse.html">Was dafür und was dagegen spricht</a></article>""")
    return '<div class="befunde">' + "".join(out) + "</div>"


# ------------------------------------------------------------------ Startseite

def datensatz():
    """Angaben für Suchmaschinen (schema.org)."""
    dateien = (("text/csv", "Eigene Auswertungen", "daten/auswertungen-eigen.csv"), ("text/csv", "Kennzahlen je Auswertung, Auslesung und Abschnitt", "daten/kennzahlen.csv"),
               ("text/csv", "Städtische Auswertungen", "daten/auswertungen-stadt.csv"), ("text/csv", "Auslesungen (DSD-Dateien)", "daten/auslesungen.csv"),
               ("text/csv", "Abschnitte", "daten/abschnitte.csv"), ("text/csv", "Kennzahlen je Tag", "daten/tage.csv"), ("text/csv", "Übersichtstabelle", "summary.csv"),
               ("application/gzip", "Daten je Tag, Stunde und km/h", "daten/stunden.csv.gz"))
    d = {"@context": "https://schema.org", "@type": "Dataset", "name": NAME + " – Messdaten",
         "description": "Private Auswertung der Geschwindigkeitsmessungen von Dialogdisplays der Stadt Neuss: Einhaltung des Tempolimits mit 3 km/h Toleranz, "
                        "Fahrzeuge je Stunde, V85, V95, bereinigt um Sommerzeit, Rauschboden und Regen. Eigene Berechnungen, nicht amtlich.",
         "url": BASIS, "inLanguage": "de", "isAccessibleForFree": True, "license": "https://creativecommons.org/publicdomain/zero/1.0/",
         "creator": {"@type": "Person", "name": "Fabian Grewing"},
         "keywords": ["Neuss", "Dialogdisplay", "Geschwindigkeitsmessung", "V85", "Tempolimit", "Informationsfreiheit"], "spatialCoverage": {"@type": "Place", "name": "Neuss"},
         "distribution": [{"@type": "DataDownload", "encodingFormat": art, "name": name, "contentUrl": BASIS + pfad} for art, name, pfad in dateien]}
    return '<script type="application/ld+json">' + json.dumps(d, ensure_ascii=False, separators=(",", ":")).replace("</", "<\\/") + "</script>"


# frühere Adressen der Übersicht: index.html#hinweise und Links in alten Mails
ALT = """<script>
(function () { var h = location.hash; if (h === "#hinweise") { location.replace("daten.html#hinweise"); }
else if (h === "#verhaltensgruppen" || h === "#statisch") { location.replace("tabelle.html" + location.search + h); } })();
</script>"""


def startseite(start, verz, ohne=()):
    beschreibung = ("Wie schnell wird in Neuss gefahren? Messungen der Dialogdisplays auf einer Karte, mit Einhaltung des Tempolimits (3 km/h Toleranz) nach Uhrzeit, neuesten "
                    "Messungen und Daten zum Herunterladen.")
    je = {m["id"]: m for m in start["messungen"]}
    alle, sch = start["zeitraeume"]["alle"], start["schneller"]
    kopf = rahmen.anfang("Wie schnell fährt Neuss?", "", beschreibung, mehr_head=datensatz() + "\n" + ALT + '\n<script src="labor.js"></script>', klasse="start")
    return kopf + f"""<section class="hell"><div class="innen auftakt">
<div>
<h1>Wie schnell fährt Neuss?</h1>
<p class="vorspann">Dialogdisplays zeigen Vorbeifahrenden ihr Tempo an und zeichnen es auf. Hier stehen die Ergebnisse von {start["standorte_gesamt"]} Messstellen in Neuss. Eine private Auswertung, kein Angebot der Stadt.</p>
<form class="suche" action="karte.html" role="search" data-suche>
<label for="suche">Straße oder Ortsteil suchen</label>
<input id="suche" name="q" type="search" autocomplete="off" placeholder="zum Beispiel Bonner Straße">
<ul class="treffer" hidden></ul><p class="muted" role="status"></p>
<div class="ungemessen" data-ungemessen aria-live="polite" hidden></div>
</form>
</div>
<div>{display(start)}</div>
</div></section>

<section class="hell zahlenband" aria-label="Zahlen"><div class="innen">
<p><strong>{millionen(start["fahrzeuge"])}</strong>Fahrzeuge gemessen, von {monat_de(start["von"])} bis {monat_de(start["bis"])}</p>
<p><strong>{alle["unter_haelfte"]} von {alle["qualifiziert_messungen"]}</strong>Messungen: Weniger als die Hälfte der Fahrzeuge hält das Limit ein, mit 3&nbsp;km/h Toleranz</p>
<p><strong>Jedes {sch["jedes"]}.</strong>Fahrzeug fährt bei Tempo {sch["limit"]} schneller als {sch["kmh"]}&nbsp;km/h</p>
<p class="muted auswahl">Gezählt sind {start["messungen_gezaehlt"]} von {start["messungen_gesamt"]} Messungen. <a href="nicht-gezaehlt.html">Welche nicht, und warum</a></p>
</div></section>

<section id="karte"><div class="innen">
<div class="titelzeile"><h2>Alle Messstellen auf der Karte</h2>{zeitknoepfe(ZEITEN_START)}</div>
<a class="sprung" href="#nach-karte">Karte überspringen</a>
{karte(start, ZEITEN_START, ohne=ohne)}
<p id="nach-karte" class="weiter"><a href="karte.html">Karte groß öffnen, filtern und sortieren</a></p>
</div></section>

<section id="befunde"><div class="innen">
<h2>Was die Messungen zeigen</h2>
{befundkarten(start)}
</div></section>

<section><div class="innen zweispaltig">
<div><h2>Neueste Messungen</h2><p class="muted">Die Zahl sagt, wie viele das Limit einhalten, mit 3&nbsp;km/h Toleranz.</p><ul class="liste">{"".join(zeile_messung(je[i]) for i in start["neueste"][:7])}</ul>{laufende(ohne)}
<p class="weiter"><a href="karte.html?sort=bis">Alle Messungen nach Datum</a></p></div>
<div><h2>Höchst- und Tiefstwerte</h2>{rekordliste(start)}</div>
</div></section>

<section class="hell"><div class="innen dreispaltig">
<div><h2>Woher die Zahlen kommen</h2><p>Gemessen haben Displays der Stadt Neuss. Einen Teil der Daten hat die Stadt nach dem Informationsfreiheitsgesetz herausgegeben, einen Teil stellt die zuständige Stelle direkt bereit.</p>
<p>Auswertung, Technik und Veröffentlichung sind ein privates Projekt von Fabian Grewing, unabhängig von der Stadt. Nicht amtlich, ohne Gewähr.</p></div>
<div><h2>Nachrechnen statt glauben</h2><p>Niemand muss diesen Ergebnissen einfach vertrauen. Deshalb liegen auch die Messdaten und die Skripte offen: So lässt sich jede Zahl nachrechnen, jede Schlussfolgerung prüfen und Eigenes auswerten.</p>
<p><a href="daten.html">CSV-Dateien und Methode</a>, <a href="{REPO}">Rohdaten und Skripte auf GitHub</a>. Die Daten sind gemeinfrei (CC0).</p></div>
<div><h2>Für Fachleute</h2><p>Die <a href="tabelle.html">großen Tabellen</a> zeigen alle Kennzahlen, auch nach den Zeiträumen der Verwaltung und je ausgelesener Datei.</p></div>
</div></section>
{json_script(daten_js(start, verz, ohne), "start-daten")}
""" + rahmen.ende(skripte='<script src="karte.js"></script>\n<script src="farbskala.js"></script>\n<script src="start.js"></script>')


# ------------------------------------------------------------------ Karte und Liste

def listenzeile(m, nr):
    k = m["zeiten"].get("alle") or {}
    q = quote_von(m)
    grund = m["ausschluss"] or ("Gerät misst erst ab dem Limit" if m.get("einhaltung_unbekannt") else "")
    hinweis = f'<small>{e(grund[0].upper() + grund[1:])}</small>' if grund else ""
    return (f'<tr data-nr="{nr}"{" class=ohne" if m["ausschluss"] else ""}><th scope="row"><a href="{e(adresse(m))}">{e(titel(m))}</a>{hinweis}</th>'
            f'<td class="num">{m["limit"] or "–"}</td>{farbskala.zelle(farbquote(m), quote_text(q))}<td class="num">{ganz(k["je_stunde"]) if k.get("je_stunde") is not None else "–"}</td>'
            f'<td class="num">{tag_de(m["bis"])}</td></tr>')


def listenzeile_ohne(x, nr):
    """Zeile einer laufenden Messung: Status und Foto beim Namen, keine Werte."""
    return (f'<tr data-nr="{nr}"><th scope="row"><a href="{e(ohne_daten.adresse(x))}">{e(x["name"])}</a><small>{e(x["status"])}, {ohne_daten.foto_vom(x)}</small></th>'
            f'<td class="num">{x["limit"] or "–"}</td>' + '<td class="num">–</td>' * 3 + "</tr>")


def listenzeilen(ms, ohne):
    """Alle Zeilen der Liste; laufende Messungen stehen nach dem Namen einsortiert, hinter den Messungen derselben Straße."""
    zeilen = [(ortsverzeichnis.norm(m["name"]), listenzeile(m, i)) for i, m in enumerate(ms)]
    for nr, x in enumerate(ohne, len(ms)):
        name = ortsverzeichnis.norm(x["name"])
        zeilen.insert(max([i for i, z in enumerate(zeilen, 1) if z[0] <= name or z[0].startswith(name)] or [0]), (name, listenzeile_ohne(x, nr)))
    return "".join(z for _, z in zeilen)


def kartenseite(start, verz, ohne=()):
    limits = sorted({m["limit"] for m in start["messungen"] if m["limit"]})
    ms = start["messungen"]
    spalten = (("name", "Messstelle", ""), ("limit", "Limit", " num"), ("quote", "Einhaltung", " num"),
               ("rate", "Fahrzeuge je Stunde", " num"), ("bis", "gemessen bis", " num"))
    kopf = "".join(f'<th scope="col" class="{k.strip()}" data-spalte="{s}"{" aria-sort=ascending" if s == "name" else ""}>{e(t)}</th>' for s, t, k in spalten)
    beschreibung = "Alle Messstellen der Dialogdisplays in Neuss auf einer Karte und als Liste: Tempolimit, Einhaltung mit 3 km/h Toleranz und Verkehr, nach Tageszeit und Tempolimit gefiltert."
    return rahmen.anfang("Karte und Liste aller Messstellen", "karte.html", beschreibung, aktiv="karte.html", klasse="weit") + f"""<h1>Karte und Liste</h1>
<p>{len(ms)} Messungen an {start["standorte_gesamt"]} Messstellen{ohne_daten.zusatz(ohne)}. Auf der Karte steht je Messstelle die jüngste, in der Liste jede.</p>
<form class="filterleiste" data-filterleiste hidden>
<div><label for="f-q">Straße oder Ortsteil</label><input id="f-q" name="q" type="search" autocomplete="off"></div>
<div><label for="f-limit">Tempolimit</label><select id="f-limit" name="limit"><option value="">alle</option>{"".join(f'<option value="{x}">Tempo {x}</option>' for x in limits)}</select></div>
<div><label for="f-zeit">Tageszeit</label><select id="f-zeit" name="zeit">{"".join(f'<option value="{z}">{e(n)}{"" if z == "alle" else " (" + e(t) + ")"}</option>' for z, n, t in ZEITEN)}</select></div>
<p role="status" class="muted" data-status></p>
</form>
<div class="ungemessen" data-ungemessen aria-live="polite" hidden></div>
<a class="sprung" href="#liste">Zur Liste springen</a>
{karte(start, (), ohne=ohne)}
<h2 id="liste">Liste</h2>
<div class="tablewrap"><table class="messliste" data-liste><thead><tr>{kopf}</tr></thead><tbody>{listenzeilen(ms, ohne)}</tbody></table></div>
<p class="muted">Einhaltung: Anteil der Fahrzeuge, die höchstens 3&nbsp;km/h über dem Limit fahren.
Graue Zeilen zählen in den Zahlen der Startseite nicht mit; der Grund steht dabei (<a href="nicht-gezaehlt.html">alle Ausnahmen</a>).</p>
<p>Eine Straße fehlt? <a href="messung-vorschlagen.html">So lässt sich eine Messung vorschlagen</a>.</p>
<p>Mehr Spalten, die Zeiträume der Verwaltung und die einzelnen Dateien stehen in den <a href="tabelle.html">großen Tabellen</a>.</p>
{json_script(daten_js(start, verz, ohne), "start-daten")}
""" + rahmen.ende(skripte='<script src="karte.js"></script>\n<script src="farbskala.js"></script>\n<script src="start.js"></script>')


# ------------------------------------------------------------------ Was nicht mitzählt

GRUPPEN = (("Ort oder Zeitraum unsicher", "Ort oder Zeitraum nicht gesichert", "Die Displays ziehen von Straße zu Straße, und eine ausgelesene Datei enthält oft Daten von zwei Orten. Wann ein "
            "Display umgehängt wurde, lässt sich meist aus den Daten bestimmen. Wo das nicht sicher gelingt, könnten Fahrzeuge einer anderen Straße in den Zahlen stecken."),
           ("an der Grenze zweier Tempolimits gemessen", "An der Grenze zweier Tempolimits gemessen", ""),
           ("Geschwindigkeiten nicht plausibel", "Geschwindigkeiten nicht plausibel", ""),
           ("", "Zu kurz gemessen", ""))


def zeitraum_tage(m):
    von, bis = tag_de(m["von"]), tag_de(m["bis"])
    return von if von == bis else f"{von} bis {bis}"


def nicht_gezaehlt(start):
    """Jede Messung, die in den Zahlen über alle Messstellen fehlt, mit ihrem Grund, und was sonst herausgerechnet ist."""
    raus, r = [m for m in start["messungen"] if m["ausschluss"]], start["regel"]
    gruppen = {}
    for m in raus:
        gruppen.setdefault(next(i for i, g in enumerate(GRUPPEN) if m["ausschluss"].startswith(g[0])), []).append(m)
    teile = []
    for i, ms in sorted(gruppen.items()):
        _, name, text = GRUPPEN[i]
        zeilen = "".join(f'<li id="{e(m["id"])}"><a href="{e(adresse(m))}"><strong>{e(titel(m))}</strong></a>, {zeitraum_tage(m)}<br>{e(m.get("begruendung") or m["ausschluss"])}</li>'
                         for m in ms)
        teile.append(f'<h3>{e(name)} ({len(ms)})</h3>{f"<p>{e(text)}</p>" if text else ""}<ul class="gruende">{zeilen}</ul>')
    ohne = [m for m in start["messungen"] if m["id"] in start["einhaltung_unbekannt"]]
    einhaltung = "" if not ohne else (
        f'<h2 id="einhaltung">Messungen ohne Angabe zur Einhaltung</h2><p>Diese {len(ohne)} Messungen zählen bei Fahrzeugen und Verkehr mit, bei der Einhaltung nicht: Das Gerät zeichnete erst ab etwa dem '
        'Tempolimit auf. Wer langsamer fuhr, steht nicht in den Daten, und der Anteil lässt sich deshalb nicht bestimmen.</p><ul class="gruende">'
        + "".join(f'<li id="{e(m["id"])}"><a href="{e(adresse(m))}"><strong>{e(titel(m))}</strong></a>, {zeitraum_tage(m)}: Tempo {m["limit"]}, '
                  f'aufgezeichnet ab {m["erfasst_ab"]}&nbsp;km/h</li>' for m in ohne) + "</ul>")
    return rahmen.anfang("Was nicht mitzählt, und warum", "nicht-gezaehlt.html", "Welche Messungen der Dialogdisplays in Neuss in den Zahlen über alle Messstellen fehlen, jede mit ihrem Grund.",
                         aktiv="daten.html") + f"""<p class="pfad"><a href="daten.html">Daten</a></p>
<h1>Was nicht mitzählt, und warum</h1>
<p class="vorspann">In die Zahlen über alle Messstellen gehen {start["messungen_gezaehlt"]} von {start["messungen_gesamt"]} Messungen ein. Die übrigen {len(raus)} stehen hier einzeln, jede mit ihrem Grund.</p>
<p>Ausgewählt wird nach festen Regeln, nicht danach, wie das Ergebnis ausfällt. Eine Messung zählt, wenn Ort und Zeitraum gesichert sind, ein Tempolimit für die ganze Messung gilt,
die Geschwindigkeiten plausibel sind und mindestens {r["min_tage"]} Tage und {r["min_stunden"]} Stunden aufgezeichnet wurden. Auch was nicht mitzählt, bleibt sichtbar: auf der Seite der Straße,
grau auf der <a href="karte.html">Karte</a> und in den <a href="daten.html">Dateien</a>. (<a href="{DOKU}stadtzahlen.md">Regeln im Einzelnen</a>)</p>
<h2 id="messungen">Messungen, die nicht mitzählen</h2>
{"".join(teile)}
{einhaltung}
<h2 id="stunden">Stunden mit wenig Verkehr</h2>
<p>Beim Verlauf über den Tag zählt eine Messung in einer Stunde nur mit, wenn dort insgesamt mindestens {r["min_fahrzeuge_je_stunde"]} Fahrzeuge erfasst sind. Nachts sind es deshalb weniger Messungen als am Tag.
Wie viele es je Stunde sind, steht auf der <a href="befunde/nacht.html">Seite zu Tag und Nacht</a>.</p>
<h2 id="fahrzeuge">Einzelne Fahrzeuge und Zeiten</h2>
<p>Auch innerhalb einer Messung zählt nicht jeder Eintrag. Was auf eine Straße zutrifft, steht dort unter „Genauer hinsehen“.</p>
<ul>
<li><strong>Regen:</strong> Zeiten mit Regen am Standort zählen nicht, weil Regen das Radar stört (Datenbasis: Deutscher Wetterdienst, Werte zusammengefasst). (<a href="{DOKU}wetter.md">Regen</a>)</li>
<li><strong>Störungen:</strong> Sehr langsame Werte, deren Zahl nicht vom Verkehr abhängt, sind herausgerechnet, wo sich das belegen lässt. (<a href="{DOKU}rauschen.md">Störungen</a>)</li>
<li><strong>Uhr:</strong> Fahrzeuge ohne nutzbare Uhrzeit zählen nicht, wenn sich die Zeit nicht rekonstruieren lässt. (<a href="{DOKU}uhr-bewertung.md">Prüfung der Uhr</a>)</li>
<li><strong>Andere Straße:</strong> Daten vom vorigen oder nächsten Ort des Displays sind der dortigen Messung zugeordnet. (<a href="{DOKU}auswertungen.md">Zuordnung</a>)</li>
<li><strong>Gegenverkehr:</strong> Er sieht die Anzeige nicht und steht deshalb getrennt auf der Straßenseite.</li>
</ul>
""" + rahmen.ende()


# ------------------------------------------------------------------ Messung vorschlagen

HAUPTSATZUNG = "https://www.neuss.de/fileadmin/Redaktion/downloads/ortsrecht/30-01_hauptsatzung.pdf"
ANREGUNGEN = "https://www.neuss.de/service/anregungen-und-beschwerden"


def vorschlagen(verz):
    """Wohin mit dem Wunsch nach einer Messung: Bezirksausschuss und Anregung an den Rat (docs/ortsverzeichnis.md)."""
    je = verz.teile_je_bezirk()
    zeilen = "".join(f'<li id="bezirk-{b["nr"].lower()}"><a href="{e(b["ausschuss"])}"><strong>Bezirksausschuss&nbsp;{b["nr"]}</strong></a> ({e(b["name"])})<br>Stadtteile: {e(", ".join(je[b["nr"]]))}</li>'
                     for b in verz.bezirke)
    doppelt = sorted({t for t in sum(je.values(), []) if sum(t in x for x in je.values()) > 1})
    return rahmen.anfang("Eine Messung vorschlagen", "messung-vorschlagen.html", "Wie sich in Neuss eine Messung mit einem Dialogdisplay vorschlagen lässt und welcher Bezirksausschuss für welchen Stadtteil zuständig ist.",
                         aktiv="karte.html") + f"""<p class="pfad"><a href="karte.html">Karte und Liste</a></p>
<h1>Eine Messung vorschlagen</h1>
<p class="vorspann">Wo ein Display hängt, entscheidet die Stadt Neuss. Diese Seite wertet nur aus, sie nimmt keine Vorschläge an und leitet nichts weiter. Es gibt aber zwei offizielle Wege.</p>
<h2>Über den Bezirksausschuss</h2>
<p>Jeder der acht Stadtbezirke hat einen Bezirksausschuss. Er kann zu allem, was den Bezirk betrifft, Vorschläge machen (<a href="{HAUPTSATZUNG}">Hauptsatzung</a>, §&nbsp;9), und dort stellt die Verwaltung auch
die Ergebnisse der Dialogdisplays vor. Ansprechbar sind die Mitglieder des Ausschusses. Die Verweise führen zu Mitgliedern und Sitzungen im Ratsinformationssystem der Stadt.</p>
<ul class="gruende">{zeilen}</ul>
<p class="muted">Die Grenzen der Bezirke folgen der Gebietskarte zur Hauptsatzung, sie ist hier auf etwa 50&nbsp;m genau nachgezeichnet.{" Durch " + " und ".join(doppelt) + " verläuft eine Bezirksgrenze." if doppelt else ""}
Für eine einzelne Straße nennt die <a href="./">Suche auf der Startseite</a> den Bezirk.</p>
<h2>Als Anregung an den Rat</h2>
<p>Nach der Gemeindeordnung kann man sich mit Anregungen und Beschwerden an den Rat wenden, allein oder gemeinsam mit anderen; Unterschriften muss man dafür nicht sammeln. In Neuss berät darüber der Ausschuss für Anregungen,
Beschwerden und Bürgerbeteiligung (AABB). Eingaben gehen mit Name und Anschrift per E-Mail an <a href="mailto:aabb@stadt.neuss.de?subject=Eingabe%20f%C3%BCr%20den%20AABB">aabb@stadt.neuss.de</a>,
Betreff „Eingabe für den AABB“. Alle Angaben, die dafür nötig sind, nennt die <a href="{ANREGUNGEN}">Stadt auf ihrer Seite</a>.</p>
<h2>Was in den Vorschlag gehört</h2>
<ul>
<li>die Straße und die Stelle, möglichst mit Hausnummer oder Querstraße</li>
<li>die Fahrtrichtung, die gemessen werden soll, und das Tempolimit dort</li>
<li>was die Messung klären soll, zum Beispiel das Tempo zu einer bestimmten Tageszeit oder nach einer Änderung an der Straße</li>
<li>ob in der Nähe schon gemessen wurde: Das zeigt die <a href="karte.html">Karte</a>.</li>
</ul>
""" + rahmen.ende()


# ------------------------------------------------------------------ Befunde

def stundenbild(start):
    """24 Säulen: Median der Einhaltung je Tagesstunde."""
    b, h, l, o = 720, 240, 44, 24
    sx = (b - l - 8) / 24
    s = [f'<svg class="hist" viewBox="0 0 {b} {h + o + 40}" role="img" aria-label="Median der Einhaltung je Tagesstunde">']
    for p in (0, 25, 50, 75, 100):
        y = o + h * (1 - p / 100)
        s.append(f'<line class="hist-gitter" x1="{l}" x2="{b - 8}" y1="{y:.1f}" y2="{y:.1f}"/><text class="hist-text" x="{l - 6}" y="{y + 4:.1f}" text-anchor="end">{p}&#8239;%</text>')
    werte = [x["qualifiziert_median"] for x in start["stunden"]]
    for i, x in enumerate(start["stunden"]):
        w = x["qualifiziert_median"]
        if w is None:
            continue
        px, y = l + i * sx, o + h * (1 - w / 100)
        text = f'{i}–{i + 1} Uhr: {dez(w)} % halten das Limit ein (Median aus {x["messungen"]} Messungen)'
        s.append(f'<g data-tipp="{e(text)}"><rect class="treffer" x="{px:.1f}" y="{o}" width="{sx:.1f}" height="{h}"/>'
                 f'<path class="{"b-nacht" if i >= 22 or i < 6 else "b-tag"}" d="M{px + 1.5:.1f} {o + h}V{y + 3:.1f}q0 -3 3 -3H{px + sx - 4.5:.1f}q3 0 3 3V{o + h}Z"/></g>')
        if w in (min(v for v in werte if v is not None), max(v for v in werte if v is not None)):
            s.append(f'<text class="hist-text hist-limit-text" x="{px + sx / 2:.1f}" y="{y - 6:.1f}" text-anchor="middle">{prozent(w)}&#8239;%</text>')
    for i in range(0, 25, 3):
        s.append(f'<text class="hist-text" x="{l + i * sx:.1f}" y="{o + h + 18}" text-anchor="middle">{i}</text>')
    s.append(f'<text class="hist-text" x="{(l + b) / 2}" y="{o + h + 36}" text-anchor="middle">Uhrzeit</text>')
    return "".join(s) + "</svg>"


def vergleichsbild(start, tiefe="../"):
    """Streubild: Einhaltung vormittags (x) gegen nachts (y), ein Punkt je Messung."""
    g, l, u = 440, 46, 42
    x = lambda p: l + (g - l - 10) * p / 100  # noqa: E731
    y = lambda p: 10 + (g - 10 - u) * (1 - p / 100)  # noqa: E731
    s = [f'<svg class="hist streu" viewBox="0 0 {g} {g}" role="group" aria-label="Einhaltung vormittags gegen nachts, ein Punkt je Messung">']
    for p in (0, 25, 50, 75, 100):
        s.append(f'<line class="hist-gitter" x1="{l}" x2="{g - 10}" y1="{y(p):.1f}" y2="{y(p):.1f}"/><line class="hist-gitter" x1="{x(p):.1f}" x2="{x(p):.1f}" y1="10" y2="{g - u}"/>'
                 f'<text class="hist-text" x="{l - 6}" y="{y(p) + 4:.1f}" text-anchor="end">{p}</text><text class="hist-text" x="{x(p):.1f}" y="{g - u + 16}" text-anchor="middle">{p}</text>')
    s.append(f'<line class="hist-limit" x1="{x(0)}" y1="{y(0)}" x2="{x(100)}" y2="{y(100)}"/><text class="hist-text hist-limit-text" x="{x(26):.0f}" y="{y(33):.0f}" text-anchor="middle" '
             f'transform="rotate(-45 {x(26):.0f} {y(33):.0f})">nachts wie vormittags</text>')
    for m in start["messungen"]:
        if m["ausschluss"] or m.get("einhaltung_unbekannt") or not {"nacht", "vormittag"} <= set(m["zeiten"]):
            continue
        v, n = m["zeiten"]["vormittag"]["qualifiziert"], m["zeiten"]["nacht"]["qualifiziert"]
        text = f'{titel(m)}: vormittags {dez(v)} %, nachts {dez(n)} %'
        s.append(f'<a href="{e(adresse(m, tiefe))}" data-tipp="{e(text)}" aria-label="{e(text)}"><circle class="b-punkt" cx="{x(v):.1f}" cy="{y(n):.1f}" r="5"/></a>')
    s.append(f'<text class="hist-text" x="{(l + g) / 2:.0f}" y="{g - 6}" text-anchor="middle">Einhaltung 6–12 Uhr in %</text>'
             f'<text class="hist-text" x="14" y="{(g - u) / 2:.0f}" text-anchor="middle" transform="rotate(-90 14 {(g - u) / 2:.0f})">Einhaltung 22–6 Uhr in %</text>')
    return "".join(s) + "</svg>"


def rechenweg(text, dateien, tiefe="../"):
    links = ", ".join(f'<a href="{tiefe}daten/{d}">{d}</a>' for d in dateien)
    return f'<section class="rechenweg"><h2>So ist es gerechnet</h2>{text}<p>Dateien zum Nachrechnen: {links} (<a href="{tiefe}DATEN.md">Datenwörterbuch</a>).</p></section>'


def _flusssatz(start):
    f = start.get("verkehrsfluss") or {}
    if not f.get("stark"):
        return ""
    return (f' {f["stark"]} der gezählten Messungen liegen nahe an einer Ampel oder an einer Kreuzung ohne Vorfahrt. Dort kann die Einhaltung günstiger aussehen als bei '
            f'freier Fahrt (<a href="{DOKU}verkehrsfluss.md">mehr dazu</a>).' + (f' Bei {f["unbekannt"]} ist die Lage dafür zu ungenau bekannt.' if f.get("unbekannt") else ""))


def _auswahlsatz(start):
    r = start["regel"]
    return (f'<p>Es zählen {start["messungen_gezaehlt"]} von {start["messungen_gesamt"]} Messungen: mindestens {r["min_tage"]} Tage lang und {r["min_stunden"]} Stunden aufgezeichnet, Ort und Zeitraum gesichert, nicht nachweislich an der Grenze zweier Tempolimits, plausible Geschwindigkeiten '
            f'(<a href="../nicht-gezaehlt.html">was nicht mitzählt, und warum</a>). Die Displays hängen dort, wo Verwaltung und Bezirksausschüsse sie haben wollten; die Zahlen gelten für diese Straßen, '
            f"nicht für ganz Neuss.{_flusssatz(start)}</p>")


def befund_seite(titel_, datei, beschreibung, inhalt):
    return (rahmen.anfang(titel_, "befunde/" + datei, beschreibung, tiefe="../", aktiv="befunde/index.html", klasse="detail artikel",
                          mehr_head=rahmen.krumen(("Befunde", "befunde/index.html"), (titel_, "befunde/" + datei)))
            + f'<p class="pfad"><a href="index.html">Befunde</a></p>\n<h1>{e(titel_)}</h1>\n{inhalt}\n' + rahmen.ende("../", skripte='<script src="../start.js"></script>'))


def befund_nacht(start):
    z, v = start["zeitraeume"], start["nacht_gegen_vormittag"]
    na, vo, n = z["nacht"], z["vormittag"], v["messungen"]
    je = [m for m in start["messungen"] if not m["ausschluss"] and not m.get("einhaltung_unbekannt")]
    ausnahmen = sorted((m for m in je if m["zeiten"]["nacht"]["qualifiziert"] >= m["zeiten"]["vormittag"]["qualifiziert"]), key=lambda m: m["name"])
    liste = "".join(f'<li><a href="{e(adresse(m, "../"))}">{e(titel(m))}</a>: nachts {dez(m["zeiten"]["nacht"]["qualifiziert"])}&nbsp;%, vormittags {dez(m["zeiten"]["vormittag"]["qualifiziert"])}&nbsp;%</li>'
                    for m in ausnahmen)
    return befund_seite("Nachts halten weniger das Limit ein", "nacht.html", f"Einhaltung des Tempolimits (mit 3 km/h Toleranz) nach Uhrzeit an {n} Messungen der Dialogdisplays in Neuss.", f"""
<p class="vorspann">Zwischen 22 und 6 Uhr halten in der mittleren Messung {prozent(na["qualifiziert_median"])}&nbsp;% der Fahrzeuge das Tempolimit ein, zwischen 6 und 12 Uhr sind es {prozent(vo["qualifiziert_median"])}&nbsp;%,
beides mit 3&nbsp;km/h Toleranz. Das gilt fast überall: An {v["qualifiziert_niedriger"]} von {n} Messungen war die Einhaltung nachts niedriger.</p>
<figure><h2>Im Lauf des Tages</h2>{stundenbild(start)}<figcaption>Anteil der Fahrzeuge, die das Limit mit 3&nbsp;km/h Toleranz einhalten, Median der Messungen je Tagesstunde. Dunkel: 22 bis 6 Uhr.</figcaption></figure>
<figure class="schmal"><h2>Jede Messung einzeln</h2>{vergleichsbild(start)}<figcaption>Ein Punkt je Messung. Unter der Linie: nachts halten weniger das Limit ein als vormittags. Antippen öffnet die Straße.</figcaption></figure>
<h2>Der Anteil steigt, die Zahl meist nicht</h2>
<p>Nachts sind viel weniger Fahrzeuge unterwegs. Je Stunde fahren deshalb nur an {v["mehr_zu_schnell_je_stunde"]} von {n} Messungen nachts mehr Fahrzeuge zu schnell (mehr als 3&nbsp;km/h über dem Limit) als vormittags.
Wer nachts unterwegs ist, trifft also seltener auf ein zu schnelles Fahrzeug, aber ein größerer Teil derer, die fahren, ist zu schnell.</p>
<h2>Woran das liegen könnte</h2>
<p>Die Displays messen Tempo, keine Gründe. Tagsüber fahren mehr Fahrzeuge hintereinander, und wer hinter einem langsameren fährt, wird mitgebremst. Nachts ist die Straße öfter frei.
Das könnte einen Teil des Unterschieds erklären, belegt ist es hier nicht. Auch wer nachts fährt und wohin, kann eine Rolle spielen.</p>
<p>Weniger als die Hälfte der Fahrzeuge hielt das Limit nachts an {na["unter_haelfte"]} von {na["qualifiziert_messungen"]} Messungen ein, vormittags an {vo["unter_haelfte"]} von {vo["qualifiziert_messungen"]}.</p>
{f"<h2>Die Ausnahmen</h2><p>An diesen Messungen war die Einhaltung nachts gleich oder höher:</p><ul>{liste}</ul>" if ausnahmen else ""}
<p><a href="../karte.html?zeit=nacht">Nachtwerte auf der Karte</a></p>
""" + rechenweg(_auswahlsatz(start) + f'<p>Median heißt: Jede Messung zählt gleich viel. Zählt man alle Fahrzeuge zusammen, sind es nachts {prozent(na["qualifiziert_alle_fahrzeuge"])}&nbsp;% und vormittags '
                f'{prozent(vo["qualifiziert_alle_fahrzeuge"])}&nbsp;%; ein großer Teil davon kommt dann von einer einzigen Straße. {len(start["einhaltung_unbekannt"])} Messungen fehlen, weil das Gerät dort erst ab dem Limit aufzeichnete. '
                f'Zeiten mit Regen zählen nicht, weil das Radar dann gestört ist (Datenbasis: Deutscher Wetterdienst, Werte zusammengefasst). Zu Raten und Anteilen: <a href="{DOKU}raten.md">Dokumentation</a>.</p>',
                ("kennzahlen.csv", "auswertungen-eigen.csv", "auswertungen-eigen-stunden.csv.gz")))


def befund_einhaltung(start):
    gut = sorted((m for m in start["messungen"] if farbquote(m) is not None), key=lambda m: (farbquote(m), m["name"]))
    z, n = start["zeitraeume"]["alle"], len(gut)
    zeilen = "".join(f'<tr><th scope="row"><a href="{e(adresse(m, "../"))}">{e(titel(m))}</a></th><td class="num">{m["limit"]}</td>{farbskala.zelle(farbquote(m), dez(farbquote(m)) + "&nbsp;%")}'
                     f'<td class="num">{ganz(m["zeiten"]["alle"]["je_stunde"]) if m["zeiten"]["alle"]["je_stunde"] is not None else "–"}</td><td class="num">{tag_de(m["bis"])}</td></tr>' for m in gut)
    lz = "".join(f'<tr><th scope="row">Tempo {x["limit"]}</th><td class="num">{x["qualifiziert_messungen"]}</td>{farbskala.zelle(x["qualifiziert_median"], quote_text(x["qualifiziert_median"]))}'
                 f'<td class="num">{x["unter_haelfte"]}</td></tr>' for x in start["limits"] if x["qualifiziert_messungen"])
    gross = [x for x in start["limits"] if x["qualifiziert_messungen"] >= 10]
    satz = ""
    if len(gross) >= 2:
        satz = ("<p>Die Limits mit mindestens zehn Messungen: " + ", ".join(
            f'bei Tempo {x["limit"]} halten in der mittleren Messung {prozent(x["qualifiziert_median"])}&nbsp;% das Limit ein' for x in gross)
            + ". Es sind aber verschiedene Straßen; was ein anderes Limit auf derselben Straße bewirkt, zeigt dieser Vergleich nicht.</p>")
    fehlen = z["messungen"] - z["qualifiziert_messungen"]
    return befund_seite("Wie viele halten das Limit ein?", "einhaltung.html", f"Einhaltung des Tempolimits mit 3 km/h Toleranz an {n} Messungen der Dialogdisplays in Neuss.", f"""
<p class="vorspann">In der mittleren Messung halten {prozent(z["qualifiziert_median"])}&nbsp;% der Fahrzeuge das Tempolimit ein, mit 3&nbsp;km/h Toleranz. An {z["unter_haelfte"]} von {n} Messungen ist es weniger als die Hälfte,
an {sum(farbquote(m) >= 90 for m in gut)} sind es mindestens 90&nbsp;%.</p>
<figure><h2>Jede Messung ein Punkt</h2>{punktwolke(start, gross=True, tiefe="../")}<figcaption>Ein Punkt je Messung, in Schritten von {KLASSE} Prozentpunkten. Die Farbe folgt dem genauen Wert. Antippen öffnet die Straße.</figcaption></figure>
<h2>Nach Tempolimit</h2>{satz}
<div class="tablewrap"><table><thead><tr><th>Limit</th><th class="num">Messungen</th><th class="num">Einhaltung (Median)</th><th class="num">davon unter der Hälfte</th></tr></thead><tbody>{lz}</tbody></table></div>
<h2>Alle Messungen, niedrigste Einhaltung zuerst</h2>
<div class="tablewrap"><table><thead><tr><th>Messstelle</th><th class="num">Limit</th><th class="num">Einhaltung</th><th class="num">Fahrzeuge je Stunde</th><th class="num">gemessen bis</th></tr></thead><tbody>{zeilen}</tbody></table></div>
""" + rechenweg(_auswahlsatz(start) + '<p>Eingehalten heißt: höchstens 3&nbsp;km/h über dem Tempolimit. Die Displays sind nicht geeicht, kleinere Überschreitungen lassen sich nicht sicher feststellen '
                f'(<a href="{DOKU}stufen.md">Toleranz und Farbskala</a>).' + (f" {fehlen} Messungen fehlen, weil das Gerät dort erst ab dem Limit aufzeichnete." if fehlen else "") + "</p>",
                ("kennzahlen.csv", "auswertungen-eigen.csv")))


def verlaufsbild(v):
    """Anteil über Limit plus Toleranz je Monat, je Fahrtrichtung eine Linie; Punkte ohne Füllung: Anzeige aus."""
    farben = {"Norf": "vg-1", "Grevenbroich": "vg-2"}
    monate = sorted({m["monat"] for r in v.values() for m in r["monate"]})
    nr = lambda s: int(s[:4]) * 12 + int(s[5:7]) - 1  # noqa: E731
    m0, m1 = nr(monate[0]), nr(monate[-1])
    b, h, l, r_, o = 720, 230, 44, 96, 26
    ymax = 10 * math.ceil(max(m["zu_schnell_prozent"] for r in v.values() for m in r["monate"]) / 10)
    x = lambda s: l + (b - l - r_) * (nr(s) - m0) / max(1, m1 - m0)  # noqa: E731
    y = lambda p: o + h * (1 - p / ymax)  # noqa: E731
    s = [f'<svg class="hist verlauf" viewBox="0 0 {b} {o + h + 44}" role="img" aria-label="Anteil der Fahrzeuge über 53 km/h je Monat und Fahrtrichtung">']
    zu = sorted(m["monat"] for r in v.values() for m in r["monate"] if m["verdeckt"])
    halb = (b - l - r_) / max(1, m1 - m0) / 2
    s.append(f'<rect class="b-zeit" x="{x(zu[0]) - halb:.1f}" y="{o}" width="{x(zu[-1]) - x(zu[0]) + 2 * halb:.1f}" height="{h}"/>'
             f'<text class="hist-text hist-limit-text" x="{(x(zu[0]) + x(zu[-1])) / 2:.1f}" y="{o - 8}" text-anchor="middle">Anzeige aus</text>')
    for p in range(0, ymax + 1, 10):
        s.append(f'<line class="hist-gitter" x1="{l}" x2="{b - r_}" y1="{y(p):.1f}" y2="{y(p):.1f}"/><text class="hist-text" x="{l - 6}" y="{y(p) + 4:.1f}" text-anchor="end">{p}&#8239;%</text>')
    ende = []
    for richtung, r in v.items():
        k = farben[richtung]
        teile, vor = [], None
        for m in r["monate"]:
            if vor is None or nr(m["monat"]) - vor > 2 or (teile and teile[-1][-1]["verdeckt"] != m["verdeckt"] and nr(m["monat"]) - vor > 1):
                teile.append([])
            teile[-1].append(m)
            vor = nr(m["monat"])
        for t in teile:
            ecken = " ".join("%.1f,%.1f" % (x(m["monat"]), y(m["zu_schnell_prozent"])) for m in t)
            s.append(f'<polyline class="linie {k}" points="{ecken}"/>' if len(t) > 1 else "")
        for m in r["monate"]:
            text = f'{monat_de(m["monat"] + "-01")}, Richtung {richtung}: {dez(m["zu_schnell_prozent"])} % über {r["limit"] + 3} km/h, Anzeige {"aus" if m["verdeckt"] else "an"}'
            s.append(f'<g data-tipp="{e(text)}"><circle class="treffer" cx="{x(m["monat"]):.1f}" cy="{y(m["zu_schnell_prozent"]):.1f}" r="12"/>'
                     f'<circle class="punkt-{"offen" if m["verdeckt"] else "voll"} {k}" cx="{x(m["monat"]):.1f}" cy="{y(m["zu_schnell_prozent"]):.1f}" r="4.5"/></g>')
        ende.append((y(r["monate"][-1]["zu_schnell_prozent"]), x(r["monate"][-1]["monat"]), richtung))
    for ey, ex, name in ende:
        s.append(f'<text class="hist-text hist-limit-text" x="{ex + 10:.1f}" y="{ey + 4:.1f}">{e(name)}</text>')
    for mo in range(m0, m1 + 1):
        if mo % 12 in (0, 6) or mo == m0:
            t = f"{mo // 12}-{mo % 12 + 1:02d}"
            s.append(f'<text class="hist-text" x="{x(t):.1f}" y="{o + h + 18}" text-anchor="middle">{MONATE[mo % 12][:3]}</text>'
                     + (f'<text class="hist-text" x="{x(t):.1f}" y="{o + h + 34}" text-anchor="middle">{mo // 12}</text>' if mo % 12 == 0 or mo == m0 else ""))
    return "".join(s) + "</svg>"


def befund_villestrasse(start):
    v = start["verdeckt"]
    n = v["Norf"]
    k = n.get("kontrolle")
    zeilen = "".join(f'<tr><th scope="row">Richtung {e(r)}</th><td class="num">{dez(x["offen"]["zu_schnell_prozent"])}&nbsp;%</td><td class="num">{dez(x["verdeckt"]["zu_schnell_prozent"])}&nbsp;%</td>'
                     f'<td class="num">{ganz(x["offen"]["fahrzeuge"])}</td><td class="num">{ganz(x["verdeckt"]["fahrzeuge"])}</td></tr>'
                     for r, x in v.items())
    jahr = int(n["verdeckt_von"][:4])
    kontrolle = ""
    if k:
        kontrolle = (f'<li><strong>Der Unterschied bleibt, als die Anzeige wieder läuft.</strong> Im Winter {k["davor"] and int(k["von"][:4]) - 1}/{k["von"][2:4]} waren in Richtung Norf {dez(k["davor"]["zu_schnell_prozent"])}&nbsp;% schneller als '
                     f'{n["limit"] + 3}&nbsp;km/h, im Winter {k["von"][:4]}/{k["bis"][2:4]} {dez(k["danach"]["zu_schnell_prozent"])}&nbsp;%. Die Anzeige lief beide Male.</li>')
    return befund_seite("Villestraße: Das Display blieb dunkel", "villestrasse.html", "Vergleich der Messungen auf der Villestraße in Neuss mit und ohne Anzeige des Dialogdisplays.", f"""
<p class="vorspann">Vom Frühjahr bis Juli {jahr} zeichnete das Display auf der Villestraße (Tempo {n["limit"]}) auf, zeigte aber nichts an. In dieser Zeit fuhren mehr Fahrzeuge zu schnell (mehr als 3&nbsp;km/h über dem Limit) als an denselben
Kalendertagen im Jahr davor. <strong>Ob die dunkle Anzeige der Grund war, ist nicht belegt.</strong></p>
<figure><h2>Anteil über {n["limit"] + 3}&nbsp;km/h je Monat</h2>{verlaufsbild(v)}<figcaption>Nur Schultage (Montag bis Freitag, ohne Ferien und Feiertage), Zeiten ohne Regen (Datenbasis: Deutscher Wetterdienst, Werte zusammengefasst), Monate mit genug Fahrzeugen. {n["limit"] + 3}&nbsp;km/h ist das Limit plus 3&nbsp;km/h Messtoleranz. Offene Punkte: Anzeige aus.</figcaption></figure>
<h2>Gleiche Kalendertage, {jahr - 1} mit und {jahr} ohne Anzeige</h2>
<div class="tablewrap"><table><thead><tr><th></th><th class="num">über {n["limit"] + 3} km/h, Anzeige an</th><th class="num">Anzeige aus</th><th class="num">Fahrzeuge an</th><th class="num">Fahrzeuge aus</th></tr></thead><tbody>{zeilen}</tbody></table></div>
<h2>Warum die Ursache offen ist</h2>
<ol>{kontrolle}
<li><strong>Auch langsamere Fahrzeuge sind schneller geworden.</strong> In Richtung Norf hat sich die ganze Verteilung um etwa denselben Faktor verschoben. Eine Anzeige, die Zuschnelle bremst, sollte vor allem den oberen Teil verändern.
Eine andere Ausrichtung des Radars verschiebt dagegen alle Werte.</li>
<li><strong>Das Gerät wurde gleichzeitig umgestellt.</strong> Mit der verdeckten Messung änderten sich auch Einstellungen des Geräts. Ob es dabei neu montiert oder ausgerichtet wurde, wissen wir nicht.</li></ol>
<p>Zwei Lesarten bleiben: Die Fahrenden haben sich an das Display gewöhnt und fahren seitdem schneller, oder das Gerät misst seit der Umstellung anders. Entscheiden ließe sich das mit Angaben zu Montage und Ausrichtung
oder mit einem zweiten Messgerät.</p>
<h2>Was die Verwaltung schreibt</h2>
<blockquote class="verw"><p>Bei den Standorten auf der Villestraße wurde diesmal eine „verdeckte Messung“ vorgenommen. Ein Unterschied zu den Ergebnissen der „offenen Messung“ vom Jahresanfang ist nicht festzustellen.</p></blockquote>
<p class="muted">Mitteilung zur Sitzung des Bezirksausschusses III am 14.11.2024. Sie vergleicht V85 und Mittelwert in ganzen km/h; dort beträgt der Unterschied 1 bis 2&nbsp;km/h. Am Anteil der Fahrzeuge über {n["limit"] + 3}&nbsp;km/h ist er besser zu sehen.</p>
<p><a href="../standorte/villestrasse.html">Alle Messungen der Villestraße</a></p>
""" + rechenweg(f'<p>„Gleiche Kalendertage“ schaltet die Jahreszeit aus: verglichen werden nur Schultage zwischen {tag_de(n["verdeckt_von"])} und {tag_de(n["verdeckt_bis"])} mit denselben Tagen des Vorjahres (Richtung Norf). '
                f'Spannen, weitere Prüfungen und Grenzen stehen in der <a href="{DOKU}verdeckt.md">Dokumentation</a>; ihre Zahlen weichen um wenige Zehntel ab, weil sie auch Zeiten mit Regen zählt.</p>',
                ("auswertungen-eigen-stunden.csv.gz", "auslesungen.csv")))


def befunde_index(start):
    return (rahmen.anfang("Befunde: Tempo nach Uhrzeit und Straße", "befunde/index.html", "Was die Messungen der Dialogdisplays in Neuss zeigen: Tag und Nacht, Einhaltung des Tempolimits, Messung mit und ohne Anzeige.", tiefe="../",
                          aktiv="befunde/index.html", klasse="weit")
            + f'<h1>Was die Messungen zeigen</h1>\n<p>Vergleiche über viele Messstellen, mit Rechenweg und Dateien zum Nachrechnen.</p>\n{befundkarten(start, "../", "h2")}\n'
              f'<h2>Höchst- und Tiefstwerte</h2><p class="muted">Aus den {start["messungen_gezaehlt"]} Messungen, die mitzählen (<a href="{DOKU}stadtzahlen.md">Regeln</a>). Ein Skript sucht sie heraus.</p>'
              f'<div class="schmal">{rekordliste(start, "../")}</div>'
            + rahmen.ende("../", skripte='<script src="../start.js"></script>'))


# ------------------------------------------------------------------ Daten

def groesse(pfad):
    try:
        n = os.path.getsize(pfad)
    except OSError:
        return ""
    return f"{dez(n / 1e6)} MB" if n >= 1e6 else f"{max(1, n // 1000)} KB"


DATEILISTE = (
    ("Zum Einstieg", (("daten/kennzahlen.csv", "Einhaltung, Raten, V85 und Mittel je Messung, auch nach Tageszeit"),
                      ("daten/auswertungen-eigen.csv", "Welches Display hat wann wo gemessen (eigene Auswertungen)"),
                      ("start.json", "Zahlen der Startseite und der Befunde"))),
    ("Zum Weiterrechnen", (("daten/auswertungen-eigen-stunden.csv.gz", "Fahrzeuge je Messung, Tag, Stunde und km/h"), ("daten/tage.csv", "Kennzahlen je Tag"),
                           ("daten/luecken.csv", "Stunden ohne Daten"), ("daten/saettigung.csv", "Geschätzter Anteil nicht erfasster Fahrzeuge"),
                           ("daten/bewegungen.csv", "Wann Displays umgehängt wurden"),
                           ("daten/gehend/kennzahlen.csv", "Gegenverkehr, der die Anzeige nicht sieht"))),
    ("Zeiträume der Verwaltung und ausgelesene Dateien", (("daten/auswertungen-stadt.csv", "Zeiträume und Zahlen aus den Mitteilungen der Verwaltung"),
                                                        ("daten/auswertungen-stadt-stunden.csv.gz", "dasselbe je Tag, Stunde und km/h"), ("daten/auslesungen.csv", "Ausgelesene Dateien mit Gerät, Lage und Prüfung der Uhr"),
                                                        ("daten/stunden.csv.gz", "Fahrzeuge je ausgelesener Datei, Tag, Stunde und km/h"), ("daten/abschnitte.csv", "Dateien, an erkannten Brüchen geteilt"),
                                                        ("summary.csv", "Übersicht der Dateien"), ("auslesungen.yaml", "Alle Einzelheiten je Datei (YAML)"))),
)


def datenseite(start, ziel):
    teile = []
    for name, dateien in DATEILISTE:
        zeilen = "".join(f'<tr><th scope="row"><a href="{p}">{e(p.split("daten/")[-1])}</a></th><td>{e(t)}</td><td class="num">{groesse(os.path.join(ziel, *p.split("/")))}</td></tr>' for p, t in dateien)
        teile.append(f'<h3>{e(name)}</h3><div class="tablewrap"><table><tbody>{zeilen}</tbody></table></div>')
    stand = f'Die jüngste Messung endet am {tag_de(start["bis"])}.' if start.get("bis") else ""
    return rahmen.anfang("Verkehrsdaten: Download und Methode", "daten.html", "Daten der Dialogdisplays in Neuss zum Herunterladen (CSV, CC0), Datenwörterbuch und Methode der Auswertung.", mehr_head=datensatz(), aktiv="daten.html") + f"""<h1>Daten und Methode</h1>
<p class="vorspann">Alle Daten stehen hier zum Herunterladen, als CSV und gemeinfrei (<a href="lizenzen.html">CC0</a>). {stand}</p>
<h2 id="dateien">Dateien</h2>
<p>Was jede Spalte bedeutet, steht im <a href="DATEN.md">Datenwörterbuch</a>. Alles zusammen, auch die einzelnen Fahrzeuge, gibt es als <a href="{REPO}/releases/latest">ZIP</a>;
die Rohdateien der Geräte und alle Skripte liegen auf <a href="{REPO}">GitHub</a>. KI-Assistenten finden eine Übersicht in <a href="llms.txt">llms.txt</a>.</p>
{"".join(teile)}
<h2 id="methode">Von der Rohdatei zur Zahl</h2>
<ol>
<li><strong>Auslesen.</strong> Jedes Display speichert für jedes Fahrzeug Zeit und Tempo. Die Dateien stammen von der Stadt Neuss: Einen Teil hat sie nach dem Informationsfreiheitsgesetz herausgegeben, einen Teil stellt die zuständige Stelle direkt bereit. (<a href="{DOKU}dsd-format.md">Dateiformat</a>)</li>
<li><strong>Uhr prüfen.</strong> Die Geräteuhren kennen keine Sommerzeit und waren teils verstellt. Alle Zeiten sind in Ortszeit umgerechnet; wo die Uhr nicht stimmt, sind die Zeiten rekonstruiert, oder die Fahrzeuge zählen nicht mit. (<a href="{DOKU}uhr-bewertung.md">Prüfung der Uhr</a>)</li>
<li><strong>Dem Ort zuordnen.</strong> Eine Datei enthält oft noch das Ende der vorigen Messstelle. Wann ein Display umgehängt wurde, steht in den Daten; danach sind die Messungen geteilt. (<a href="{DOKU}auswertungen.md">Zuordnung</a>)</li>
<li><strong>Störungen abziehen.</strong> Sehr langsame Werte, die nicht vom Verkehr abhängen, sind herausgerechnet, wo das belegt ist. Zeiten mit Regen zählen nicht, weil Regen das Radar stört (Datenbasis: Deutscher Wetterdienst, Werte zusammengefasst). (<a href="{DOKU}rauschen.md">Störungen</a>, <a href="{DOKU}wetter.md">Regen</a>)</li>
<li><strong>Vergleichen.</strong> Eingehalten heißt: höchstens 3&nbsp;km/h über dem Tempolimit. Das ist die einzige Toleranz. Sie steht für die Ungenauigkeit der Geräte, nicht für eine erlaubte Überschreitung. (<a href="{DOKU}stufen.md">Toleranz und Farben</a>, <a href="{DOKU}stadtzahlen.md">Zahlen über alle Messstellen</a>)</li>
</ol>
<h2 id="hinweise">Hinweise und Grenzen</h2>
<ul>
<li>Die Auswertungen sind eigene Berechnungen von Fabian Grewing aus den Rohdaten der Stadt Neuss, nicht amtlich und nicht geprüft. Alle Angaben ohne Gewähr. Gefährdung, Lärm und Ereignisse sind Schätzungen und kein Gutachten.</li>
<li>Die Displays sind keine geeichten Messgeräte. Unterschiede von wenigen km/h sind nicht sicher.</li>
<li>Gemessen wird nur dort, wo ein Display hing. Wer daran vorbeifährt, sieht sein Tempo und fährt vielleicht anders als sonst.</li>
<li>Die Lage der Messstellen ist meist aus Straßennamen und Beschreibungen geschätzt. (<a href="{DOKU}standorte.md">Lage</a>)</li>
<li>Ein Gerät zählt Fahrzeuge, keine Personen. Auch Fahrräder können darunter sein.</li>
<li>Nach jeder Messung ist ein Gerät einige Sekunden fast blind. Bei dichtem Verkehr fehlen deshalb Fahrzeuge, auf manchen Straßen geschätzt mindestens ein Drittel in der verkehrsreichsten Stunde. (<a href="{DOKU}totzeit.md#sättigung">Schätzung</a>)</li>
</ul>
<h2 id="mehr">Fachansichten</h2>
<ul>
<li><a href="nicht-gezaehlt.html">Was nicht mitzählt, und warum</a>: jede ausgenommene Messung mit ihrem Grund</li>
<li><a href="tabelle.html">Große Tabellen</a>: eigene und städtische Auswertungen, ausgelesene Dateien, Abschnitte, alle Kennzahlen</li>
<li><a href="brueche.html">Brüche in den Messungen</a> und ihre Erklärung</li>
<li><a href="{REPO}#readme">Dokumentation auf GitHub</a></li>
</ul>
""" + rahmen.ende()


def weiterleitung(ziel, pfad):
    """Seite unter einer früheren Adresse; führt ohne JavaScript weiter und steht nicht im Suchindex."""
    return (f'<!doctype html>\n<html lang="de"><head><meta charset="utf-8"><title>Weiterleitung – {NAME}</title><meta name="robots" content="noindex">'
            f'<link rel="canonical" href="{BASIS}{pfad}"><meta http-equiv="refresh" content="0; url={ziel}"></head>'
            f'<body><p>Diese Seite steht jetzt unter <a href="{ziel}">einer neuen Adresse</a>.</p></body></html>\n')


def ohne_zahlen():
    """Startseite eines Probelaufs, in dem keine Messung mitzählt (docs/stadtzahlen.md)."""
    return rahmen.anfang("Wie schnell fährt Neuss?", "") + '<h1>Wie schnell fährt Neuss?</h1><p>Noch keine Messung, die mitzählt. <a href="tabelle.html">Alle Tabellen</a></p>' + rahmen.ende()


def bauen(start, ziel, ohne=None):
    """Schreibt die Seiten; gibt die Dateinamen zurück. ohne: laufende Messungen (Standard: belege/ohne-daten.json)."""
    if not start["messungen_gezaehlt"]:
        seiten = {"index.html": ohne_zahlen()}
    else:
        verz = ortsverzeichnis.Verzeichnis()
        ohne = ohne_daten.eintraege(start) if ohne is None else ohne
        ortsverzeichnis.schreibe(ortsverzeichnis.bauen(start, verz, ohne), os.path.join(ziel, "suche.json"))
        seiten = {"index.html": startseite(start, verz, ohne), "karte.html": kartenseite(start, verz, ohne), "nicht-gezaehlt.html": nicht_gezaehlt(start), "messung-vorschlagen.html": vorschlagen(verz), "daten.html": datenseite(start, ziel), "befunde/index.html": befunde_index(start),
                  "befunde/nacht.html": befund_nacht(start), "befunde/einhaltung.html": befund_einhaltung(start)}
        if "Norf" in start["verdeckt"]:
            seiten["befunde/villestrasse.html"] = befund_villestrasse(start)
    os.makedirs(os.path.join(ziel, "befunde"), exist_ok=True)
    for name, text in seiten.items():
        with open(os.path.join(ziel, *name.split("/")), "w", encoding="utf-8", newline="\n") as fh:
            fh.write(text)
    if "befunde/einhaltung.html" in seiten:  # frühere Adresse des Befunds (bis Januar 2027)
        with open(os.path.join(ziel, "befunde", "abstand.html"), "w", encoding="utf-8", newline="\n") as fh:
            fh.write(weiterleitung("einhaltung.html", "befunde/einhaltung.html"))
    return list(seiten)


def main():
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--start", required=True, help="start.json (stadtzahlen.py)")
    ap.add_argument("--ziel", required=True, help="gebauter Seitenordner (_site)")
    a = ap.parse_args()
    with open(a.start, encoding="utf-8") as fh:
        print(", ".join(bauen(json.load(fh), a.ziel)), file=sys.stderr)


if __name__ == "__main__":
    main()
