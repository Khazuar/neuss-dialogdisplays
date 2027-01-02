# SPDX-License-Identifier: MIT
"""Baut je Standortordner eine Detailseite (standorte/<name>.html) fuer die GitHub Pages.

Aufruf (nach dsd2csv.py, das auswertung.json schreibt):
  python3 -I seiten_bauen.py --auswertung _site/auswertung.json --ziel _site

Eingaben:
  auswertung.json          Kennzahlen je DSD-Datei (dsd2csv.py)
  belege/metadaten.json    Angaben der Verwaltung und Geraete-Konfiguration (metadaten.py)
  belege/uhr-bewertung.json  Urteil zur Geraeteuhr je Abschnitt (uhr_belege.py)
  belege/neuss-adressen.csv  Hauskoordinaten für die Häuser auf der Lagekarte (tools/adressen_laden.py), optional

Die Seiten sind statisches HTML ohne Verbindungen zu anderen Servern. Nur die Auswahl nach Zeit, Tagen und Gruppe braucht
ein kleines eigenes Skript (site/filter.js), das ausschliesslich die eingebettete Datentabelle liest. Alle Texte aus den
Daten werden maskiert. Der Wortlaut der Verwaltung steht als Auszug da; massgeblich ist das verlinkte Dokument.
"""
import argparse
import collections
import datetime
import functools
import html
import json
import math
import os
import re
import sys
import urllib.parse

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))  # python -I nimmt das Skriptverzeichnis nicht auf
import einhaltung  # noqa: E402
import limitwechsel  # noqa: E402
import ohne_daten  # noqa: E402
import saettigung  # noqa: E402
import verkehrsfluss  # noqa: E402
import einschwingen  # noqa: E402
import gruppen  # noqa: E402
import karten  # noqa: E402
import rahmen  # noqa: E402
import standorte  # noqa: E402
import strassenseite  # noqa: E402
from dsd2csv import WETTER_VARIANTEN, aufprall_kmh, aufprall_marke, eingehalten_bis, standort_slug  # noqa: E402
import farbskala  # noqa: E402
from uhr_belege import gesamturteil  # noqa: E402

REPO = "https://github.com/Khazuar/neuss-verkehrsmessungen"
MIN_FAHRZEUGE_ABSCHNITT = 2000  # kleinere Uhr-Abschnitte werden zusammengefasst

EINSTUFUNG = {
    "voellig_unkritisch": ("völlig unkritisch", "ok"), "unkritisch": ("unkritisch", "ok"), "unauffaellig": ("unauffällig", "ok"),
    "noch_akzeptabel": ("noch akzeptabel", "mid"), "grenzwertig": ("grenzwertig", "mid"), "ueberdurchschnittlich_hoch": ("überdurchschnittlich hoch", "bad"),
    "deutlich_zu_hoch": ("deutlich zu hoch", "bad"), "ueberhoeht": ("überhöht", "bad"),
}
URTEIL = {"plausibel": "ok", "eingeschraenkt": "mid", "unbrauchbar": "bad"}
URTEIL_TEXT = {"plausibel": "plausibel", "eingeschraenkt": "eingeschränkt", "unbrauchbar": "unbrauchbar"}
ART_TEXT = {"unzureichend_belegt": "nicht ausreichend belegt", "widerspruch": "Widerspruch in den Belegen",
            "zurueckgesetzt": "Uhr zurückgesetzt (Standarddatum 2020-01-01)"}
ZEITRAEUME = [("alle", "Alle ausgewerteten Fahrzeuge"), ("bereinigt", "Nur Fahrzeuge mit nutzbarer Zeit"),
              ("nacht", "Nacht (22–6 Uhr)"), ("vormittag", "Vormittag (6–12 Uhr)"), ("nachmittag", "Nachmittag (12–19 Uhr)"),
              ("abend", "Abend (19–22 Uhr)"), ("schulweg", "Schulweg (Mo–Fr, 7–8 Uhr)")]
METHODE_TEXT = {
    "name_zeitraum": "über Straßenname und Erfassungszeitraum",
    "name_werte": "über Straßenname, Sitzungsdatum und die Werte der DSD-Datei (Abgleich nicht unabhängig)",
    "name_werte_zeitraum_abweichend": "über Straßenname und die Werte der DSD-Datei; der genannte Zeitraum passt nicht (Abgleich nicht unabhängig)",
    "name_einzige_datei": "nur über Straßenname und Sitzungsdatum, es kommt keine andere Datei in Frage",
}


# ------------------------------------------------------------------ Formatierung

def e(x):
    return html.escape("" if x is None else str(x), quote=True)


def ganz(n):
    return f"{n:,}".replace(",", ".") if isinstance(n, int) else "–"


def dez(x, stellen=1):
    return f"{x:.{stellen}f}".replace(".", ",") if isinstance(x, (int, float)) else "–"


def iso_de(s):
    """'2025-10-26' -> '26.10.2025'"""
    m = re.match(r"(\d{4})-(\d{2})-(\d{2})", s or "")
    return f"{m.group(3)}.{m.group(2)}.{m.group(1)}" if m else (s or "–")


def zeit_de(s):
    """'2025-10-26 08:38:52' -> '26.10.2025 08:38'"""
    m = re.match(r"(\d{4})-(\d{2})-(\d{2})[ T](\d{2}):(\d{2})", s or "")
    return f"{m.group(3)}.{m.group(2)}.{m.group(1)} {m.group(4)}:{m.group(5)}" if m else (s or "–")


def bereinige(ordner):
    """'07_2024_ Einsteinstraße' -> 'Einsteinstraße', 'Stationär_Villestraße/FR GV' -> 'Stationär Villestraße / FR GV'"""
    teile = []
    for i, t in enumerate(ordner.split("/")):
        t = re.sub(r"^\d+(?:[-_]\d{4})?_\s*" if i == 0 else r"^\d{4}_", "", t)
        teile.append(t.replace("_", " ").strip())
    return " / ".join(teile)


def quote_pfad(p):
    return urllib.parse.quote(p, safe="/")


VERWALTUNG_MASSSTAB = ("Die Verwaltung bewertet nach der V85. Eine qualifizierte Einhaltung von mindestens 85&nbsp;% entspricht einer V85 von höchstens "
                       "Limit&nbsp;+&nbsp;3&nbsp;km/h.")  # die Seite selbst bewertet nur nach der Einhaltung (docs/stufen.md)


def abstand_text(v85, limit):
    """Abstand der V85 zum Tempolimit in Worten, nur neben den Angaben der Verwaltung; leer ohne Tempolimit."""
    if not isinstance(v85, (int, float)) or not limit:
        return ""
    d = v85 - limit
    return "genau am Limit" if d == 0 else f"{ganz(abs(d))}&nbsp;km/h {'über' if d > 0 else 'unter'} dem Limit"


def badge(text, art):
    return f'<span class="badge {art}">{e(text)}</span>'


# ------------------------------------------------------------------ Bausteine

def quote_text(q):
    return "–" if q is None else f"{dez(q, 2)}&nbsp;%"


def kennzahlen_tabelle(row, abschnitt=False):
    """Tabelle der Kennzahlen: alle Fahrzeuge, bereinigt und die Teilzeiträume (bei einem Abschnitt nur Fahrzeuge mit nutzbarer Zeit)."""
    quellen = {"alle": row, "bereinigt": row.get("bereinigt") or {}, **(row.get("teilzeitraeume") or {})}
    zeilen = []
    for key, label in ZEITRAEUME:
        if abschnitt and key == "bereinigt":
            continue
        if abschnitt and key == "alle":
            label = "Alle Fahrzeuge des Abschnitts (nutzbare Zeit)"
        q = quellen.get(key) or {}
        n = q.get("anzahl_fahrzeuge")
        g, h = q.get("geschwindigkeit_kmh") or {}, q.get("einhaltung") or {}
        if not n:
            zeilen.append(f'<tr><th scope="row">{e(label)}</th><td class="num">0</td><td colspan="5" class="muted">keine Fahrzeuge</td></tr>')
            continue
        quote = h.get("qualifizierte_einhaltungsquote_prozent")
        zeilen.append(
            f'<tr><th scope="row">{e(label)}</th><td class="num">{ganz(n)}</td>{farbskala.zelle(quote, quote_text(quote))}'
            f'<td class="num">{dez(g.get("mittel"))}</td><td class="num">{ganz(g.get("v85"))}</td>'
            f'<td class="num">{ganz(g.get("v95"))}</td><td class="num">{ganz(g.get("v99"))}</td></tr>')
    return ('<div class="tablewrap"><table><caption class="muted">Kennzahlen nach Zeitraum, '
            'Tageszeiten in Ortszeit. Einhaltung: Anteil der Fahrzeuge bis 3&nbsp;km/h über dem Tempolimit.</caption><thead><tr><th>Zeitraum</th>'
            '<th class="num">Fahrzeuge</th><th class="num">Einhaltung</th><th class="num">Ø km/h</th>'
            '<th class="num">V85</th><th class="num">V95</th><th class="num">V99</th></tr></thead><tbody>' + "".join(zeilen) + "</tbody></table></div>"
            + (f'<p class="muted">Einhaltung nicht bestimmbar: Das Gerät zeichnete erst ab {row["einhaltung_erst_ab_kmh"]}&nbsp;km/h auf, langsamere '
               "Fahrzeuge fehlen.</p>" if row.get("einhaltung_erst_ab_kmh") else ""))


def uhr_abschnitt(row, abschnitte, rel):
    uhr = row.get("uhr") or {}
    ges = gesamturteil(abschnitte)
    if ges:
        bew, anteil = ges
        kopf = (f'{badge("Uhr " + URTEIL_TEXT[bew], URTEIL[bew])} {dez(100 * anteil, 1)}&nbsp;% der Fahrzeuge liegen in Abschnitten, '
                'deren Uhr anhand von Belegen als plausibel gelten kann (Tabelle unten).')
    else:
        kopf = "Für diese Datei liegt keine Prüfung der Uhr anhand von Belegen vor."
    nutzbar = {"nutzbar": "nutzbar", "teilweise_nutzbar": "teilweise nutzbar", "nicht_nutzbar": "nicht nutzbar"}.get(uhr.get("nutzbarkeit"))
    z = [f'<h4>Geräteuhr</h4><p>{kopf}</p>']
    if nutzbar:
        z.append(f'<p>Zeitstempel für die Auswertung nach Tageszeit: <strong>{nutzbar}</strong> '
                 f'({dez(uhr.get("fahrzeuge_mit_nutzbarer_zeit_prozent"), 1)}&nbsp;% der Fahrzeuge, kein Reset, keine Datumssprünge, '
                 'kein Versatz um Stunden). Das ist eine formale Prüfung und sagt nicht, dass die Uhrzeit stimmt; '
                 'das zeigen nur die Belege in der Tabelle.</p>')
    if uhr.get("hinweise"):
        z.append("<ul>" + "".join(f"<li>{e(h)}</li>" for h in uhr["hinweise"]) + "</ul>")
    gross = [a for a in abschnitte if a["fahrzeuge"] >= MIN_FAHRZEUGE_ABSCHNITT]
    klein = [a for a in abschnitte if a["fahrzeuge"] < MIN_FAHRZEUGE_ABSCHNITT]
    if gross or klein:
        zeilen = []
        for a in gross:
            art = ART_TEXT.get(a.get("art"), "") if a["urteil"] == "eingeschraenkt" else ""
            gruende = "".join(f"<li>{e(g)}</li>" for g in a.get("begruendung", []))
            zeilen.append(
                f'<tr><td>{e(zeit_de(a["start"]))} bis {e(zeit_de(a["ende"]))}</td><td class="num">{ganz(a["fahrzeuge"])}</td>'
                f'<td>{badge(URTEIL_TEXT[a["urteil"]], URTEIL[a["urteil"]])}{" – " + e(art) if art else ""}'
                f'{"<details><summary>Begründung</summary><ul>" + gruende + "</ul></details>" if gruende else ""}</td></tr>')
        if klein:
            urteile = ", ".join(sorted({URTEIL_TEXT[a["urteil"]] for a in klein}))
            zeilen.append(f'<tr><td>{len(klein)} weitere kurze Abschnitte</td><td class="num">{ganz(sum(a["fahrzeuge"] for a in klein))}</td>'
                          f'<td>{e(urteile)}</td></tr>')
        z.append('<div class="tablewrap"><table><caption class="muted">Abschnitte der Aufzeichnung (Gerätezeit) und Urteil zur Uhr</caption>'
                 '<thead><tr><th>Abschnitt</th><th class="num">Fahrzeuge</th><th>Urteil</th></tr></thead><tbody>' + "".join(zeilen) +
                 "</tbody></table></div>")
    z.append(f'<p class="muted">Alle Belege: <a href="{REPO}/blob/main/{quote_pfad(rel)}/uhr-analyse.md">uhr-analyse.md</a>, '
             f'Verfahren: <a href="{REPO}/blob/main/docs/uhr-bewertung.md">Bewertung der Geräteuhr</a>.</p>')
    return "".join(z)


def abgleich_tabelle(eintrag):
    ab = eintrag.get("abgleich_dsd")
    if not ab:
        return ""
    abw = ab.get("abweichung_dsd_minus_verwaltung", {})

    def zeile(name, verw, dsd, diff):
        return f'<tr><th scope="row">{e(name)}</th><td class="num">{verw}</td><td class="num">{dsd}</td><td class="num">{diff}</td></tr>'

    z = []
    if eintrag.get("v85_kmh") is not None:
        z.append(zeile("V85 (km/h)", ganz(eintrag["v85_kmh"]), ganz(ab.get("v85_kmh")), f'{abw.get("v85_kmh", 0):+d}'.replace("+0", "0")))
    if eintrag.get("mittel_kmh") is not None:
        z.append(zeile("Mittleres Tempo (km/h)", ganz(eintrag["mittel_kmh"]), dez(ab.get("mittel_kmh")), dez(abw.get("mittel_kmh"), 1)))
    je_tag = eintrag.get("fahrzeuge_je_tag")
    if je_tag:
        teile = " + ".join(f"{ganz(v)} ({k})" if k != "gesamt" else ganz(v) for k, v in je_tag.items())
        z.append(zeile("Fahrzeuge je Tag", teile, ganz(ab.get("fahrzeuge_je_tag")),
                       f'{abw["fahrzeuge_je_tag_prozent"]:+d}&nbsp;%' if "fahrzeuge_je_tag_prozent" in abw else "–"))
    if not z:
        return ""
    return ('<div class="tablewrap"><table><caption class="muted">Abgleich: Angabe der Verwaltung gegen die DSD-Datei (aus der DSD '
            'berechnet, nur Fahrzeuge mit nutzbarer Zeit, alle Geschwindigkeiten, ohne Abzug des Rauschbodens)</caption><thead><tr><th>Kennzahl</th><th class="num">Verwaltung</th>'
            '<th class="num">DSD</th><th class="num">Abweichung</th></tr></thead><tbody>' + "".join(z) + "</tbody></table></div>")


def verwaltung_karte(eintrag, mit_abgleich=True):
    q = eintrag.get("quellen") or []
    kopf = []
    if eintrag.get("zeitraum"):
        kopf.append(f'Erfassungszeitraum {iso_de(eintrag["zeitraum"][0])} bis {iso_de(eintrag["zeitraum"][1])}')
    elif eintrag.get("zeitraum_in_mitteilung"):
        kopf.append(f'Zeitraum laut Mitteilung {iso_de(eintrag["zeitraum_in_mitteilung"][0])} bis '
                    f'{iso_de(eintrag["zeitraum_in_mitteilung"][1])} (nicht verwendet)')
    else:
        kopf.append("kein Erfassungszeitraum genannt")
    z = [f'<article class="card"><h4>{e(eintrag.get("bezeichnung"))}</h4><p class="muted">{e("; ".join(kopf))}</p>']
    badges = []
    if eintrag.get("einstufung_verwaltung") in EINSTUFUNG:
        text, art = EINSTUFUNG[eintrag["einstufung_verwaltung"]]
        badges.append("Einstufung der Verwaltung: " + badge(text, art))
    if eintrag.get("massnahmen_verwaltung"):
        badges.append("Maßnahmen: " + e(eintrag["massnahmen_verwaltung"]))
    if badges:
        z.append("<p>" + " &nbsp;·&nbsp; ".join(badges) + "</p>")
    if eintrag.get("stellungnahme_verwaltung"):
        z.append('<blockquote class="verw"><p>' + "</p><p>".join(e(s) for s in eintrag["stellungnahme_verwaltung"]) +
                 "</p></blockquote>")
    fakten = []
    if eintrag.get("tempolimit_kmh"):
        fakten.append(("Tempolimit laut Mitteilung", f'{eintrag["tempolimit_kmh"]}&nbsp;km/h'))
    if eintrag.get("v85_kmh") is not None:
        abstand = abstand_text(eintrag["v85_kmh"], eintrag.get("tempolimit_kmh"))  # neben der Einstufung der Verwaltung, ohne Zuschlag
        fakten.append(("V85", f'{eintrag["v85_kmh"]}&nbsp;km/h' + (f", {abstand}" if abstand else "")))
    if eintrag.get("mittel_kmh") is not None:
        fakten.append(("Mittleres Tempo", f'{eintrag["mittel_kmh"]}&nbsp;km/h'))
    if eintrag.get("fahrzeuge_je_tag"):
        fakten.append(("Fahrzeuge je Tag", " + ".join(f"{ganz(v)} ({e(k)})" if k != "gesamt" else ganz(v)
                                                      for k, v in eintrag["fahrzeuge_je_tag"].items())))
    if eintrag.get("fahrzeuge_im_zeitraum"):
        fakten.append(("Fahrzeuge im Zeitraum", " + ".join(f"{ganz(v)} ({e(k)})" if k != "gesamt" else ganz(v)
                                                           for k, v in eintrag["fahrzeuge_im_zeitraum"].items())))
    if eintrag.get("anteil_unter"):
        a = eintrag["anteil_unter"]
        fakten.append(("Anteil", f'{dez(a["prozent"])}&nbsp;% fuhren unter {a["kmh"]}&nbsp;km/h'))
    if eintrag.get("anteil_ueber"):
        a = eintrag["anteil_ueber"]
        fakten.append(("Anteil", f'{dez(a["prozent"])}&nbsp;% fuhren über {a["kmh"]}&nbsp;km/h'))
    if fakten:
        z.append('<dl class="facts">' + "".join(f"<dt>{e(k)}</dt><dd>{v}</dd>" for k, v in fakten) + "</dl>")
    if eintrag.get("hinweise_verwaltung"):
        z.append("<p>Hinweise der Verwaltung: " + e("; ".join(eintrag["hinweise_verwaltung"])) + ".</p>")
    if mit_abgleich:
        z.append(abgleich_tabelle(eintrag))
    zu = eintrag.get("zuordnung") or {}
    z.append(f'<p class="muted">Zuordnung zu dieser DSD-Datei {e(METHODE_TEXT.get(zu.get("methode"), zu.get("methode")))}.</p>')
    if eintrag.get("zeitraum_hinweis"):
        z.append(f'<p class="muted">{e(eintrag["zeitraum_hinweis"])}.</p>')
    quellen = []
    for s in q:
        name = f'Mitteilung {s["vorlage"]}' if s.get("vorlage") else f'Mitteilung (Vorlage {s.get("ris_vorlage_id")})'
        quellen.append(f'<a href="{e(s["dokument"])}">{e(name)}</a> ({e(s.get("gremium"))}, Sitzung {e(iso_de(s.get("sitzung")))})')
    if quellen:
        z.append('<p class="muted">Quelle: ' + "; ".join(quellen) + " – Ratsinformationssystem der Stadt Neuss.</p>")
    z.append("</article>")
    return "".join(z)


HINWEIS = rahmen.HINWEIS
WETTER_QUELLE = "Datenbasis: Deutscher Wetterdienst, Werte zusammengefasst."  # steht überall, wo eine Seite Wetterangaben verwendet (docs/wetter.md)


def gefaehrdung_tabelle(row):
    """Gefaehrdung je Zeitraum mit Erklaerung."""
    return _schaetzung(row, True, False)


def laerm_tabelle(row):
    """Laerm je Zeitraum mit Erklaerung."""
    return _schaetzung(row, False, True)


def schaetzung_tabellen(row):
    """Gefaehrdung und Laerm je Zeitraum (zwei kleine Tabellen mit Erklaerung)."""
    return _schaetzung(row, True, True)


def ergebnis_ueber(quellen, limit):
    """Ein Satz: Fahrzeuge je Stunde über Limit plus Toleranz, am ganzen Tag und nachts."""
    def rate(key):
        return ((quellen.get(key) or {}).get("raten") or {}).get("ueber_limit_plus_toleranz_je_stunde")
    tag, nacht = rate("bereinigt"), rate("nacht")
    tag = rate("alle") if tag is None else tag
    if tag is None or not limit:
        return ""
    return (f'<p>Im Mittel fuhren je Stunde <strong>{dez(tag, 1)}</strong> Fahrzeuge schneller als {limit + strassenseite.TOLERANZ}&nbsp;km/h (Limit plus '
            f'{strassenseite.TOLERANZ}&nbsp;km/h Messtoleranz)' + (f', zwischen 22 und 6 Uhr {dez(nacht, 1)}' if nacht is not None else "") + '.</p>')


def ergebnis_laerm(quellen):
    laut = ((quellen.get("bereinigt") or {}).get("laerm") or (quellen.get("alle") or {}).get("laerm") or {}).get("mind_3_db_lauter_je_stunde")
    return "" if laut is None else (f'<p>Geschätzt fuhren je Stunde <strong>{dez(laut, 1)}</strong> Fahrzeuge mindestens 3&nbsp;dB lauter vorbei als eines, das genau das '
                                    'Tempolimit fährt.</p>')


def _schaetzung(row, mit_gefaehrdung, mit_laerm):
    quellen = {"alle": row, "bereinigt": row.get("bereinigt") or {}, **(row.get("teilzeitraeume") or {})}
    gz, lz, uz = [], [], []
    for key, label in ZEITRAEUME:
        label = "Ganzer Tag" if key == "bereinigt" else label
        q = quellen.get(key) or {}
        g, l, r = q.get("gefaehrdung"), q.get("laerm"), q.get("raten")
        if not r:  # Raten brauchen vollstaendig aufgezeichnete Stunden (nicht fuer die Rohdaten ohne nutzbare Zeit)
            continue
        if g and mit_gefaehrdung:
            uz.append(f'<tr><th scope="row">{e(label)}</th><td class="num">{dez(r["fahrzeuge_je_stunde"], 1)}</td>'
                      f'<td class="num">{dez(r["ueber_limit_plus_toleranz_je_stunde"], 1)}</td></tr>')
            gz.append(f'<tr><th scope="row">{e(label)}</th><td class="num">{dez(r["zusatzrisiko_je_stunde"], 2)}</td>'
                      f'<td class="num">{dez(g.get("aufprall_ab_30_kmh_je_stunde"), 1)}</td>'
                      f'<td class="num">{dez(g.get("aufprall_ueber_50_kmh_je_stunde"), 1)}</td>'
                      f'<td class="num">{dez(g.get("aufprall_p95_kmh"))}</td><td class="num">{dez(g.get("aufprall_p99_kmh"))}</td></tr>')
        if l and mit_laerm:
            lz.append(f'<tr><th scope="row">{e(label)}</th><td class="num">{dez(l.get("mind_3_db_lauter_je_stunde"), 1)}</td>'
                      f'<td class="num">{dez(l.get("mind_6_db_lauter_je_stunde"), 1)}</td>'
                      f'<td class="num">{dez(l["spitzenpegel_p99_gegenueber_limit_db"])}&nbsp;dB</td></tr>')
    z = []
    if gz:
        anh = (row.get("gefaehrdung") or {}).get("anhaltestrecke_bei_limit_m")
        z.append('<h4>Zu schnelle Fahrzeuge je Stunde</h4>' + ergebnis_ueber(quellen, row.get("tempolimit_kmh"))
                 + '<div class="tablewrap"><table><thead><tr><th>Zeitraum</th><th class="num">alle Fahrzeuge</th>'
                 '<th class="num">mehr als 3&nbsp;km/h über dem Limit</th></tr></thead><tbody>' + "".join(uz) + '</tbody></table></div>'
                 '<p class="muted">Fahrzeuge je vollständig aufgezeichneter Stunde. Etwa 3&nbsp;% erfasst das Gerät nicht, bei Regen mehr; es sind also Untergrenzen '
                 f'(<a href="{REPO}/blob/main/docs/raten.md">Raten statt Anteile</a>).</p>'
                 '<details><summary>Gefährdung: Was höheres Tempo bei einem Unfall bedeutet (Modell)</summary>'
                 '<p>Wer sich an der Straße aufhält, trägt das Risiko durch die Fahrzeuge, die <em>schneller als erlaubt</em> fahren, und es '
                 'wächst mit ihrer Zahl, nicht mit ihrem Anteil am Verkehr: Zehn zu schnelle Fahrzeuge unter hundert gefährden '
                 'nicht mehr als zehn unter tausend. Die Tabelle zählt deshalb je Stunde, und Fahrzeuge bis 3&nbsp;km/h über dem Tempolimit zählen nicht. Das Zusatzrisiko je '
                 'Stunde summiert für jedes schnellere Fahrzeug, um wie viel die Unfallschwere höher ist, verglichen mit einem Fahrzeug, das gerade '
                 'noch als eingehalten zählt (Limit&nbsp;+&nbsp;3&nbsp;km/h); sie wächst grob mit der 4. Potenz der Geschwindigkeit (Potenzmodell nach Nilsson). Die Aufprallspalten fragen: Ein Kind tritt genau dort auf die Fahrbahn, wo ein Auto mit dem '
                 f'Tempolimit gerade noch zum Stehen kommt{" (Anhaltestrecke " + dez(anh) + " m)" if anh else ""}; jedes Fahrzeug bremst mit '
                 'derselben Reaktionszeit und Verzögerung, ein schnelleres hat die Strecke schon fast verbraucht und trifft mit der '
                 'angegebenen Geschwindigkeit auf.</p>'
                 '<div class="tablewrap"><table><caption class="muted">Zusatzrisiko und Aufprall nach Zeitraum (Schätzung)</caption>'
                 '<thead><tr><th>Zeitraum</th><th class="num">Zusatzrisiko je Stunde</th>'
                 '<th class="num">Aufprall mit mindestens 30 km/h, je Stunde</th><th class="num">Aufprall über 50 km/h, je Stunde</th>'
                 '<th class="num">schnellste 5&nbsp;%: Aufprall, km/h</th><th class="num">schnellstes 1&nbsp;%: Aufprall, km/h</th></tr></thead>'
                 '<tbody>' + "".join(gz) + "</tbody></table></div>"
                 + umrechnung(row.get("tempolimit_kmh")) + "</details>")
    if lz:
        z.append('<h4>Lärm (grobe Schätzung)</h4>' + ergebnis_laerm(quellen) +
                 '<div class="tablewrap"><table><caption class="muted">Lautere Vorbeifahrten gegenüber Tempolimit, nach Zeitraum</caption><thead><tr>'
                 '<th>Zeitraum</th><th class="num">≥ 3 dB lauter, je Stunde</th><th class="num">≥ 6 dB lauter, je Stunde</th>'
                 '<th class="num">Spitzenpegel (schnellstes %)</th></tr></thead><tbody>' + "".join(lz) +
                 "</tbody></table></div>"
                 '<details class="frage"><summary>Wie wird das geschätzt?</summary><p>Nur der Anteil, der von der Geschwindigkeit der Pkw abhängt, und nur im Vergleich zu einem Fahrzeug mit dem '
                 'Tempolimit; absolute Pegel werden nicht angegeben. Gezählt werden einzelne Vorbeifahrten, die mindestens 3 bzw. 6 dB '
                 'lauter sind als ein Fahrzeug mit dem Tempolimit, je Stunde: Sie wirken je Fahrzeug (Aufwachen, Erschrecken), nicht als '
                 'Mittelwert. Einen Mittelungspegel geben wir nicht an: Er hängt von der Masse der Fahrzeuge ab und verschwindet bei viel '
                 'Verkehr, auch wenn viele zu schnell sind. Der Spitzenpegel zeigt, wie viel lauter die schnellsten Fahrten (das schnellste '
                 'Prozent) vorbeifahren.</p></details>')
    if z:
        z.append(f'<p class="muted">Modelle, Annahmen und Grenzen: <a href="{REPO}/blob/main/docs/gefaehrdung.md">Gefährdung, Lärm '
                 'und nächtliche Ereignisse</a> und <a href="{REPO}/blob/main/docs/raten.md">Raten statt Anteile</a>. Schätzungen, kein '
                 'Gutachten; Fehler können nicht ausgeschlossen werden.</p>'.replace("{REPO}", REPO))
    return "".join(z)


def umrechnung(limit):
    """Kleine Beispieltabelle: gemessenes Tempo -> Aufprallgeschwindigkeit bei diesem Tempolimit."""
    if not limit:
        return ""
    zeilen = []
    for plus in (0, 5, 10, 15, 20, 30, 40):
        v = limit + plus
        zeilen.append(f'<tr><td class="num">{v}</td><td class="num">{"Tempolimit" if plus == 0 else "+" + str(plus)}</td>'
                      f'<td class="num">{ganz(round(aufprall_kmh(v, limit)))}</td></tr>')
    return ('<details><summary>So rechnet das Modell: gemessenes Tempo und Aufprallgeschwindigkeit</summary>'
            f'<div class="tablewrap"><table><caption class="muted">Bei Tempolimit {limit}&nbsp;km/h (Reaktionszeit 1,0&nbsp;s, '
            'Verzögerung 7,0&nbsp;m/s²)</caption><thead><tr><th class="num">Gemessen, km/h</th><th class="num">Gegenüber Limit</th>'
            '<th class="num">Trifft auf mit, km/h</th></tr></thead><tbody>' + "".join(zeilen) + "</tbody></table></div></details>")


# ------------------------------------------------------------------ Histogramme

SCHMAL_WEG = ' data-schmal-weg'  # Beschriftung, die am Handy entfällt (site/style.css): dort ist die Schrift im Verhältnis größer
HIST_MIN_FAHRZEUGE = 50  # darunter kein Histogramm
HIST_BREITE_MAX = 5  # breiteste Klasse in km/h
HIST_B, HIST_H, HIST_L, HIST_R, HIST_T, HIST_U = 600, 312, 50, 12, 46, 52  # Zeichenflaeche des SVG (viewBox)


def quantil(anzahl, ab, p):
    """Kleinste Geschwindigkeit, bei der mindestens der Anteil p der Fahrzeuge erreicht ist."""
    ziel, k = p * sum(anzahl), 0
    for i, c in enumerate(anzahl):
        k += c
        if k >= ziel:
            return ab + i
    return ab + len(anzahl) - 1


def klassenbreite(anzahl, ab, limit=None):
    """Klassenbreite in ganzen km/h nach Freedman-Diaconis (2 * Quartilsabstand * n^(-1/3)), mindestens 1 km/h
    (Aufloesung der Geraete) und hoechstens HIST_BREITE_MAX. Viele Fahrzeuge ergeben 1 km/h, wenige breitere Klassen.
    Mit Tempolimit nur Breiten, bei denen beide Farbgrenzen (Limit + 3 und Aufprall 30) auf Klassengrenzen fallen (wie filter.js)."""
    n = sum(anzahl)
    iqr = quantil(anzahl, ab, 0.75) - quantil(anzahl, ab, 0.25)
    if n < 2 or iqr <= 0:
        return 1
    breite = max(1, min(HIST_BREITE_MAX, int(round(2 * iqr * n ** (-1 / 3)))))
    spanne = aufprall_marke(limit) - eingehalten_bis(limit) - 1 if limit else 0
    while spanne > 0 and spanne % breite:
        breite -= 1
    return breite


def hist_klassen(anzahl, ab, breite, limit, von, bis):
    """[(erster Wert, letzter Wert, Fahrzeuge)] von..bis. Mit Tempolimit beginnt eine Klasse gleich nach Limit + 3 km/h,
    keine Klasse enthaelt also eingehaltene und zu schnelle Werte."""
    versatz = ((eingehalten_bis(limit) + 1) if limit else 0) % breite
    summen = collections.Counter()
    for i, c in enumerate(anzahl):
        v = ab + i
        if c and von <= v <= bis:
            summen[v - ((v - versatz) % breite)] += c
    erster = von - ((von - versatz) % breite)
    return [(s, s + breite - 1, summen.get(s, 0)) for s in range(erster, bis + 1, breite)]


def schritt_nice(maximum, ziel=5):
    for s in (0.1, 0.2, 0.5, 1, 2, 5, 10, 20, 50):
        if maximum / s <= ziel:
            return s
    return 100


