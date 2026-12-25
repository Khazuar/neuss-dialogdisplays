# SPDX-License-Identifier: MIT
"""Meldet geaenderte Seiten an Suchmaschinen, die IndexNow auswerten (https://www.indexnow.org/, unter anderem Bing). Google nimmt nicht teil.

Aufruf in pages.yml, der Schluessel steht in der Umgebungsvariable INDEXNOW_KEY:
  python3 -I indexnow.py --ziel _site            nach dem Bau: vergleicht mit der veroeffentlichten Seite und nennt die Aenderungen
  python3 -I indexnow.py --melden "$LISTE"       nach dem Veroeffentlichen: meldet diese Adressen

Der Bau schreibt nach _site:
  <Schluessel>.txt    beweist den Suchmaschinen, dass die Meldung vom Betreiber der Seite kommt
  seitenstand.json    Pruefsumme des sichtbaren Textes je Seite; der naechste Bau vergleicht damit
Gemeldet werden nur Seiten aus der Sitemap, deren Text neu, geaendert oder entfernt ist: Eine Aenderung an Gestaltung oder Skripten zaehlt nicht.
Ohne Schluessel (Fork, lokaler Bau) geschieht nichts.
"""
import argparse
import hashlib
import html
import json
import os
import re
import sys
import urllib.error
import urllib.parse
import urllib.request

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))  # python -I nimmt das Skriptverzeichnis nicht auf
from rahmen import BASIS  # noqa: E402

DIENST = "https://api.indexnow.org/indexnow"
STAND = "seitenstand.json"
KENNUNG = {"User-Agent": "datenauswertung/1.0"}


def schluessel():
    """Schluessel aus der Umgebung; None, wenn keiner gesetzt ist. Er wird Teil eines Dateinamens, darum streng geprueft."""
    s = os.environ.get("INDEXNOW_KEY", "").strip()
    if s and not re.fullmatch(r"[A-Za-z0-9-]{8,128}", s):
        sys.exit("INDEXNOW_KEY: erlaubt sind 8 bis 128 Zeichen aus a-z, A-Z, 0-9 und -")
    return s or None


def pruefsumme(seite):
    """Pruefsumme von Titel und sichtbarem Text, ohne Skripte, Gestaltung und Auszeichnung."""
    text = re.sub(r"(?is)<(script|style)\b.*?</\1\s*>|<!--.*?-->", " ", seite)
    text = " ".join(html.unescape(re.sub(r"<[^>]*>", " ", text)).split())
    return hashlib.sha256(text.encode("utf-8")).hexdigest()[:16]


def stand(ziel):
    """{Pfad: Pruefsumme} der HTML-Seiten in der Sitemap; der Pfad der Startseite ist leer."""
    with open(os.path.join(ziel, "sitemap.xml"), encoding="utf-8") as f:
        pfade = [html.unescape(u)[len(BASIS):] for u in re.findall("<loc>(.*?)</loc>", f.read())]
    ergebnis = {}
    for p in pfade:
        datei = p + "index.html" if p == "" or p.endswith("/") else p
        if datei.endswith(".html"):
            with open(os.path.join(ziel, *datei.split("/")), encoding="utf-8") as f:
                ergebnis[p] = pruefsumme(f.read())
    return ergebnis


def aenderungen(alt, neu):
    """Neue, geaenderte und entfernte Pfade."""
    return sorted(p for p in set(alt) | set(neu) if alt.get(p) != neu.get(p))


def veroeffentlichter_stand():
    """Stand der Seite im Netz; leer beim ersten Mal, dann gelten alle Seiten als neu."""
    try:
        with urllib.request.urlopen(urllib.request.Request(BASIS + STAND, headers=KENNUNG), timeout=30) as r:
            return json.loads(r.read().decode("utf-8"))
    except (urllib.error.URLError, OSError, ValueError) as fehler:
        print(f"Kein veröffentlichter Stand ({fehler}), alle Seiten gelten als neu", file=sys.stderr)
        return {}


def bauen(ziel, key, alt):
    neu = stand(ziel)
    with open(os.path.join(ziel, key + ".txt"), "w", encoding="utf-8", newline="\n") as f:
        f.write(key)
    with open(os.path.join(ziel, STAND), "w", encoding="utf-8", newline="\n") as f:
        json.dump(neu, f, ensure_ascii=False, indent=0, sort_keys=True)
    return aenderungen(alt, neu)


def meldung(pfade, key):
    return {"host": urllib.parse.urlsplit(BASIS).netloc, "key": key, "keyLocation": f"{BASIS}{key}.txt", "urlList": [BASIS + p for p in pfade]}


def melden(pfade, key):
    daten = json.dumps(meldung(pfade, key)).encode("utf-8")
    anfrage = urllib.request.Request(DIENST, data=daten, headers=dict(KENNUNG, **{"Content-Type": "application/json; charset=utf-8"}))
    with urllib.request.urlopen(anfrage, timeout=30) as r:  # 200 angenommen, 202 angenommen, Schluessel wird noch geprueft; sonst HTTPError
        return r.status


def main():
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    was = ap.add_mutually_exclusive_group(required=True)
    was.add_argument("--ziel", help="gebauter Seitenordner (_site); schreibt die Aenderungen nach GITHUB_OUTPUT")
    was.add_argument("--melden", metavar="LISTE", help="JSON-Liste der Pfade aus dem Bau")
    a = ap.parse_args()
    key = schluessel()
    if not key:
        print("INDEXNOW_KEY fehlt, es wird nichts gemeldet")
        return
    if a.ziel:
        pfade = bauen(a.ziel, key, veroeffentlichter_stand())
        print(f"{len(pfade)} Seiten neu, geändert oder entfernt")
        if os.environ.get("GITHUB_OUTPUT"):
            with open(os.environ["GITHUB_OUTPUT"], "a", encoding="utf-8") as f:
                f.write("seiten=" + json.dumps(pfade) + "\n")
        return
    pfade = json.loads(a.melden or "[]")
    if not pfade:
        print("Keine Änderung zu melden")
        return
    try:
        print(f"{len(pfade)} Seiten gemeldet, Antwort {melden(pfade, key)}")
    except urllib.error.URLError as fehler:
        sys.exit(f"IndexNow hat die Meldung nicht angenommen: {fehler}")


if __name__ == "__main__":
    main()
