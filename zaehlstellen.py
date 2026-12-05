#!/usr/bin/env python3
# SPDX-License-Identifier: MIT
# Copyright (c) 2026 Fabian Grewing
"""Radzaehlstellen aus dem Open-Data-Portal des Rhein-Kreises Neuss: erzeugt belege/zaehlstellen.json (docs/zaehlstellen.md).

Zaehlstellen messen keine Geschwindigkeit, sondern zaehlen Raeder je Stunde. Sie dienen als Reihen mit belegtem Radverkehr, an denen
sich das Verhalten von Verhaltensgruppen (Wetter, Kalender, Tagesgang) messen laesst (docs/verhalten.md, Reihen).

Quellen (Opendatasoft, https://opendata.rhein-kreis-neuss.de):
  - stadt-neuss-radzaehlstelle-radschnellweg-hammer-landstrasse: Stadt Neuss, CC BY-SA 4.0 (Namensnennung, Weitergabe unter gleichen
    Bedingungen). Deshalb steht die ganze Datei belege/zaehlstellen.json unter CC BY-SA 4.0.
  - eco-counter-data: Rhein-Kreis Neuss, CC0 (Kanaele je Zaehlstelle; hier nur die beiden Radkanaele in Meerbusch).

Zeitangabe der Quelle: UTC, Beginn der Stunde. Gespeichert wird je Ortszeit-Tag eine Liste von 24 Zaehlungen (null: kein Wert). An
der Umstellung auf Sommerzeit hat ein Tag 23 Stunden (eine null), an der Rueckstellung 25 (die doppelte Stunde wird addiert).
Tage, an denen eine Zaehlstelle insgesamt 0 zaehlt, gelten als Ausfall (null), nicht als Tag ohne Raeder.

  python3 -I zaehlstellen.py --von 2022-03-01 -o belege/zaehlstellen.json
"""
import argparse
import collections
import csv
import datetime as dt
import io
import json
import os
import sys
import urllib.parse
import urllib.request

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))  # python -I nimmt das Skriptverzeichnis nicht auf
import dsd2csv  # noqa: E402  (utc_versatz_h)

PORTAL = "https://opendata.rhein-kreis-neuss.de/api/explore/v2.1/catalog/datasets"
KENNUNG = "Mozilla/5.0 (compatible; datenauswertung)"
REIHEN = {
    "Z-RS5": {"name": "Radschnellweg RS5, Hammer Landstraße (Neuss)", "datensatz": "stadt-neuss-radzaehlstelle-radschnellweg-hammer-landstrasse",
              "herausgeber": "Stadt Neuss", "lizenz": "CC BY-SA 4.0", "lizenz_url": "https://creativecommons.org/licenses/by-sa/4.0/",
              "ort": [51.2014314, 6.7041928], "ort_hinweis": "ungefähre Lage, angegeben vom Betreiber dieses Repositorys; der Datensatz hat keine Koordinaten",
              "kanaele": None, "art": "Pendelstrecke nach Düsseldorf"},
    "Z-MEE": {"name": "Rheindeich Meerbusch", "datensatz": "eco-counter-data", "zaehlstelle": "Meerbusch",
              "herausgeber": "Rhein-Kreis Neuss", "lizenz": "CC0 1.0", "lizenz_url": "https://creativecommons.org/publicdomain/zero/1.0/",
              "ort": [51.261012, 6.705018], "ort_hinweis": "Koordinaten aus dem Datensatz",
              "kanaele": ["101019715", "104019715"], "art": "Freizeit, laut ADFC auch Pendelverkehr nach Düsseldorf"},
}


def hole_csv(datensatz, wo=None):
    q = {"delimiter": ";"}
    if wo:
        q["where"] = wo
    url = f"{PORTAL}/{datensatz}/exports/csv?" + urllib.parse.urlencode(q)
    req = urllib.request.Request(url, headers={"User-Agent": KENNUNG})
    with urllib.request.urlopen(req, timeout=300) as r:
        text = r.read().decode("utf-8-sig")
    return list(csv.DictReader(io.StringIO(text), delimiter=";"))