def hist_svg(serien, limit):
    """Histogramm als Inline-SVG. serien: [(Name, CSS-Klasse, {"ab_kmh", "anzahl"})].

    Eine Reihe: Saeulen in den Farben von strassenseite.tempo_art (eingehalten, zu schnell, Aufprall 30). Mehrere Reihen: Linien im Vergleich. Hoehe = Anteil der
    Fahrzeuge je km/h, damit Reihen mit verschieden vielen Fahrzeugen und Klassenbreiten vergleichbar sind.
    Gibt (svg, Text zur Darstellung) zurueck.
    """
    ns = [sum(h["anzahl"]) for _, _, h in serien]
    breite = max(klassenbreite(h["anzahl"], h["ab_kmh"], limit) for _, _, h in serien)
    kleinster = min(h["ab_kmh"] for _, _, h in serien)
    groesster = max(h["ab_kmh"] + len(h["anzahl"]) - 1 for _, _, h in serien)
    oben = max(quantil(h["anzahl"], h["ab_kmh"], 0.9999) for _, _, h in serien) + 3  # Ausreisser (Messfehler) schneiden wir ab
    oben = min(max(oben, (limit + 15) if limit else 0), groesster)
    von, bis = (kleinster // 10) * 10, -(-oben // 10) * 10
    bis = max(bis, von + 10)
    reihen, ymax = [], 0.0
    for (name, klasse, h), n in zip(serien, ns):
        kl = hist_klassen(h["anzahl"], h["ab_kmh"], breite, limit, von, bis)
        anteile = [100.0 * c / n / breite for _, _, c in kl]
        ymax = max(ymax, max(anteile))
        reihen.append((name, klasse, kl, anteile, n))
    schritt = schritt_nice(ymax)
    ytop = max(schritt, -(-ymax // schritt) * schritt)
    pw, ph = HIST_B - HIST_L - HIST_R, HIST_H - HIST_T - HIST_U
    sc = pw / (bis - von + 1)

    def x(v):  # linker Rand von Wert v (ein Wert belegt v-0,5 bis v+0,5)
        return HIST_L + (v - 0.5 - von) * sc

    def y(a):
        return HIST_T + ph * (1 - a / ytop)

    def zahl(a):
        return f"{a:.1f}".replace(".", ",") if schritt < 1 else str(int(round(a)))

    s = [f'<svg class="hist" viewBox="0 0 {HIST_B} {HIST_H}" role="img" '
         f'aria-label="Histogramm der gemessenen Geschwindigkeiten, Klassenbreite {breite} km/h">']
    k = int(ytop / schritt + 0.5)
    for i in range(k + 1):
        a = i * schritt
        s.append(f'<line class="hist-gitter" x1="{HIST_L}" x2="{HIST_B - HIST_R}" y1="{y(a):.1f}" y2="{y(a):.1f}"/>')
        s.append(f'<text class="hist-text" x="{HIST_L - 5}" y="{y(a) + 4:.1f}" text-anchor="end">{zahl(a)}&#8239;%</text>')
    tick = 10 if bis - von <= 130 else 20
    for v in range(von, bis + 1, tick):
        s.append(f'<line class="hist-gitter" x1="{x(v) + sc / 2:.1f}" x2="{x(v) + sc / 2:.1f}" y1="{HIST_T + ph}" y2="{HIST_T + ph + 4}"/>')
        s.append(f'<text class="hist-text" x="{x(v) + sc / 2:.1f}" y="{HIST_T + ph + 19}" text-anchor="middle"{SCHMAL_WEG if (v // tick) % 2 else ""}>{v}</text>')
    s.append(f'<text class="hist-text" x="{HIST_L + pw / 2}" y="{HIST_H - 6}" text-anchor="middle">Geschwindigkeit in km/h</text>')
    if len(reihen) == 1:
        name, klasse, kl, anteile, n = reihen[0]
        for (a, b, c), anteil in zip(kl, anteile):
            if not c:
                continue
            art = "hist-" + strassenseite.tempo_art(a, limit)
            bereich = f"{a}" if a == b else f"{a}–{b}"
            s.append(f'<rect class="{art}" x="{x(a):.1f}" y="{y(anteil):.1f}" width="{max(0.5, breite * sc - 0.6):.1f}" '
                     f'height="{HIST_T + ph - y(anteil):.1f}"><title>{bereich} km/h: {ganz(c)} Fahrzeuge ({dez(100.0 * c / n, 2)} %)</title></rect>')
    else:
        for name, klasse, kl, anteile, n in reihen:
            punkte = " ".join(f"{x(a) + breite * sc / 2:.1f},{y(anteil):.1f}" for (a, _, _), anteil in zip(kl, anteile))
            s.append(f'<polyline class="hist-linie {klasse}" points="{punkte}"/>')
    marken = []
    if limit and von <= limit <= bis:
        marken.append((x(limit + 1), f"Limit {limit}", "hist-limit"))
    ty = 14 if len(reihen) == 1 else 28  # bei zwei Reihen steht die Legende in der ersten Zeile
    for px, text, klasse in marken:
        ende = px > HIST_B - 90
        s.append(f'<line class="{klasse}" x1="{px:.1f}" x2="{px:.1f}" y1="{ty - 12}" y2="{HIST_T + ph}"/>')
        s.append(f'<text class="hist-text {klasse}-text" x="{px + (-4 if ende else 4):.1f}" y="{ty}" '
                 f'text-anchor="{"end" if ende else "start"}">{e(text)}</text>')
    if len(reihen) > 1:
        for i, (name, klasse, _, _, n) in enumerate(reihen):
            s.append(f'<line class="hist-linie {klasse}" x1="{HIST_L + 8 + i * 190}" x2="{HIST_L + 30 + i * 190}" y1="12" y2="12"/>')
            s.append(f'<text class="hist-text" x="{HIST_L + 36 + i * 190}" y="16">{e(name)} ({ganz(n)})</text>')
    s.append("</svg>")
    ausserhalb = [n - sum(c for _, _, c in kl) for (_, _, kl, _, n) in reihen]
    text = f"Klassenbreite {breite}&nbsp;km/h"
    text += " (Auflösung der Geräte)" if breite == 1 else f" (zusammengefasst, weil nur {' bzw. '.join(ganz(n) for n in ns)} Fahrzeuge vorliegen)"
    if any(ausserhalb):
        schnell = max(h["ab_kmh"] + len(h["anzahl"]) - 1 for _, _, h in serien)
        mehr = max(ausserhalb)
        text += (f"; {ganz(mehr)} {'Fahrzeug' if mehr == 1 else 'Fahrzeuge'} über {bis}&nbsp;km/h "
                 f"{'ist' if mehr == 1 else 'sind'} nicht dargestellt (schnellstes: {schnell}&nbsp;km/h)")
    return "".join(s), text + "."


def rausch_svg(sp, breite=420, hoehe=190):
    """Fahrten je Stunde nach Geschwindigkeit: grau alle, rot davon verkehrsunabhaengig (Rauschboden)."""
    n = len(sp["alle"])
    rate = [x / 1000 for x in sp["alle"]]
    ymax = max(rate) * 1.1 or 1
    schritt = 10 ** math.floor(math.log10(ymax))
    for f in (1, 2, 5, 10):
        if ymax / (schritt * f) <= 4:
            schritt *= f
            break
    ol, orr, ot, ou = 36, 8, 10, 28
    sx = (breite - ol - orr) / n

    def y(w):
        return ot + (hoehe - ot - ou) * (1 - w / ymax)

    s = [f'<svg class="hist klein" viewBox="0 0 {breite} {hoehe}" role="img" aria-label="Fahrten je Stunde nach Geschwindigkeit, davon Rauschboden">']
    t = 0.0
    while t <= ymax:
        s.append(f'<line class="hist-gitter" x1="{ol}" x2="{breite - orr}" y1="{y(t):.1f}" y2="{y(t):.1f}"/>'
                 f'<text class="hist-text" x="{ol - 4}" y="{y(t) + 4:.1f}" text-anchor="end">{dez(t, 1 if schritt < 1 else 0)}</text>')
        t += schritt
    for i in range(n):
        v = sp["ab_kmh"] + i
        x = ol + i * sx
        ges, ra = rate[i], sp["rausch"][i] / 1000
        s.append(f'<rect class="rausch-alle" x="{x + 0.5:.1f}" y="{y(ges):.1f}" width="{max(sx - 1, 0.5):.1f}" height="{hoehe - ou - y(ges):.1f}">'
                 f'<title>{v} km/h: {dez(ges, 2)} Fahrten je Stunde, davon verkehrsunabhängig {dez(ra, 2)}</title></rect>')
        if ra > 0:
            s.append(f'<rect class="rausch-rot" x="{x + 0.5:.1f}" y="{y(ra):.1f}" width="{max(sx - 1, 0.5):.1f}" height="{hoehe - ou - y(ra):.1f}"/>')
        if n <= 14 or i % 2 == 0:
            s.append(f'<text class="hist-text" x="{x + sx / 2:.1f}" y="{hoehe - ou + 14}" text-anchor="middle">{v}</text>')
    s.append(f'<text class="hist-text" x="{ol + (breite - ol - orr) / 2:.1f}" y="{hoehe - 3}" text-anchor="middle">Geschwindigkeit in km/h</text></svg>')
    return "".join(s)


def rauschen_abschnitt(row, mit_filter=False):
    """Rauschboden: Anteil der Messwerte, die nicht vom Verkehr abhaengen (rauschen.py), mit Bild und Hinweis.

    mit_filter: Die Auswahl der Seite bietet den Rauschboden an und zeigt ihn im Histogramm; das Bild steht dann nur im noscript-Block."""
    r = row.get("rauschen")
    if not r:
        return ""
    if r.get("je_abschnitt"):  # je Abschnitt geschaetzt (ein Bruch kann ein Ortswechsel sein)
        teile = []
        for a in (row.get("abschnitte") or {}).get("liste") or []:
            if a.get("rauschen"):
                teile.append(f'<p class="muted abschnitt-titel">Abschnitt {a["nr"]}: {iso_de(a["von"])} bis {iso_de(a["bis"])}</p>' +
                             rauschen_abschnitt({"rauschen": a["rauschen"]}).replace('<h4>Rauschboden (verkehrsunabhängige Messwerte)</h4>', "", 1))
        return ('<h4>Rauschboden (verkehrsunabhängige Messwerte)</h4><p>Rauschboden und Regenanteil sind je Abschnitt geschätzt und abgezogen, '
                f'weil ein Bruch ein Ortswechsel sein kann ({ganz(r.get("abgezogen_fahrzeuge"))} Fahrzeuge insgesamt).</p>' + "".join(teile))
    z = ['<h4>Rauschboden (verkehrsunabhängige Messwerte)</h4>']
    if not r.get("geprueft"):
        z.append(f'<p>Nicht geprüft: {e(r.get("grund"))}. Die Kennzahlen enthalten alle aufgezeichneten Fahrzeuge.</p>')
    elif r.get("belegt"):
        z.append(f'<p>Bei {dez(r.get("abgezogen_anteil_prozent", r["anteil_prozent"]), 1)}&nbsp;% der Messwerte dieser Datei ({ganz(r["abgezogen_fahrzeuge"])} Fahrzeuge) hängt die Rate '
                 f'nicht vom Verkehr ab: Sie bleibt über den Tag gleich, während der Verkehr schwankt. Diese Werte liegen im Mittel bei '
                 f'{dez(r["mittel_kmh"], 1)}&nbsp;km/h, 95&nbsp;% davon unter {r["obergrenze_kmh"]}&nbsp;km/h. Sie sind aus allen Kennzahlen auf dieser '
                 'Seite herausgerechnet. Was dahintersteckt (Fußgänger, Tiere, Echos, Störungen), lässt sich aus den Daten nicht sagen.</p>')
    elif r.get("grund") and "nachweisbar" in r["grund"]:
        z.append('<p>Ein verkehrsunabhängiger Rauschboden lässt sich in dieser Datei nicht nachweisen. Es wurde nichts herausgerechnet.</p>')
    else:
        z.append(f'<p>Ein verkehrsunabhängiger Anteil von etwa {dez(r.get("anteil_prozent"), 1)}&nbsp;% wurde geschätzt, ist aber nicht belegt '
                 f'({e(r.get("grund"))}). Es wurde nichts herausgerechnet; die Kennzahlen enthalten alle aufgezeichneten Fahrzeuge.</p>')
    rg = r.get("regen")
    if rg and rg.get("belegt"):
        z.append(f'<p>Bei Regen kommen weitere langsame Datensätze hinzu, die nicht von Fahrzeugen stammen: In den {ganz(rg["regenstunden"])} Regenstunden '
                 f'dieser Datei sind es im Mittel {dez(rg["zusatz_je_regenstunde"], 1)} je Stunde, 95&nbsp;% davon unter {rg["obergrenze_kmh"]}&nbsp;km/h. '
                 f'Sie sind herausgerechnet ({ganz(rg.get("abgezogen_fahrzeuge", 0))} Fahrzeuge). Die Verkehrsmenge in Regenstunden bleibt unsicher, weil '
                 'jeder dieser Datensätze das Gerät kurz sperrt und Fahrzeuge verdecken kann. Niederschlag: Quelle: Deutscher Wetterdienst '
                 f'(<a href="{REPO}/blob/main/docs/wetter.md">Wetterdaten</a>).</p>')
    elif rg and rg.get("grund") and rg.get("regenstunden"):
        z.append(f'<p class="muted">Ein Regenanteil ist nicht belegt ({e(rg["grund"])}); bei Regen wurde nichts zusätzlich herausgerechnet. '
                 'Niederschlag: Quelle: Deutscher Wetterdienst.</p>')
    sp = r.get("spektrum")
    if sp and sp.get("alle"):
        bild = ('<figure class="histfig">' + rausch_svg(sp) + '<figcaption class="muted">Fahrten je Stunde nach Geschwindigkeit: grau alle, '
                'rot davon verkehrsunabhängig (geschätzt aus dem Verlauf über den Tag, nur Zeiten mit nutzbarer Uhr).</figcaption></figure>')
        # Wo die Auswahl den Rauschboden anbietet (Gruppe "Rauschboden"), zeigt sie ihn im Histogramm; das Bild bleibt ohne JavaScript.
        z.append("<noscript>" + bild + "</noscript>" if mit_filter else bild)
    z.append(f'<p class="muted">Verfahren und Grenzen: <a href="{REPO}/blob/main/docs/rauschen.md">Rauschboden</a>.</p>')
    return "".join(z)


ZEIT_OPTIONEN = [("alle", "Ganztägig (alle Stunden)"), ("nacht", "Nacht (22–6 Uhr)"), ("vormittag", "Vormittag (6–12 Uhr)"),
                 ("nachmittag", "Nachmittag (12–19 Uhr)"), ("abend", "Abend (19–22 Uhr)"), ("schulweg", "Schulweg (7–8 Uhr)")]
TAGE_OPTIONEN = [("alle", "Alle Tage"), ("werktag", "Werktage (Mo–Fr)"), ("samstag", "Samstage"), ("sonn", "Sonn- und Feiertage")] + \
    [(str(i), t if i < 7 else "Feiertage an Werktagen und Samstagen") for i, t in enumerate(gruppen.TAGE)]


FERIEN_OPTIONEN = [("alle", "Alle Tage"), ("ja", "Schulferien"), ("nein", "Keine Schulferien")]
WETTER_OPTIONEN = [("alle", "Alle Stunden"), ("trocken", "Nur trockene Stunden")]
# eigene Auswertungen: ohne Regen (10-Minuten-Fenster, erste Option, wie die Kennzahlen), getrennt nach Regentagen und trockenen Tagen; zum
# Vergleich alle Stunden
WETTER_OPTIONEN_EIGEN = [("trocken", "Alle Tage (ohne Regen)"), ("regentage", "Regentage (ab 2 mm, ohne Regen)"),
                         ("trockentage", "Trockene Tage (unter 0,1 mm)"), ("alle", "Alle Stunden, auch mit Regen")]
AMPEL_OPTIONEN = [("alle", "Alle Fahrzeuge"), ("takt", "Alle Phasen"),
                  ("gruen", "Grünphase (geschätzt)"), ("kern", "Grünphase ohne die ersten 10 und letzten 5 s"),
                  ("rot", "Rotphase (außerhalb der geschätzten Grünphase)")]


def json_in_html(obj):
    """JSON fuer ein script-Element: kein vorzeitiges Ende durch '</' und keine Kommentarsequenzen."""
    return json.dumps(obj, ensure_ascii=False, separators=(",", ":")).replace("</", "<\\/").replace("<!--", "<\\!--")


def filter_daten(daten, namen=None):
    """Datentabelle für filter.js: Zellen und Verhaltensgruppen (mit Namen für die Auswahl).

    namen: {Abschnittsnummer: [Bezeichnung je Gruppe]} aus verhaltensgruppen.json (stadtgruppen.py)."""
    def teil(d, nr):
        x = {k: v for k, v in d.items() if k not in ("abschnitte", "gehend")}  # die Richtung gehend hat eine eigene Auswahl
        if x.get("verhalten") and (namen or {}).get(nr):
            x["verhalten"] = dict(x["verhalten"], namen=namen[nr])
        return x
    out = teil(daten, 1)
    if out.get("limit"):
        out["aufprall"] = aufprall_marke(out["limit"])  # kleinstes Tempo mit Aufprall 30: Grenze der Farben und des zweiten Anteils
    if daten.get("abschnitte"):
        out["abschnitte"] = [teil(a, a["nr"]) for a in daten["abschnitte"]]
    return out


def ferien_optionen(daten):
    """Optionen der Auswahl Schulferien; liegt die Messung ganz in den Ferien oder ganz ausserhalb, steht das an der leeren Option."""
    da = {"ja" if int(k.split("|")[0]) >= gruppen.FERIEN else "nein" for k in daten.get("z") or {}}
    return [(v, t if v == "alle" or v in da else t + " (keine Daten in dieser Messung)") for v, t in FERIEN_OPTIONEN]


def ampel_optionen(daten):
    """Optionen der Auswahl Ampelphase: nur Zeitscheiben mit Fahrzeugen (im Ganzen oder in einem Abschnitt); etwa ohne „Grünphase ohne Ränder“,
    wenn die geschätzte Grünphase kürzer als die Ränder ist."""
    da = {k for d in [daten] + list(daten.get("abschnitte") or ()) for k, x in (d.get("ampel") or {}).items() if x.get("z")}
    return [(v, t) for v, t in AMPEL_OPTIONEN if v == "alle" or v in da]


def filter_abschnitt(row, daten, sid, namen=None):
    """Auswahl nach Tageszeit, Tagen, Schulferien, Abschnitt und Verhaltensgruppe. Die Daten stehen als Tabelle (JSON) im Seitentext, filter.js rechnet daraus.

    Das Feld "Gruppe" gibt es, wenn ein Abschnitt Verhaltensgruppen hat oder ein Rauschboden herausgerechnet ist."""
    if not daten or not daten.get("z"):
        return ""
    daten = filter_daten(daten, namen)
    abschnitte_ = daten.get("abschnitte") or []
    abschnitt_opt = []
    if abschnitte_:
        liste = (row.get("abschnitte") or {}).get("liste") or []
        abschnitt_opt = [("alle", GANZER_ZEITRAUM)] + [(str(a["nr"]), abschnitt_option(a)) for a in abschnitte_]
    mit_vg = bool(daten.get("verhalten") or any(a.get("verhalten") for a in abschnitte_))
    gruppen_opt = []
    if mit_vg or daten.get("r"):
        gruppen_opt = [("alle", "Alle Daten")]
        vg = daten.get("verhalten") or {}
        for i, _ in enumerate(vg.get("profile") or []):
            gruppen_opt.append((f"v{i + 1}", (vg.get("namen") or [None] * (i + 1))[i] or f"Gruppe {i + 1}"))
        if daten.get("r"):
            gruppen_opt.append(("rausch", "Rauschboden (herausgerechnet)"))

    def auswahl(name, label, opts):
        return (f'<div><label for="{sid}-{name}">{e(label)}</label><select id="{sid}-{name}" data-feld="{name}">' +
                "".join(f'<option value="{e(v)}">{e(t)}</option>' for v, t in opts) + "</select></div>")

    mit_trocken = bool(daten.get("trocken") or any(a.get("trocken") for a in abschnitte_))
    mit_tagen = bool(daten.get("regentage") or daten.get("trockentage") or any(a.get("regentage") or a.get("trockentage") for a in abschnitte_))
    mit_ampel = bool(daten.get("ampel") or any(a.get("ampel") for a in abschnitte_))
    felder = (auswahl("zeit", "Tageszeit", ZEIT_OPTIONEN) + auswahl("tage", "Tage", TAGE_OPTIONEN) +
              auswahl("ferien", "Schulferien", ferien_optionen(daten)) +
              (auswahl("wetter", "Wetter", WETTER_OPTIONEN_EIGEN if mit_tagen else WETTER_OPTIONEN) if mit_trocken else "") +
              (auswahl("ampel", "Ampelphase", ampel_optionen(daten)) if mit_ampel else "") +
              (auswahl("abschnitt", "Abschnitt", abschnitt_opt) if abschnitt_opt else "") +
              (auswahl("gruppe", "Gruppe", gruppen_opt) if gruppen_opt else ""))
    return ('<noscript><p class="muted">Die Auswahl nach Tageszeit, Wochentag, Schulferien, Abschnitt und Gruppe benötigt JavaScript. Ohne JavaScript zeigt diese Seite '
            'die Auswertung für alle Fahrzeuge (Tabellen und Histogramm) und die Zeiträume in den Tabellen.</p></noscript>'
            f'<section class="filter" data-filter hidden>'
            '<p class="muted">Wählen Sie Tageszeit, Tage, Schulferien' + (', Abschnitt' if abschnitt_opt else '') + (' und Gruppe' if gruppen_opt else '') +
            '; Kennzahlen und Verteilung gelten dann für diese Auswahl. Es zählen nur vollständig aufgezeichnete Stunden, deshalb sind es '
            'etwas weniger Fahrzeuge als auf der Straßenseite.</p>'
            '<details class="frage"><summary>Was wird gezählt, und was bedeutet „ohne Regen“?</summary><p class="muted">Es zählen vollständig aufgezeichnete Stunden mit nutzbarer Uhrzeit (Ortszeit); der Rauschboden ist herausgerechnet, wo belegt. '
            'Schulferien sind die amtlichen Ferien in Nordrhein-Westfalen vom ersten bis zum letzten Ferientag, mit den Wochenenden und Feiertagen darin; '
            'bewegliche Ferientage einzelner Schulen sind nicht berücksichtigt. '
            + ('<span class="labor">Gruppen sind die Verhaltensgruppen des Abschnitts (Abschnitt „Verhaltensgruppen“): Bei einer Gruppe bleiben alle aufgezeichneten '
               'Fahrten grau sichtbar, farbig ist, was die Gruppe nach dem Modell davon erklärt.</span>' if mit_vg else '') +
            (' Ohne Regen heißt: Die 10 Minuten mit Regen am Standort fallen weg, dazu die 10 Minuten davor und danach; eine Stunde zählt dann nur '
             'mit ihrem Rest. Regen am Standort zeigen die drei nächsten Wetterstationen (10-Minuten-Werte, wo es keine gibt Stundenwerte mit der '
             'Stunde davor und danach) und, bei Geräten, die schon sehr langsame Werte aufzeichnen, die Störungen des Radars selbst. Bei Regen '
             'erzeugt das Gerät Störungen, und jede sperrt es für einige Sekunden, sodass bei Regen Fahrzeuge fehlen '
             f'(<a href="{REPO}/blob/main/docs/totzeit.md">Gerätesperre</a>, <a href="{REPO}/blob/main/docs/wetter.md#regen-am-standort">Regen am Standort</a>). '
             'Die Kennzahlen dieser Auswertung zählen deshalb nur Zeiten ohne Regen. Regentage haben an der nächsten Wetterstation mindestens 2 mm '
             'Niederschlag, trockene Tage weniger als 0,1 mm; gezählt werden auch dort nur die Zeiten ohne Regen. „Alle Stunden, auch mit Regen“ '
             'zeigt zum Vergleich, wie stark der Regen die Zahlen bewegt. ' + WETTER_QUELLE if mit_tagen else
             ' Mit „nur trockene Stunden“ fallen Stunden mit Regen am Standort weg, dazu die Stunde davor und die danach: Bei Regen erzeugt '
             'das Gerät Störungen, und jede sperrt es für einige Sekunden, sodass in Regenstunden Fahrzeuge fehlen '
             f'(<a href="{REPO}/blob/main/docs/totzeit.md">Gerätesperre</a>). Der Vergleich zeigt, wie stark das die Zahlen bewegt. {WETTER_QUELLE}' if mit_trocken else '') +
            (' „Ampelphase“ teilt die Fahrzeuge nach ihrer Lage im Umlauf des Ampeltakts (Abschnitt „Verkehrstaktung“): Die Grünphase ist aus den '
             'Daten geschätzt, als der Teil des Umlaufs, in dem der schnelle Verkehr mit hoher Rate am Display ankommt; die Signalzeiten selbst '
             'sind nicht bekannt. „Ohne die ersten 10 und letzten 5 s“ lässt Anfahren und Bremsen am Rand weg. Mit '
             'einer Ampelphase zählen nur Stunden der Programmzeiten, deren Tag eine Phase hat; zum Vergleich zu denselben Stunden dient „Alle Phasen“. '
             'Jede Zeitscheibe zählt von einer Stunde nur ihren Anteil am Umlauf; Raten je Stunde gelten darum je Stunde dieser Phase. '
             'Der Rauschboden ist je Stunde geschätzt; jede Zeitscheibe verliert davon ebenso ihren Anteil. '
             f'<a href="{REPO}/blob/main/docs/kreuzungen.md#verkehrstaktung">Verfahren</a>.' if mit_ampel else '') +
            ' Die graue Gesamtkurve zeigt alle Fahrzeuge des ganzen Zeitraums, farbig ist die Auswahl, in derselben Höhenskala (Fahrzeuge je Stunde, bezogen auf alle aufgezeichneten Stunden): '
            'So sieht man, wie viel kleiner oder größer die Auswahl ist.'
            '</p></details><div class="controls">' + felder +
            '<div class="check"><label><input type="checkbox" data-isoliert> Auswahl isoliert darstellen (Höhe bezogen auf die Auswahl, ohne Gesamtkurve)</label></div></div>' +
            ('<p class="muted filter-abschnitt-info"></p>' if abschnitt_opt else '') +
            '<div class="filter-ergebnis" aria-live="polite"></div>'
            f'<script type="application/json" class="filter-daten">{json_in_html(daten)}</script></section>')


def farbtext(limit):
    """Was die Farben der Säulen heißen, mit den Grenzen dieses Limits; leer ohne Limit (wie filter.js)."""
    return (f": blau eingehalten (bis {eingehalten_bis(limit)}&nbsp;km/h, mit 3&nbsp;km/h Toleranz), orange zu schnell, "
            f"rot Aufprall 30 (ab {aufprall_marke(limit)}&nbsp;km/h)") if limit else ""


def histogramm_abschnitt(row, mit_filter=False):
    """Geschwindigkeitsverteilung: Histogramm aller Fahrzeuge der Datei.

    mit_filter: Die Seite hat den Abschnitt mit der Auswahl (JavaScript), der dasselbe Histogramm zeigt (auch Tag gegen Nacht
    laesst sich dort waehlen). Das feste Histogramm steht dann nur noch im noscript-Block fuer Besucher ohne JavaScript."""
    h = row.get("histogramm")
    if not h or sum(h["anzahl"]) < HIST_MIN_FAHRZEUGE:
        return ""
    limit = row.get("tempolimit_kmh")
    svg, text = hist_svg([("alle", "", h)], limit)
    z = ['<h4>Verteilung der Geschwindigkeiten</h4><figure class="histfig">' + svg +
         '<figcaption class="muted">Höhe der Säulen: Anteil der Fahrzeuge je km/h, alle ausgewerteten Fahrzeuge'
         f'{farbtext(limit)}. {text}</figcaption></figure>']
    if mit_filter:
        z = ["<noscript>" + z[0] + "</noscript>"]
    return "".join(z)


def nacht_abschnitt(row):
    n = row.get("nacht_ereignisse")
    if not n:
        return ""
    z = ['<h4>Ereignisse pro Nacht</h4>']
    if not n.get("naechte"):
        return z[0] + '<p>Keine vollständig aufgezeichnete Nacht mit nutzbarer Zeit; Auswertung nicht möglich.</p>'
    zeilen, saetze = [], []
    for s in n.get("schwellen", []):
        label = f'ab {s["ab_kmh"]}&nbsp;km/h' + (" (doppeltes Tempolimit)" if s.get("doppeltes_tempolimit") else "")
        zeilen.append(f'<tr><th scope="row">{label}</th><td class="num">{ganz(s["naechte_mit_fahrt"])} von {ganz(n["naechte"])}</td>'
                      f'<td class="num">{dez(s["anteil_naechte_prozent"], 1)}&nbsp;%</td><td class="num">{ganz(s["fahrten_gesamt"])}</td>'
                      f'<td class="num">{dez(s["fahrten_je_nacht"], 2)}</td></tr>')
        if s["naechte_mit_fahrt"]:
            saetze.append(f'In {ganz(s["naechte_mit_fahrt"])} von {ganz(n["naechte"])} Nächten ({dez(s["anteil_naechte_prozent"], 0)}&nbsp;%) '
                          f'fuhr mindestens ein Fahrzeug mit {s["ab_kmh"]}&nbsp;km/h oder mehr')
    if saetze:
        z.append("<p>" + ". ".join(saetze[:2]) + ".</p>")
    z.append(f'<p class="muted">Nacht: {e(n["definition"])}. Ausfälle des Geräts zählen als Nächte ohne Ereignis. Einzelne sehr hohe Werte '
             'können Messfehler des Radarsensors sein; die Uhrzeit ist nur auf etwa eine Stunde belegt.</p>')
    z.append('<div class="tablewrap"><table><caption class="muted">Nächtliche Fahrten mit sehr hohem Tempo</caption><thead><tr>'
             '<th>Tempo</th><th class="num">Nächte mit mindestens einer Fahrt</th><th class="num">Anteil der Nächte</th>'
             '<th class="num">Fahrten gesamt</th><th class="num">Fahrten je Nacht</th></tr></thead><tbody>' + "".join(zeilen) +
             "</tbody></table></div>")
    return "".join(z)


def widersprueche(row, meta_messung):
    """Widersprueche und Auffaelligkeiten zwischen DSD-Datei und Angaben der Verwaltung als Liste von Saetzen."""
    z = []
    for v in (meta_messung or {}).get("verwaltung", []):
        w = v.get("tempolimit_widerspruch")
        if w:
            if w["verwendet_kmh"] != w["dsd_kmh"]:
                z.append(f'Tempolimit: Die Mitteilung nennt {w["mitteilung_kmh"]}&nbsp;km/h, die Anzeige-Schwelle in der DSD-Konfiguration '
                         f'steht auf {w["dsd_kmh"]}&nbsp;km/h. Für die Einhaltung gilt {w["verwendet_kmh"]}&nbsp;km/h.')
            else:
                z.append(f'Tempolimit: Die Mitteilung nennt {w["mitteilung_kmh"]}&nbsp;km/h, die DSD-Konfiguration {w["dsd_kmh"]}&nbsp;km/h; '
                         f'gerechnet wird mit {w["dsd_kmh"]}&nbsp;km/h ({e(w["grund"])}).')
        ab = v.get("abgleich_dsd") or {}
        for seite_, a in (ab.get("ausserhalb_des_erfassungszeitraums") or {}).items():
            innen = f'V85 {ab.get("v85_kmh")}&nbsp;km/h, Ø {dez(ab.get("mittel_kmh"))}&nbsp;km/h'
            z.append(f'Die Datei enthält {ganz(a["fahrzeuge"])} Fahrzeuge {seite_} dem Erfassungszeitraum der Mitteilung '
                     f'({iso_de(a["von"])} bis {iso_de(a["bis"])}; V85 {a["v85_kmh"]}&nbsp;km/h, Ø {dez(a["mittel_kmh"])}&nbsp;km/h, innerhalb des Zeitraums '
                     f'{innen}). Sie gehören nicht zur städtischen Auswertung; zu welchem Standort sie gehören, zeigen die eigenen Auswertungen.')
        je_tag, dsd_tag = v.get("fahrzeuge_je_tag") or {}, ab.get("fahrzeuge_je_tag")
        if len(je_tag) == 2 and dsd_tag and 0.4 <= dsd_tag / sum(je_tag.values()) <= 0.75:
            z.append(f'Die Mitteilung nennt zwei Richtungen ({" + ".join(ganz(x) for x in je_tag.values())} Fahrzeuge je Tag), die DSD-Datei '
                     f'hat {ganz(dsd_tag)} je Tag, etwa so viel wie eine Richtung. Möglicherweise liegt nur die Datei einer Richtung vor.')
    for dd in (meta_messung or {}).get("doppelte_daten", []):
        z.append(f'Diese Datei enthält dieselben Fahrzeugdaten wie {e(dd["datei"])} ({dez(dd["anteil_dieser_datei_prozent"], 0)}&nbsp;% dieser Datei '
                 f'sind dort ebenfalls enthalten).')
    return z


GANZER_ZEITRAUM = "Ganzer Zeitraum"


def abschnitt_option(a):
    """Eintrag der Abschnittsauswahl."""
    return f'Abschnitt {a["nr"]} ({iso_de(a["von"])} bis {iso_de(a["bis"])})'


def wahrscheinlichkeit_text(p):
    return "über 99,9&nbsp;%" if p >= 0.999 else f"{dez(100 * p, 1)}&nbsp;%"


def _tage_zwischen(a, b):
    return abs((datetime.date.fromisoformat(a) - datetime.date.fromisoformat(b)).days)


def bruch_begruendung(bruch, verw, gleich, standort_name):
    """Begründung eines Bruchs als Liste von HTML-Sätzen: Statistik, Lücke, Zeiträume der Verwaltung, Brüche an anderen Standorten am selben Tag."""
    z = [e(s) for s in bruch.get("begruendung", [])]
    for v in verw:
        zr = v.get("zeitraum")
        if not zr or len(zr) != 2:
            continue
        for rolle, tag, rest in (("Beginn", zr[0], bruch["datum"]), ("Ende", zr[1], bruch["vorher_bis"])):
            if _tage_zwischen(tag, rest) <= 3:
                z.append(f'Die Mitteilung nennt für „{e(v.get("bezeichnung"))}“ den Erfassungszeitraum {iso_de(zr[0])} bis {iso_de(zr[1])}; '
                         f'der {rolle.lower()} dieses Zeitraums ({iso_de(tag)}) liegt {_tage_zwischen(tag, rest)} Tage vom Bruch.')
    andere = sorted({s for (s, _), tage in gleich.items() if s != standort_name and any(_tage_zwischen(t, bruch["datum"]) <= 1 for t in tage)})
    if andere:
        z.append(f'Am selben Tag (±1 Tag) gibt es Brüche in Auslesungen von {len(andere)} anderen Standorten. Das spricht für einen gemeinsamen Anlass '
                 '(Geräte wurden umgehängt), nicht für Wetter an einem Ort.')
    return z


def abschnitte_text(a):
    """Einleitung zu den Abschnitten einer Auslesung (oder warum es keine gibt). Leer ohne Block."""
    if not a:
        return ""
    if not a.get("geprueft"):
        return f'<p>Brüche nicht geprüft: {e(a.get("grund"))}.</p>'
    nachsatz = ""
    if a.get("ausschlaege"):
        nachsatz += (' Kurze Ausschläge, nach denen der Verkehr zum alten Niveau zurückkehrt (zum Beispiel Feiertage), sind keine Brüche: '
                     + ", ".join(f'{iso_de(x["von"])} bis {iso_de(x["bis"])}' for x in a["ausschlaege"]) + ".")
    if not a.get("liste"):
        return (f'<p>In den {ganz(a["tage"])} vollständig aufgezeichneten Tagen wurde kein Bruch erkannt: Die Geschwindigkeitsverteilung ändert sich '
                f'nicht so stark, dass die Auslesung getrennt ausgewertet werden müsste (Verfahren: <a href="{REPO}/blob/main/docs/abschnitte.md">Abschnitte</a>).'
                f'{nachsatz}</p>')
    return (f'<p>Das Verhalten des Verkehrs ändert sich in dieser Auslesung an {a["brueche"]} {"Stelle" if a["brueche"] == 1 else "Stellen"} so stark, '
            'dass die Teile getrennt ausgewertet werden: Wahrscheinlich hing das Gerät danach an einer anderen Stelle oder war anders eingestellt. '
            'Der Grund lässt sich aus den Daten nicht sagen. Die Wahrscheinlichkeit sagt, wie sicher ein Bruch an dieser Stelle im statistischen Modell '
            f'ist (Tageswerte, ohne Wochentagsunterschiede, Schulferien und Feiertage), nicht, was geschah.{nachsatz}</p>')


def beginn_text(beginn):
    """Spalte „Beginn“ der Abschnittstabelle: Beginn der Auslesung oder Bruch (mit Wahrscheinlichkeit)."""
    if beginn["art"] != "Bruch":
        return "Beginn der Auslesung"
    return f'Bruch, {wahrscheinlichkeit_text(beginn["wahrscheinlichkeit"])}'


def bruch_uebersicht(row, meta_messung, gleich, standort_name, mid):
    """Reiter Daten (id "daten"): Abschnitte der Auslesung mit Zeitraum, Fahrzeugen und der Begründung jedes Bruchs."""
    a = row.get("abschnitte")
    if not a:
        return ""
    z = ["<h4>Abschnitte der Auslesung</h4>", abschnitte_text(a)]
    if not a.get("liste"):
        return "".join(z)
    verw = (meta_messung or {}).get("verwaltung", [])
    zeilen = []
    for ab in a["liste"]:
        zeilen.append(f'<tr><th scope="row">Abschnitt {ab["nr"]}</th><td>{iso_de(ab["von"])} bis {iso_de(ab["bis"])}</td>'
                      f'<td class="num">{ganz(ab["tage"])}</td><td class="num">{ganz(ab.get("anzahl_fahrzeuge"))}</td><td>{beginn_text(ab["beginn"])}</td></tr>')
    z.append('<div class="tablewrap"><table><caption class="muted">Abschnitte, an Brüchen getrennt (Fahrzeuge mit nutzbarer Zeit)'
             '</caption><thead><tr><th>Abschnitt</th><th>Zeitraum</th><th class="num">Tage</th><th class="num">Fahrzeuge</th><th>Beginn</th></tr></thead><tbody>' +
             "".join(zeilen) + "</tbody></table></div>")
    for ab in a["liste"]:
        beginn = ab["beginn"]
        if beginn["art"] != "Bruch":
            continue
        sätze = bruch_begruendung(beginn, verw, gleich, standort_name)
        z.append(f'<p id="{e(mid)}-bruch-{ab["nr"]}"><strong>Bruch vor Abschnitt {ab["nr"]} am {iso_de(beginn["datum"])}</strong>, Wahrscheinlichkeit '
                 f'{wahrscheinlichkeit_text(beginn["wahrscheinlichkeit"])}:</p><ul>' + "".join(f"<li>{s}</li>" for s in sätze) + "</ul>")
    z.append(f'<p class="muted">Verfahren, Schwellen und Grenzen: <a href="{REPO}/blob/main/docs/abschnitte.md">Abschnitte</a>. Die Abschnitte lassen sich '
             'auf der Straßenseite unter „Mehr Filter“ einzeln auswerten.</p>')
    return "".join(z)


def abschnitte_einzeln(row):
    """Reiter Analyse, ohne JavaScript: Kennzahlen und Verteilung je Abschnitt als aufklappbare Blöcke."""
    a = row.get("abschnitte") or {}
    if not a.get("liste"):
        return ""
    z = ['<h4>Abschnitte einzeln</h4><p class="muted">Dieselbe Auswertung je Abschnitt (Rauschboden wie für den ganzen Zeitraum '
         'herausgerechnet).</p>']
    for ab in a["liste"]:
        zz = [f'<details class="abschnitt"><summary>Abschnitt {ab["nr"]}: {iso_de(ab["von"])} bis {iso_de(ab["bis"])} '
              f'({ganz(ab["tage"])} Tage, {ganz(ab.get("anzahl_fahrzeuge"))} Fahrzeuge)</summary>']
        if ab.get("anzahl_fahrzeuge"):
            sub = dict(ab, tempolimit_kmh=row.get("tempolimit_kmh"))
            zz.append(kennzahlen_tabelle(sub, abschnitt=True))
            zz.append(histogramm_abschnitt(sub))
        else:
            zz.append("<p>Keine Fahrzeuge mit nutzbarer Zeit.</p>")
        zz.append("</details>")
        z.append("".join(zz).replace("<h4>", "<h5>").replace("</h4>", "</h5>"))
    return "".join(z)


def messung_fakten(row, meta_messung):
    g = (meta_messung or {}).get("geraet", {})
    limit = row.get("tempolimit_kmh")
    quelle = {"mitteilung_verwaltung": "laut Mitteilung der Verwaltung", "parameter": "vorgegeben"}.get(row.get("tempolimit_quelle"), "aus der DSD-Konfiguration")
    fakten = [("Datei", e(row["datei"])),
              ("Tempolimit", f'{limit}&nbsp;km/h ({quelle}{"; DSD-Konfiguration " + str(row["tempolimit_dsd_kmh"]) + " km/h" if row.get("tempolimit_dsd_kmh") else ""})' if limit else "unbekannt"),
              ("Fahrzeuge in der Datei", ganz(row.get("fahrzeuge_in_datei"))),
              ("Fahrzeuge in der Auswertung", ganz(row.get("anzahl_fahrzeuge")))]
    if row.get("fahrzeuge_gehend_in_datei"):
        fakten.append(("Richtung gehend (Gegenverkehr)", f'{ganz(row["fahrzeuge_gehend_in_datei"])} Fahrzeuge in der Datei, getrennt ausgewertet '
                                                   '(Abschnitt „Gegenverkehr“)'))
    ab, unter = row.get("auswertung_ab_kmh"), row.get("fahrzeuge_unter_auswertung_ab")
    if ab:
        fakten.append(("Ausgewertet ab", f'{ab}&nbsp;km/h ({ganz(unter)} langsamere Fahrzeuge in der Datei sind nicht berücksichtigt)'))
    mz = row.get("messzeitraum")
    if mz:
        fakten.append(("Zeitstempel in der Datei", f'{zeit_de(mz["start"])} bis {zeit_de(mz["ende"])} (Gerätezeit)'))
    bz = (row.get("bereinigt") or {}).get("messzeitraum")
    if bz:
        fakten.append(("Davon mit nutzbarer Zeit", f'{zeit_de(bz["start"])} bis {zeit_de(bz["ende"])} (Ortszeit), '
                                                   f'{ganz((row.get("bereinigt") or {}).get("anzahl_fahrzeuge"))} Fahrzeuge'))
    if g.get("konfiguration"):
        fakten.append(("Gerät (Konfiguration)", e(g["konfiguration"])))
    if g.get("name"):
        fakten.append(("Name im Gerät", e(g["name"])))
    if g.get("tempolimit_anzeige_kmh"):
        fakten.append(("Anzeige-Schwelle", f'{g["tempolimit_anzeige_kmh"]}&nbsp;km/h'))
    if g.get("erfassung_ab_kmh") is not None:
        fakten.append(("Erfassung ab", f'{g["erfassung_ab_kmh"]}&nbsp;km/h'))
    if g.get("verdeckte_messung"):
        fakten.append(("Anzeige", f'verdeckte Messung (Display zeigte nichts an; <a href="{REPO}/blob/main/docs/verdeckt.md">Vergleich mit der '
                                  'offenen Messung</a>)'))
    if row.get("warnungen"):
        fakten.append(("Übersprungene Datensätze", f'{ganz(row["warnungen"])} mit ungültigem Zeitstempel'))
    return '<dl class="facts">' + "".join(f"<dt>{e(k)}</dt><dd>{v}</dd>" for k, v in fakten) + "</dl>"


def ausfaelle(uhr_abschnitte):
    """Lücken zwischen den Abschnitten der Aufzeichnung (Gerätezeit), ab einer Stunde."""
    if len(uhr_abschnitte) < 2:
        return ""
    z = []
    ab = sorted(uhr_abschnitte, key=lambda a: a["start"])
    for a, b in zip(ab, ab[1:]):
        try:
            t0 = datetime.datetime.fromisoformat(a["ende"])
            t1 = datetime.datetime.fromisoformat(b["start"])
        except (ValueError, TypeError):
            continue
        dauer = (t1 - t0).total_seconds() / 3600
        if dauer >= 1:
            z.append(f'<li>{e(zeit_de(a["ende"]))} bis {e(zeit_de(b["start"]))}: {dez(dauer / 24, 1) + " Tage" if dauer >= 48 else dez(dauer, 0) + " Stunden"} '
                     'ohne Aufzeichnung</li>')
    if not z:
        return ""
    return ('<h4>Ausfälle</h4><p class="muted">Lücken zwischen den Abschnitten der Aufzeichnung (Gerätezeit; bei verstellter Uhr nur ungefähr).</p><ul>' +
            "".join(z) + "</ul>")


def messqualitaet(row, mit_filter):
    """Rauschboden, Regenphantome und die Wetterstation."""
    z = [rauschen_abschnitt(row, mit_filter=mit_filter)]
    rg = (row.get("rauschen") or {}).get("regen") or {}
    st = rg.get("wetterstation")
    b = row.get("bereinigt") or {}
    fenster = b.get("regenstunden_weggelassen") is not None  # eigene Auswertung: Regen je 10 Minuten
    if st:
        regel = ('Als Regen am Standort gelten 10 Minuten, wenn eine der drei nächsten Stationen mit Wert in ihnen, den 10 Minuten davor oder danach '
                 'Regen meldet oder das Gerät selbst die Störungen eines Regens zeigt; wo es keine 10-Minuten-Werte gibt, gilt das für die ganze '
                 'Stunde mit der Stunde davor und danach' if fenster else
                 'Als Regen am Standort gilt eine Stunde, wenn eine der drei nächsten Stationen mit Wert in ihr, der Stunde davor oder der danach '
                 'Regen meldet oder das Gerät selbst die Störungen eines Regens zeigt')
        z.append(f'<p class="muted">Niederschlag von der Station {e(st["name"])} ({dez(st["abstand_km"], 1)}&nbsp;km von der geschätzten Lage); fehlen dort '
                 f'Werte, gilt die nächste weitere ({e(", ".join(st.get("weitere", [])))}). {regel} '
                 f'(<a href="{REPO}/blob/main/docs/wetter.md#regen-am-standort">Regen am Standort</a>). Quelle: Deutscher Wetterdienst.</p>')
    if fenster:
        z.append(f'<p>Die Kennzahlen dieser Auswertung zählen nur Zeiten ohne Regen am Standort: {ganz(int(round(b["regenstunden_weggelassen"])))} '
                 f'Stunden mit Regen (oder kurz davor und danach, in 10-Minuten-Schritten) sind weggelassen, mit '
                 f'{ganz(b.get("fahrzeuge_in_regenstunden", 0))} Fahrzeugen. Bei Regen sperren die Störungen des Radars das Gerät, sodass Fahrzeuge '
                 f'fehlen (<a href="{REPO}/blob/main/docs/totzeit.md">Gerätesperre</a>). '
                 'Auf der Straßenseite lassen sich unter „Mehr Filter“ Regentage, trockene Tage und alle Stunden vergleichen.</p>')
    return "".join(z)


def vergleich_teil(row, meta_messung):
    """Reiter Vergleich einer staedtischen Auswertung: Angaben der Verwaltung gegen die DSD (roh, im Zeitraum der Mitteilung; metadaten.py) und
    gegen die staedtische Auswertung (bereinigt, aus dem Gesamtstrom des Geraets im selben Zeitraum)."""
    verw = (meta_messung or {}).get("verwaltung", [])
    z = []
    wid = widersprueche(row, meta_messung)
    if wid:
        z.append(strassenseite.klapphinweis("Widersprüche zwischen Datei und Mitteilung", "<ul>" + "".join(f"<li>{w}</li>" for w in wid) + "</ul>"))
    if not verw:
        z.append("<p>Zu dieser Auswertung liegen keine Zahlen der Verwaltung vor, mit denen sich vergleichen ließe.</p>")
        return "".join(z)
    b = row.get("bereinigt") or {}
    gb = b.get("geschwindigkeit_kmh") or {}
    for v in verw:
        ab = v.get("abgleich_dsd") or {}

        def zeile(name, verw_, roh, unser):
            return f'<tr><th scope="row">{e(name)}</th><td class="num">{verw_}</td><td class="num">{roh}</td><td class="num">{unser}</td></tr>'
        zz = []
        if v.get("v85_kmh") is not None:
            zz.append(zeile("V85 (km/h)", ganz(v["v85_kmh"]), ganz(ab.get("v85_kmh")), ganz(gb.get("v85"))))
        if v.get("mittel_kmh") is not None:
            zz.append(zeile("Mittleres Tempo (km/h)", ganz(v["mittel_kmh"]), dez(ab.get("mittel_kmh")), dez(gb.get("mittel"))))
        je_tag = v.get("fahrzeuge_je_tag")
        if je_tag:
            teile = " + ".join(f"{ganz(x)} ({e(k)})" if k != "gesamt" else ganz(x) for k, x in je_tag.items())
            zz.append(zeile("Fahrzeuge je Tag", teile, ganz(ab.get("fahrzeuge_je_tag")), "–"))
        if not zz:
            continue
        a, b_ = v.get("v85_kmh"), gb.get("v85")
        satz = ("" if a is None or b_ is None else f"<p>Beide kommen auf eine V85 von <strong>{ganz(a)}&nbsp;km/h</strong>.</p>" if a == b_ else
                f"<p>Die Verwaltung nennt eine V85 von <strong>{ganz(a)}&nbsp;km/h</strong>, diese Auswertung kommt auf <strong>{ganz(b_)}&nbsp;km/h</strong>.</p>")
        spalten = ('<details class="frage"><summary>Was bedeuten die Spalten?</summary><p>DSD roh: aus der DSD-Datei im Zeitraum '
                 'der Mitteilung (ohne Zeitraum: ganze Datei), alle Geschwindigkeiten, ohne Abzug des Rauschbodens (so rechnet offenbar die Verwaltung); '
                 'diese Auswertung: die städtische Auswertung, aus allen Auslesungen des Geräts im selben Zeitraum (Ortszeit), nur Fahrzeuge mit '
                 'nutzbarer Zeit, Rauschboden und Regenphantome herausgerechnet, wo belegt.</p></details>')
        z.append(f'<h4>{e(v.get("bezeichnung"))}</h4>{satz}<div class="tablewrap"><table><thead><tr><th>Kennzahl</th>'
                 '<th class="num">Verwaltung</th><th class="num">DSD roh</th><th class="num">Diese Auswertung</th></tr></thead><tbody>' + "".join(zz) +
                 "</tbody></table></div>" + spalten)
        zu = v.get("zuordnung") or {}
        z.append(f'<p class="muted">Zuordnung zu dieser DSD-Datei {e(METHODE_TEXT.get(zu.get("methode"), zu.get("methode")))}.</p>')
    if (row.get("abschnitte") or {}).get("liste"):
        z.append('<p class="muted">Diese Auswertung hat Abschnitte (siehe „Datenqualität, Lage und Downloads“); der Vergleich gilt für den ganzen Zeitraum, wie die Verwaltung ihn berichtet.</p>')
    z.append(f'<p class="muted">Herkunft und Zuordnung der Angaben: <a href="{REPO}/blob/main/docs/metadaten.md">Metadaten</a>.</p>')
    return "".join(z)


def je_abschnitt(row, baustein, mid, art):
    """Ein Baustein (Gefährdung, Lärm) für den ganzen Zeitraum und je Abschnitt; eine Auswahl (seite.js) zeigt einen davon."""
    liste = (row.get("abschnitte") or {}).get("liste") or []
    ganz_ = baustein(row)
    if not liste or not ganz_:
        return ganz_
    opts = [("alle", GANZER_ZEITRAUM)] + [(str(a["nr"]), abschnitt_option(a)) for a in liste]
    z = [f'<div class="controls" data-abschnittwahl hidden><div><label for="{e(mid)}-{art}-abschnitt">Abschnitt</label>'
         f'<select id="{e(mid)}-{art}-abschnitt">' + "".join(f'<option value="{v}">{e(t)}</option>' for v, t in opts) + "</select></div></div>",
         f'<div data-abschnitt="alle"><p class="muted abschnitt-titel">{GANZER_ZEITRAUM}</p>{ganz_}</div>']
    for a in liste:
        teil = baustein(dict(a, tempolimit_kmh=row.get("tempolimit_kmh")))
        z.append(f'<div data-abschnitt="{a["nr"]}"><p class="muted abschnitt-titel">Abschnitt {a["nr"]}: {iso_de(a["von"])} bis {iso_de(a["bis"])}'
                 '</p>'
                 f'{teil or "<p>Keine Werte.</p>"}</div>')
    return "".join(z)


SEITEN = (("kommend", "Richtung kommend: Fahrzeuge auf das Display zu (sehen die Anzeige)"),
          ("gehend", "Richtung gehend: Fahrzeuge vom Display weg (sehen die Anzeige nicht)"))
GEHEND_TEXT = ("Die Richtung gehend zählt Fahrzeuge, die sich vom Display entfernen: den Gegenverkehr, nachdem er am Gerät vorbeigefahren ist. "
               "Er sieht die Anzeige nicht. Derselbe Radar misst beide Richtungen im selben Feld vor dem Display und trennt sie nach der "
               "Fahrtrichtung. Gleiche Zeit, gleiche Geräteuhr und dieselben Abschnitte wie die Richtung kommend; Rauschboden und Regenanteil "
               "sind eigens geschätzt. Beide Richtungen sind getrennt ausgewertet und nie zusammengelegt; das Tempolimit ist das der Richtung kommend.")


def richtung_gehend(m):
    """Die Richtung gehend eines Eintrags (Auslesung, eigene oder staedtische Auswertung) fuer die Reiter: {"row", "zellen", "einsatz"} wie beim
    Eintrag selbst, oder None, wenn das Geraet keinen Gegenverkehr aufgezeichnet hat. Bei einer Auswertung aus ihren Kennzahlen (einsaetze.py),
    bei einer Auslesung aus ihrem Block "gehend" (dsd2csv.py); das Einschwingen kommt aus der eigenen Auswertung (bei eigener Auswertung =
    Auslesung aus der eigenen Auswertung der Auslesung)."""
    ein = m.get("einsatz") or m.get("einsatz_daten")
    quelle = m.get("einsatz") or m.get("stadt")
    if quelle:
        r = quelle.get("gehend")
        if not r or not r.get("kennzahlen"):
            return None
        k = r["kennzahlen"]
        row = dict({key: v for key, v in (k.get("bereinigt") or {}).items() if key != "beschreibung"}, standort=m["row"]["standort"],
                   datei=m["row"]["datei"], tempolimit_kmh=m["row"].get("tempolimit_kmh"), bereinigt=k.get("bereinigt") or {},
                   teilzeitraeume=k.get("teilzeitraeume") or {}, rauschen=k.get("rauschen"), abschnitte=k.get("abschnitte") or {},
                   nacht_ereignisse=k.get("nacht_ereignisse"))
    else:
        r = m["row"].get("gehend")
        if not r:
            return None
        row = dict(r, standort=m["row"]["standort"], datei=m["row"]["datei"], tempolimit_kmh=m["row"].get("tempolimit_kmh"))
    ein_r = None
    if ein and ein.get("gehend"):  # Einschwingen der Richtung gehend: gleiche Abschnitte, ohne Art der Aenderung (die gibt es nur in Richtung kommend)
        es_von = {x["nr"]: x["einschwingen"] for x in ein["gehend"].get("abschnitte") or []}
        ein_r = dict(ein, abschnitte=[dict(a, einschwingen=es_von.get(a["nr"]), grenze_davor={k_: v for k_, v in a["grenze_davor"].items()
                                                                                                  if k_ != "aenderung"})
                                      for a in ein["abschnitte"]])
    return {"row": row, "zellen": (m.get("zellen") or {}).get("gehend"), "einsatz": ein_r}


def zwei_seiten(m, art, inhalt):
    """Ein Reiter fuer beide Richtungen (seite.js zeigt die gewaehlte; ohne JavaScript stehen beide untereinander). inhalt: Funktion
    (Eintrag, Kennung fuer Element-IDs) -> HTML oder None; fuer die Richtung gehend bekommt sie einen Eintrag mit deren row, zellen und einsatz.
    Ohne Richtung gehend nur die Richtung kommend, wie bisher."""
    vorne = inhalt(m, m["id"])
    r = richtung_gehend(m)
    if vorne is None or not r:
        return vorne
    hinten = inhalt(dict(m, row=r["row"], zellen=r["zellen"], einsatz=r["einsatz"] if m.get("einsatz") else None,
                         einsatz_daten=r["einsatz"], gehend=True), m["id"] + "-r")
    sid = f'{m["id"]}-{art}-seite'
    return (f'<div class="controls" data-seitenwahl hidden><div><label for="{e(sid)}">Richtung</label><select id="{e(sid)}">'
            + "".join(f'<option value="{v}">{e(t)}</option>' for v, t in SEITEN) + '</select></div></div>'
            f'<div data-seite="kommend"><p class="muted seite-titel" data-ohne-skript>{e(SEITEN[0][1])}</p>{vorne}</div>'
            f'<div data-seite="gehend"><p class="muted seite-titel" data-ohne-skript>{e(SEITEN[1][1])}</p>'
            f'{strassenseite.klapphinweis(strassenseite.GEGENVERKEHR, e(GEHEND_TEXT))}{_verkehr_hinweis(m)}{hinten or "<p>Keine Werte.</p>"}</div>')


def _verkehr_hinweis(m):
    """Bei der Richtung gehend: die Verkehrsfuehrung an der Messstelle (welcher Verkehr dort in Gegenrichtung fahren darf)."""
    st = (((m.get("metadaten") or {}).get("standorte") or {}).get(m["row"]["standort"]) or {}).get("standort")
    vk = verkehr_text(st)
    return strassenseite.klapphinweis("Verkehrsführung an der Messstelle", vk) if vk else ""


def analyse_teil(row, daten, mid, namen=None):
    if not row.get("anzahl_fahrzeuge"):
        return "<p>Die Datei enthält keine Fahrzeugdaten.</p>"
    z = []
    auswahl = filter_abschnitt(row, daten, mid, namen)
    tabelle = kennzahlen_tabelle(row)
    # Mit der Auswahl (JavaScript) zeigt sie die Kennzahlen je Tageszeit, Tage und Abschnitt; die feste Tabelle steht dann nur ohne JavaScript.
    z.append("<noscript>" + tabelle + "</noscript>" if auswahl else tabelle)
    z.append(auswahl)
    z.append(histogramm_abschnitt(row, mit_filter=bool(auswahl)))
    einzeln = abschnitte_einzeln(row)
    # Mit der Auswahl (JavaScript) wählt man den Abschnitt oben; die Blöcke je Abschnitt stehen dann nur ohne JavaScript da
    z.append("<noscript>" + einzeln + "</noscript>" if einzeln and 'data-feld="abschnitt"' in auswahl else einzeln)
    return "".join(z)


def gefaehrdung_teil(row):
    return gefaehrdung_tabelle(row) + nacht_abschnitt(row)


QUELLE_TEXT = {"ordnername": "Ordnername", "mitteilung": "Mitteilung der Verwaltung", "ris": "Ratsinformationssystem",
               "datacollect": "Bericht der Messsoftware (DataCollect)", "manuell": "von Hand korrigiert", "osm": "OpenStreetMap",
               "lieferung": "Angabe der Verwaltung zur Lieferung der Daten"}
HIMMEL_TEXT = {"N": "Norden", "NNO": "Nordnordost", "NO": "Nordosten", "ONO": "Ostnordost", "O": "Osten", "OSO": "Ostsüdost",
               "SO": "Südosten", "SSO": "Südsüdost", "S": "Süden", "SSW": "Südsüdwest", "SW": "Südwesten", "WSW": "Westsüdwest",
               "W": "Westen", "WNW": "Westnordwest", "NW": "Nordwesten", "NNW": "Nordnordwest"}
OSM_LIZENZ = '©<a href="https://www.openstreetmap.org/copyright">OpenStreetMap-Mitwirkende</a>, ODbL'


OSM_BELEGE = os.path.join(os.path.dirname(os.path.abspath(__file__)), "belege", "osm.json")
FOTOS = os.path.join(os.path.dirname(os.path.abspath(__file__)), "belege", "fotos.json")
FOTO_RECHTE = ("Von der Stadt Neuss zur Verfügung gestellt und mit ihrer Zustimmung veröffentlicht, alle Rechte vorbehalten (nicht CC0). "
               "Verkleinert; Kennzeichen und Personen sind unkenntlich gemacht.")
FOTO_NICHT_VEROEFFENTLICHT = ("Die Fotos liegen dem Betreiber dieses Repositories vor und sind nicht veröffentlicht; die Angaben daraus "
                              "(Lage, Blickrichtung, Zeitpunkt) sind von Hand eingetragen.")


@functools.lru_cache(maxsize=None)
def fotos_je_ordner(pfad=FOTOS):
    """({Ordner: [Foto aus belege/fotos.json]}, veroeffentlicht); ({}, False) ohne Datei."""
    if not os.path.exists(pfad):
        return {}, False
    with open(pfad, encoding="utf-8") as fh:
        d = json.load(fh)
    out = collections.defaultdict(list)
    for f in d["fotos"]:
        out[f["ordner"]].append(f)
    return dict(out), bool(d.get("veroeffentlicht"))


def foto_web(rel, f):
    """Adresse der verkleinerten Kopie eines Fotos der Verwaltung (site/foto/), von der Straßenseite aus: Nummer des Ordners und Datum, oder der
    Name im Feld kopie (Fotos, die vor den Daten auf der Seite standen, behalten so ihre Adresse)."""
    if f.get("kopie"):
        return f'../foto/{f["kopie"]}'
    return f'../foto/{rel.split("_")[0]}-{f["aufnahme"][:10]}.jpg'


def fotos_html(rel, daten_ab=None, fotos=None, veroeffentlicht=None):
    """Fotos zum Ordner rel; daten_ab (ISO): Beginn der eigenen Auswertung. Liegt das Foto vor diesem Tag, hing das Display laut Foto schon
    dort, aufgezeichnet ist erst ab daten_ab (Montage ohne Aufzeichnung, docs/auswertungen.md). Fotos der Verwaltung mit Beschriftung im
    Bild; veroeffentlicht gilt fuer sie (Vorgabe aus belege/fotos.json). Weitere Fotos (herkunft privat) tragen veroeffentlicht, urheber,
    rechte und beschreibung selbst."""
    if fotos is None:
        fotos, standard = fotos_je_ordner()
        veroeffentlicht = standard if veroeffentlicht is None else veroeffentlicht
    liste = fotos.get(rel) or []
    if not liste:
        return ""
    teile = []
    for privat in (False, True):
        zeilen = []
        for f in sorted((f for f in liste if (f.get("herkunft") == "privat") == privat), key=lambda f: f["aufnahme"]):
            frei = f.get("veroeffentlicht", False) if privat else veroeffentlicht
            link = f'Foto vom {e(iso_de(f["aufnahme"][:10]))}'
            bild = ""
            if frei and privat:
                link = f'<a href="{REPO}/blob/main/{quote_pfad(rel)}/{quote_pfad(f["datei"])}">{link}</a>'
            elif frei:
                bild = (f'<a class="foto" href="{foto_web(rel, f)}"><img src="{foto_web(rel, f)}" loading="lazy" '
                        f'alt="Straße mit dem Display an seinem Mast, Aufnahme vom {e(iso_de(f["aufnahme"][:10]))}"></a>')
            if privat:
                satz = link + (f' (Urheber: {e(f["urheber"])})' if f.get("urheber") else "")
                satz += (f', etwa {e(f["aufnahme"][11:16])} Uhr' if len(f["aufnahme"]) > 10 else "") + f': {e(f.get("beschreibung") or "")}'
                satz += "" if satz.endswith(".") else "."
                if f.get("rechte"):
                    satz += f' <span class="muted">{e(f["rechte"])}</span>'
            else:
                satz = (f'{link}, Uhrzeit laut Beschriftung etwa {e(f["aufnahme"][11:16])} (Richtwert): <q>{e(f["beschriftung"])}</q>'
                        + ("" if f["beschriftung"].endswith(".") else "."))
                if f.get("korrektur"):
                    satz += " " + e(ohne_daten.korrektur_text(f))
            if daten_ab and f["aufnahme"][:10] < daten_ab[:10]:
                ab = iso_de(daten_ab[:10]) + (f', {daten_ab[11:16]} Uhr' if len(daten_ab) > 10 else "")
                satz += (f' Die Aufzeichnung dieser Auswertung beginnt erst am {e(ab)}; laut Foto hing das Display schon vorher hier. '
                         "Für die Tage dazwischen liegen keine Messwerte vor.")
            zeilen.append(f"<li>{satz}{bild}</li>")
        if not zeilen:
            continue
        if privat:
            teile.append("<h4>Weitere Fotos</h4><ul>" + "".join(zeilen) + "</ul>")
        else:
            # rechte am Foto: anderer Hinweis als der gemeinsame (Fotos ohne ausdrückliche Zustimmung zur Veröffentlichung)
            hinweise = ([h for h in collections.OrderedDict((f.get("rechte") or FOTO_RECHTE, None) for f in liste if f.get("herkunft") != "privat")]
                        if veroeffentlicht else [FOTO_NICHT_VEROEFFENTLICHT])
            teile.append("<h4>Fotos der Verwaltung</h4><ul>" + "".join(zeilen) + "</ul>" + "".join(f'<p class="muted">{e(h)}</p>' for h in hinweise))
    return "".join(teile)


@functools.lru_cache(maxsize=None)
def osm_eintraege(pfad=OSM_BELEGE):
    """Eintraege aus belege/osm.json (ODbL) nach id; {} ohne Datei."""
    if not os.path.exists(pfad):
        return {}
    with open(pfad, encoding="utf-8") as fh:
        return {x["id"]: x for x in json.load(fh)["eintraege"]}


def verkehr_text(st, osm=None):
    """Verkehrsfuehrung an der Messstelle (belege/standort-hinweise.json, Art verkehr) als Liste mit Quellen, oder "". Verweise auf
    belege/osm.json ({"osm": id}) werden dort aufgeloest (osm: {id: Eintrag}, sonst die Datei des Repositories)."""
    zeilen = []
    for v in (st or {}).get("verkehr") or []:
        q = v.get("quelle") or {}
        if v.get("osm"):
            x = (osm if osm is not None else osm_eintraege()).get(v["osm"])
            if not x or x.get("art") == "kreuzung":  # Kreuzungen stehen in kreuzungen_html
                continue
            v = dict(v, text=x["text"])
            q = {"typ": "osm", "stand": x.get("stand")}
        if q.get("typ") == "osm":
            quelle = f'OpenStreetMap, Stand {e(iso_de(q.get("stand")))} ({OSM_LIZENZ})'
        elif q.get("dokument"):
            quelle = (f'<a href="{e(q["dokument"])}">{e(QUELLE_TEXT.get(q.get("typ"), q.get("typ") or ""))}</a>'
                      + (f' ({e(q["vorlage"])}, {e(iso_de(q["sitzung"]))})' if q.get("sitzung") else ""))
        else:
            quelle = e(QUELLE_TEXT.get(q.get("typ"), q.get("typ") or ""))
        zitat = f'<br><q>{e(v["zitat"])}</q>' if v.get("zitat") else ""
        zeilen.append(f'<li>{e(v["text"])} <span class="muted">({quelle})</span>{zitat}</li>')
    return "<ul>" + "".join(zeilen) + "</ul>" if zeilen else ""
FALL_TEXT = {"auf_die_kreuzung": "Display blickt auf die Kreuzung", "von_der_kreuzung_weg": "Display blickt von ihr weg"}
FORM_TEXT = {"X": "Kreuzung", "T": "Einmündung"}


def _strom(s):
    """'L-' -> 'L−' (Abbieger mit echtem Minuszeichen)."""
    return s[:-1] + "−" if s.endswith("-") else s


def kreuzung_name(x):
    """'Einmündung Karl-Schorn-Straße' aus einem Kreuzungseintrag von belege/osm.json."""
    k = x["kreuzung"]
    quer = sorted({a["name"] for a in k["arme"] if a["name"] not in (k.get("strasse"), k.get("fortsetzung"))})
    return f'{FORM_TEXT.get(k.get("form"), "Kreuzung")} {", ".join(quer)}'


def kreuzungen_html(st, osm=None):
    """Kreuzungen im Feld (belege/osm.json, art kreuzung): Arme und die Ströme, die das Gerät je Richtung sehen kann (docs/kreuzungen.md).
    Fakten und Geometrie, keine Deutung der Messwerte."""
    osm = osm if osm is not None else osm_eintraege()
    eintr = [osm[v["osm"]] for v in (st or {}).get("verkehr") or [] if osm.get(v.get("osm"), {}).get("art") == "kreuzung"]
    if not eintr:
        return ""
    z = ['<h4>Kreuzungen im Feld</h4><p class="muted">Welche Ströme das Gerät an einer Kreuzung in Richtung kommend und gehend sehen kann, '
         'folgt aus Lage, Armen und Einbahnregeln: G geradeaus, L+ und R+ Einbieger, L− und R− Abbieger, Q Querverkehr; links und rechts in '
         'Blickrichtung des Displays; α ist der Winkel eines Arms zum Arm der Messstraße am Display (Erklärung im Repository unter '
         'docs/kreuzungen.md). Das beschreibt, was möglich ist, nicht, was gemessen wurde.</p>']
    for x in eintr:
        k = x["kreuzung"]
        nah = next((a for a in k["arme"] if a.get("alpha_grad") == 0), None)

        def seite(a):  # L oder R in Blickrichtung (Fall 1: vom Display zur Kreuzung, Fall 2: von der Kreuzung weg), nur für Querarme
            if not nah or a is nah or a["name"] in (k.get("strasse"), k.get("fortsetzung")) or "peilung_grad" not in a:
                return ""
            faelle = [k["fall"]] if k.get("fall") else ["auf_die_kreuzung", "von_der_kreuzung_weg"]
            t = []
            for f in faelle:
                blick = (nah["peilung_grad"] + (180 if f == "auf_die_kreuzung" else 0)) % 360
                t.append(("R" if 0 < (a["peilung_grad"] - blick) % 360 < 180 else "L") + ("" if len(faelle) == 1 else
                         (" in Fall 1" if f == "auf_die_kreuzung" else " in Fall 2")))
            return ", ".join(t) + ", "
        arme = "; ".join(f'{e(a["name"])} ({seite(a)}α {ganz(a.get("alpha_grad"))}°' + ("" if a["zufluss"] and a["abfluss"] else
                         ", nur zur Kreuzung hin" if a["zufluss"] else ", nur von der Kreuzung weg" if a["abfluss"] else ", gesperrt") + ")"
                         for a in k["arme"])
        zeilen = []
        for fall, st_ in (k.get("stroeme") or {}).items():
            zellen = ["<br>".join(e(_strom(t.split(": ", 1)[0]) + " (" + t.split(": ", 1)[1] + ")") for t in st_.get(r) or []) or "–"
                      for r in ("kommend", "gehend")]
            zeilen.append(f'<tr><th>{e(FALL_TEXT.get(fall, fall))}</th><td>{zellen[0]}</td><td>{zellen[1]}</td></tr>')
        z.append(f'<div class="tablewrap"><table><caption>{e(x["text"])}. '
                 f'Arme: {arme}. <span class="muted">(OpenStreetMap, Stand {e(iso_de(x.get("stand")))}, {OSM_LIZENZ})</span></caption>'
                 '<thead><tr><th>Fall</th><th>kommend</th><th>gehend</th></tr></thead><tbody>' + "".join(zeilen) + "</tbody></table></div>")
    return "".join(z)


def stroeme_text(q, osm=None):
    """Vermutete Ströme einer Deutung (Register, quelle = {osm, stroeme}) als Satz, oder ""."""
    x = (osm if osm is not None else osm_eintraege()).get((q or {}).get("osm"))
    if not x or x.get("art") != "kreuzung":
        return ""
    s = q.get("stroeme") or []
    if isinstance(s, dict):
        liste = "; ".join(f'{FALL_TEXT.get(f, f)}: {", ".join(_strom(t) for t in v)}' for f, v in s.items())
    else:
        liste = ", ".join(_strom(t) for t in s)
    return (f'Vermutete Ströme: {liste} an der {kreuzung_name(x)} ({ganz(x["kreuzung"].get("entfernung_m"))} m; '
            'Tabelle „Kreuzungen im Feld“ unter „Datenqualität, Lage und Downloads“).')


UMFELD_BELEGE = os.path.join(os.path.dirname(os.path.abspath(__file__)), "belege", "osm-umfeld.json")


@functools.lru_cache(maxsize=None)
def umfeld_eintraege(pfad=UMFELD_BELEGE):
    """Kreuzungen um jedes Display aus belege/osm-umfeld.json (ODbL, tools/osm_umfeld.py) nach Ordner; {} ohne Datei."""
    if not os.path.exists(pfad):
        return {}
    with open(pfad, encoding="utf-8") as fh:
        return {x["standort"]: x for x in json.load(fh)["standorte"]}


VORFAHRT_BELEGE = os.path.join(os.path.dirname(os.path.abspath(__file__)), "belege", "vorfahrt.json")
VORFAHRT_TEXT = {"stopp": "Stopp", "vorfahrt_gewaehren": "Vorfahrt gewähren"}


@functools.lru_cache(maxsize=None)
def vorfahrt_eintraege(pfad=VORFAHRT_BELEGE):
    """Vorfahrtregelung aus Ortskenntnis (belege/vorfahrt.json) nach Ordner; {} ohne Datei."""
    if not os.path.exists(pfad):
        return {}
    with open(pfad, encoding="utf-8") as fh:
        return json.load(fh)["standorte"]


def wartepflicht_text(k, vorfahrt):
    """Spalte Wartepflicht: Schilder laut OpenStreetMap, dazu Angaben aus Ortskenntnis zu dieser Kreuzung. (Text, aus Ortskenntnis?)"""
    teile = list(k.get("wartepflicht") or ())
    eigen = False
    for v in vorfahrt:
        if v["quer"] not in k["quer"]:
            continue
        eigen = True
        if v["regel"] == "rechts_vor_links":
            teile.append("rechts vor links (Ortskenntnis)")
        else:
            teile = [t for t in teile if t != v["wartet"]]
            teile.append(f'{v["wartet"]} ({VORFAHRT_TEXT[v["regel"]]}, Ortskenntnis)')
    return ", ".join(teile) or "–", eigen


def umfeld_html(rel, umfeld=None, vorfahrt=None):
    """Kreuzungen und Einmündungen der Messstraße in der Nähe des geschätzten Standorts, mit Ampel und Wartepflicht laut OpenStreetMap
    (Wartepflicht ergänzt um Angaben aus Ortskenntnis, belege/vorfahrt.json)."""
    x = (umfeld if umfeld is not None else umfeld_eintraege()).get(rel)
    vf = (vorfahrt if vorfahrt is not None else vorfahrt_eintraege()).get(rel) or []
    if not x:
        return ""
    kopf = "<h4>Kreuzungen und Einmündungen in der Nähe</h4>"
    if x.get("lage_zu_ungenau"):
        return (kopf + f'<p class="muted">Die Lage ist nur auf ±{ganz(x["unsicherheit_m"])} m bekannt. Welche Kreuzungen nahe am Display liegen, '
                f'lässt sich daraus nicht sagen (erst ab ±100 m).</p>')
    if x.get("ohne_strasse") or not x.get("messstrasse_gefunden", True):
        return kopf + '<p class="muted">Die Messstraße ist in OpenStreetMap unter diesem Namen nicht zu finden.</p>'
    ende = (x.get("messzeit") or [None, None])[1]
    stand = (f'Stand von OpenStreetMap am {e(iso_de(x["stand_osm"]))}' + (", dem letzten Tag der Messzeit" if x["stand_osm"] == ende else "")
             if x.get("stand_osm") else "heutiger Stand von OpenStreetMap")
    fuss = (f'<p class="muted">Bis {ganz(x["radius_m"])} m vom geschätzten Standort (±{ganz(x["unsicherheit_m"])} m); die Entfernung ist nur so genau '
            f'wie der Standort. {stand}. Ampel: Signalanlage bis 60 m auf einem Arm der Messstraße; „nur über die Querstraße“: Signalanlage nur auf '
            f'einem Querarm, oft eine Fußgängerampel; „ohne Kreuzung“: Signalanlage auf der Messstraße weiter als 60 m von jeder Kreuzung. Wartepflicht: Stopp- oder Vorfahrt-gewähren-Schild bis 40 m. Unbenannte Zufahrten (Parkplatz, Hof) sind nicht aufgeführt. Was in OpenStreetMap fehlt, fehlt '
            f'auch hier ({OSM_LIZENZ}, <a href="{REPO}/blob/main/tools/osm_umfeld.py">tools/osm_umfeld.py</a>).</p>')
    if not x.get("kreuzungen") and not x.get("ampeln_ohne_kreuzung"):
        return kopf + f'<p>Keine Kreuzung oder Einmündung der Messstraße bis {ganz(x["radius_m"])} m.</p>' + fuss
    zeilen = []
    mit_ortskenntnis = False
    for k in x["kreuzungen"]:
        name = f'{FORM_TEXT.get(k.get("form"), "Kreuzung")} {", ".join(k["quer"])}'
        if k.get("abknickend"):
            name += f' (die Messstraße knickt ab, geradeaus {k["abknickend"]["geradeaus"]})'
        ampel = ("ja (in OpenStreetMap als Fußgängerampel)" if k.get("fussgaengerampel") else "ja") if k.get("ampel") else             "nur über die Querstraße" if k.get("ampel_quer") else "nein"
        warte, eigen = wartepflicht_text(k, vf)
        mit_ortskenntnis |= eigen
        zeilen.append(f'<tr><td>{e(name)}</td><td class="num">{ganz(k["entfernung_m"])} m</td><td>{e(ampel)}</td><td>{e(warte)}</td></tr>')
    for a in x.get("ampeln_ohne_kreuzung") or ():
        art = "Fußgängerampel" if a.get("fussgaenger") else "Ampel"
        zeilen.append(f'<tr><td>{art} ohne Kreuzung</td><td class="num">{ganz(a["entfernung_m"])} m</td><td>ja</td><td>–</td></tr>')
    if mit_ortskenntnis:
        fuss += (f'<p class="muted">„Ortskenntnis“: Vorfahrtregelung, die OpenStreetMap nicht nennt, aus Ortskenntnis angegeben, Stand am Tag der '
                 f'Angabe (<a href="{REPO}/blob/main/belege/vorfahrt.json">belege/vorfahrt.json</a>).</p>')
    return (kopf + '<div class="tablewrap"><table><thead><tr><th>Kreuzung</th><th>Entfernung</th><th>Ampel</th><th>Wartepflicht</th></tr></thead><tbody>' +
            "".join(zeilen) + "</tbody></table></div>" + fuss)


LAGE_METHODE_TEXT = {"punkt": "Koordinaten des Masts", "adresse": "Hausnummer", "zwischen_nr": "zwischen zwei Hausnummern", "kreuzung": "Kreuzung",
                "zwischen_strassen": "Abschnitt zwischen zwei Querstraßen", "strasse": "nur die Straße"}


def lage_karte(st, verz, halb=450, gehend=False):
    """Karte zum Vergrößern um die geschätzte Lage (karten.py) mit den Häusern im Umkreis von halb Metern, Nummern nur an der eigenen Straße,
    und der Fahrtrichtung, wenn es genau eine gibt (gehend: das Gerät zeichnet auch den Gegenverkehr auf); "" außerhalb des Kartengrunds."""
    haeuser, strasse = [], standorte.schluessel(st.get("strasse") or "")
    for a in (a for lst in verz.je_name.values() for a in lst) if verz is not None else ():
        if abs(a.ost - st["utm32_ost"]) <= halb and abs(a.nord - st["utm32_nord"]) <= halb:
            haeuser.append(karten.punkt(*standorte.utm32_zu_wgs84(a.ost, a.nord), stellen=2) + (f"{a.nr}{a.zusatz}" if standorte.schluessel(a.strasse) == strasse else None,))
    fr, richtung = st.get("fahrtrichtung"), (st.get("ausrichtung") or {}).get("verkehr_grad")
    if richtung is None and isinstance(fr, dict):
        richtung = fr["peilung_grad"]
    bild = karten.lagekarte(st["breite"], st["laenge"], st["unsicherheit_m"], None, " gross", hoch=0.62, weite=66.0, bild=860, strasse=st.get("strasse"),
                            haeuser=sorted(haeuser, key=lambda h: (h[0], h[1], h[2] or "")), richtung=richtung, gehend=gehend)
    if not bild:
        return ""
    zeichen = [f'gestrichelter Kreis: Unsicherheit der Lage (±{ganz(st["unsicherheit_m"])} m)'] if st["unsicherheit_m"] > 30 else []
    if richtung is not None:
        zeichen.append("Pfeil zum Punkt: erfasster Verkehr, der auf das Display zufährt" + (", kleiner Pfeil: erfasster Gegenverkehr" if gehend else "")
                       + "; die Länge der Pfeile sagt nichts über die Reichweite des Radars")
    if haeuser:
        zeichen.append("kleine Punkte: Häuser, an der Straße der Messstelle kräftiger und beim Vergrößern mit Hausnummer")
    return bild + (f'<p class="muted">{e("; ".join(zeichen)[:1].upper() + "; ".join(zeichen)[1:])}.</p>' if zeichen else "")


def standort_abschnitt(st, verz, rel=None, daten_ab=None, gehend=False):
    """Geschätzte Lage der Messstelle (metadaten.json, standorte.py) mit Karte, Unsicherheit und Belegen."""
    art = {"benannt": "ok", "manuell korrigiert": "ok", "berichtet": "mid", "vermutet": "mid", "widersprüchlich": "bad"}.get(st["sicherheit"], "mid")
    lat, lon = st["breite"], st["laenge"]
    osm = f"https://www.openstreetmap.org/?mlat={lat}&mlon={lon}#map=17/{lat}/{lon}"
    t = [f'<h3>Geschätzte Lage</h3><p>{dez(lat, 5)}° N, {dez(lon, 5)}° O, Unsicherheit ±{ganz(st["unsicherheit_m"])} m '
         f'{badge(st["sicherheit"], art)}<br><span class="muted">{e(LAGE_METHODE_TEXT.get(st["methode"], st["methode"]))}: {e(st["beschreibung"])}'
         f' · <a href="{e(osm)}">auf OpenStreetMap ansehen</a> (öffnet eine fremde Seite)</span></p>']
    t.append(lage_karte(st, verz, gehend=gehend))
    if st.get("mehrdeutig"):
        t.append(f'<p class="muted">{e(st["mehrdeutig"])}.</p>')
    if st.get("widerspruch"):
        t.append(f'<p class="muted">{e(st["widerspruch"])}.</p>')
    fr = st.get("fahrtrichtung")
    for f in ([fr] if isinstance(fr, dict) else fr or []):
        t.append(f'<p class="muted">Fahrtrichtung zur {e(f["ziel"])}: Kompassrichtung etwa {ganz(f["peilung_grad"])}° (±{ganz(f["unsicherheit_grad"])}°).</p>')
    au = st.get("ausrichtung")
    if au and au.get("blick_grad") is not None:
        ziel = (f'Richtung {e(au["blick_zu"])}' if au.get("blick_zu") else
                f'nach {e(HIMMEL_TEXT.get(au.get("blick_himmelsrichtung"), au.get("blick_himmelsrichtung") or ""))}')
        achse = " (entlang der Straße, Richtung aus den Hauskoordinaten)" if au.get("grundlage") == "Straßenachse" else ""
        t.append(f'<p class="muted">Ausrichtung (von Hand angegeben): Das Display blickt {ziel}, Kompassrichtung etwa '
                 f'{ganz(au["blick_grad"])}° (±{ganz(au["unsicherheit_grad"])}°){achse}; erfasst wird der Verkehr aus dieser Richtung '
                 f'(Fahrtrichtung etwa {ganz(au["verkehr_grad"])}°).</p>')
    if au and au.get("seite"):
        t.append(f'<p class="muted">Das Display hängt auf der {"linken" if au["seite"] == "links" else "rechten"} Fahrbahnseite '
                 "(aus Sicht des erfassten Verkehrs).</p>")
    vk = verkehr_text(st)
    if vk:
        t.append("<h4>Verkehrsführung</h4>" + vk)
    if rel:
        t.append(umfeld_html(rel) + f'<p class="muted">{e(verkehrsfluss.pruefe(rel)["text"])}</p>')
    t.append(kreuzungen_html(st))
    zeilen = []
    for b in st["belege"]:
        q = b.get("quelle") or {}
        quelle = QUELLE_TEXT.get(q.get("typ"), q.get("typ") or "")
        if q.get("dokument"):
            quelle = f'<a href="{e(q["dokument"])}">{e(quelle)}</a>' + (f' ({e(q["vorlage"])}, {e(iso_de(q["sitzung"]))})' if q.get("sitzung") else "")
        else:
            quelle = e(quelle)
        zeilen.append(f'<tr><td>{e(b["text"] or "")}</td><td>{e(b["stufe"])}</td><td>{quelle}</td><td>±{ganz(b["radius_m"])} m</td>'
                      f'<td>{"gewählt" if b["verwendet"] else "widerspricht" if b["widerspricht"] else "bestätigt"}</td></tr>')
    t.append('<details><summary>Hinweise, aus denen die Lage folgt</summary><div class="tablewrap"><table><thead><tr><th>Hinweis</th><th>Stufe</th><th>Quelle</th>'
             "<th>Radius</th><th>Verwendung</th></tr></thead><tbody>" + "".join(zeilen) + "</tbody></table></div>"
             f'<p class="muted">Die Radien sind Annahmen, nicht gemessen; Verfahren und Grenzen in <a href="{REPO}/blob/main/docs/standorte.md">docs/standorte.md</a>.</p></details>')
    if rel:
        t.append(fotos_html(rel, daten_ab))
    return "".join(t)


# ------------------------------------------------------------------ Verhaltensgruppen (verhaltensgruppen.json von stadtgruppen.py, docs/verhalten.md)

VG_FARBEN = 5
VG_STAND = {"nachgewiesen": "lokal nachgewiesen", "nicht_nachweisbar": "geprüft, hier nicht nachweisbar", "erwartet": "nicht prüfbar"}


def vg_index(vg):
    """{'Ordner/Datei': [Abschnitt]} aus verhaltensgruppen.json."""
    return (vg or {}).get("abschnitte") or {}


def vg_stadt(vg):
    return {s["id"]: s for s in (vg or {}).get("stadt", [])}


def vg_art(g, stadt, namen):
    """Bezeichnung der Art einer A-Gruppe: Hauptgruppe, die Stadtgruppe (wenn stadtweit gefunden, mit Deutung) oder die Tempolage."""
    d = g.get("deutung")  # feste Deutung dieser Gruppe (Register, mit Belegen)
    st = (d.get("stufe") or "Hypothese") + (f', Kategorie {d["kategorie"]}' if d and d.get("kategorie") else "") if d else ""
    zusatz = f' · {d["deutung"]} ({st})' if d else ""
    if g["klasse"] == "haupt":
        return "Hauptgruppe" + zusatz
    if d:
        return d["deutung"] + f' ({st})'
    s = stadt.get(g.get("stadt"))
    if s and s.get("gefunden"):
        return s["anzeige"]
    return namen.get(g["klasse"], g["klasse"])


def vg_namen(vg, rel, datei):
    """{Abschnittsnummer: [Bezeichnung je Gruppe]} für die Auswahl im Reiter Analyse."""
    stadt, namen = vg_stadt(vg), (vg or {}).get("klassen_namen", {})
    out = {}
    for a in vg_index(vg).get(f"{rel}/{datei}", []):
        if a.get("gruppen"):
            out[a["nr"]] = [f'{g["name"]} · {vg_art(g, stadt, namen)} · Modus {dez(g["modus_kmh"], 0)} km/h · {dez(100 * g["anteil"], 0)} %'
                            for g in a["gruppen"]]
    return out


def _merkmale_kurz(g, merkmale, n=3):
    """Die deutlichsten Unterschiede zur Hauptgruppe am Ort, als Text."""
    eff = g.get("effekte_gegen_haupt") or {}
    liste = sorted(((abs(v["z"]), c, v["faktor"]) for c, v in eff.items() if v.get("z") is not None and abs(v["z"]) >= 3), reverse=True)[:n]
    return "; ".join(f'{e(merkmale.get(c, c))} ×{dez(f, 2)}' for _, c, f in liste) or "–"


def _absolut_kurz(g):
    """Faktoren ohne Dichte (Menge der Gruppe selbst) fuer leichten Regen und Ferien, als Text."""
    eff = g.get("effekte_absolut") or {}
    teile = []
    for c, name in (("regen_0_5", "Regen"), ("ferien", "Ferien")):
        v = eff.get(c)
        if v:
            t = f'{name} ×{dez(v["faktor"], 2)}'
            teile.append(t if v.get("z") is not None and abs(v["z"]) >= 2 else f"({t})")
    return "; ".join(teile) or "–"


def vg_profil_svg(gruppen, breite=600, hoehe=220):
    """Geschwindigkeitsprofile der Gruppen eines Abschnitts als Linien (Anteil je km/h innerhalb der Gruppe), 0 bis 90 km/h."""
    if not gruppen:
        return ""
    ol, orr, ot, ou = 44, 12, 12, 34
    pw, ph = breite - ol - orr, hoehe - ot - ou
    werte = [[100 * p / 2 for p in g["profil"][:-1]] for g in gruppen]  # Prozent je km/h
    ymax = max(max(w) for w in werte) or 1
    schritt = schritt_nice(ymax, 4)
    ytop = max(schritt, -(-ymax // schritt) * schritt)

    def x(v):
        return ol + v / 90 * pw

    def y(a):
        return ot + ph * (1 - a / ytop)
    s = [f'<svg class="hist" viewBox="0 0 {breite} {hoehe}" role="img" aria-label="Geschwindigkeitsprofile der Verhaltensgruppen">']
    for i in range(int(ytop / schritt + 0.5) + 1):
        a = i * schritt
        s.append(f'<line class="hist-gitter" x1="{ol}" x2="{breite - orr}" y1="{y(a):.1f}" y2="{y(a):.1f}"/>'
                 f'<text class="hist-text" x="{ol - 5}" y="{y(a) + 4:.1f}" text-anchor="end">{dez(a, 1 if schritt < 1 else 0)}&#8239;%</text>')
    for v in range(0, 91, 10):
        s.append(f'<text class="hist-text" x="{x(v):.1f}" y="{ot + ph + 16}" text-anchor="middle">{v}</text>')
    s.append(f'<text class="hist-text" x="{ol + pw / 2}" y="{hoehe - 4}" text-anchor="middle">Geschwindigkeit in km/h</text>')
    for i, w in enumerate(werte):
        punkte = " ".join(f"{x(2 * j + 1):.1f},{y(a):.1f}" for j, a in enumerate(w))
        titel = gruppen[i].get("name") or f"Gruppe {i + 1}"
        s.append(f'<polyline class="hist-linie vg-{i % VG_FARBEN + 1}" points="{punkte}"><title>{e(titel)}</title></polyline>')
    s.append("</svg>")
    return "".join(s)


def gruppen_einleitung():
    return ('<p>Verhaltensgruppen sind Teile des Verkehrs mit festem Geschwindigkeitsprofil, deren Menge sich auf ihre eigene Weise mit Tageszeit, '
            'Wochentag, Licht, Regen, Temperatur, Schnee, Ferien und Verkehrsmenge ändert. Geprüft sind sie durch die Vorhersage ungesehener Wochen '
            f'und einen Vergleich mit verschobenem Wetter (<a href="{REPO}/blob/main/docs/verhalten.md">Verfahren und Grenzen</a>). '
            'Forschungsstand: Die Gruppen fließen in keine Kennzahl ein.</p>'
            '<p class="muted">Namen: <strong>A2·3</strong> ist Gruppe 3 (nach Tempo geordnet) in Abschnitt 2. <strong>MS-…</strong> ist eine '
            'Gruppe dieses Standorts, die in mehreren Abschnitten oder Auswertungen wiederkehrt („assoziiert“). <strong>S-…</strong> ist eine Gruppe der '
            'ganzen Stadt (<a href="../verhaltensgruppen.html">Übersicht der Stadtgruppen</a>); „korreliert“ nennt, wie ähnlich das Verhalten '
            'einer Gruppe dem der Stadtgruppe ist. Eine Deutung ersetzt den Namen, sobald sie tragfähig ist.</p>')


def _beziehungen(g, stadt):
    bez = []
    if g.get("ms"):
        bez.append(f'assoziiert mit <a href="#{e(g["ms"])}">{e(g["ms"])}</a>')
    s = stadt.get(g.get("stadt"))
    if s and g.get("korrelation_stadt") is not None:
        bez.append(f'korreliert mit <a href="../verhaltensgruppen.html#{e(s["id"])}">{e(s["id"])}</a> ({dez(100 * g["korrelation_stadt"], 0)}&nbsp;%)')
    return "<br>".join(bez) or "–"


def _spanne(x):
    if x.get("erwartet_anteil") is None:
        return ""
    sp = x.get("erwartet_spanne") or []
    return f'etwa {dez(100 * x["erwartet_anteil"], 1)}&nbsp;%' + (f' (Hälfte der Fundstellen {dez(100 * sp[0], 1)} bis {dez(100 * sp[1], 1)}&nbsp;%)' if len(sp) == 2 else "")


def stadtgruppen_im_abschnitt(a, stadt):
    """Stadtgruppen, die der Abschnitt nicht selbst als Gruppe hat: mit dem Profil der Stadt lokal nachgewiesen, nicht nachweisbar oder nur erwartet."""
    zeilen = []
    for x in a.get("stadtgruppen") or []:
        s = stadt.get(x["stadt"]) or {}
        name = f'<a href="../verhaltensgruppen.html#{e(x["stadt"])}">{e(s.get("anzeige") or x["stadt"])}</a>'
        if s.get("vergleich"):  # Sonde: Profil einer gedeuteten Gruppe anderswo; die Deutung wird nicht uebertragen
            if x["stand"] == "nachgewiesen":
                text = (f'trägt hier: ein Teil des Verkehrs mit diesem Profil, Anteil {dez(100 * x["anteil"], 1)}&nbsp;% (Vorhersage ungesehener Wochen '
                        f'um {dez(1000 * x["gewinn"], 1)} Tausendstel nats je Fahrt besser). Das überträgt nicht die Deutung der Quelle.')
            elif x["stand"] == "nicht_nachweisbar":
                text = "geprüft, trägt hier nicht."
            else:
                continue
            zeilen.append(f"<li>{name}: {text}</li>")
            continue
        if x["stand"] == "nachgewiesen":
            text = (f'mit dem Profil der Stadtgruppe <strong>lokal nachgewiesen</strong>: Anteil {dez(100 * x["anteil"], 1)}&nbsp;% '
                    f'(Vorhersage ungesehener Wochen um {dez(1000 * x["gewinn"], 1)} Tausendstel nats je Fahrt besser).')
        elif x["stand"] == "nicht_nachweisbar":
            text = f'mit dem Profil der Stadtgruppe geprüft, hier nicht nachweisbar. Nach der Stadtebene wäre ein Anteil von {_spanne(x)} zu erwarten.'
        else:
            text = (f'erwartet nach der Stadtebene: Anteil {_spanne(x)}. Der Abschnitt ist zu kurz für eine Prüfung; '
                    'lokale Belege reichen nicht, das ist keine Messung.')
        zeilen.append(f"<li>{name}: {text}</li>")
    if not zeilen:
        return ""
    return '<p class="muted">Stadtgruppen, die dieser Abschnitt nicht als eigene Gruppe hat:</p><ul class="vg-stadt">' + "".join(zeilen) + "</ul>"


def gruppen_teil(m, vg):
    """Reiter Gruppen je Auslesung: Verhaltensgruppen je Abschnitt mit Namen, Beziehungen (MS, S) und den Stadtgruppen, die fehlen."""
    if not vg:
        return ("<p>Für diese Seite liegen keine Verhaltensgruppen vor: Sie werden nur mit numpy gerechnet "
                f'(<a href="{REPO}/blob/main/docs/verhalten.md">Verfahren</a>).</p>')
    eigene = vg_index(vg).get(f'{m["rel"]}/{m["row"]["datei"]}' + ("|gehend" if m.get("gehend") else ""))
    if not eigene:
        return ("<p>Für diese Auslesung gibt es kein Verhaltensmodell: ohne Tempolimit, ohne Wetterdaten oder ohne vollständig aufgezeichnete "
                "Stunden.</p>")
    stadt, namen, merkmale = vg_stadt(vg), vg.get("klassen_namen", {}), vg.get("merkmale", {})
    z = []
    for a in eigene:
        titel = f'Abschnitt {a["nr"]}' if len(eigene) > 1 else GANZER_ZEITRAUM
        z.append(f'<h4>{titel} ({ganz(a.get("tage"))} Tage mit Wetterdaten, {ganz(a.get("fahrzeuge"))} Fahrten)</h4>')
        if not a.get("geprueft"):
            z.append(f'<p>Kein eigenes Modell: {e(a.get("grund"))}.</p>')
        elif a["K"] == 1:
            z.append("<p>Eine Gruppe reicht: Mehrere Gruppen sagen ungesehene Wochen nicht besser voraus. Der Verkehr ändert hier seine Menge, aber "
                     "kaum seine Zusammensetzung.</p>")
        else:
            z.append(f'<p class="muted">Mit {a["K"]} Gruppen werden ungesehene Wochen um {dez(1000 * a["cv_gewinn"][a["K"] - 1], 1)} '
                     'Tausendstel nats je Fahrt besser vorhergesagt als mit einer.</p>')
            z.append('<figure class="histfig">' + vg_profil_svg(a["gruppen"]) + '<figcaption class="muted">Geschwindigkeitsprofile der Gruppen '
                     '(jede Linie zeigt die Verteilung innerhalb ihrer Gruppe).</figcaption></figure>')
            zeilen = []
            for i, g in enumerate(a["gruppen"]):
                vorbehalt = "" if g["belastbar"] else ' <span class="muted">(klein oder instabil)</span>'
                zeilen.append(f'<tr><th scope="row"><span class="vg-marke vg-{i % VG_FARBEN + 1}"></span>{e(g["name"])}</th>'
                              f'<td>{e(vg_art(g, stadt, namen))}{vorbehalt}</td><td class="num">{ganz(int(g["modus_kmh"]))}</td>'
                              f'<td class="num">{dez(100 * g["anteil"], 1)}&nbsp;%</td><td class="num">{dez(g["stabil"], 2) if g["stabil"] is not None else "–"}</td>'
                              f'<td>{_merkmale_kurz(g, merkmale) if g["klasse"] != "haupt" else "Bezug"}</td>'
                              f'<td>{_absolut_kurz(g)}</td>'
                              f'<td>{_beziehungen(g, stadt) if g["klasse"] != "haupt" else "–"}</td></tr>')
            z.append('<div class="tablewrap"><table><caption class="muted">Gruppen dieses Abschnitts. Modus: häufigstes Tempo (2-km/h-Klassen). Stabil: '
                     'Übereinstimmung des Profils zwischen geraden und ungeraden Wochen (1 = gleich). Verhalten: die deutlichsten Unterschiede zur '
                     'Hauptgruppe am selben Ort (Faktor auf die Menge). Absolut: Faktor auf die Menge der Gruppe selbst bei leichtem Regen (0,5 bis 2 mm) und in '
                     'Schulferien, ohne Bezug auf den übrigen Verkehr; in Klammern, wenn er weniger als zwei Standardfehler von 1 abweicht. ' + WETTER_QUELLE + '</caption><thead><tr><th>Gruppe</th><th>Art</th><th class="num">Modus km/h</th>'
                     '<th class="num">Anteil</th><th class="num">Stabil</th><th>Verhalten</th><th>Absolut</th><th>Beziehungen</th></tr></thead><tbody>' +
                     "".join(zeilen) + "</tbody></table></div>")
        for d in a.get("bereichsdeutungen") or []:
            v, b = d["bereich_kmh"]
            z.append(f'<p><strong>Messwerte von {ganz(v)} bis unter {ganz(b)} km/h:</strong> {e(d["deutung"])} ({e(d.get("stufe") or "Hypothese")}{", Kategorie " + e(d["kategorie"]) if d.get("kategorie") else ""}). '
                     f'{e(d.get("kriterien") or "")}</p>')
            if d.get("quelle"):
                z.append(f'<p class="muted">{e(stroeme_text(d["quelle"]))}</p>' if stroeme_text(d["quelle"]) else "")
            if d.get("belege"):
                z.append("<ul>" + "".join(f"<li>{e(x)}</li>" for x in d["belege"]) + "</ul>")
        z.append(stadtgruppen_im_abschnitt(a, stadt))
    return "".join(z)


def standort_gruppen(vg, slug, messungen):
    """MS-Gruppen des Standorts (einmal je Seite): Gruppen, die in mehreren Abschnitten oder Auswertungen wiederkehren."""
    if not vg:
        return ""
    stadt, namen = vg_stadt(vg), vg.get("klassen_namen", {})
    ms = (vg.get("standorte") or {}).get(slug) or []
    z = ["<h3>Gruppen dieses Standorts</h3>"]
    if not ms:
        z.append("<p>Keine Gruppe kehrt an diesem Standort in mehreren Abschnitten oder Auswertungen wieder (gleiche Art, Profil-Kosinus ab 0,9 und "
                 "Korrelation des Verhaltens ab 0,5).</p>")
    else:
        datum = {m["id"]: messung_label(m).split(" · ")[0] for m in messungen}
        zeilen = []
        for x in ms:
            s = stadt.get(x.get("stadt")) or {}
            art = s["anzeige"] if s.get("gefunden") else namen.get(x["klasse"], x["klasse"])
            mitgl = []
            for k in x["mitglieder"]:
                mid, name = k.split("/", 1)
                mitgl.append(e(name) + (f' <span class="muted">({e(datum[mid])})</span>' if len(messungen) > 1 and mid in datum else ""))
            korr = f'{dez(100 * x["korrelation_stadt"], 0)}&nbsp;%' if x.get("korrelation_stadt") is not None else "–"
            zeilen.append(f'<tr id="{e(x["id"])}"><th scope="row">{e(x["id"])}</th><td>{e(art)}</td><td>{", ".join(mitgl)}</td>'
                          f'<td class="num">{dez(x["modus_kmh"], 0)}</td><td class="num">{dez(100 * x["anteil_median"], 1)}&nbsp;%</td><td class="num">{korr}</td></tr>')
        z.append('<div class="tablewrap"><table><caption class="muted">Wiederkehrende Gruppen: Mitglieder aus verschiedenen Abschnitten oder Auswertungen '
                 'mit gleicher Art, ähnlichem Profil (Kosinus ab 0,9) und ähnlichem Verhalten (Korrelation ab 0,5). Korrelation: mit dem Verhalten der '
                 'Stadtgruppe.</caption><thead><tr><th>Gruppe</th><th>Art</th><th>Mitglieder</th><th class="num">Modus km/h</th><th class="num">Anteil (Median)</th>'
                 '<th class="num">Korrelation mit der Stadtgruppe</th></tr></thead><tbody>' + "".join(zeilen) + "</tbody></table></div>")
    z.append('<p class="muted">Die Gruppen der ganzen Stadt, ihre Deutung und das gesicherte Verhalten: '
             '<a href="../verhaltensgruppen.html">Übersicht der Stadtgruppen</a>.</p>')
    return "".join(z)


def _effekte_tabelle(s, merkmale):
    zeilen = []
    for c, v in s["effekte"].items():
        klasse = ' class="vg-gesichert"' if v["gesichert"] else ""
        zeilen.append(f'<tr{klasse}><th scope="row">{e(merkmale.get(c, c))}</th>'
                      f'<td class="num">×{dez(v["faktor"], 2)}</td><td class="num">{dez(v["von"], 2)} bis {dez(v["bis"], 2)}</td>'
                      f'<td class="num">{"×" + dez(v["placebo"], 2) if v["placebo"] is not None else "–"}</td><td>{"gesichert" if v["gesichert"] else "–"}</td></tr>')
    return ('<div class="tablewrap"><table><caption class="muted">Verhalten gegenüber der Hauptgruppe am selben Ort, gemittelt über alle Fundstellen '
            '(Faktor auf die Menge, 95-%-Bereich). Placebo: derselbe Wert mit verschobenem Wetter, Licht und Ferien. Gesichert: deutlich von 1 '
            'verschieden und deutlich stärker als im Placebo.</caption><thead><tr><th>Merkmal</th><th class="num">Faktor</th><th class="num">95-%-Bereich</th>'
            '<th class="num">Placebo</th><th>Urteil</th></tr></thead><tbody>' + "".join(zeilen) + "</tbody></table></div>")


def verhaltensgruppen_seite(vg):
    """Übersicht der Stadtgruppen (verhaltensgruppen.html): Deutung, Belege, gesichertes Verhalten, Fundstellen."""
    u = vg.get("uebersicht") or {}
    merkmale = vg.get("merkmale", {})
    z = [rahmen.anfang(
        "Verhaltensgruppen", "verhaltensgruppen.html", noindex=True, mehr_head='<script src="labor.js"></script>',
        beschreibung="Verhaltensgruppen im Verkehr an den Dialogdisplays in Neuss: Gruppen der Stadt, ihre Deutung und ihr Verhalten.") + f"""<nav class="muted" aria-label="Navigation"><a href="daten.html">← Daten</a></nav>
<p class="kein-labor">Diese Seite ist Forschungsstand und gehört nicht zur Auswertung. <a href="index.html">Zur Startseite</a>.</p>
<div class="labor">
<h1>Verhaltensgruppen der Stadt</h1>
{strassenseite.klapphinweis("Forschungsstand, eigene Berechnung ohne Gewähr", e(HINWEIS) + " Forschungsstand: Die Gruppen fließen in keine Kennzahl ein.")}
<p>Eine Verhaltensgruppe ist ein Teil des Verkehrs mit festem Geschwindigkeitsprofil, dessen Menge sich auf eigene Weise mit Tageszeit, Licht, Wetter,
Ferien und Verkehrsmenge ändert. Je Abschnitt einer Auslesung sucht ein Modell so viele Gruppen, wie ungesehene Wochen besser vorhersagen; in
{ganz(u.get("mit_mehreren_gruppen"))} von {ganz(u.get("mit_modell"))} Abschnitten mit Modell sind es mehr als eine (mit verschobenem Wetter, Licht und
Ferien nur in {ganz(u.get("placebo_mit_mehreren_gruppen"))}). Gruppen gleicher Tempolage aus allen Standorten bilden eine Stadtgruppe; ihr Verhalten
ist der Mittelwert der Unterschiede zur Hauptgruppe am jeweiligen Ort. <a href="{REPO}/blob/main/docs/verhalten.md">Verfahren und Grenzen</a>. {WETTER_QUELLE}</p>
<p class="muted">Namen: S- (Stadt), MS- (Standort), A (Abschnitt). Die Namen der Stadtgruppen stehen im Register und werden nie wiederverwendet:
Buchstabe der Tempolage bei der Aufnahme (R sehr langsam, L langsam, M nahe der Hauptgruppe, F schneller) und laufende Nummer. Eine Deutung hat
eine Stufe (Hypothese, gestützt, tragfähig); ab „tragfähig“ ersetzt sie den Namen.</p>
"""]
    for s in vg.get("stadt", []):
        z.append(f'<section class="vg-stadtgruppe" id="{e(s["id"])}"><h2>{e(s["anzeige"])}</h2>')
        fakten = [("Tempolage", e(s["art"]))]
        if s.get("deutung"):
            fakten.append(("Deutung", f'{e(s["deutung"])} <span class="badge">{e(s.get("stufe") or "Hypothese")}</span>'))
        vq = s.get("verhalten_quelle")
        if s.get("vergleich"):
            fakten.append(("Quelle", "Profil einer Abschnittsgruppe mit fester Deutung, als Sonde in allen Abschnitten geprüft; wo es trägt, wird die "
                           "Deutung nicht übertragen" + (f' (Quelle: {e(vq["schluessel"])}, Abschnitt {vq["nr"]}, Modus {dez(vq["modus_kmh"], 0)}&nbsp;km/h)' if vq else "")))
        if s.get("kriterien"):
            fakten.append(("Kriterien", e(s["kriterien"])))
        if s.get("belege"):
            fakten.append(("Belege", "<ul>" + "".join(f"<li>{e(b)}</li>" for b in s["belege"]) + "</ul>"))
        fakten.append(("Fundstellen", f'{ganz(s["gruppen"])} Gruppen in {ganz(s["abschnitte"])} Abschnitten an {ganz(len(s["standorte"]))} Standorten'
                       + (f'; im Placebo {ganz(s["placebo_gruppen"])} Gruppen' if s.get("placebo_gruppen") is not None else "")))
        if s.get("modus_median_kmh") is not None:
            sp = s.get("anteil_spanne") or [None, None]
            fakten.append(("Typisch", f'Modus {dez(s["modus_median_kmh"], 0)}&nbsp;km/h, Anteil {dez(100 * s["anteil_median"], 1)}&nbsp;% '
                           f'(Hälfte der Fundstellen {dez(100 * sp[0], 1)} bis {dez(100 * sp[1], 1)}&nbsp;%)'))
        if s.get("vorlagen_geprueft"):
            fakten.append(("Mit Stadtprofil geprüft", f'in {ganz(s["vorlagen_geprueft"])} Abschnitten ohne eigene Gruppe dieser Art, '
                           f'lokal nachgewiesen in {ganz(s["vorlagen_nachgewiesen"])}'))
        z.append('<dl class="facts">' + "".join(f"<dt>{e(k)}</dt><dd>{v}</dd>" for k, v in fakten) + "</dl>")
        if not s.get("gefunden"):
            z.append("<p>Stadtweit nicht als eigene Gruppe gesichert: an weniger als 3 Standorten gefunden oder ohne gesichertes Verhalten.</p>")
        if vq:
            z.append('<p class="muted">Verhalten an der Quelle (gegen die Hauptgruppe der anderen Richtung, gleiche Stunden):</p>'
                     + _effekte_tabelle({"effekte": {c: dict(v, placebo=None, gesichert=v["von"] > 1 or v["bis"] < 1) for c, v in vq["effekte"].items()}},
                                        merkmale))
        if s.get("effekte"):
            if s.get("vergleich"):
                z.append(f'<p class="muted">Verhalten an den Fundstellen (ohne Placebo-Durchgang; Korrelation mit der Quelle: '
                         f'{dez(100 * s["korrelation_quelle"], 0) + "&nbsp;%" if s.get("korrelation_quelle") is not None else "–"}):</p>')
            z.append(_effekte_tabelle(s, merkmale))
        if s["standorte"]:
            z.append("<p>Standorte: " + ", ".join(f'<a href="standorte/{e(x["seite"])}.html">{e(x["name"])}</a>' for x in s["standorte"]) + ".</p>")
        z.append("</section>")
    z.append("</div>\n" + rahmen.ende(verweise=(("Verhaltensgruppen", f"{REPO}/blob/main/docs/verhalten.md"),)))
    return "".join(z)


def verhaltensgruppen_kurz(vg):
    """Kurzfassung der Stadtgruppen für die Übersichtsseite (index.html)."""
    return [{"id": s["id"], "anzeige": s["anzeige"], "stufe": s.get("stufe"), "standorte": len(s["standorte"]), "gefunden": s["gefunden"]}
            for s in (vg or {}).get("stadt", [])]


def messung_id(rel, datei):
    """Kennung einer Auslesung (DSD-Datei) auf der Standortseite und in den Daten: 'a-<ordner>-<datei>'. Die eigene Auswertung dazu heisst
    'e-...', die erste staedtische Auswertung 's-...' (einsaetze.py)."""
    return "a-" + standort_slug(f"{rel}-{os.path.splitext(datei)[0]}")


def fahrtrichtungen(meta_messung, rel):
    fr = []
    for v in (meta_messung or {}).get("verwaltung", []):
        if v.get("fahrtrichtung") and v["fahrtrichtung"] not in fr:
            fr.append(v["fahrtrichtung"])
    m = re.search(r"\bFR\.?\s+([^/]+)", rel)
    if m and not fr:
        fr.append(m.group(1).strip())
    return fr


def messung_label(m):
    bz = (m["row"].get("bereinigt") or {}).get("messzeitraum") or m["row"].get("messzeitraum") or {}
    zeit = f'{iso_de((bz.get("start") or "")[:10])} bis {iso_de((bz.get("ende") or "")[:10])}' if bz else "ohne Zeitraum"
    fr = fahrtrichtungen(m["meta_messung"], m["rel"])
    return f'{zeit} · {bereinige(m["rel"])} · {m["row"]["datei"]}' + (f' · FR {", ".join(fr)}' if fr else "")


def standortgruppen(auswertung, metadaten):
    """Auslesungen je Standort: gleiche Straße (geschätzte Lage) und sich überlappende Lagekreise; Ordner ohne Lage bleiben für sich.

    Gibt [(slug, Name, [Ordner])] zurück, nach Name geordnet; die Slugs sind eindeutig."""
    ordner = list(collections.OrderedDict((r["standort"], None) for r in auswertung["standorte"]))
    st = {rel: ((metadaten.get("standorte") or {}).get(rel) or {}).get("standort") for rel in ordner}
    eltern = {rel: rel for rel in ordner}

    def wurzel_(x):
        while eltern[x] != x:
            eltern[x] = eltern[eltern[x]]
            x = eltern[x]
        return x
    for i, a in enumerate(ordner):
        for b in ordner[i + 1:]:
            sa, sb = st[a], st[b]
            if not sa or not sb or not sa.get("strasse") or standorte.schluessel(sa["strasse"]) != standorte.schluessel(sb.get("strasse") or ""):
                continue
            if math.hypot(sa["utm32_ost"] - sb["utm32_ost"], sa["utm32_nord"] - sb["utm32_nord"]) <= sa["unsicherheit_m"] + sb["unsicherheit_m"]:
                eltern[wurzel_(a)] = wurzel_(b)
    gruppen_ = collections.OrderedDict()
    for rel in ordner:
        gruppen_.setdefault(wurzel_(rel), []).append(rel)
    erg, vergeben = [], collections.Counter()
    for rels in gruppen_.values():
        s = st[rels[0]]
        name = s["strasse"] if s and s.get("strasse") else bereinige(rels[0])
        if len(rels) == 1 and not (s and s.get("strasse")):
            name = bereinige(rels[0])
        erg.append([name, rels])
    erg.sort(key=lambda x: (standorte.schluessel(x[0]), x[1]))
    gleiche = collections.defaultdict(list)  # gleiche Straße, aber getrennte Lagen
    for name, rels in erg:
        gleiche[standort_slug(name)].append(st[rels[0]])
    out = []
    for name, rels in erg:
        slug = standort_slug(name)
        n = vergeben[slug]
        vergeben[slug] += 1
        if len(gleiche[slug]) > 1:
            namen = [stellen_name(s, [x for x in gleiche[slug] if x is not s]) or f"{i}. Stelle" for i, s in enumerate(gleiche[slug], 1)]
            name = f"{name} ({namen[n] if namen.count(namen[n]) == 1 else str(n + 1) + '. Stelle'})"
        out.append((f"{slug}-{n + 1}" if n else slug, name, rels))
    return out


def stellen_name(s, andere):
    """Kurze Ortsangabe, die eine Messstelle von den anderen derselben Straße unterscheidet: aus der Beschreibung der Lage, sonst die Himmelsrichtung."""
    b = (s or {}).get("beschreibung") or ""
    for muster, text in ((r"an der Kreuzung mit (.+)", "nahe {}"), (r"Hausnummer (.+) im Verzeichnis", "Höhe Nr. {}"), (r"(zwischen .+)", "{}")):
        m = re.fullmatch(muster, b)
        if m:
            return text.format(m.group(1))
    andere = [x for x in andere if x]
    if not s or not andere:
        return None
    ost, nord = (s[k] - sum(x[k] for x in andere) / len(andere) for k in ("utm32_ost", "utm32_nord"))
    return (("östliche" if ost > 0 else "westliche") if abs(ost) >= abs(nord) else "nördliche" if nord > 0 else "südliche") + " Stelle"


def allgemein_teil(name, messungen, verz, ordner=None):
    """Fakten über den Standort (Lage, Straße, Tempolimit, Auswertungen, Auslesungen, Quellen). ordner: nur dessen Lage zeigen, die Tabellen
    nennen immer alle Messungen der Straße."""
    z = []
    rels = list(collections.OrderedDict((m["rel"], None) for m in messungen))
    limits = collections.OrderedDict()
    for m in messungen:
        lim = m["row"].get("tempolimit_kmh")
        if lim:
            limits.setdefault(lim, []).append(m)
    fakten = [("Straße", e(name)), ("Ordner in der Lieferung der Stadt", "<br>".join(f'<a href="{REPO}/tree/main/{quote_pfad(r)}">{e(r)}</a>' for r in rels))]
    if limits:
        fakten.append(("Tempolimit", "<br>".join(
            f'{l}&nbsp;km/h' + (f' ({e(", ".join(messung_label(m).split(" · ")[0] for m in ms))})' if len(limits) > 1 else "") for l, ms in limits.items())))
    bez = collections.OrderedDict()
    for m in messungen:
        for v in (m["meta_messung"] or {}).get("verwaltung", []):
            bez.setdefault(v.get("bezeichnung"), None)
    if bez:
        fakten.append(("Bezeichnung der Verwaltung", "<br>".join(e(b) for b in bez)))
    fr = []
    for m in messungen:
        for f in fahrtrichtungen(m["meta_messung"], m["rel"]):
            if f not in fr:
                fr.append(f)
    if fr:
        fakten.append(("Fahrtrichtungen", e(", ".join(fr))))
    z.append('<dl class="facts">' + "".join(f"<dt>{e(k)}</dt><dd>{v}</dd>" for k, v in fakten) + "</dl>")
    # Lage je Ordner (gleiche Lage nur einmal); mit mehreren Ordnern zeigt seite.js nur die Lage der gewählten Auswertung oder Auslesung
    bloecke = {}
    for rel in rels:
        st = ((messungen[0]["metadaten"] or {}).get("standorte") or {}).get(rel, {}).get("standort")
        if not st:
            continue
        k = (st["utm32_ost"], st["utm32_nord"], st["unsicherheit_m"])
        bloecke.setdefault(k, {"rels": [], "st": st})["rels"].append(rel)
    for b in bloecke.values():
        if ordner and ordner not in b["rels"]:
            continue
        beginne = [m["einsatz_daten"].get("von_zeit") or m["einsatz_daten"]["von"] for m in messungen
                   if m["rel"] in b["rels"] and m.get("einsatz_daten")]
        inhalt = standort_abschnitt(b["st"], verz, b["rels"][0], min(beginne) if beginne else None,
                                    any(richtung_gehend(m) for m in messungen if m["rel"] in b["rels"]))
        if len(rels) > 1:
            inhalt = f'<p class="muted">Ordner {e(", ".join(b["rels"]))}:</p>' + inhalt
        z.append(inhalt)
    z.append(auswertungen_tabellen(messungen))
    zeilen = []
    for m in messungen:
        r = m["row"]
        a = (r.get("abschnitte") or {}).get("liste") or []
        fr_m = fahrtrichtungen(m["meta_messung"], m["rel"])
        zeilen.append(f'<tr><td><a href="#{e(m["id"])}" data-messung-link="{e(m["id"])}">{e(messung_label(m).split(" · ")[0])}</a></td>'
                      f'<td>{e(m["rel"])}<br><span class="muted">{e(r["datei"])}</span></td><td>{e(", ".join(fr_m)) or "–"}</td>'
                      f'<td class="num">{ganz(r.get("tempolimit_kmh"))}</td><td class="num">{ganz(r.get("anzahl_fahrzeuge"))}</td>'
                      f'<td class="num">{len(a) or 1}</td></tr>')
    z.append('<h3>Auslesungen (DSD-Dateien)</h3><div class="tablewrap"><table><thead><tr><th>Zeitraum (nutzbare Zeit)</th><th>Ordner und Datei</th>'
             '<th>Fahrtrichtung</th><th class="num">Limit km/h</th><th class="num">Fahrzeuge</th><th class="num">Abschnitte</th></tr></thead><tbody>' +
             "".join(zeilen) + "</tbody></table></div>")
    links = []
    for rel in rels:
        links.append(f'<a href="{REPO}/blob/main/{quote_pfad(rel)}/metadaten.yaml">metadaten.yaml ({e(bereinige(rel))})</a>')
    for m in messungen:
        basis = os.path.splitext(m["row"]["datei"])[0]
        links.append(f'<a href="../{quote_pfad(m["rel"])}/{urllib.parse.quote(basis)}.yaml">Auslesung {e(m["row"]["datei"])} (YAML)</a>')
    z.append('<h3>Daten und Quellen</h3><ul class="links">' + "".join(f"<li>{x}</li>" for x in links) + "</ul>")
    return "".join(z)


# ------------------------------------------------------------------ Auswertungen (einsaetze.py, docs/auswertungen.md)

EINSATZ_STATUS = {  # eigene Auswertungen
    "identisch": "eigene Auswertung = Auslesung",
    "abgeleitet": "mit Daten aus anderen Auslesungen desselben Geräts (abgeleitet, nicht bestätigt)",
    "unsicher": "Grenzen zu anderen Standorten desselben Geräts unsicher (abgeleitet, nicht bestätigt)",
    "bestaetigt": "aus mehreren Auslesungen zusammengesetzt; Grenzen von der Verwaltung bestätigt",
    "gekuerzt": "ohne Daten der Auslesung, die zu einem anderen Standort oder zu keinem gehören (abgeleitet, nicht bestätigt)",
    "ergaenzt": "mit rekonstruierter Geräteuhr (abgeleitet, nicht bestätigt)",
}
STADT_QUELLE = {  # staedtische Auswertungen: woher der Zeitraum stammt
    "mitteilung": "Zeitraum laut Mitteilung der Verwaltung",
    "pdf": "Zeitraum von der Verwaltung so angegeben (Auswertung der Verwaltung, nicht veröffentlicht)",
    "nicht_angegeben": "Zeitraum nicht angegeben: ganze Auslesung",
}
ZUORDNUNG_TEXT = {"umhaengen": "Umhängen", "bewegung": "Umhängen (Bewegung erkannt)", "ereignis": "Ereignis", "unerklaert": "unerklärt",
                  "verwaltung": "Angabe der Verwaltung"}
GRENZE_TEXT = {"datenbeginn": "Beginn der Daten (Montage davor, Zeitpunkt unbekannt)", "datenende": "Ende der Daten",
               "ortswechsel_ohne_bewegung": "Ortswechsel an einem Bruch, ohne erkennbare Transportlücke",
               "messungswechsel_am_bruch": "Wechsel der Auslesung am selben Standort an einem Bruch (Auslesen, Umstellen)",
               "dateigrenze_ungeprueft": "Dateigrenze, ungeprüft (die Daten erlauben keine Bruchsuche, etwa weil das Gerät tagsüber nichts "
                                         "aufzeichnete; die Grenze folgt der Datei der Verwaltung)"}
BEWEGUNG_STUFE_TEXT = {"umhaengen": "Umhängen (Transportlücke)", "aktionstag": "Umhängen am Aktionstag", "inbetriebnahme": "Inbetriebnahme nach Pause",
                       "inbetriebnahme_ungeprueft": "Inbetriebnahme nach Pause (ohne Vergleich)"}


def zeit_de(s):
    """'2025-10-26T10:20:00' -> '26.10.2025 10:20'"""
    m = re.match(r"(\d{4})-(\d{2})-(\d{2})[T ](\d{2}):(\d{2})", s or "")
    return f"{m.group(3)}.{m.group(2)}.{m.group(1)} {m.group(4)}:{m.group(5)}" if m else iso_de(s)


def grenze_text(g):
    """Beginn, Ende oder Grenze eines Einsatz-Abschnitts (einsaetze.py) als Text."""
    if not g:
        return "–"
    if g["art"] == "bewegung":
        b = g.get("bewegung") or {}
        if not b:
            return "Bewegung"
        zeit = (f'{zeit_de(b["von"])}–{b["bis"][11:16]}' if b["von"][:10] == b["bis"][:10] else f'{zeit_de(b["von"])} bis {zeit_de(b["bis"])}')
        z = f', Änderung z = {dez(b["z"], 1)}' if b.get("z") is not None else ""
        tp = f', Wechsel im Tagesverlauf um {b["tagesprobe"][11:16]}' if b.get("tagesprobe") else ""
        return f'{BEWEGUNG_STUFE_TEXT.get(b["stufe"], b["stufe"])} {zeit}{z}{tp}' + (f' ({g["text"]})' if g.get("text") else "")
    if g["art"] == "bruch":
        zu = g.get("zuordnung") or {}
        erkl = f' ({ZUORDNUNG_TEXT.get(zu["art"], zu["art"])}{": " + zu["text"] if zu.get("text") else ""})' if zu else ""
        return f'Bruch am {iso_de(g.get("datum"))}{erkl}'
    text = GRENZE_TEXT.get(g["art"], g["art"])
    if not g.get("datum"):
        return text
    weg = g.get("ausgenommen") or []
    return f'{text} am {iso_de(g["datum"])}' + (f'; {" und ".join(iso_de(d) for d in weg)} ausgenommen' if weg else "")
STUFE_TEXT = {"belegt": "belegt", "moeglich": "möglich", "plausibel": "plausibel", "bestaetigt": "von der Verwaltung bestätigt", "offen": "offen"}


def einsaetze_laden(pfad):
    """(einsaetze.json, Zellen je Einsatz) oder (None, {}) ohne Datei."""
    if not pfad or not os.path.exists(pfad):
        return None, {}
    with open(pfad, encoding="utf-8") as fh:
        ein = einhaltung.streiche_auswertungen(json.load(fh))
    zellen = {}
    zp = os.path.join(os.path.dirname(pfad), "einsaetze-zellen.json")
    if os.path.exists(zp):
        with open(zp, encoding="utf-8") as fh:
            zellen = json.load(fh)
    return ein, zellen


def einsatz_eintrag(e, host, zellen):
    """Eintrag wie messung_eintrag fuer eine eigene Auswertung, die nicht mit ihrer Auslesung zusammenfaellt (Zeile aus ihren Kennzahlen)."""
    k = e.get("kennzahlen") or {}
    block = {key: v for key, v in (k.get("bereinigt") or {}).items() if key != "beschreibung"}
    if k.get("einhaltung_erst_ab_kmh"):
        block["einhaltung_erst_ab_kmh"] = k["einhaltung_erst_ab_kmh"]
    row = dict(block, standort=host["rel"], datei=host["row"]["datei"], tempolimit_kmh=e["limit"], bereinigt=k.get("bereinigt") or {},
               teilzeitraeume=k.get("teilzeitraeume") or {}, rauschen=k.get("rauschen"), abschnitte=k.get("abschnitte") or {},
               nacht_ereignisse=k.get("nacht_ereignisse"), verhalten=k.get("verhalten"))
    return {"id": e["id"], "rel": host["rel"], "row": row, "meta_messung": host["meta_messung"], "metadaten": host["metadaten"], "uhr_abschnitte": [],
            "zellen": zellen.get(e["id"]), "einsatz": e}


def einsatz_label(m):
    e = m["einsatz"]
    richtung = f' · FR {e["fahrtrichtung"]}' if e.get("fahrtrichtung") else ""
    return f'{iso_de(e["von"])} bis {iso_de(e["bis"])}{richtung} · eigene Auswertung: {EINSATZ_STATUS[e["status"]]}'


def _messung_link(mid, index, text=None):
    """Verweis auf einen Eintrag (Auslesung a-, eigene Auswertung e-, staedtische s-) auf seiner Standortseite."""
    i = index.get(mid) or {}
    anker = i.get("ziel") or mid
    ziel = f'{i["slug"]}.html#{anker}' if i.get("slug") else f'#{anker}'
    return f'<a href="{e(ziel)}">{e(text or (i.get("name", "") + ", " + i.get("datei", "")))}</a>'


def einsatz_teil(m, index):
    """Reiter Daten (id "daten") fuer eine eigene Auswertung: Beginn und Ende, Abschnitte mit ihren Grenzen, Herkunft der Daten, Belege."""
    ein = m["einsatz"]
    host = index.get(ein["messung"]) or {}
    badge = "ok" if ein["status"] == "bestaetigt" else "bad" if ein["status"] == "unsicher" else "mid"
    z = [f'<p><span class="badge {badge}">{e(EINSATZ_STATUS[ein["status"]])}</span></p>',
         '<p>Eine <strong>eigene Auswertung</strong> umfasst den Zeitraum, in dem das Gerät nach unserer Zuordnung an diesem Standort in diese '
         'Fahrtrichtung gemessen hat. Grundlage sind alle Auslesungen des Geräts zusammen: Umhängen zeigt sich als Lücke in den Daten, nach der '
         'sich der Verkehr deutlich ändert (Transportlücke), oder als Inbetriebnahme nach einer längeren Pause. Zwischen zwei solchen Bewegungen '
         'hing das Gerät an einem Ort; diese Zeiträume sind den Standorten zugeordnet (Ordner und Dateien, Mitteilungen der Verwaltung, '
         'Tempolimit, Ähnlichkeit). Die Zuordnung ist nicht von der Verwaltung bestätigt, wenn das nicht ausdrücklich dasteht. Den Zeitraum, '
         'den die Verwaltung angibt, zeigt die Auswahl über den Abschnitten unter „Städtische Auswertungen“, die Dateien selbst unter „Auslesungen“.</p>']
    fakten = [("Zeitraum der eigenen Auswertung", f'{zeit_de(ein["von_zeit"])} bis {zeit_de(ein["bis_zeit"])}'),
              ("Beginn", e(grenze_text(ein["beginn"]))), ("Ende", e(grenze_text(ein["ende"]))),
              ("Zugrunde liegende Auslesung", _messung_link(ein["messung"], index)),
              ("Gerät", e(ein["geraet"]) or "–"), ("Fahrtrichtung", e(ein["fahrtrichtung"]) or "–")]
    if ein.get("rekonstruiert"):
        fakten.append(("Rekonstruierte Geräteuhr", f'{dez(ein["rekonstruiert"], 0)} Fahrzeuge aus Abschnitten mit zurückgesetzter Uhr, deren Lage '
                                                   'wir aus Ankern bestimmt haben (Montage, Auslesen, Zeitumstellung; docs/auswertungen.md)'))
    if ein["ausgenommene_tage"]:
        fakten.append(("Ausgenommen (Wechsel ohne Transportlücke)", e(", ".join(iso_de(d) for d in ein["ausgenommene_tage"]))))
    if ein.get("stadt"):
        fakten.append(("Städtische Auswertung derselben Auslesung", "<br>".join(_messung_link(s, index, STADT_TITEL.get(s)) for s in ein["stadt"])))
    rk = (ein.get("gehend") or {}).get("kennzahlen")
    if rk:
        fakten.append(("Richtung gehend (Gegenverkehr)", f'{ganz((rk.get("bereinigt") or {}).get("anzahl_fahrzeuge"))} Fahrzeuge, getrennt ausgewertet '
                                                   '(Abschnitt „Gegenverkehr“)'))
    z.append('<dl class="facts">' + "".join(f"<dt>{e(k)}</dt><dd>{v}</dd>" for k, v in fakten) + "</dl>")
    zeilen = []
    for a in ein["abschnitte"]:
        quellen = "; ".join(f'{_messung_link(t["messung"], index)} ({dez(t["fahrzeuge"], 0)} Fahrzeuge'
                            + (f', davon {dez(t["rekonstruiert"], 0)} mit rekonstruierter Uhr' if t["rekonstruiert"] else "") + ')'
                            for t in ein["teile"] if t["abschnitt"] == a["nr"])
        sicher = "–" if a.get("abstand") is None else ("sicher" if a["sicher"] else "unsicher") + f' (Abstand {dez(a["abstand"], 1)})'
        zeilen.append(f'<tr><td class="num">{a["nr"]}</td><td>{zeit_de(a["von"])} bis {zeit_de(a["bis"])}</td><td>{e(grenze_text(a["grenze_davor"]))}</td>'
                      f'<td>{quellen}</td><td>{e(sicher)}</td><td>{e("; ".join(a.get("belege") or [])) or "–"}</td></tr>')
    z.append('<h4>Abschnitte der eigenen Auswertung</h4><div class="tablewrap"><table><thead><tr><th class="num">Nr.</th><th>Zeitraum</th><th>Grenze davor</th>'
             '<th>Daten aus Auslesung</th><th>Zuordnung</th><th>Belege</th></tr></thead><tbody>' + "".join(zeilen) + "</tbody></table></div>"
             '<p class="muted">Zuordnung: Abstand der besten Gesamtzuordnung aller Abschnitte des Geräts zur besten, in der dieser Abschnitt woanders '
             'hingehört (sicher ab 1,5 Punkten). Belege: Anteil der Tage in der Auslesung, Anteil im Zeitraum der Mitteilung, '
             f'Tempolimit. Verfahren: <a href="{REPO}/blob/main/docs/auswertungen.md">Auswertungen</a>.</p>')
    if ein.get("nicht_beruecksichtigt"):
        z.append('<h4>Nicht berücksichtigt</h4><p>Diese Daten der Auslesung gehören zu keinem bekannten Standort (das Gerät hing nach unserer '
                 'Zuordnung an einem anderen Ort). Sie gehen in keine eigene Auswertung ein.</p><ul>' +
                 "".join(f'<li>{zeit_de(x["von"])} bis {zeit_de(x["bis"])}: {dez(x["fahrzeuge"], 0)} Fahrzeuge</li>'
                         for x in ein["nicht_beruecksichtigt"]) + "</ul>")
    if host:
        z.append(f'<p class="muted">Kennzahlen und Auswahl in den anderen Abschnitten gelten für die eigene Auswertung. Die Angaben der Verwaltung '
                 f'gehören zur Auslesung {_messung_link(ein["messung"], index, host.get("datei"))}; den Vergleich mit ihnen zeigt die städtische '
                 'Auswertung.</p>')
    return "".join(z)


def messung_hinweis(m, index):
    """Hinweis an einer Auslesung, deren Daten zum Teil zu einer anderen eigenen Auswertung oder zu keiner gehoeren, oder die keine hat."""
    ohne = m.get("ohne_einsatz")
    if ohne:
        links = []
        for eid in ohne.get("daten_in") or []:
            ziel = next((x for x in index.values() if x.get("einsatz") == eid), None)
            links.append(f'<a href="{e(ziel["slug"])}.html#{e(eid)}">{e(ziel["name"])}</a>' if ziel else e(eid))
        return strassenseite.klapphinweis("Keine eigene Auswertung", (f'Die Daten dieser Auslesung gehören nach unserer Zuordnung zur eigenen Auswertung {", ".join(links)} (abgeleitet, nicht bestätigt).'
                 if links else e(ohne["grund"][0].upper() + ohne["grund"][1:]) + "."))
    ein = m.get("einsatz_info")
    if not ein or not (ein["abgegeben"] or ein.get("nicht_beruecksichtigt")):
        return ""
    teile = []
    for a in ein["abgegeben"]:
        ziel = next((x for x in index.values() if x.get("einsatz") == a["an"]), None)
        link = f'<a href="{e(ziel["slug"])}.html#{e(a["an"])}">{e(ziel["name"])}</a>' if ziel else e(a["an"])
        teile.append(f'{zeit_de(a["von"])} bis {zeit_de(a["bis"])} gehören zur eigenen Auswertung {link}' + ("" if a.get("sicher", True) else " (unsicher)"))
    for a in ein.get("nicht_beruecksichtigt") or []:
        teile.append(f'{zeit_de(a["von"])} bis {zeit_de(a["bis"])} gehören zu keinem bekannten Standort')
    return strassenseite.klapphinweis("Enthält Daten eines anderen Standorts", 'Nach unserer Zuordnung (abgeleitet, nicht bestätigt): ' + "; ".join(teile) + '. Die Kennzahlen dieser Ansicht gelten für die ganze Auslesung; die Auswertung nach '
            'unserer Zuordnung zeigt die eigene Auswertung.')


def bruch_zuordnung(mid, brueche):
    """Zuordnung der Brueche einer Auslesung (einsaetze.py) als kurze Liste."""
    liste = [b for b in brueche if b["messung"] == mid]
    if not liste:
        return ""
    z = []
    for b in liste:
        zu = b["zuordnung"]
        text = f'{ZUORDNUNG_TEXT.get(zu["art"], zu["art"])}, {STUFE_TEXT.get(zu["stufe"], zu["stufe"])}' + (f': {zu["text"]}' if zu["text"] else "")
        z.append(f'<li>Bruch am {iso_de(b["datum"])}: {e(text)}</li>')
    return ('<h4>Erklärung der Brüche</h4><ul>' + "".join(z) + f'</ul><p class="muted">Alle Brüche mit Belegen: <a href="../brueche.html">Übersicht der '
            'Brüche</a>.</p>')


def brueche_seite(ein, index):
    """Seite brueche.html: alle Brueche mit Zuordnung und Belegen, unerklaerte zuerst."""
    reihen = {"unerklaert": 0, "bewegung": 1, "umhaengen": 1, "ereignis": 2, "verwaltung": 3}
    liste = sorted(ein.get("brueche", []), key=lambda b: (reihen.get(b["zuordnung"]["art"], 9), b["datum"]))
    zeilen = []
    for b in liste:
        zu = b["zuordnung"]
        bew = zu.get("bewegung")
        beleg = (f'Änderung z = {dez(bew["z"], 1)}' if bew.get("z") is not None else "ohne Vergleich") + (
            f', Wechsel im Tagesverlauf um {bew["tagesprobe"][11:16]}' if bew.get("tagesprobe") else "") + (
            f', Fahrzeuge je Stunde {bew["fz_h"][0]} → {bew["fz_h"][1]}' if bew.get("fz_h") else "") if bew else "–"
        ev = "; ".join(x["name"] for x in b["ereignisse"]) or "–"
        zeilen.append(f'<tr><td>{_messung_link(b["messung"], index, b["name"] + ", " + b["datei"])}</td><td>{iso_de(b["datum"])}</td>'
                      f'<td>{e(ZUORDNUNG_TEXT.get(zu["art"], zu["art"]))}</td><td>{e(STUFE_TEXT.get(zu["stufe"], zu["stufe"]))}</td>'
                      f'<td>{e(zu["text"]) or "–"}</td><td>{e(beleg)}</td><td>{e(ev)}</td><td class="num">{len(b["gleicher_tag"])}</td></tr>')
    z = ein.get("zaehlung", {})
    return rahmen.anfang(
        "Brüche in den Auslesungen", "brueche.html",
        beschreibung="Tage, an denen sich die Messdaten eines Dialogdisplays in Neuss dauerhaft ändern, mit Zuordnung und Belegen.") + f"""<nav class="muted" aria-label="Navigation"><a href="daten.html">← Daten</a></nav>
<h1>Brüche in den Auslesungen und ihre Erklärung</h1>
{strassenseite.klapphinweis("Eigene Berechnung ohne Gewähr", e(HINWEIS))}
<p>Ein Bruch ist der Tag, an dem sich die Daten einer Auslesung dauerhaft ändern. Jeder Bruch wird, soweit möglich, erklärt: durch eine Angabe der
Verwaltung, durch eine Bewegung des Geräts kurz davor (Transportlücke mit anderem Verkehr danach, oder Inbetriebnahme nach einer Pause; die
Bruchsuche braucht auf jeder Seite eine Woche und lässt Ferien aus, darum liegt der Bruch oft einige Tage nach dem Umhängen) oder durch ein
Ereignis (erster Schultag nach den Ferien, länger dauernde Ereignisse). Unerklärte Brüche stehen oben; sie sind Fragen an die Verwaltung. Verfahren und Schwellen:
<a href="{REPO}/blob/main/docs/auswertungen.md">Auswertungen</a>. Daten: <a href="daten/brueche.csv">brueche.csv</a>. „Gleicher Tag“: Zahl der anderen Auslesungen mit einem Bruch ±1 Tag (Hinweis auf eine Umhängaktion).</p>
<p>{len(liste)} Brüche: {e(", ".join(f"{ZUORDNUNG_TEXT.get(k.split('/')[0], k)} ({STUFE_TEXT.get(k.split('/')[1], k.split('/')[1])}) {v}" for k, v in sorted(z.items())))}.</p>
<div class="tablewrap"><table><thead><tr><th>Auslesung</th><th>Bruch</th><th>Zuordnung</th><th>Stufe</th><th>Erklärung</th><th>Belege (Bewegung)</th>
<th>Ereignisse in der Nähe</th><th class="num">gleicher Tag</th></tr></thead><tbody>{"".join(zeilen)}</tbody></table></div>
""" + rahmen.ende()


def einsaetze_uebersicht(ein, auswertung, uebersicht, slug_von):
    """Eine Zeile je eigener Auswertung fuer die Ansicht „Eigene Auswertungen“ der Übersicht (eigen-uebersicht.json)."""
    zeilen = {messung_id(r["standort"], r["datei"]): r for r in auswertung["standorte"]}
    defekt = ein.get("defekt") or {}
    out = []
    for x in ein.get("einsaetze", []):
        r = zeilen.get(x["messung"])
        if not r:
            continue
        u = uebersicht.get(f'{r["standort"]}/{r["datei"]}') or {}
        k = x.get("kennzahlen")
        metriken = _metriken(k["bereinigt"], k.get("teilzeitraeume")) if k else _metriken(r.get("bereinigt") or r, r.get("teilzeitraeume"), r)
        ziel = x["id"] if x["status"] != "identisch" or x["messung"] in defekt else x["messung"]
        tage = ((datetime.date.fromisoformat(x["bis"]) - datetime.date.fromisoformat(x["von"])).days + 1) if x["von"] and x["bis"] else None
        out.append({"standort": r["standort"], "ort": u.get("standort"), "seite": f'standorte/{slug_von.get(r["standort"])}.html#{ziel}',
                    "verwaltung": " / ".join(u.get("verwaltung") or []), "datei": r["datei"], "limit": x["limit"], "von": x["von"], "bis": x["bis"],
                    "tage": tage, "status": x["status"], "teile": len([t for t in x["teile"] if t["von"]]), "verdeckt": bool(u.get("verdeckt")),
                    "limitwechsel": u.get("limitwechsel"), "verkehrsfluss": u.get("verkehrsfluss"), "ohne_wertung": bool(u.get("ohne_wertung")),
                    "metriken": metriken})
    return out


STADT_TITEL = {}  # ID der staedtischen Auswertung -> kurzer Titel fuer Verweise (bauen fuellt)


def stadt_label_text(s):
    """Kurzer Titel einer staedtischen Auswertung: Zeitraum der Verwaltung (oder der Daten) und Herkunft."""
    if s.get("zeitraum"):
        zeit = f'{iso_de(s["zeitraum"][0])} bis {iso_de(s["zeitraum"][1])}'
    else:
        zeit = f'{iso_de(s.get("von"))} bis {iso_de(s.get("bis"))}' if s.get("von") else "ohne Daten"
    richtung = f' · FR {s["fahrtrichtung"]}' if s.get("fahrtrichtung") else ""
    return f'{zeit}{richtung} · städtische Auswertung: {STADT_QUELLE[s["quelle"]]}'


def eintrag_label(m, eigen=False):
    """Titel eines Eintrags der Standortseite (Auswahl und Ueberschrift ohne JavaScript)."""
    if m.get("stadt"):
        return stadt_label_text(m["stadt"])
    if m.get("einsatz"):
        return einsatz_label(m)
    text = messung_label(m)
    return text.replace(" · ", " · eigene Auswertung = Auslesung: ", 1) if eigen else text


def ist_eigene(m):
    """Eintrag einer eigenen Auswertung: aus mehreren Auslesungen (einsatz) oder gleich einer Auslesung."""
    return bool(m.get("einsatz") or (m.get("einsatz_daten") and not m.get("einsatz_eintrag")))


def eintrag_titel(m):
    """Titel eines Eintrags für Besucher: bei eigenen Auswertungen nur Zeitraum und Richtung, sonst wie eintrag_label."""
    if not ist_eigene(m):
        return eintrag_label(m)
    ein = m.get("einsatz") or m["einsatz_daten"]
    zeit = f'{iso_de(ein["von"])} bis {iso_de(ein["bis"])}'
    return zeit + (f' · Richtung {strassenseite.richtung_text(ein["fahrtrichtung"])}' if ein.get("fahrtrichtung") else "")


def stadt_eintrag(s, host, zellen):
    """Eintrag wie messung_eintrag fuer eine staedtische Auswertung (Zeile aus ihren Kennzahlen; einsaetze.py). host: ihre erste Auslesung."""
    k = s.get("kennzahlen") or {}
    block = {key: v for key, v in (k.get("bereinigt") or {}).items() if key != "beschreibung"}
    if k.get("einhaltung_erst_ab_kmh"):
        block["einhaltung_erst_ab_kmh"] = k["einhaltung_erst_ab_kmh"]
    row = dict(block, standort=host["rel"], datei=host["row"]["datei"], tempolimit_kmh=s["limit"], bereinigt=k.get("bereinigt") or {},
               teilzeitraeume=k.get("teilzeitraeume") or {}, rauschen=k.get("rauschen"), abschnitte=k.get("abschnitte") or {},
               nacht_ereignisse=k.get("nacht_ereignisse"))
    return {"id": s["id"], "rel": host["rel"], "row": row, "meta_messung": host["meta_messung"], "metadaten": host["metadaten"],
            "uhr_abschnitte": [], "zellen": zellen.get(s["id"]), "stadt": s}


def stadt_verwaltung(s):
    """Reiter Verwaltung einer staedtischen Auswertung: die Angabe der Mitteilung (Karte) oder der Zeitraum aus der Auswertung der Verwaltung."""
    z = [f'<p><span class="badge {"ok" if s["quelle"] == "mitteilung" else "mid"}">{e(STADT_QUELLE[s["quelle"]])}</span></p>']
    if s.get("verwaltung"):
        z.append('<p class="muted">Auszug aus der Mitteilung der Verwaltung an die Bezirksausschüsse. Die Sätze stehen im Wortlaut da (Trennfehler '
                 'des PDF-Textes repariert); maßgeblich ist das verlinkte Dokument. Nennt die Verwaltung Zahlen, steht der Vergleich mit den Daten darunter.</p>')
        z.append(verwaltung_karte(s["verwaltung"], mit_abgleich=False))
    p = s.get("pdf")
    if p:
        z.append(f'<p>Den Zeitraum {iso_de(p["von"])} bis {iso_de(p["bis"])} hat die Verwaltung in ihrer Auswertung so angegeben'
                 + (f' („{e(p["bezeichnung"])}“)' if p.get("bezeichnung") else "") + '. Die Auswertung selbst ist nicht veröffentlicht.'
                 + (f' {e(p["anmerkung"])}' if p.get("anmerkung") else "") + '</p>')
    return "".join(z)


def _zeitraum_text(von, bis):
    return f'{zeit_de(von)} bis {zeit_de(bis)}'


def stadt_teil(m, index):
    """Reiter Daten (id "daten") fuer eine staedtische Auswertung: Zeitraum der Verwaltung, die Daten darin nach Abschnitten und nach den eigenen
    Auswertungen, Bewegungen des Geraets im Zeitraum und Daten der eigenen Auswertung ausserhalb."""
    s = m["stadt"]
    z = [f'<p><span class="badge {"ok" if s["quelle"] == "mitteilung" else "mid"}">{e(STADT_QUELLE[s["quelle"]])}</span></p>',
         '<p>Eine <strong>städtische Auswertung</strong> umfasst den Zeitraum, den die Verwaltung für ihre Auswertung angibt (Mitteilung an die '
         'Politik, sonst ihre Auswertung in der Software des Herstellers). Die Verwaltung kennt den Zeitpunkt des Umhängens oft nur ungefähr; der '
         'Zeitraum kann darum Daten eines anderen Standorts enthalten oder Daten dieses Standorts auslassen. Die Kennzahlen hier sind aus allen '
         'Auslesungen des Geräts in diesem Zeitraum berechnet, wie die eigenen Auswertungen (Rauschboden und Regenphantome herausgerechnet). '
         'Den Zeitraum nach unserer Zuordnung zeigt die Auswahl über den Abschnitten unter „Eigene Auswertungen“.</p>']
    fakten = []
    if s.get("zeitraum"):
        fakten.append(("Zeitraum der Verwaltung", f'{iso_de(s["zeitraum"][0])} bis {iso_de(s["zeitraum"][1])} (ganze Tage)'))
    if s.get("von_zeit"):
        fakten.append(("Daten im Zeitraum", "<br>".join(_zeitraum_text(a, b) for a, b in s["fenster"])
                       + ' <span class="muted">(Ortszeit; die Software der Verwaltung rechnet in Gerätezeit ohne Sommerzeit)</span>'))
    fakten.append(("Auslesungen", "<br>".join(_messung_link(a, index) for a in s["auslesungen"])))
    fakten += [("Gerät", e(s["geraet"]) or "–"), ("Fahrtrichtung", e(s["fahrtrichtung"]) or "–")]
    if s.get("eigene"):
        fakten.append(("Eigene Auswertung derselben Auslesung", "<br>".join(_messung_link(x, index, x) for x in s["eigene"])))
    rk = (s.get("gehend") or {}).get("kennzahlen")
    if rk:
        fakten.append(("Richtung gehend (Gegenverkehr)", f'{ganz((rk.get("bereinigt") or {}).get("anzahl_fahrzeuge"))} Fahrzeuge, getrennt ausgewertet'))
    z.append('<dl class="facts">' + "".join(f"<dt>{e(k)}</dt><dd>{v}</dd>" for k, v in fakten) + "</dl>")
    zeilen = []
    for a in s["abschnitte"]:
        teile = []
        for x in a["anteile"]:
            ziel = (f'eigene Auswertung {_messung_link(x["eigen"], index, (index.get(x["eigen"]) or {}).get("name") or x["eigen"])}'
                    if x["eigen"] else "keiner eigenen Auswertung zugeordnet")
            teile.append(f'{_zeitraum_text(x["von"], x["bis"])}: {ziel}, etwa {dez(x["fahrzeuge"], 0)} Fahrzeuge')
        zeilen.append(f'<tr><td class="num">{a["nr"]}</td><td>{_zeitraum_text(a["von"], a["bis"])}</td><td>{"<br>".join(teile) or "–"}</td></tr>')
    if zeilen:
        z.append('<h4>Daten im Zeitraum</h4><div class="tablewrap"><table><caption class="muted">Abschnitte (an Bewegungen, Brüchen und Dateigrenzen '
                 'getrennt) und die eigenen Auswertungen, zu denen ihre Daten nach unserer Zuordnung gehören; Fahrzeuge vor Abzug des Rauschbodens, '
                 'nach Stunden gezählt</caption><thead><tr><th class="num">Nr.</th><th>Zeitraum</th><th>Zuordnung</th></tr></thead><tbody>'
                 + "".join(zeilen) + "</tbody></table></div>")
    if s.get("fremd_fahrzeuge"):
        z.append(strassenseite.klapphinweis("Enthält Daten eines anderen Standorts", f'Im Zeitraum liegen etwa {dez(s["fremd_fahrzeuge"], 0)} Fahrzeuge, die nach unserer Zuordnung zu keiner '
                 'eigenen Auswertung dieses Standorts gehören (abgeleitet, nicht bestätigt).'))
    if s.get("bewegungen"):
        z.append('<h4>Bewegungen des Geräts im Zeitraum</h4><ul>' + "".join(
            f'<li>{e(BEWEGUNG_STUFE_TEXT.get(b["stufe"], b["stufe"]))}: {_zeitraum_text(b["von"], b["bis"])}</li>' for b in s["bewegungen"]) + "</ul>")
    if s.get("weggelassen"):
        z.append('<h4>Nicht im Zeitraum</h4><p>Diese Daten der eigenen Auswertung liegen außerhalb des Zeitraums der Verwaltung:</p><ul>' + "".join(
            f'<li>{_zeitraum_text(x["von"], x["bis"])}: etwa {dez(x["fahrzeuge"], 0)} Fahrzeuge</li>' for x in s["weggelassen"]) + "</ul>")
    z.append(f'<p class="muted">Verfahren: <a href="{REPO}/blob/main/docs/auswertungen.md">Auswertungen</a>.</p>')
    return "".join(z)


def auswertungen_tabellen(messungen):
    """Reiter Allgemein: eigene und staedtische Auswertungen des Standorts als Tabellen (Verweise wechseln den Eintrag)."""
    z = []
    eigene = [m["einsatz_eintrag"]["einsatz"] if m.get("einsatz_eintrag") else m.get("einsatz_daten") for m in messungen]
    zeilen = []
    for m, x in zip(messungen, eigene):
        if not x:
            continue
        ziel = m["einsatz_eintrag"]["id"] if m.get("einsatz_eintrag") else m["id"]
        n = ((x.get("kennzahlen") or {}).get("bereinigt") or m["row"].get("bereinigt") or {}).get("anzahl_fahrzeuge")
        zeilen.append(f'<tr><td><a href="#{e(ziel)}" data-messung-link="{e(ziel)}">{e(iso_de(x["von"]))} bis {e(iso_de(x["bis"]))}</a></td>'
                      f'<td>{e(EINSATZ_STATUS[x["status"]])}</td><td class="num">{ganz(x["limit"])}</td><td class="num">{ganz(n)}</td></tr>')
    if zeilen:
        z.append('<h3>Eigene Auswertungen</h3><div class="tablewrap"><table><thead><tr><th>Zeitraum</th><th>Art</th><th class="num">Limit km/h</th>'
                 '<th class="num">Fahrzeuge</th></tr></thead><tbody>' + "".join(zeilen) + "</tbody></table></div>")
    zeilen = []
    for m in messungen:
        for st in m.get("stadt_eintraege") or []:
            x = st["stadt"]
            n = ((x.get("kennzahlen") or {}).get("bereinigt") or {}).get("anzahl_fahrzeuge")
            zeilen.append(f'<tr><td><a href="#{e(st["id"])}" data-messung-link="{e(st["id"])}">{e(stadt_label_text(x).split(" · ")[0])}</a></td>'
                          f'<td>{e(STADT_QUELLE[x["quelle"]])}</td><td>{e(((x.get("verwaltung") or {}).get("bezeichnung")) or "–")}</td>'
                          f'<td class="num">{ganz(n)}</td></tr>')
    if zeilen:
        z.append('<h3>Städtische Auswertungen</h3><div class="tablewrap"><table><thead><tr><th>Zeitraum</th><th>Herkunft des Zeitraums</th>'
                 '<th>Bezeichnung der Verwaltung</th><th class="num">Fahrzeuge</th></tr></thead><tbody>' + "".join(zeilen) + "</tbody></table></div>")
    return "".join(z)


def stadt_uebersicht(ein, auswertung, uebersicht, slug_von):
    """Eine Zeile je staedtischer Auswertung fuer die Ansicht „Städtische Auswertungen“ der Übersicht (stadt-uebersicht.json)."""
    zeilen = {messung_id(r["standort"], r["datei"]): r for r in auswertung["standorte"]}
    out = []
    for x in ein.get("staedtische", []):
        r = zeilen.get(x["auslesungen"][0])
        k = x.get("kennzahlen")
        if not r or not k:
            continue
        u = uebersicht.get(f'{r["standort"]}/{r["datei"]}') or {}
        von, bis = (x["zeitraum"] or [x["von"], x["bis"]])
        tage = (datetime.date.fromisoformat(bis) - datetime.date.fromisoformat(von)).days + 1 if von and bis else None
        out.append({"standort": r["standort"], "ort": u.get("standort"), "seite": f'standorte/{slug_von.get(r["standort"])}.html#{x["id"]}',
                    "verwaltung": (x.get("verwaltung") or {}).get("bezeichnung") or (x.get("pdf") or {}).get("bezeichnung") or "",
                    "datei": ", ".join(zeilen[a]["datei"] for a in x["auslesungen"] if a in zeilen), "limit": x["limit"], "von": von, "bis": bis,
                    "tage": tage, "quelle": x["quelle"], "fremd": x.get("fremd_fahrzeuge") or 0, "verdeckt": bool(u.get("verdeckt")),
                    "limitwechsel": u.get("limitwechsel"), "verkehrsfluss": u.get("verkehrsfluss"), "ohne_wertung": bool(u.get("ohne_wertung")),
                    "metriken": _metriken(k["bereinigt"], k.get("teilzeitraeume"))})
    return out


ES_REIHEN = (("mittel", "Mittel", "es-mittel"), ("v85", "V85", "es-v85"), ("v95", "V95", "es-v95"))
ES_B, ES_H, ES_L, ES_R, ES_T, ES_U = 600, 312, 46, 66, 30, 52


def einschwingen_svg(es, limit):
    """Mittel, V85 und V95 je Schritt nach dem Beginn eines Einsatz-Abschnitts, mit dem spaeteren Stand (gestrichelt, Band: Schwankung)."""
    sch = es["schritte"]
    xmax = max(s["bis_tag"] for s in sch)
    werte = [s[g] for s in sch for g, _, _ in ES_REIHEN]
    for g, _, _ in ES_REIHEN:
        if es.get(g):
            werte += [es[g]["stand"] - es[g]["schwankung"], es[g]["stand"] + es[g]["schwankung"]]
    unten, oben = math.floor(min(werte) - 1), math.ceil(max(werte) + 1)
    if limit and unten - 8 <= limit <= oben + 8:
        unten, oben = min(unten, limit - 1), max(oben, limit + 1)
    schritt = schritt_nice(oben - unten)
    unten, oben = int(unten // schritt * schritt), int(-(-oben // schritt) * schritt)
    pw, ph = ES_B - ES_L - ES_R, ES_H - ES_T - ES_U

    def x(tag):
        return ES_L + pw * tag / xmax

    def y(v):
        return ES_T + ph * (1 - (v - unten) / (oben - unten))
    s = [f'<svg class="hist" viewBox="0 0 {ES_B} {ES_H}" role="img" aria-label="Mittleres Tempo, V85 und V95 je Schritt nach dem Beginn">']
    v = unten
    while v <= oben + 1e-9:
        s.append(f'<line class="hist-gitter" x1="{ES_L}" x2="{ES_L + pw}" y1="{y(v):.1f}" y2="{y(v):.1f}"/>'
                 f'<text class="hist-text" x="{ES_L - 5}" y="{y(v) + 4:.1f}" text-anchor="end">{dez(v, 0)}</text>')
        v += schritt
    tick = next((t for t in (1, 2, 7, 14, 28, 56, 91, 182) if xmax / t <= 8), 364)
    for tg in range(0, int(xmax) + 1, tick):
        s.append(f'<line class="hist-gitter" x1="{x(tg):.1f}" x2="{x(tg):.1f}" y1="{ES_T + ph}" y2="{ES_T + ph + 4}"/>'
                 f'<text class="hist-text" x="{x(tg):.1f}" y="{ES_T + ph + 19}" text-anchor="middle">{tg}</text>')
    s.append(f'<text class="hist-text" x="{ES_L + pw / 2:.1f}" y="{ES_H - 6}" text-anchor="middle">Tage nach dem Beginn</text>'
             f'<text class="hist-text" x="4" y="14">km/h</text>')
    bezug = einschwingen.BEZUG_AB
    if es.get("mittel") and bezug < xmax:
        s.append(f'<rect class="es-bezug" x="{x(bezug):.1f}" y="{ES_T}" width="{x(xmax) - x(bezug):.1f}" height="{ph}"/>'
                 f'<text class="hist-text" x="{x(bezug) + 4:.1f}" y="{ES_T + 12}">Stand ab Tag {bezug}</text>')
    if limit and unten <= limit <= oben:
        s.append(f'<line class="hist-limit" x1="{ES_L}" x2="{ES_L + pw}" y1="{y(limit):.1f}" y2="{y(limit):.1f}"/>'
                 f'<text class="hist-text hist-limit-text" x="{ES_L + pw - 4}" y="{y(limit) - 4:.1f}" text-anchor="end">Limit {limit}</text>')
    if es.get("urteil") == "einschwingen" and es.get("stabil_tage") and es["stabil_tage"] < xmax:
        xs = x(es["stabil_tage"])
        s.append(f'<line class="hist-stabil" x1="{xs:.1f}" x2="{xs:.1f}" y1="{ES_T}" y2="{ES_T + ph}"/>'
                 f'<text class="hist-text" x="{xs + 4:.1f}" y="{ES_T + ph - 6}">stabil nach ~{dez(es["stabil_tage"], 0)} Tagen</text>')
    letzte = []
    for g, name, klasse in ES_REIHEN:
        if es.get(g):
            st, sd = es[g]["stand"], es[g]["schwankung"]
            s.append(f'<rect class="es-band {klasse}" x="{ES_L}" y="{y(st + sd):.1f}" width="{pw}" height="{max(0.5, y(st - sd) - y(st + sd)):.1f}"/>'
                     f'<line class="es-stand {klasse}" x1="{ES_L}" x2="{ES_L + pw}" y1="{y(st):.1f}" y2="{y(st):.1f}"/>')
        punkte = " ".join(f'{x((p["von_tag"] + p["bis_tag"]) / 2):.1f},{y(p[g]):.1f}' for p in sch)
        s.append(f'<polyline class="es-linie {klasse}" points="{punkte}"/>')
        for p in sch:
            s.append(f'<circle class="es-punkt {klasse}" cx="{x((p["von_tag"] + p["bis_tag"]) / 2):.1f}" cy="{y(p[g]):.1f}" r="3.5">'
                     f'<title>Tag {dez(p["von_tag"], 0)} bis {dez(p["bis_tag"], 0)}: {name} {dez(p[g], 1)} km/h ({ganz(p["fahrzeuge"])} Fahrzeuge)</title></circle>')
        letzte.append([y(sch[-1][g]), name])
    letzte.sort()
    for i in range(1, len(letzte)):  # Beschriftungen am rechten Rand nicht uebereinander
        letzte[i][0] = max(letzte[i][0], letzte[i - 1][0] + 18)
    for ly, name in letzte:
        s.append(f'<text class="hist-text es-name" x="{ES_L + pw + 6}" y="{ly + 4:.1f}">{name}</text>')
    s.append("</svg>")
    return "".join(s)


def _vz(x, stellen=1):
    return ("+" if x > 0 else "−" if x < 0 else "±") + dez(abs(x), stellen)


def aenderung_text(a):
    """Art der Aenderung an einer Grenze (einschwingen.klassifizieren) mit den Merkmalen, in Worten (HTML)."""
    k = a.get("klasse")
    if not k:
        return ""
    text = e(einschwingen.KLASSE_TEXT.get(k, k))
    if k == "standortwechsel" and "menge" not in a:
        return text + " (Montage: das Gerät kam von einem anderen Ort)"
    if "menge" not in a:
        return text + (f' (Werktage davor: {a.get("tage_vor", 0)}, danach: {a.get("tage_nach", 0)})' if "tage_vor" in a else "")
    teile = [f'Verkehrsmenge {_vz(100 * (math.exp(a["menge"]) - 1), 0)}&nbsp;%',
             f'Tagesgang {"ähnlich" if a["tvd_profil"] < einschwingen.KLASSE_SCHWELLEN["tvd"] else "anders"} '
             f'({dez(100 * a["tvd_profil"], 0)}&nbsp;% der Fahrzeuge zu anderen Stunden)',
             f'Tempo (Median) {_vz(a["tempo"])}&nbsp;km/h' + (f' (Faktor {dez(a["faktor"], 3)})' if a.get("faktor") else "")]
    if a.get("sofort") is not None:
        teile.append(f'davon im ersten Schritt {dez(100 * a["sofort"], 0)}&nbsp;%')
    if any(a.get("ferien") or []):
        teile.append("Ferientage auf " + ("beiden Seiten" if all(a["ferien"]) else "einer Seite"))
    return f'{text}: verglichen mit {a["tage_vor"]} Werktagen davor und {a["tage_nach"]} danach ' + ", ".join(teile)


SPRUNG_AB_KMH = 10  # Unterschied zwischen Beginn und stabilem Stand, ab dem der Text eine andere Aufstellung nahelegt


def einschwingen_urteil(es):
    if es.get("urteil") == "zu_kurz":
        return ('Ob sich das Tempo nach dem Beginn noch verändert hat, lässt sich hier nicht sagen: Dafür ist der Zeitraum zu kurz (nötig sind mindestens '
                f'{einschwingen.MIN_BEZUG} Schritte ab Tag {einschwingen.BEZUG_AB}).')
    m = es["mittel"]
    if es["urteil"] == "einschwingen":
        g = "mittel" if es["mittel"].get("belegt") else "v85"
        x = es[g]
        d = f'{dez(abs(x["a"]), 1)}&nbsp;km/h'
        if abs(x["a"]) >= SPRUNG_AB_KMH:  # so viel ändert Gewöhnung nicht: keinen abklingenden Verlauf behaupten
            return (f'<strong>Am Anfang sind die Werte ganz anders als später</strong> ({"im Mittel" if g == "mittel" else "beim V85"} etwa {d} {"höher" if x["a"] > 0 else "niedriger"}). '
                    'Ein so großer Unterschied passt eher dazu, dass das Gerät anfangs woanders oder anders ausgerichtet war, als dazu, dass sich das Fahrverhalten '
                    'geändert hat; belegt ist die Ursache nicht.')
        satz = (f'Zu Beginn fuhren die Fahrzeuge im Mittel etwa {d} {"schneller" if x["a"] > 0 else "langsamer"} als später.' if g == "mittel" else
                f'Zu Beginn lag die V85 etwa {d} {"höher" if x["a"] > 0 else "niedriger"} als später.')
        return (f'<strong>Das Tempo hat sich nach dem Beginn noch verändert.</strong> {satz} Der stabile Stand war nach etwa {dez(es["stabil_tage"], 0)} Tagen erreicht.')
    return (f'<strong>Keine Veränderung nach dem Beginn messbar.</strong> Die Schritte weichen nicht stärker vom späteren Stand ab als üblich '
            f'(erster Schritt im Mittel {_vz(m["abweichung_erster"])}&nbsp;km/h, Schwankung der Schritte ±{dez(m["schwankung"], 1)}&nbsp;km/h).')


def einschwingen_einleitung():
    return ('<details class="frage"><summary>Wie wird das ausgewertet?</summary><p>Nach jeder Montage und nach jeder Änderung vor Ort (ein Bruch) kann der Verkehr eine Weile brauchen, bis er sich eingespielt hat. '
            'Für jeden Abschnitt eines Einsatzes zeigen wir, wie sich das mittlere Tempo, der V85 und der V95 nach seinem Beginn entwickeln, bis ein '
            f'stabiler Stand erreicht ist. Die Schritte sind einen bis sieben Tage lang, so dass jeder rund {ganz(einschwingen.N_SCHRITT)} Fahrzeuge hat. '
            'Unterschiede zwischen Werktagen und Wochenenden sind herausgerechnet. Als stabiler Stand gilt der Verkehr ab Tag '
            f'{einschwingen.BEZUG_AB}; das Band zeigt, wie stark die Schritte dort schwanken. Ein Einschwingen nennen wir belegt, wenn ein '
            'abklingender Verlauf die Schritte deutlich besser beschreibt als ein gleichbleibender Stand. Vor der Montage gibt es keine Daten: '
            'Messbar ist nur, ob sich der Verkehr nach dem Beginn noch ändert, nicht wie er ohne Display wäre.</p>'
            f'<p class="muted">Verfahren: <a href="{REPO}/blob/main/docs/einschwingen.md">Einschwingen und Art der Änderung</a>.</p></details>')


def einschwingen_teil(m):
    """Reiter Einschwingen: je Einsatz-Abschnitt Beginn, Art der Aenderung, Urteil, Diagramm und Schritte."""
    if m.get("einsatz_eintrag") or m.get("stadt"):
        return "<p>Das Einschwingen gibt es je eigener Auswertung (Auswahl oben unter „Eigene Auswertungen“).</p>"
    ein = m.get("einsatz") or m.get("einsatz_daten")
    if not ein:
        return "<p>Zu dieser Auslesung gibt es keine eigene Auswertung und damit kein Einschwingen.</p>"
    z = []
    for a in ein["abschnitte"]:
        es = a.get("einschwingen")
        g = a["grenze_davor"]
        ab = zeit_de(es["beginn"] if es else a["von"])
        titel = f'Abschnitt {a["nr"]}: ab {ab}' if len(ein["abschnitte"]) > 1 else f"Ab {ab}"
        z.append(f"<h4>{e(titel)}</h4>")
        fakten = [("Beginn", e(grenze_text(g)))]
        if es:
            inbetrieb = g["art"] == "bewegung" and (g.get("bewegung") or {}).get("stufe", "").startswith("inbetriebnahme")
            fakten.append(("Zeitpunkt", "spätestens (erstes Fahrzeug nach der Pause; montiert vielleicht schon früher)" if inbetrieb and es.get("zeit_genau")
                           else "minutengenau (Transportlücke oder verfeinerter Bruch)" if es.get("zeit_genau") else
                           "ungefähr (erstes Fahrzeug, Datenbeginn oder Dateigrenze)"))
        if g.get("aenderung"):
            fakten.append(("Art der Änderung", aenderung_text(g["aenderung"])))
        if es:
            fakten.append(("Schritte", f'{es["schritt_tage"]} {"Tag" if es["schritt_tage"] == 1 else "Tage"} '
                                       f'(im Mittel {ganz(es["fahrzeuge_je_tag"])} Fahrzeuge je Tag)'))
        if es and es.get("urteil") == "einschwingen":
            fakten.append(("Zeitkonstante der Veränderung", f'{dez(es["mittel" if es["mittel"].get("belegt") else "v85"]["tau"], 1)} Tage'))
        fakten = '<dl class="facts">' + "".join(f"<dt>{e(k)}</dt><dd>{v}</dd>" for k, v in fakten) + "</dl>"
        if not es:
            z.append("<p>Zu wenige vollständig aufgezeichnete Stunden für eine Auswertung.</p>" + fakten)
            continue
        z.append(f"<p>{einschwingen_urteil(es)}</p>")
        stand = ("" if es.get("urteil") == "zu_kurz" else
                 f' Gestrichelte Linien durch das Band: stabiler Stand ab Tag {einschwingen.BEZUG_AB}; Band: übliche Schwankung der Schritte dort.')
        z.append(f'<figure class="histfig">{einschwingen_svg(es, ein["limit"])}<figcaption class="muted">Je Schritt ein Punkt (Mitte des Schritts).{stand}'
                 '</figcaption></figure>')
        zeilen = "".join(f'<tr><td class="num">{dez(s["von_tag"], 0)}–{dez(s["bis_tag"], 0)}</td><td>{zeit_de(s["von"])} bis {zeit_de(s["bis"])}</td>'
                         f'<td class="num">{ganz(s["fahrzeuge"])}</td><td class="num">{dez(s["mittel"], 1)}</td><td class="num">{dez(s["v85"], 1)}</td>'
                         f'<td class="num">{dez(s["v95"], 1)}</td><td class="num">{dez(100 * s["abdeckung"], 0)}&nbsp;%</td></tr>' for s in es["schritte"])
        stand = ""
        if es.get("mittel"):
            stand = (f'<tfoot><tr><td>ab {einschwingen.BEZUG_AB}</td><td>stabiler Stand (± Schwankung)</td><td></td>'
                     + "".join(f'<td class="num">{dez(es[g_]["stand"], 1)} ± {dez(es[g_]["schwankung"], 1)}</td>' for g_, _, _ in ES_REIHEN)
                     + "<td></td></tr></tfoot>")
        z.append('<details><summary>Beginn und einzelne Schritte</summary>' + fakten + '<div class="tablewrap"><table><thead><tr><th class="num">Tag</th><th>Zeitraum</th>'
                 '<th class="num">Fahrzeuge</th><th class="num">Mittel</th><th class="num">V85</th><th class="num">V95</th>'
                 '<th class="num">Stunden aufgezeichnet</th></tr></thead><tbody>' + zeilen + "</tbody>" + stand + "</table></div>"
                 '<p class="muted">km/h; Unterschiede zwischen Werktag, Samstag und Sonntag herausgerechnet (Verschiebung: '
                 + ", ".join(f'{k} {_vz(v, 2)}' for k, v in es["tagtyp_versatz"].items()) + ').</p></details>')
    return "".join(z)


def verwaltung_teil(m):
    if m.get("stadt"):
        return stadt_verwaltung(m["stadt"])
    verw = (m["meta_messung"] or {}).get("verwaltung", [])
    vorspann = (f'<p class="muted">Angaben der Verwaltung zur Auslesung {e(m["row"]["datei"])}, auf der diese eigene Auswertung beruht.</p>'
                if m.get("einsatz") else "")
    if not verw:
        return ("<p>Zu dieser Auslesung hat die Verwaltung (soweit auffindbar) keine Einschätzung veröffentlicht. Sie berichtet Ergebnisse je "
                "Messstelle seit Februar 2024; für frühere Auslesungen gibt es nur den Namen des Ordners. Ohne Mitteilung gibt es keine "
                "städtische Auswertung.</p>")
    quelle = ('<p class="muted">Auszüge aus den Mitteilungen der Verwaltung an die Bezirksausschüsse. Die Sätze stehen im Wortlaut da (Trennfehler des '
         'PDF-Textes repariert); maßgeblich ist das verlinkte Dokument. Nennt die Verwaltung Zahlen, steht der Vergleich mit '
         'den Daten darunter; er gilt für den Zeitraum der Verwaltung.</p>')
    z = [vorspann]
    for v in verw:
        z.append(verwaltung_karte(v, mit_abgleich=False))
    return "".join(z) + quelle


def fahrzeugzahlen(m):
    """Warum an verschiedenen Stellen verschiedene Fahrzeugzahlen stehen: von der Datei bis zu den Stunden, aus denen die Raten kommen."""
    row, b = m["row"], m["row"].get("bereinigt") or {}
    n = b.get("anzahl_fahrzeuge")
    if not n:
        return ""
    regen = b.get("fahrzeuge_in_regenstunden") if b.get("regenstunden_weggelassen") is not None else None
    zellen = (m.get("zellen") or {}).get("trocken") if regen is not None else m.get("zellen")
    voll = sum(sum(z[1::2]) for z in ((zellen or {}).get("z") or {}).values())
    zeilen = []
    if row.get("fahrzeuge_in_datei"):
        zeilen.append(("in der Datei des Geräts", row["fahrzeuge_in_datei"], ""))
    if regen is not None:
        zeilen.append(("mit brauchbarer Uhrzeit, ohne erkannte Störungen", n + regen, "damit rechnet, wo es ihn gibt, der Vergleich mit der Verwaltung (für deren Zeitraum)"))
    zeilen.append(("davon in Zeiten ohne Regen" if regen is not None else "mit brauchbarer Uhrzeit, ohne erkannte Störungen", n, "steht oben auf der Seite" if ist_eigene(m) else ""))
    if voll:
        zeilen.append(("davon in vollständig aufgezeichneten Stunden", int(round(voll)), "daraus kommen die Werte je Stunde und die Werte unter „Mehr Filter“"))
    return ('<h4>Welche Fahrzeuge zählen mit?</h4><div class="tablewrap"><table><thead><tr><th>Fahrzeuge</th><th class="num">Anzahl</th><th>Verwendung</th></tr></thead><tbody>'
            + "".join(f'<tr><th scope="row">{e(t)}</th><td class="num">{ganz(int(round(x)))}</td><td>{e(w)}</td></tr>' for t, x, w in zeilen) + "</tbody></table></div>")


def messung_teil(m, gleich, index=None, brueche=None):
    if m.get("einsatz"):
        return einsatz_teil(m, index or {})
    if m.get("stadt"):
        return stadt_teil(m, index or {})
    row = m["row"]
    daten = m["zellen"]
    z = [messung_hinweis(m, index or {}), messung_fakten(row, m["meta_messung"])]
    z.append(uhr_abschnitt(row, m["uhr_abschnitte"], m["rel"]))
    z.append(ausfaelle(m["uhr_abschnitte"]))
    z.append(bruch_uebersicht(row, m["meta_messung"], gleich, m["rel"], m["id"]))
    z.append(bruch_zuordnung(m["id"], brueche or []))
    z.append(messqualitaet(row, mit_filter=bool(daten and daten.get("z") and daten.get("r"))))
    for dd in (m["meta_messung"] or {}).get("doppelte_daten", []):
        z.append(strassenseite.klapphinweis("Gleiche Daten wie in einer anderen Datei", f'Diese Datei enthält dieselben Fahrzeugdaten wie {e(dd["datei"])} ({dez(dd["anteil_dieser_datei_prozent"], 0)}&nbsp;% '
                 'dieser Datei sind dort ebenfalls enthalten).'))
    return "".join(z)


LABOR_ABSCHNITTE = {"gruppen"}  # Forschungsstand: nur im Labor-Modus sichtbar (site/labor.js)


def hat_vergleich(m):
    """Den Vergleich mit der Verwaltung gibt es nur für eine städtische Auswertung mit Zahlen der Verwaltung (Mitteilung)."""
    v = (m.get("stadt") or {}).get("verwaltung") or {}
    return bool(any(v.get(k) is not None for k in ("v85_kmh", "mittel_kmh")) or v.get("fahrzeuge_je_tag"))


AMPELTAKT = None  # ampeltakt.json von ampelphasen.py (main: neben der auswertung.json)


@functools.lru_cache(maxsize=None)
def ampeltakt_eintraege(pfad=None):
    """{eigen_id: [Abschnitte mit Takt]} aus ampeltakt.json (ampelphasen.py, tools/verhalten/ampeltakt.py); {} ohne Datei."""
    pfad = pfad or AMPELTAKT
    if not pfad or not os.path.exists(pfad):
        return {}
    out = collections.defaultdict(list)
    with open(pfad, encoding="utf-8") as fh:
        for x in json.load(fh)["abschnitte"]:
            if x.get("takte"):
                out[x["eigen_id"]].append(x)
    return dict(out)


EINSATZ_ZELLEN = ("ampel",) + tuple(WETTER_VARIANTEN)  # was eine Auslesung von der gleichen eigenen Auswertung uebernimmt


def mit_ampelscheiben(zellen, ez):
    """Zellen einer Auslesung mit den Zeitscheiben ("ampel") und den Varianten der Auswahl „Wetter“ (ohne Regenstunden, Regentage, trockene
    Tage) der gleichen eigenen Auswertung ez, im Ganzen, je Abschnitt und gehend. Eine Variante, die die eigene Auswertung nicht hat, entfaellt."""
    def teil(z, e_):
        if not e_ or not z:
            return z
        z = dict(z)
        for k in EINSATZ_ZELLEN:
            if e_.get(k):
                z[k] = e_[k]
            elif k != "ampel":
                z.pop(k, None)
        if z.get("abschnitte"):
            ea = {a.get("nr"): a for a in e_.get("abschnitte") or ()}
            neu = []
            for a in z["abschnitte"]:
                a = dict(a)
                for k in EINSATZ_ZELLEN:
                    if (ea.get(a["nr"]) or {}).get(k):
                        a[k] = ea[a["nr"]][k]
                    elif k != "ampel":
                        a.pop(k, None)
                neu.append(a)
            z["abschnitte"] = neu
        return z
    out = teil(zellen, ez)
    if out.get("gehend") and ez.get("gehend"):
        out["gehend"] = teil(out["gehend"], ez["gehend"])
    return out


def mit_einsatz_kennzahlen(row, x):
    """Zeile einer Auslesung, die mit ihrer eigenen Auswertung x zusammenfaellt, mit deren Kennzahlen (bereinigt, Tageszeiten und Abschnitte, nur
    Stunden ohne Regen am Standort; einsaetze.py), auch fuer die Richtung gehend. Die Angaben zur ganzen Datei (alle Fahrzeuge) bleiben."""
    def teil(r, k):
        if not r or not k or not k.get("bereinigt"):
            return r
        r = dict(r, bereinigt=k["bereinigt"], teilzeitraeume=k.get("teilzeitraeume") or r.get("teilzeitraeume"))
        alt = (r.get("abschnitte") or {}).get("liste") or []
        neu = {a["nr"]: a for a in (k.get("abschnitte") or {}).get("liste") or []}
        if alt and all(a.get("nr") in neu and neu[a["nr"]].get("von") == str(a.get("von", ""))[:10] for a in alt):
            r["abschnitte"] = dict(r["abschnitte"], liste=[dict(a, **{key: v for key, v in neu[a["nr"]].items() if key not in ("nr", "von", "bis", "tage", "rauschen")})
                                                           for a in alt])
        return r
    out = teil(row, x.get("kennzahlen"))
    if out.get("gehend") and (x.get("gehend") or {}).get("kennzahlen"):
        out = dict(out, gehend=teil(out["gehend"], x["gehend"]["kennzahlen"]))
    return out


def eigen_id(m):
    """Kennung der eigenen Auswertung eines Eintrags: eigener Eintrag (einsatz) oder Auslesung, die mit ihr zusammenfaellt; sonst None."""
    if m.get("einsatz"):
        return m["einsatz"]["id"]
    if m.get("einsatz_daten") and not m.get("einsatz_eintrag") and not m.get("stadt"):
        return m["einsatz_daten"]["id"]
    return None


def takt_abschnitte(eid, takt=None):
    return (takt if takt is not None else ampeltakt_eintraege()).get(eid) or [] if eid else []


def stunden_text(stunden):
    """[{tagestyp, stunde}] -> 'werktags 6–8 und 16–19 Uhr; samstags 9–15 Uhr' (Ende ausschliesslich)."""
    teile = []
    for typ in ("werktags", "samstags"):
        hs = sorted(x["stunde"] for x in stunden if x["tagestyp"] == typ)
        if not hs:
            continue
        bloecke, a = [], hs[0]
        for x, y in zip(hs, hs[1:] + [None]):
            if y != x + 1:
                bloecke.append(f"{a}–{x + 1}")
                a = y
        teile.append(f'{typ} {" und ".join(bloecke)} Uhr')
    return "; ".join(teile)


def programmstunden(t):
    """Programmstunden an den Tagen mit Phase (je Tag die Stunden seines Tagestyps): Bezug für 'Fahrzeuge je Stunde' im Phasenbild."""
    je_typ = collections.Counter(x["tagestyp"] for x in t["stunden"])
    typ = lambda d: "werktags" if d.weekday() < 5 else "samstags" if d.weekday() == 5 else "sonntags"  # noqa: E731
    return sum(je_typ[typ(datetime.date.fromisoformat(d))] for d in t["tage"])


def phasen_nullpunkt(t, richtung):
    """Sekunde im Umlauf, die im Phasenbild 0 ist: Beginn des Zeitfensters des schnellen Verkehrs dieser Richtung, sonst der Bezugsrichtung,
    sonst der Schwerpunkt des schnellen Verkehrs der Bezugsrichtung (0 im Beleg). (Sekunde, Art)"""
    f = (t.get("fenster") or {}).get(richtung)
    if f:
        return f["von_s"], "eigen"
    fb = (t.get("fenster") or {}).get(t["bezug"])
    if fb:
        return fb["von_s"], "bezug"
    return 0, "schwerpunkt"


def phasenbild_svg(t, richtung, breite=560, hoehe=256, mit_fenster=True):
    """Phasenbild eines Takts: Sekunde im Umlauf (waagerecht, 0 = Beginn des Zeitfensters des schnellen Verkehrs, phasen_nullpunkt) und Tempo
    (senkrecht); Deckkraft nach der Wurzel der Fahrzeuge je Programmstunde, damit eine Spitze die übrigen Felder nicht verdeckt; gestrichelt das
    Ende des Zeitfensters."""
    pr, baender, k, U = t["profil"][richtung], t["baender_kmh"], t["profil_klasse_s"], float(t["umlauf_s"])
    tage, stunden = len(t["tage"]), programmstunden(t)
    je_h = tage / stunden * float(t["umlauf_s"]) / 36 if stunden else 0  # Fahrzeuge je 100 Umläufe (eine Stunde hat 3600/Umlauf Umläufe)
    nb = len(baender)
    mx = max((max(z) for z in pr), default=0) * je_h or 1
    l, r, o, u = 44, 10, 28, 52
    null, _ = phasen_nullpunkt(t, richtung)
    if (t.get("profil_null_s") or {}).get(richtung) is not None:  # Klassen schon ab dem Nullpunkt gebildet (ampeltakt.py)
        null = 0
    sx = (breite - l - r) / U
    h = (hoehe - o - u) / nb
    X = lambda s_: l + s_ * sx  # noqa: E731
    s = [f'<svg class="hist" viewBox="0 0 {breite} {hoehe}" role="img" aria-label="Phasenbild Richtung {richtung}, Umlauf {t["umlauf_s"]} s">']
    for i, z in enumerate(pr):
        a0 = (i * k - null) % U
        a1 = a0 + min(k, U - i * k)
        stuecke = [(a0, min(a1, U))] + ([(0.0, a1 - U)] if a1 > U else [])  # eine Klasse über das Ende des Umlaufs: zwei Stücke
        for j, n in enumerate(z):
            if n <= 0:
                continue
            n_h = n * je_h
            titel = (f'{ganz(round(a0))} bis {ganz(round(a1 % U if a1 > U else a1))} s, {baender[j]}{"–" + str(baender[j + 1]) if j + 1 < nb else "+"} km/h: '
                     f'{dez(n_h, 1)} Fahrzeuge je 100 Umläufe')
            for x0, x1 in stuecke:
                s.append(f'<rect class="hist-ok" x="{X(x0):.1f}" y="{o + (nb - 1 - j) * h:.1f}" width="{(x1 - x0) * sx + 0.3:.1f}" '
                         f'height="{h + 0.3:.1f}" data-anteil="{n_h / mx:.4f}" fill-opacity="{0.04 + 0.96 * math.sqrt(n_h / mx):.2f}">'
                         f'<title>{titel}</title></rect>')
    for j, b_ in enumerate(baender):
        if j % 2 == 0:
            s.append(f'<text class="hist-text" x="{l - 4}" y="{o + (nb - j) * h + 4:.1f}" text-anchor="end">{b_}</text>')
    for sek in range(0, int(U) + 1, 10):
        s.append(f'<text class="hist-text" x="{X(sek):.1f}" y="{hoehe - u + 19}" text-anchor="middle"{SCHMAL_WEG if sek % 20 else ""}>{sek}</text>')
    s.append(f'<text class="hist-text" x="{l + (breite - l - r) / 2:.0f}" y="{hoehe - 4}" text-anchor="middle">Sekunden im Umlauf von '
             f'{ganz(t["umlauf_s"])} s</text>')
    s.append(f'<text class="hist-text" x="4" y="16">km/h</text>')
    f = (t.get("fenster") or {}).get(richtung)
    if f and mit_fenster:
        s.append(f'<path class="hist-limit" d="M{X(f["laenge_s"]):.1f} {o}V{hoehe - u}"/>')
    s.append("</svg>")
    return "".join(s)


def taktung_richtung(ab_liste, r, limit_text, mit_ampel=True):
    """Der Inhalt einer Richtung im Reiter Verkehrstaktung: je Abschnitt und Umlauf das Phasenbild mit Erklärung. Ohne Ampel in der Nähe
    (mit_ampel False) ist der Takt nur ein zyklisches Muster: kein Zeitfenster, 0 ist der Beginn der Häufung des schnellen Verkehrs."""
    z = []
    for ab in ab_liste:
        if len(ab_liste) > 1:
            z.append(f'<h3>Abschnitt {ab["abschnitt"]}: {e(iso_de(ab["von"]))} bis {e(iso_de(ab["bis"]))}</h3>')
        for t in ab["takte"]:
            z.append(f'<h4>Umlauf {ganz(t["umlauf_s"])} s</h4><p>{e(stunden_text(t["stunden"]))}</p>')
            if not any(any(x) for x in t["profil"][r]):
                z.append("<p>Keine Fahrzeuge in dieser Richtung.</p>")
                continue
            tz = (t.get("takt_z") or {}).get(r)
            einzelheiten = f'Phase an {len(t["tage"])} Tagen bestimmt (aus der Richtung {e(t["bezug"])}). '
            if tz is not None:
                einzelheiten += (f'Taktmaß Z dieser Richtung: {dez(tz, 1)} (Median über die Tage; ohne Takt um 1, ab 2 getaktet). ')
            f = t["fenster"].get(r)
            U = t["umlauf_s"]
            null, art = phasen_nullpunkt(t, r)
            if not mit_ampel:
                tz = (t.get("takt_z") or {}).get(r)
                eigen = tz is None or tz >= 2
                txt = ((f'0 ist der Beginn des Abschnitts im Umlauf, in dem der schnelle Verkehr ({limit_text(ab)}) '
                        f'{"dieser Richtung" if art == "eigen" else "der Richtung " + e(t["bezug"])} gehäuft ankommt; ein Bezugspunkt, '
                        'kein Signalwechsel. Eine Grünphase gibt es hier nicht, weil laut OpenStreetMap keine Ampel an einer '
                        'Kreuzung in der Nähe liegt.') + ("" if eigen else
                       f' Diese Richtung zeigt den Takt nicht selbst (Taktmaß Z {dez(tz, 1)}).'))
            elif art == "eigen":
                andere = [x for x in ("kommend", "gehend") if x != r and (t["fenster"].get(x))]
                bez = ""
                vs = t.get("versatz_gehend_s")
                vs = vs if vs and vs["tage"] >= 7 else None  # an wenigen Tagen kein belastbarer Versatz
                if andere:
                    d = (t["fenster"][andere[0]]["von_s"] - null) % U
                    bez = f' Die geschätzte Grünphase der Richtung {andere[0]} beginnt {ganz(d)} s nach der dieser Richtung.'
                if vs:
                    bez = (f' Beide Richtungen zeigen den Takt: Der Pulk der Richtung gehend liegt im Mittel {ganz(round(abs(vs["median"])))} s '
                           f'{"nach" if vs["median"] >= 0 else "vor"} dem der Richtung kommend (an {vs["tage"]} Tagen; die mittlere Hälfte der '
                           f'Tage liegt in einer Spanne von {dez(vs["iqr"], 1)} s).')
                un = (f' (± {dez(f["von_unsicher_s"], 1)} s Beginn, ± {dez(f["laenge_unsicher_s"], 1)} s Länge über die Tage)'
                      if f.get("von_unsicher_s") is not None else "")
                txt = (f'0 ist der Beginn der geschätzten Grünphase, die gestrichelte Linie ihr Ende nach {f["laenge_s"]} s{un}. Geschätzt ist sie '
                       f'aus dem schnellen Verkehr dieser Richtung ({limit_text(ab)}) als der Block des Umlaufs, für den „innen eine hohe, außen '
                       f'eine niedrige Ankunftsrate“ die Ankünfte am besten erklärt; innen kommen '
                       f'{dez(f["kontrast"], 1) if f.get("kontrast") else "deutlich mehr"}-mal so viele schnelle Fahrzeuge je Sekunde an wie außen. '
                       f'Bei einer Ampel davor ist das ihre Grün- und Gelbzeit, versetzt um die Fahrzeit bis zum Display. Die Auswahl „Ampelphase“ '
                       f'(oben auf der Straßenseite unter „Mehr Filter“) zeigt die Grünphase, dieselbe ohne die ersten 10 und letzten 5 s und die Rotphase.{bez}')
            elif art == "bezug":
                tz = (t.get("takt_z") or {}).get(r)
                txt = ((f'Diese Richtung zeigt den Takt nicht selbst (Taktmaß Z {dez(tz, 1)}; ohne Takt liegt es um 1, ab 2 gilt eine Richtung als '
                        f'getaktet); darum gibt es für sie keine geschätzte Grünphase und keine Auswahl „Ampelphase“. ' if tz is not None and
                        tz < 2 else 'Für den schnellen Verkehr dieser Richtung ergibt sich keine abgegrenzte Grünphase. ')
                       + f'0 ist der Beginn der geschätzten Grünphase der Richtung {e(t["bezug"])}.')
            else:
                txt = ('Für den schnellen Verkehr ergibt sich keine abgegrenzte Grünphase. 0 ist der Schwerpunkt der Ankunftszeiten des schnellen '
                       f'Verkehrs der Richtung {e(t["bezug"])}.')
            z.append(f'<figure class="histfig"><div class="check" hidden><label><input type="checkbox" data-wurzel checked> '
                     f'Kleine Werte sichtbarer machen</label></div>{phasenbild_svg(t, r, mit_fenster=mit_ampel)}'
                     f'<figcaption class="muted">Je kräftiger das Blau, desto mehr Fahrzeuge kommen in diesen 5 Sekunden des Umlaufs mit diesem Tempo vorbei.</figcaption>'
                     f'<details class="frage"><summary>Bild genauer erklärt</summary><p>{einzelheiten}Jedes Feld zählt, wie viele Fahrzeuge in 100 Umläufen der '
                     f'Programmzeit in diesen 5 Sekunden des Umlaufs mit diesem Tempo am Display vorbeifahren '
                     f'(die genaue Zahl steht beim Zeigen auf ein Feld). Der Umlauf wiederholt sich: Nach {ganz(U)} s beginnt er wieder '
                     f'bei 0. {txt} Wann die Ampel schaltet, ist nicht bekannt; die Uhr des Geräts geht nur auf etwa 10 bis 30 s genau. Die Deckkraft folgt der Wurzel der Anzahl, solange „Kleine Werte sichtbarer machen“ gewählt ist.</p></details></figure>')
    return "".join(z)


def taktung_teil(m, takt=None, umfeld=None):
    """Reiter Verkehrstaktung einer eigenen Auswertung (ampeltakt.json): Programme, Phasenbild je Richtung (Auswahl wie bei den anderen
    Reitern), Zeitfenster, Gang der Uhr. Beschreibt den Takt in den Daten; woher er kommt, sagt er nicht."""
    abschnitte = takt_abschnitte(eigen_id(m), takt)
    if not abschnitte:
        return None
    zeiten = collections.OrderedDict()  # Umlauf -> Programmstunden
    for ab in abschnitte:
        for t in ab["takte"]:
            zeiten.setdefault(t["umlauf_s"], stunden_text(t["stunden"]))
    einzeln = len(abschnitte) == 1
    z = ["<p>Zu manchen Zeiten kommt der Verkehr hier in einem festen Takt an: " + ", ".join(
        f"alle <strong>{ganz(u_)} Sekunden</strong>" + (f" ({e(h)})" if einzeln else "") for u_, h in zeiten.items())
        + ". Das passt zu Ampeln mit festem Programm; welche Ampel es ist, zeigen die Daten nicht.</p>"]
    verfahren = ['<p>Viele Ampeln fahren feste Signalprogramme: Der Umlauf ist eine ganze Zahl von Sekunden, und er liegt jeden Tag zur selben '
         'Uhrzeit. Dann kommt der Verkehr gebündelt, im selben Takt. Diese Auswertung zeigt einen solchen Takt. Woher er kommt, sagt das nicht: '
         'Er kann von einer Ampel nahe am Display stammen oder von einer weiter entfernten, deren Pulks bis hierher reichen.</p>']
    u = (umfeld if umfeld is not None else umfeld_eintraege()).get(m.get("rel"))
    mit_ampel = bool(u and any(k.get("ampel") for k in u.get("kreuzungen") or ()))
    if u and u.get("lage_zu_ungenau"):
        z.append(f'<p class="muted">Ob eine Ampel in der Nähe liegt, ist offen: Die Lage ist nur auf ±{ganz(u["unsicherheit_m"])} m bekannt.</p>')
    elif u:
        amp = [k for k in u.get("kreuzungen") or () if k.get("ampel")]
        z.append('<p class="muted">Laut OpenStreetMap ' + (
            "Ampel bis " + ganz(u["radius_m"]) + " m: " + ", ".join(f'{FORM_TEXT.get(k.get("form"), "Kreuzung")} {e(", ".join(k["quer"]))} '
                                                               f'({ganz(k["entfernung_m"])} m)' for k in amp)
            if amp else f'keine Ampel an einer Kreuzung der Messstraße bis {ganz(u["radius_m"])} m') + " (siehe „Datenqualität, Lage und Downloads“).</p>")

    def limit_text(ab):
        return f'ab {ganz(round(max(20, 0.6 * (ab.get("limit") or 0))))} km/h'
    mit = [(r, titel) for r, titel in SEITEN if any(any(any(x) for x in t["profil"][r]) for ab in abschnitte for t in ab["takte"])]
    if len(mit) > 1:  # Auswahl der Richtung wie in den anderen Abschnitten (seite.js)
        sid = f'{m["id"]}-taktung-seite'
        z.append(f'<div class="controls" data-seitenwahl hidden><div><label for="{e(sid)}">Richtung</label><select id="{e(sid)}">'
                 + "".join(f'<option value="{v}">{e(t_)}</option>' for v, t_ in SEITEN) + '</select></div></div>')
        for r, titel in mit:
            z.append(f'<div data-seite="{r}"><p class="muted seite-titel" data-ohne-skript>{e(titel)}</p>'
                     + (strassenseite.klapphinweis(strassenseite.GEGENVERKEHR, e(GEHEND_TEXT)) if r == "gehend" else "")
                     + taktung_richtung(abschnitte, r, limit_text, mit_ampel) + '</div>')
    else:
        z.append(taktung_richtung(abschnitte, "kommend", limit_text, mit_ampel))
    gang = [g for ab in abschnitte for g in ab.get("gang") or ()]
    if gang:
        verfahren.append('<p>Gang der Geräteuhr aus diesem Takt: ' + "; ".join(
            f'{e(iso_de(g["von"]))} bis {e(iso_de(g["bis"]))}: {dez(g["gang_s_je_tag"], 2)} s je Tag' for g in gang) + '.</p>')
    verfahren.append(f'<p>Verfahren: <a href="{REPO}/blob/main/docs/kreuzungen.md#verkehrstaktung">docs/kreuzungen.md</a> (Abschnitt '
             f'„Verkehrstaktung“), <a href="{REPO}/blob/main/tools/verhalten/ampeltakt.py">tools/verhalten/ampeltakt.py</a>. Gezählt sind nur die '
             'Stunden des jeweiligen Programms, an Tagen mit bestimmter Phase; der Rauschboden ist im Phasenbild nicht abgezogen.</p>')
    return "".join(z) + '<details class="frage"><summary>Wie wird ein Takt erkannt?</summary>' + "".join(verfahren) + "</details>"


# ------------------------------------------------------------------ Zusammenbau der Straßenseite

OBEN = ("analyse", "gegenverkehr")  # stecken im Kopf der Straßenseite (Leiste über den Diagrammen); als eigene Seiten für Fachleute und ohne JavaScript
ABSCHNITTE = (("analyse", "Auswertung mit allen Filtern"), ("gegenverkehr", "Gegenverkehr"),
              ("einschwingen", "Wie sich der Verkehr nach dem Aufhängen eingespielt hat"), ("taktung", "Verkehrstaktung"),
              ("verwaltung", "Was die Verwaltung mitgeteilt hat"), ("gefaehrdung", "Gefährdung und Lärm"), ("gruppen", "Verhaltensgruppen"),
              ("daten", "Datenqualität, Lage und Downloads"))


def abschnitt_inhalt(art, m, kontext):
    """Inhalt eines Abschnitts unter „Genauer hinsehen“ für einen Eintrag; None, wo es ihn nicht gibt."""
    k = kontext
    ohne_eigene = m.get("einsatz_eintrag") or m.get("stadt")  # was es nur je eigener Auswertung gibt, fehlt hier
    if art == "analyse":
        return zwei_seiten(m, art, lambda x, sid: analyse_teil(x["row"], x["zellen"], sid, None if x.get("einsatz_eintrag") or x.get("gehend") or x.get("stadt")
                                                              else vg_namen(k["vg"], x["rel"], x["row"]["datei"])))
    if art == "gegenverkehr":
        return gegenverkehr_teil(m)
    if art == "einschwingen":
        if ohne_eigene or not (m.get("einsatz") or m.get("einsatz_daten")):
            return None
        return zwei_seiten(m, art, lambda x, sid: einschwingen_teil(x)) + einschwingen_einleitung()
    if art == "taktung":
        return taktung_teil(m)
    if art == "verwaltung":
        z = [verwaltung_teil(m)]
        for s in [m] if m.get("stadt") else k["stadt_von"].get(m["id"], []):
            if hat_vergleich(s):
                z.append(f'<h3>Vergleich mit den Daten{"" if m.get("stadt") else ": " + e(stadt_label_text(s["stadt"]).split(" · ")[0])}</h3>'
                         + vergleich_teil(s["row"], {"verwaltung": [s["stadt"]["verwaltung"]], "doppelte_daten": (s["meta_messung"] or {}).get("doppelte_daten", [])}))
        html = "".join(z)
        return html + (f'<p class="muted">{VERWALTUNG_MASSSTAB}</p>' if "V85" in html or "Einstufung der Verwaltung" in html else "")
    if art == "gefaehrdung":
        return zwei_seiten(m, art, lambda x, sid: '<div>' + je_abschnitt(x["row"], gefaehrdung_teil, sid, "gefaehrdung")
                           + '</div><div data-anker="laerm">' + je_abschnitt(x["row"], laerm_tabelle, sid, "laerm") + "</div>")
    if art == "gruppen":
        if ohne_eigene:
            return None
        return ((gruppen_einleitung() if k["vg"] else "") + zwei_seiten(m, art, lambda x, sid: gruppen_teil(x, k["vg"]))
                + standort_gruppen(k["vg"], k["slug"], k["messungen"]))
    return (fahrzeugzahlen(m) + saettigung_teil(m) + messung_teil(m, k["gleich"], k["index"], k["brueche"]) + "<h3>Diese Straße</h3>"
            + allgemein_teil(k["name"], k["messungen"], k["verz"], m["rel"]))


def gegenverkehr_teil(m):
    """Abschnitt Gegenverkehr: Kennzahlen und Verteilung der Richtung gehend; None, wenn das Gerät keinen aufgezeichnet hat."""
    r = richtung_gehend(m)
    if not r or not r["row"].get("anzahl_fahrzeuge"):
        return None
    return (f"<p>{e(GEHEND_TEXT)}</p>{_verkehr_hinweis(m)}{kennzahlen_tabelle(r['row'])}{histogramm_abschnitt(r['row'])}"
            f'<p><a href="#{e(m["id"])}/analyse/gehend">Nach Tageszeit, Tagen und Wetter filtern</a></p>')


SAETTIGUNG = None  # saettigung.json von ampelphasen.py (main: neben der auswertung.json)


@functools.lru_cache(maxsize=None)
def saettigung_eintraege(pfad=None):
    return saettigung.lesen(pfad or SAETTIGUNG)


def saettigung_von(m):
    """{Richtung: Kennzahlen} einer eigenen Auswertung (saettigung.py), sonst {}: Für einzelne Dateien und Zeiträume der Verwaltung gilt die Schätzung nicht."""
    if not ist_eigene(m):
        return {}
    return saettigung_eintraege().get((m.get("einsatz") or m.get("einsatz_daten") or {}).get("id")) or {}


def saettigung_teil(m):
    """Geschätzte Vollständigkeit der Zählung je Richtung unter „Datenqualität, Lage und Downloads“, auch wo oben kein Hinweis steht."""
    x = saettigung_von(m)
    if not x:
        return ""
    return ("<h4>Nicht erfasste Fahrzeuge (Schätzung)</h4>" + "".join(
        f'<p>{e(vor + saettigung.text(x[r]))}</p>' for r, vor in (("kommend", ""), ("gehend", "Gegenverkehr: ")) if r in x)
        + f'<p class="muted">{e(saettigung.FOLGE)} <a href="{saettigung.DOKU}">Verfahren</a></p>')


def kopf_messung(m):
    """Eintrag für den Kopf der Seite (strassenseite.py), mit der Richtung gehend, wo es sie gibt."""
    x, r = strassenseite.messung(m), richtung_gehend(m)
    x["saettigung"] = saettigung_von(m)
    if r:
        g = strassenseite.messung(dict(m, row=r["row"], zellen=r["zellen"]))
        if (g["zeiten"].get("alle") or {}).get("v85") is not None and (x["zeiten"].get("alle") or {}).get("v85") is not None:
            x["gehend"], x["gehend_text"] = g, f"<p>{e(GEHEND_TEXT)}</p>{_verkehr_hinweis(m)}"
    return x


def teil_name(eintrag_id, art):
    return f"{eintrag_id}-{art}.html"


def _tiefer(inhalt, slug):
    """Verweise eines Abschnitts von der Straßenseite (standorte/) auf seine eigene Datei (standorte/teile/) umrechnen."""
    da = set(re.findall(r' id="([^"]+)"', inhalt))  # Ziele im Abschnitt selbst
    inhalt = re.sub(r' href="#([^"]*)"', lambda x: x.group(0) if x.group(1) in da else f' href="{slug}.html#{x.group(1)}"', inhalt)
    return re.sub(r' (href|src)="(?!https?:|mailto:|data:|#)', r' \1="../', inhalt)


def teilseite(name, slug, art, titel, m, inhalt):
    """Ein Abschnitt als eigene kleine Seite: site/seite.js lädt ihren Inhalt beim Aufklappen in die Straßenseite, ohne JavaScript ist sie über
    einen Verweis erreichbar."""
    datei = teil_name(m["id"], art)
    return (rahmen.anfang(f"{name}: {titel}", f"standorte/teile/{datei}", tiefe="../../", noindex=True, aktiv="karte.html", mehr_head='<script src="../../labor.js"></script>')
            + f'<p class="pfad"><a href="../{slug}.html#{e(m["id"])}">← {e(name)}</a></p>\n<h1>{e(name)}</h1>\n<h2>{e(titel)}</h2>\n<p class="muted">{e(eintrag_titel(m))}</p>\n'
            f'<div id="teil" data-abschnitt-art="{art}">{_tiefer(inhalt, slug)}</div>\n'
            + rahmen.ende("../../", (), ('<script src="../../farbskala.js" defer></script>\n<script src="../../filter.js" defer></script>\n' if "data-filter" in inhalt else "")
                           + ('<script src="../../karte.js" defer></script>\n' if "data-lagekarte" in inhalt else "") + '<script src="../../seite.js" defer></script>'))


def standortseite(name, messungen, verz=None, gleich=None, vg=None, slug=None, index=None, brueche=None, teile=None, start=None, ohne=()):
    """Seite eines Standorts mit allen Auslesungen und Auswertungen. messungen: die Auslesungen, [dict(id, rel, row, meta_messung,
    uhr_abschnitte, zellen, metadaten)], dazu optional "einsatz_eintrag" (eigene Auswertung, die nicht mit der Auslesung zusammenfaellt;
    einsaetze.py), "einsatz_info" und "stadt_eintraege" (staedtische Auswertungen, deren erste Auslesung diese ist).

    Oben steht je eigener Auswertung ein Block (strassenseite.py), darunter „Genauer hinsehen“ mit den Abschnitten für jeden Eintrag. Deren Inhalt
    steht in eigenen Dateien: teile (dict) nimmt sie auf, {Dateiname in standorte/teile/: HTML}.

    slug: Name der Seite (standortgruppen); ihm sind die MS-Gruppen in verhaltensgruppen.json zugeordnet. index: {ID: Name, Datei, Seite} fuer
    Verweise auf andere Seiten; brueche: Zuordnung der Brueche (einsaetze.json); start: start.json, fuer die Messungen in der Naehe."""
    teile = {} if teile is None else teile
    eigene, stadt, auslesungen, stadt_von = [], [], [], {}  # Auslesungen, die die Verwaltung selbst "defekt" nennt, nur als eigene Auswertung
    for m in messungen:
        if m.get("einsatz_eintrag"):
            eigene.append(m["einsatz_eintrag"])
            stadt_von[m["einsatz_eintrag"]["id"]] = m.get("stadt_eintraege") or []
        elif not m.get("ausblenden") and m.get("einsatz_daten"):
            eigene.append(m)  # eigene Auswertung = Auslesung: derselbe Eintrag
        stadt += m.get("stadt_eintraege") or []
        stadt_von[m["id"]] = m.get("stadt_eintraege") or []
        if not m.get("ausblenden") and not (m.get("einsatz_daten") and not m.get("einsatz_eintrag")):
            auslesungen.append(m)
    stadt.sort(key=lambda x: (x["stadt"]["von_zeit"] or "", x["id"]))
    alle = eigene + stadt + auslesungen
    slug = slug or standort_slug(name)
    kontext = {"name": name, "slug": slug, "messungen": messungen, "verz": verz, "gleich": gleich or {}, "vg": vg, "index": index or {}, "brueche": brueche,
               "stadt_von": stadt_von}
    haupt = [kopf_messung(m) for m in eigene or auslesungen or stadt]
    hier = [x for x in ohne if x["seite"] == slug]  # laufende Messungen in dieser Straße (ohne_daten.py)
    for x in haupt:
        strassenseite.begruende(x, start)
        x["vergleich"] = strassenseite.vergleich(x, start)
    vorn = strassenseite.vorauswahl(haupt) if haupt else None
    kopf = haupt[vorn] if haupt else None
    kurz = re.sub("<[^>]+>", "", strassenseite.satz(kopf)) if kopf and (kopf["zeiten"].get("alle") or {}).get("v85") is not None else ""
    z = [rahmen.anfang(
        f"{name}: Tempomessung", f"standorte/{slug}.html", tiefe="../", aktiv="karte.html", klasse="detail strasse",
        beschreibung=f"Geschwindigkeitsmessungen in Neuss, {name}. {kurz}".strip(),
        mehr_head='<link rel="help" type="text/plain" href="../llms.txt" title="Hinweise für Sprachmodelle: Daten je eigener Auswertung unter /daten/, '
                  'nicht je Auslesung">\n<script src="../labor.js"></script>\n' + rahmen.krumen(("Karte und Liste", "karte.html"), (name, f"standorte/{slug}.html"))),
        f'<p class="pfad"><a href="../karte.html">Karte und Liste</a></p>\n<h1>{e(name)}</h1>\n']
    for i in sorted(range(len(haupt)), key=lambda j: j != vorn):  # die Vorauswahl zuerst: ohne JavaScript stehen alle untereinander
        z.append(strassenseite.ansicht(haupt[i], len(haupt), hier))
    z.append(strassenseite.liste(haupt, vorn, hier))
    z += [strassenseite.laufend(x) for x in hier]
    z.append('<section class="genauer"><h2>Genauer hinsehen</h2>')
    for m in messungen:
        if m.get("ausblenden"):
            z.append(strassenseite.klapphinweis("Datei laut Verwaltung fehlerhaft", f'Die Auslesung {e(m["row"]["datei"])} bezeichnet die Verwaltung selbst als fehlerhaft '
                     f'(„{e(m["ausblenden"])}“); sie steht hier nicht als Auslesung. '
                     + ("Ihre Daten gehen nach unserer Zuordnung in die eigene Auswertung ein, die hier steht." if m.get("einsatz_eintrag") else
                        "Ihre Daten gehören nach unserer Zuordnung zu keiner eigenen Auswertung an diesem Standort.")))

    # nicht aufgeführte Auslesungen: Verweise auf sie führen zu ihrer eigenen Auswertung
    versteckt = {m["einsatz_eintrag"]["id"]: m["id"] for m in messungen if m.get("ausblenden") and m.get("einsatz_eintrag")}

    def option(m, text):
        eid = (m.get("einsatz_daten") or {}).get("id")  # eigene Auswertung = Auslesung: auch unter der ID der eigenen Auswertung erreichbar
        auch = eid if eid and eid != m["id"] and not m.get("einsatz_eintrag") else versteckt.get(m["id"])
        return (f'<option value="{e(m["id"])}"' + (f' data-auch="{e(auch)}"' if auch else "")
                + (" selected" if kopf and m["id"] == kopf["id"] else "") + f'>{e(text)}</option>')
    if alle:  # vorn die Messungen, die auch oben stehen; Zeiträume der Verwaltung und einzelne Dateien in einer zweiten Auswahl für Fachleute
        erste = eigene or auslesungen or stadt
        gruppen_ = [("Zeiträume der Verwaltung", [option(m, eintrag_label(m)) for m in stadt if stadt is not erste]),
                    ("Ausgelesene Dateien", [option(m, eintrag_label(m)) for m in auslesungen if auslesungen is not erste])]
        z.append(f'<div class="messwahl" hidden><div class="controls"{" hidden" if len(erste) == 1 else ""}><div><label for="messwahl">Messung</label><select id="messwahl" data-messwahl>'
                 + "".join(option(m, eintrag_titel(m)) for m in erste) + "</select></div></div>")
        if any(o for _, o in gruppen_):
            z.append('<details class="frage"><summary>Für Fachleute: Zeiträume der Verwaltung und einzelne Dateien</summary>'
                     '<p>Die Messungen auf dieser Seite folgen unserer Zuordnung: wann das Gerät tatsächlich hier hing. Die Abschnitte gibt es auch für den Zeitraum, den die '
                     f'Verwaltung nennt, und für jede ausgelesene Datei (<a href="{REPO}/blob/main/docs/auswertungen.md">Unterschied</a>).</p>'
                     '<div class="controls"><div><label for="fachwahl">Abschnitte zeigen für</label><select id="fachwahl" data-fachwahl><option value="">die Messung oben</option>'
                     + "".join(f'<optgroup label="{e(t)}">' + "".join(o) + "</optgroup>" for t, o in gruppen_ if o) + "</select></div></div></details>"
                     '<p class="notice" role="note" data-fachhinweis hidden>Die Abschnitte zeigen jetzt die Auswahl für Fachleute, nicht die Messung oben auf der Seite. <a data-fachwerkzeug>Kennzahlen und Verteilung dafür</a></p>')
        z.append("</div>")
    for art, titel in ABSCHNITTE:
        verweise = []
        for m in alle:
            inhalt = abschnitt_inhalt(art, m, kontext)
            if inhalt:
                teile[teil_name(m["id"], art)] = teilseite(name, slug, art, titel, m, inhalt)
                verweise.append(f'<li><a href="teile/{e(teil_name(m["id"], art))}" data-eintrag="{e(m["id"])}">{e(eintrag_titel(m))}</a></li>')
        if verweise and art in OBEN:
            z.append(f'<details class="tiefer" data-ohne-skript data-oben="{art}"><summary>{e(titel)}</summary><ul class="links">{"".join(verweise)}</ul></details>')
        elif verweise:
            z.append(f'<details class="tiefer{" labor" if art in LABOR_ABSCHNITTE else ""}" id="r-{art}" data-reiter="{art}"><summary>{e(titel)}</summary>'
                     f'<ul class="links teil-verweise">{"".join(verweise)}</ul><div class="teil-inhalt"></div></details>')
    z.append("</section>")
    z.append(strassenseite.nachbarn_html(slug, start, ohne))
    mit_filter = any("data-filter" in t for t in teile.values())
    z.append(rahmen.ende("../", (("Herkunft der Metadaten", f"{REPO}/blob/main/docs/metadaten.md"),),
                         ('<script src="../farbskala.js" defer></script>\n<script src="../filter.js" defer></script>\n' if mit_filter else "") + '<script src="../karte.js" defer></script>\n<script src="../seite.js" defer></script>'))
    return "".join(z)


def messung_eintrag(rel, row, metadaten, uhr_dateien, zellen):
    meta_standort = (metadaten.get("standorte") or {}).get(rel) or {}
    meta_messung = next((m for m in meta_standort.get("messungen", []) if m["datei"] == row["datei"]), None)
    return {"id": messung_id(rel, row["datei"]), "rel": rel, "row": row, "meta_messung": meta_messung, "metadaten": metadaten,
            "uhr_abschnitte": (uhr_dateien.get(f'{rel}/{row["datei"]}') or {}).get("abschnitte", []), "zellen": (zellen or {}).get(row["datei"])}


def _beginn(m):
    bz = (m["row"].get("bereinigt") or {}).get("messzeitraum") or m["row"].get("messzeitraum") or {}
    return (bz.get("start") or "9999", m["rel"], m["row"]["datei"])


def seite(rel, rows, meta_standort, uhr_dateien, zellen=None, verz=None, gleich=None, vg=None, mit_teilen=True):
    """Seite für einen einzelnen Ordner (für Tests und Aufrufe ohne Standortgruppen); mit_teilen: ihre Abschnitte dahinter."""
    metadaten = {"standorte": {rel: meta_standort or {}}}
    messungen = sorted((messung_eintrag(rel, r, metadaten, uhr_dateien, zellen) for r in rows), key=_beginn)
    st = (meta_standort or {}).get("standort") or {}
    teile = {}
    haupt = standortseite(st.get("strasse") or bereinige(rel), messungen, verz, gleich, vg, standort_slug(rel), teile=teile)
    return haupt + "".join(teile.values()) if mit_teilen else haupt


def weiterleitung(ziel, titel):
    return (f'<!doctype html>\n<html lang="de">\n<head>\n<meta charset="utf-8">\n<title>{e(titel)} – {e(rahmen.NAME)}</title>\n'
            f'<meta http-equiv="refresh" content="0; url={e(ziel)}">\n<link rel="canonical" href="{e(ziel)}">\n</head>\n<body>\n'
            f'<p>Diese Seite ist umgezogen: <a href="{e(ziel)}">{e(titel)}</a>.</p>\n</body>\n</html>\n')


def lade_zellen(ordner, rel, rows):
    """Zellendaten (<datei>.zellen.json von dsd2csv.py) der Auslesungen eines Standorts: {Dateiname: Daten}."""
    erg = {}
    for r in rows:
        pfad = os.path.join(ordner or "", rel, os.path.splitext(r["datei"])[0] + ".zellen.json")
        if ordner and os.path.exists(pfad):
            with open(pfad, encoding="utf-8") as fh:
                erg[r["datei"]] = json.load(fh)
    return erg


def _metrik(d):
    """Kennzahlen einer Auswahl (Datei, Abschnitt oder Tageszeit) für die Übersicht, wie die Spalten von summary.csv."""
    g, h, r = d.get("geschwindigkeit_kmh") or {}, d.get("einhaltung") or {}, d.get("raten") or {}
    return {"n": d.get("anzahl_fahrzeuge"), "mittel": g.get("mittel"), "v85": g.get("v85"), "v95": g.get("v95"), "v99": g.get("v99"),
            "qual": h.get("qualifizierte_einhaltungsquote_prozent"),
            "proStunde": r.get("fahrzeuge_je_stunde"), "ueber": r.get("ueber_limit_plus_toleranz_je_stunde"), "risiko": r.get("zusatzrisiko_je_stunde")}


def _metriken(d, teil, roh=None):
    """Kennzahlen je Zeitraum der Übersicht (index.html): alle Fahrzeuge (nach Abzug des Rauschbodens, roh: der Datei) und die Tageszeiten.

    Ein Abschnitt zählt nur Fahrzeuge mit nutzbarer Zeit; „roh“ und „bereinigt“ sind dort gleich."""
    m = {"roh": _metrik(roh or d), "bereinigt": _metrik(d)}
    for k in ("proStunde", "ueber", "risiko"):  # Raten brauchen vollstaendig aufgezeichnete Stunden: auch die Rohdaten zeigen die der nutzbaren Zeit
        m["roh"][k] = m["bereinigt"][k]
    for k, t in (teil or {}).items():
        m[k] = _metrik(t)
    return m


def abschnitte_uebersicht(auswertung, uebersicht):
    """Eine Zeile je Abschnitt aller Auslesungen für die Ansicht „Abschnitte“ der Übersicht (abschnitte.json).

    Auslesungen ohne erkannten Bruch (oder ohne mögliche Suche) stehen als ein Abschnitt da, damit nichts fehlt."""
    out = []
    for r in auswertung["standorte"]:
        u = uebersicht.get(f'{r["standort"]}/{r["datei"]}') or {}
        if u.get("defekt"):  # von der Verwaltung selbst als defekt bezeichnet: nicht aufgefuehrt
            continue
        liste = (r.get("abschnitte") or {}).get("liste") or []
        bz = (r.get("bereinigt") or {}).get("messzeitraum") or r.get("messzeitraum") or {}
        basis = {"standort": r["standort"], "ort": u.get("standort"), "seite": f'{u["seite"]}/daten' if u.get("seite") else None,
                 "verwaltung": u.get("verwaltung") or [], "datei": r["datei"], "limit": r.get("tempolimit_kmh"), "anzahl": len(liste) or 1,
                 "verdeckt": bool(u.get("verdeckt")), "limitwechsel": u.get("limitwechsel"), "verkehrsfluss": u.get("verkehrsfluss"), "ohne_wertung": bool(u.get("ohne_wertung"))}
        if not liste:
            von, bis = (bz.get("start") or "")[:10], (bz.get("ende") or "")[:10]
            tage = (datetime.date.fromisoformat(bis) - datetime.date.fromisoformat(von)).days + 1 if von and bis else None
            pruef = (r.get("abschnitte") or {}).get("geprueft")
            out.append(dict(basis, nr=1, von=von, bis=bis, tage=tage, bruch=None,
                            hinweis="" if pruef is False else "kein Bruch erkannt", metriken=_metriken(r.get("bereinigt") or r, r.get("teilzeitraeume"), r)))
            continue
        for a in liste:
            out.append(dict(basis, nr=a["nr"], von=a["von"], bis=a["bis"], tage=a["tage"], bruch=(a.get("beginn") or {}).get("wahrscheinlichkeit"),
                            hinweis="", metriken=_metriken(a, a.get("teilzeitraeume"))))
    return out


def bauen(auswertung, metadaten, uhr, ziel, zellen_ordner=None, adressen=None, verhalten=None, einsaetze=None, ohne=None):
    """Eine Seite je Standort, Weiterleitungen von den alten Seiten je Ordner und uebersicht.json für die Übersichtsseite.

    einsaetze: Pfad zu einsaetze.json (einsaetze.py); dann gibt es eigene und staedtische Auswertungen auf den Seiten, eigen-uebersicht.json,
    stadt-uebersicht.json und brueche.html. ohne: laufende Messungen (Standard: ohne_daten.eintraege, wenn Messungen in start.json zählen)."""
    einhaltung.streiche_auslesungen(auswertung)
    ein, ein_zellen = einsaetze_laden(einsaetze)
    stadt_von = collections.defaultdict(list)  # erste Auslesung -> staedtische Auswertungen
    for s in (ein or {}).get("staedtische", []):
        stadt_von[s["auslesungen"][0]].append(s)
        STADT_TITEL[s["id"]] = stadt_label_text(s)
    ein_von = {x["messung"]: x for x in (ein or {}).get("einsaetze", [])}
    brueche = (ein or {}).get("brueche", [])
    defekt = (ein or {}).get("defekt") or {}  # Auslesungen, die die Verwaltung selbst "defekt" nennt: nur als eigene Auswertung
    ohne_von = {o["messung"]: o for o in (ein or {}).get("messungen_ohne_einsatz", [])}
    verz = standorte.Verzeichnis.laden(adressen) if adressen and os.path.exists(adressen) else None
    vg = None
    if verhalten and os.path.exists(verhalten):
        with open(verhalten, encoding="utf-8") as fh:
            vg = json.load(fh)
        if not (vg.get("uebersicht") or {}).get("mit_modell"):  # ohne numpy gibt es kein Modell: keine leeren Gruppenseiten
            vg = None
    for alt in ("verhaltensgruppen.html", "verhaltensgruppen-kurz.json"):  # Reste eines frueheren Laufs mit numpy
        if not vg and os.path.exists(os.path.join(ziel, alt)):
            os.remove(os.path.join(ziel, alt))
    # Tage der Brüche je Auslesung, um Brüche am selben Tag an anderen Standorten zu nennen
    gleich = {(r["standort"], r["datei"]): [ab["beginn"]["datum"] for ab in (r.get("abschnitte") or {}).get("liste", []) if ab["beginn"]["art"] == "Bruch"]
              for r in auswertung["standorte"]}
    je_ordner = collections.OrderedDict()
    for row in auswertung["standorte"]:
        je_ordner.setdefault(row["standort"], []).append(row)
    os.makedirs(os.path.join(ziel, "standorte", "teile"), exist_ok=True)
    geschrieben = set()  # Dateien in standorte/teile/; was ein früherer Lauf dort ließ, wird am Ende gelöscht
    seiten, uebersicht, neue = {}, {}, set()
    gruppen_ = standortgruppen(auswertung, metadaten)
    start = None  # Zahlen ueber alle Messstellen (stadtzahlen.py laeuft vorher), fuer die Messungen in der Naehe
    if os.path.exists(os.path.join(ziel, "start.json")):
        with open(os.path.join(ziel, "start.json"), encoding="utf-8") as fh:
            start = json.load(fh)
    if ohne is None:
        ohne = ohne_daten.eintraege(start) if start and start.get("messungen_gezaehlt") else []  # sonst Probelauf ohne Karte
    slug_von, index = {}, {}
    for slug, name, rels in gruppen_:
        neue.add(slug)
        for rel in rels:
            slug_von[rel] = slug
            for r in je_ordner[rel]:
                mid = messung_id(rel, r["datei"])
                x = ein_von.get(mid)
                eigen = x["id"] if x and (x["status"] != "identisch" or mid in defekt) else None
                index[mid] = {"slug": slug, "name": name, "datei": r["datei"], "einsatz": eigen}
                if x:  # eigene Auswertung = Auslesung: der Verweis fuehrt zur Auslesung
                    index[x["id"]] = {"slug": slug, "name": name, "datei": r["datei"], "ziel": eigen or mid}
                for s in stadt_von.get(mid, []):
                    index[s["id"]] = {"slug": slug, "name": name, "datei": r["datei"]}
    dazu = sorted({x["seite"] for x in ohne} - neue)  # Straßen, in denen erst eine Messung läuft
    neue.update(dazu)
    for slug in dazu:
        with open(os.path.join(ziel, "standorte", slug + ".html"), "w", encoding="utf-8", newline="\n") as fh:
            fh.write(strassenseite.neue_seite(slug, start, ohne))
        seiten[slug] = []
    for slug, name, rels in gruppen_:
        messungen = []
        for rel in rels:
            rows = je_ordner[rel]
            zellen = lade_zellen(zellen_ordner, rel, rows)
            messungen += [messung_eintrag(rel, r, metadaten, uhr["dateien"], zellen) for r in rows]
        messungen.sort(key=_beginn)
        for m in messungen:
            x = ein_von.get(m["id"])
            if x:
                m["einsatz_daten"] = x
            if m["id"] in defekt:
                m["ausblenden"] = defekt[m["id"]]
            if m["id"] in ohne_von:
                m["ohne_einsatz"] = ohne_von[m["id"]]
            if stadt_von.get(m["id"]):
                m["stadt_eintraege"] = [stadt_eintrag(s, m, ein_zellen) for s in stadt_von[m["id"]] if s.get("kennzahlen")]
            if x and (x["status"] != "identisch" or m["id"] in defekt):
                m["einsatz_info"] = x
                m["einsatz_eintrag"] = einsatz_eintrag(x, m, ein_zellen)
            elif x and (x.get("kennzahlen") or {}).get("verhalten"):  # eigene Auswertung = Auslesung: ihre Verhaltensgruppen
                m["row"] = dict(m["row"], verhalten=x["kennzahlen"]["verhalten"])
                ez = ein_zellen.get(x["id"]) or {}
                vz = {d.get("nr", 1): d["verhalten"] for d in (ez.get("abschnitte") or [ez]) if d.get("verhalten")}
                if m["zellen"] and vz:
                    m["zellen"] = dict(m["zellen"])
                    if m["zellen"].get("abschnitte"):
                        m["zellen"]["abschnitte"] = [dict(d, verhalten=vz[d["nr"]]) if d["nr"] in vz else d for d in m["zellen"]["abschnitte"]]
                    elif vz.get(1):
                        m["zellen"]["verhalten"] = vz[1]
            if x and not m.get("einsatz_eintrag"):  # eigene Auswertung = Auslesung: ihre Kennzahlen (ohne Regenstunden) und Zellen
                m["row"] = mit_einsatz_kennzahlen(m["row"], x)
                if m["zellen"]:
                    m["zellen"] = mit_ampelscheiben(m["zellen"], ein_zellen.get(x["id"]) or {})
        teile = {}
        with open(os.path.join(ziel, "standorte", slug + ".html"), "w", encoding="utf-8", newline="\n") as fh:
            fh.write(standortseite(name, messungen, verz, gleich, vg, slug, index, brueche, teile, start, ohne))
        for datei, inhalt in teile.items():
            geschrieben.add(datei)
            with open(os.path.join(ziel, "standorte", "teile", datei), "w", encoding="utf-8", newline="\n") as fh:
                fh.write(inhalt)
        seiten[slug] = rels
        for m in messungen:
            verw = [v.get("bezeichnung") for v in (m["meta_messung"] or {}).get("verwaltung", []) if v.get("bezeichnung")]
            uebersicht[f'{m["rel"]}/{m["row"]["datei"]}'] = {"seite": f"standorte/{slug}.html#{m['id']}", "standort": name, "verwaltung": verw}
            if m["row"].get("einhaltung_erst_ab_kmh"):  # die Tabelle liest die Werte der Datei aus summary.csv
                uebersicht[f'{m["rel"]}/{m["row"]["datei"]}']["ohne_einhaltung"] = True
            if m.get("ausblenden"):  # die Uebersicht fuehrt die Auslesung nicht auf
                uebersicht[f'{m["rel"]}/{m["row"]["datei"]}']["defekt"] = m["ausblenden"]
            if ((m["meta_messung"] or {}).get("geraet") or {}).get("verdeckte_messung"):  # Display ohne Anzeige (DSD-Flag)
                uebersicht[f'{m["rel"]}/{m["row"]["datei"]}']["verdeckt"] = True
            grenze = limitwechsel.pruefe(m["rel"], m["row"].get("tempolimit_kmh"))
            if grenze:  # Warnzeichen in der Tabelle
                uebersicht[f'{m["rel"]}/{m["row"]["datei"]}']["limitwechsel"] = grenze["text"]
                uebersicht[f'{m["rel"]}/{m["row"]["datei"]}']["ohne_wertung"] = grenze["stufe"] == "belegt"
            fluss = verkehrsfluss.pruefe(m["rel"])
            if fluss["stufe"] == "stark":
                uebersicht[f'{m["rel"]}/{m["row"]["datei"]}']["verkehrsfluss"] = fluss["text"]
        for rel in rels:  # alte Adresse je Ordner -> neue Seite
            alt = standort_slug(rel)
            if alt not in neue:
                erste = next(m for m in messungen if m["rel"] == rel)
                with open(os.path.join(ziel, "standorte", alt + ".html"), "w", encoding="utf-8", newline="\n") as fh:
                    fh.write(weiterleitung(f"{slug}.html#{erste['id']}", name))
    for alt in os.listdir(os.path.join(ziel, "standorte", "teile")):
        if alt.endswith(".html") and alt not in geschrieben:
            os.remove(os.path.join(ziel, "standorte", "teile", alt))
    with open(os.path.join(ziel, "uebersicht.json"), "w", encoding="utf-8", newline="\n") as fh:
        json.dump(uebersicht, fh, ensure_ascii=False, separators=(",", ":"))
    with open(os.path.join(ziel, "abschnitte.json"), "w", encoding="utf-8", newline="\n") as fh:
        json.dump(abschnitte_uebersicht(auswertung, uebersicht), fh, ensure_ascii=False, separators=(",", ":"))
    if ein:  # Auswertungen fuer die Uebersicht und die Seite der Brueche
        with open(os.path.join(ziel, "eigen-uebersicht.json"), "w", encoding="utf-8", newline="\n") as fh:
            json.dump(einsaetze_uebersicht(ein, auswertung, uebersicht, slug_von), fh, ensure_ascii=False, separators=(",", ":"))
        with open(os.path.join(ziel, "stadt-uebersicht.json"), "w", encoding="utf-8", newline="\n") as fh:
            json.dump(stadt_uebersicht(ein, auswertung, uebersicht, slug_von), fh, ensure_ascii=False, separators=(",", ":"))
        with open(os.path.join(ziel, "brueche.html"), "w", encoding="utf-8", newline="\n") as fh:
            fh.write(brueche_seite(ein, {k: dict(v, slug="standorte/" + v["slug"]) for k, v in index.items()}))
    if vg:  # Übersicht der Stadtgruppen und ihre Kurzfassung für index.html
        with open(os.path.join(ziel, "verhaltensgruppen.html"), "w", encoding="utf-8", newline="\n") as fh:
            fh.write(verhaltensgruppen_seite(vg))
        with open(os.path.join(ziel, "verhaltensgruppen-kurz.json"), "w", encoding="utf-8", newline="\n") as fh:
            json.dump(verhaltensgruppen_kurz(vg), fh, ensure_ascii=False, separators=(",", ":"))
    return seiten


def main():
    hier = os.path.dirname(os.path.abspath(__file__))
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--auswertung", required=True, help="auswertung.json von dsd2csv.py")
    ap.add_argument("--metadaten", default=os.path.join(hier, "belege", "metadaten.json"))
    ap.add_argument("--uhr", default=os.path.join(hier, "belege", "uhr-bewertung.json"))
    ap.add_argument("--adressen", default=os.path.join(hier, "belege", "neuss-adressen.csv"), help="Hauskoordinaten für die Häuser auf der Lagekarte")
    ap.add_argument("--verhalten", help="Verhaltensgruppen (stadtgruppen.py; Standard: verhaltensgruppen.json neben der auswertung.json), optional")
    ap.add_argument("--ziel", required=True, help="Ausgabeordner (die Seiten landen in <ziel>/standorte/)")
    ap.add_argument("--zellen", help="Ordner mit den .zellen.json von dsd2csv.py (Standard: Ordner der auswertung.json)")
    ap.add_argument("--einsaetze", help="einsaetze.json von einsaetze.py (Standard: neben der auswertung.json, falls vorhanden)")
    ap.add_argument("--takt", help="ampeltakt.json von ampelphasen.py (Standard: neben der auswertung.json, falls vorhanden)")
    a = ap.parse_args()
    global AMPELTAKT, SAETTIGUNG
    daten = []
    for pfad in (a.auswertung, a.metadaten, a.uhr):
        with open(pfad, encoding="utf-8") as fh:
            daten.append(json.load(fh))
    ordner = os.path.dirname(os.path.abspath(a.auswertung))
    AMPELTAKT = a.takt or os.path.join(ordner, "ampeltakt.json")
    SAETTIGUNG = os.path.join(ordner, "saettigung.json")
    slugs = bauen(*daten, a.ziel, a.zellen or ordner, a.adressen, a.verhalten or os.path.join(ordner, "verhaltensgruppen.json"),
                  a.einsaetze or os.path.join(ordner, "einsaetze.json"))
    print(f"{len(slugs)} Standortseiten in {os.path.join(a.ziel, 'standorte')}", file=sys.stderr)


if __name__ == "__main__":
    main()
