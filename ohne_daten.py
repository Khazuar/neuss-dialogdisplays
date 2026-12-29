# SPDX-License-Identifier: MIT
# Copyright (c) 2026 Fabian Grewing
"""Laufende Messungen: Displaystandorte, die gemeldet sind, für die aber noch keine DSD-Datei vorliegt (belege/ohne-daten.json).

eintraege() berechnet Lage (standorte.py) und Straßenseite; seiten_bauen.py, startseite_bauen.py und ortsverzeichnis.py zeigen sie zusammen mit den
Messungen. In start.json und unter /daten/ stehen sie nicht: Keine Zahl der Seite zählt sie mit. Auf der Seite heißen sie „Messung läuft“ oder,
wenn das Display schon weg ist (abgehaengt), „Daten stehen aus“; „ohne Daten“ ist nur der interne Name. Ablauf: docs/standorte.md.
"""
import json
import os
import re

import standorte
from dsd2csv import standort_slug

HIER = os.path.dirname(os.path.abspath(__file__))
PFAD = os.path.join(HIER, "belege", "ohne-daten.json")
ADRESSEN = os.path.join(HIER, "belege", "neuss-adressen.csv")
LAEUFT, STEHT_AUS = "Messung läuft", "Daten stehen aus"
PFLICHT = ("id", "strasse", "hausnummer", "aufnahme", "beschriftung", "kopie", "geraet", "fahrtrichtung", "tempolimit", "abgehaengt")


def laden(pfad=PFAD):
    """(Einträge, Rechtehinweis der Fotos) aus der Belegdatei; ([], "") ohne Datei."""
    if not os.path.exists(pfad):
        return [], ""
    with open(pfad, encoding="utf-8") as fh:
        d = json.load(fh)
    return d["eintraege"], d.get("rechte") or ""


def lage(x, verz):
    """Standort wie bei jeder Messung: aus Straße und Hausnummer, sonst der ganzen Straße; von Hand angegebene Mastkoordinaten gehen vor."""
    hinweise = []
    if x.get("punkt"):
        hinweise.append(dict(x["punkt"], art="punkt", stufe="manuell", strasse=x["strasse"], text="Mast, von Hand angegeben"))
    st = standorte.bestimme(x["strasse"] + (f' {x["hausnummer"]}' if x["hausnummer"] else ""), verz, hinweise)
    if st is None:
        raise ValueError(f'{x["id"]}: {x["strasse"]} steht nicht im Adressverzeichnis')
    if hinweise and st["methode"] != "punkt":
        raise ValueError(f'{x["id"]}: Punkt verworfen ({"; ".join(v["grund"] for v in st["nicht_verwendet"])})')
    return st


def seite_von(st, start):
    """Vorhandene Straßenseite, zu der der Standort gehört, oder None: unter den Seiten derselben Straße die nächstgelegene, zuerst solche, deren
    Lagekreis sich mit seinem überlappt. Einträge ohne Daten ändern so keine Adresse (seiten_bauen.standortgruppen kennt sie nicht)."""
    beste = None
    for m in (start or {}).get("messungen") or ():
        if standorte.schluessel(m["name"].split(" (")[0]) != standorte.schluessel(st["strasse"]):
            continue
        weit = float("inf")
        if m["breite"]:
            weit = standorte.abstand(standorte.wgs84_zu_utm32(m["breite"], m["laenge"]), (st["utm32_ost"], st["utm32_nord"]))
        rang = (weit > st["unsicherheit_m"] + (m["unsicherheit_m"] or 0), weit, m["seite"])
        beste = min(beste or rang, rang)
    return beste[2] if beste else None


def eintraege(start, verz=None, roh=None):
    """Fertige Einträge, nach Straße geordnet. start: start.json (stadtzahlen.py), für die Zuordnung zu vorhandenen Seiten; verz:
    standorte.Verzeichnis; roh: Einträge statt der Belegdatei (Tests)."""
    liste, rechte = laden() if roh is None else (roh, "")
    if not liste:
        return []
    verz = verz or standorte.Verzeichnis.laden(ADRESSEN)
    out = []
    for x in liste:
        st = lage(x, verz)
        seite = seite_von(st, start)
        blick = {"blick_zu": x["punkt"]["blick_zu"]} if (x.get("punkt") or {}).get("blick_zu") else {}
        out.append({"id": x["id"], "name": x["strasse"], "seite": seite or standort_slug(x["strasse"]), "neu": seite is None, "hausnummer": x["hausnummer"],
                    "tag": x["aufnahme"][:10], "beschriftung": x["beschriftung"], "kopie": x["kopie"], "korrektur": x.get("korrektur"), "rechte": rechte,
                    "richtung": x["fahrtrichtung"], "limit": x["tempolimit"], "laeuft": not x["abgehaengt"], "status": STEHT_AUS if x["abgehaengt"] else LAEUFT,
                    "breite": st["breite"], "laenge": st["laenge"], "unsicherheit_m": st["unsicherheit_m"], "ausrichtung": dict(st.get("ausrichtung") or {}, **blick)})
    return sorted(out, key=lambda x: (standorte.schluessel(x["name"]), x["tag"], x["id"]))


def tag_de(s):
    return f"{int(s[8:10])}.{int(s[5:7])}.{s[:4]}"


def foto_vom(x):
    return f'Foto vom {tag_de(x["tag"])}'


def adresse(x, tiefe=""):
    """Wie startseite_bauen.adresse; auf einer Seite nur für diese Messung ohne Sprungmarke, damit sie oben beginnt."""
    return f'{tiefe}standorte/{x["seite"]}.html' + ("" if x["neu"] else "#" + x["id"])


def zusatz(ohne):
    """„, dazu 9 laufende Messungen“ für den Satz mit der Zahl der Messungen; leer, wenn keine läuft. site/start.js: zaehltext."""
    n = sum(x["laeuft"] for x in ohne)
    return "" if not n else ", dazu eine laufende Messung" if n == 1 else f", dazu {n} laufende Messungen"


def korrektur_text(f):
    """Satz am Foto, wenn in der Beschriftung im Bild ein falscher Name steht (Feld korrektur, auch in belege/fotos.json); sonst leer."""
    k = f.get("korrektur")
    if not k:
        return ""
    m = re.search(re.escape(k["im_bild"]) + r"(\s+\d+(?:\s?[a-z](?!\w))?)?", f["beschriftung"])
    nr = (m.group(1) or "") if m else ""
    artikel = "die " if re.search(r"(straße|allee|gasse)$", k["richtig"], re.I) else "der " if re.search(r"(weg|platz|ring|damm|wall)$", k["richtig"], re.I) else ""
    return f'Im Bild steht „{k["im_bild"]}{nr}“. Laut Verwaltung ist das ein Schreibfehler, gemeint ist {artikel}{k["richtig"]}{nr}.'