def ortszeit(utc_text):
    u = dt.datetime.fromisoformat(utc_text[:19])
    return u + dt.timedelta(hours=dsd2csv.utc_versatz_h(u))


def reihe_bauen(zeilen, kanaele, von):
    je = collections.defaultdict(lambda: [None] * 24)
    for z in zeilen:
        if kanaele and z.get("channel_id") not in kanaele:
            continue
        t = ortszeit(z["date"])
        if t.date() < von or z.get("counts") in (None, ""):
            continue
        tag = je[t.date().isoformat()]
        tag[t.hour] = (tag[t.hour] or 0) + int(z["counts"])
    out = {}
    for d in sorted(je):
        werte = je[d]
        out[d] = werte if sum(w or 0 for w in werte) > 0 else None
    return out


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--von", default="2022-03-01", help="erster Tag (JJJJ-MM-TT), wie belege/wetter.json")
    ap.add_argument("-o", "--ausgabe", default="belege/zaehlstellen.json")
    a = ap.parse_args()
    von = dt.date.fromisoformat(a.von)
    erg = {"hinweis": "Stündliche Radzählungen (Ortszeit, je Tag 24 Werte, null = kein Wert oder Ausfall) aus dem Open-Data-Portal des "
                      "Rhein-Kreises Neuss; erzeugt von zaehlstellen.py, siehe docs/zaehlstellen.md.",
           "lizenz": "CC BY-SA 4.0 (wegen der Reihe Z-RS5 der Stadt Neuss; die Reihe Z-MEE ist CC0), https://creativecommons.org/licenses/by-sa/4.0/",
           "quellenvermerk": "Quelle: Stadt Neuss (Z-RS5, CC BY-SA 4.0) und Rhein-Kreis Neuss (Z-MEE, CC0), Open-Data-Portal Rhein-Kreis Neuss; "
                             "ausgewählt und auf Ortszeit-Stunden umgerechnet",
           "stand": dt.date.today().isoformat(), "reihen": {}}
    for rid, r in REIHEN.items():
        wo = f"date>='{von.isoformat()}'" + (f" and counter_name='{r['zaehlstelle']}'" if r.get("zaehlstelle") else "")
        tage = reihe_bauen(hole_csv(r["datensatz"], wo), set(r["kanaele"] or []), von)
        mit = [d for d, w in tage.items() if w]
        meta = {k: v for k, v in r.items() if k != "zaehlstelle"}
        meta["quelle"] = f"https://opendata.rhein-kreis-neuss.de/explore/assets/{r['datensatz']}/"
        meta["quellenvermerk"] = f"Quelle: {r['herausgeber']}, Open-Data-Portal Rhein-Kreis Neuss, {r['lizenz']}"
        erg["reihen"][rid] = dict(meta, von=mit[0] if mit else None, bis=mit[-1] if mit else None, tage=tage)
        print(f"{rid}: {len(mit)} Tage mit Zählungen ({mit[0] if mit else '-'} bis {mit[-1] if mit else '-'}), "
              f"{sum(1 for w in tage.values() if w is None)} Ausfalltage", file=sys.stderr)
    with open(a.ausgabe, "w", encoding="utf-8", newline="\n") as fh:
        fh.write("{\n" + ",\n".join(f' {json.dumps(k, ensure_ascii=False)}: {json.dumps(v, ensure_ascii=False)}' for k, v in erg.items() if k != "reihen"))
        fh.write(',\n "reihen": {\n' + ",\n".join(
            f'  {json.dumps(rid)}: {{' + ", ".join(f'{json.dumps(k, ensure_ascii=False)}: {json.dumps(v, ensure_ascii=False)}' for k, v in r.items() if k != "tage")
            + ', "tage": {\n' + ",\n".join(f'   "{d}": {json.dumps(w, separators=(",", ":"))}' for d, w in r["tage"].items()) + "\n  }}"
            for rid, r in erg["reihen"].items()) + "\n }\n}\n")


if __name__ == "__main__":
    main()
