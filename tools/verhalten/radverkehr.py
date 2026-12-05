"""Wo traegt ein Vergleichsprofil, und verhaelt es sich dort wie an seiner Quelle? (docs/verhalten.md, Vergleichsprofile)

Liest die Vorlagenpruefungen je Abschnitt aus einsaetze.json (einsaetze.py, Vorder- und Rueckseiten) und das Verhalten an der Quelle aus
verhaltensgruppen.json (stadtgruppen.py) und schluesselt auf nach Aehnlichkeit zur Quelle: Tempolimit, Verkehrsmenge der Hauptgruppe
und Entfernung (zur Innenstadt und zur Quelle; Lage aus belege/metadaten.json). Je Schicht: wie oft die Vorlage lokal nachgewiesen ist,
ihr Anteil, das gemittelte Verhalten gegenueber der Hauptgruppe (Random-Effects wie in stadtgruppen.py) und die Korrelation dieses Verhaltens
mit dem an der Quelle. Eine Fundstelle uebertraegt nicht die Deutung der Quelle.

Ohne Placebo-Durchgang fuer Vorlagen: Ein Befund hier ist ein Hinweis, kein Beleg.

  python3 -I tools/verhalten/radverkehr.py --einsaetze _vorschau/einsaetze.json --auswertung _vorschau/auswertung.json --gruppen _vorschau/verhaltensgruppen.json [--id VP1]
"""
import argparse
import collections
import json
import math
import os
import statistics
import sys

HIER = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
sys.path.insert(0, HIER)
import seiten_bauen  # noqa: E402
import stadtgruppen  # noqa: E402
import standorte  # noqa: E402

INNENSTADT = (51.1979, 6.6913)  # Markt / Quirinusmuenster
MERKMALE_KURZ = ("regen_0_1", "regen_0_5", "regen_2", "nach_regen", "temp_10c", "nacht", "daemmerung", "ferien", "feiertag", "dichte_log")


def abstand_km(a, b):
    pa, pb = standorte.wgs84_zu_utm32(*a), standorte.wgs84_zu_utm32(*b)
    return math.hypot(pa[0] - pb[0], pa[1] - pb[1]) / 1000


def zeilen(einsaetze, metadaten, vid, rel_von):
    """Je gepruefter Abschnitt: Vorlagenergebnis und Merkmale des Ortes. rel_von: {Auslesungs-ID: Ordner}."""
    lage = {}
    for rel, st in (metadaten.get("standorte") or {}).items():
        s = st.get("standort") or {}
        if "breite" in s:
            lage[rel] = (s["breite"], s["laenge"])
    out = []
    for e in einsaetze.get("einsaetze", []):
        for seite, k in (("vorne", e.get("kennzahlen")), ("hinten", (e.get("rueckseite") or {}).get("kennzahlen"))):
            v = (k or {}).get("verhalten") or {}
            if not v.get("geprueft"):
                continue
            for a in v["abschnitte"]:
                t = next((x for x in a.get("vorlagen") or [] if x.get("id") == vid), None)
                if t is None:
                    continue
                haupt = next((g for g in a.get("gruppen") or [] if g.get("klasse") == "haupt"), None)
                fz_h = a["fahrzeuge"] / max(a["stunden"], 1)
                out.append({"auswertung": e["id"], "seite": e["seite"], "rel": rel_von.get(e["messung"]), "geraeteseite": seite, "nr": a["nr"], "limit": e["limit"],
                            "fz_je_stunde": fz_h, "haupt_modus": haupt["modus_kmh"] if haupt else None, "lage": lage.get(rel_von.get(e["messung"])),
                            "nachgewiesen": bool(t["nachgewiesen"]), "anteil": t.get("anteil"), "gewinn": t["gewinn"],
                            "d": t.get("effekte_gegen_haupt") or {}, "se": t.get("se_gegen_haupt") or {}})
    return out


def zusammenfassen(lst, ref_z):
    n = len(lst)
    nw = [z for z in lst if z["nachgewiesen"] and z["se"]]
    erg = {"geprueft": n, "nachgewiesen": len(nw), "quote": round(len(nw) / n, 2) if n else None,
           "anteil_median": round(statistics.median(z["anteil"] for z in nw), 3) if nw else None, "effekte": {}}
    zs = {}
    for c in MERKMALE_KURZ:
        m = stadtgruppen.meta([z["d"].get(c) for z in nw], [z["se"].get(c) for z in nw])
        if m:
            erg["effekte"][c] = (round(math.exp(m["mittel"]), 2), round(math.exp(m["mittel"] - 1.96 * m["se"]), 2),
                                 round(math.exp(m["mittel"] + 1.96 * m["se"]), 2))
            zs[c] = m["mittel"] / m["se"] if m["se"] > 0 else None
    r = stadtgruppen.korrelation(zs, ref_z) if ref_z else None
    erg["korrelation_referenz"] = None if r is None else round(r, 2)
    return erg


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--einsaetze", required=True)
    ap.add_argument("--auswertung", required=True, help="auswertung.json von dsd2csv.py (Ordner der Auslesungen)")
    ap.add_argument("--gruppen", required=True, help="verhaltensgruppen.json von stadtgruppen.py")
    ap.add_argument("--metadaten", default=os.path.join(HIER, "belege", "metadaten.json"))
    ap.add_argument("--id", default=None, help="ID des Vergleichsprofils (Standard: das erste im Register)")
    ap.add_argument("--json", help="Ergebnis zusaetzlich als JSON")
    a = ap.parse_args()
    with open(a.einsaetze, encoding="utf-8") as fh:
        einsaetze = json.load(fh)
    with open(a.gruppen, encoding="utf-8") as fh:
        vg = json.load(fh)
    with open(a.metadaten, encoding="utf-8") as fh:
        metadaten = json.load(fh)
    with open(a.auswertung, encoding="utf-8") as fh:
        rel_von = {seiten_bauen.messung_id(r["standort"], r["datei"]): r["standort"] for r in json.load(fh)["standorte"]}
    ref = next(s for s in vg["stadt"] if s.get("vergleich") and (a.id is None or s["id"] == a.id))
    ort = ref.get("verhalten_quelle") or {}
    ref_z = {c: v["z"] for c, v in (ort.get("effekte") or {}).items()}
    rel_ref = (ort.get("schluessel") or "").split("/")[0]
    st_ref = ((metadaten.get("standorte") or {}).get(rel_ref) or {}).get("standort") or {}
    lage_ref = (st_ref["breite"], st_ref["laenge"]) if "breite" in st_ref else INNENSTADT
    lst = [z for z in zeilen(einsaetze, metadaten, ref["id"], rel_von) if not (z["rel"] == rel_ref and z["geraeteseite"] == "hinten")]
    for z in lst:
        z["km_innenstadt"] = abstand_km(z["lage"], INNENSTADT) if z["lage"] else None
        z["km_referenz"] = abstand_km(z["lage"], lage_ref) if z["lage"] else None
    fz_ref = next((z["fz_je_stunde"] for z in zeilen(einsaetze, metadaten, ref["id"], rel_von)
                   if z["rel"] == rel_ref and z["geraeteseite"] == "vorne"), None)

    print(f'{ref["anzeige"]}: Quelle {ort.get("schluessel")} Abschnitt {ort.get("nr")}, Modus {ort.get("modus_kmh")} km/h')
    print("Verhalten an der Quelle (gegen die Hauptgruppe der anderen Seite des Geraets):")
    for c in MERKMALE_KURZ:
        v = (ort.get("effekte") or {}).get(c)
        if v:
            print(f'  {c:12} x{v["faktor"]:.2f} ({v["von"]:.2f}-{v["bis"]:.2f}) z={v["z"]}')
    schichten = collections.OrderedDict()
    schichten["alle"] = lst
    schichten["Vorderseiten"] = [z for z in lst if z["geraeteseite"] == "vorne"]
    schichten["Rueckseiten"] = [z for z in lst if z["geraeteseite"] == "hinten"]
    schichten["Tempo 30"] = [z for z in lst if z["limit"] == 30]
    schichten["Tempo 20"] = [z for z in lst if z["limit"] == 20]
    schichten["Tempo 40/50"] = [z for z in lst if z["limit"] in (40, 50)]
    schichten["Innenstadt bis 1,5 km"] = [z for z in lst if z["km_innenstadt"] is not None and z["km_innenstadt"] <= 1.5]
    schichten["1,5 bis 4 km"] = [z for z in lst if z["km_innenstadt"] is not None and 1.5 < z["km_innenstadt"] <= 4]
    schichten["ueber 4 km"] = [z for z in lst if z["km_innenstadt"] is not None and z["km_innenstadt"] > 4]
    if fz_ref:
        schichten[f"Verkehrsmenge wie an der Quelle (Faktor 2 um {fz_ref:.0f}/h)"] = [z for z in lst if fz_ref / 2 <= z["fz_je_stunde"] <= fz_ref * 2]
        schichten["aehnlich: Tempo 30, bis 2 km, Menge Faktor 2"] = [z for z in lst if z["limit"] == 30 and z["km_innenstadt"] is not None
                                                                      and z["km_innenstadt"] <= 2 and fz_ref / 2 <= z["fz_je_stunde"] <= fz_ref * 2]
    erg = collections.OrderedDict((k, zusammenfassen(v, ref_z)) for k, v in schichten.items())
    print()
    kopf = "Schicht".ljust(52) + "gepr. nachg. Quote Anteil  r(Ref)  " + "  ".join(c for c in ("regen_0_5", "regen_2", "temp_10c", "nacht", "ferien"))
    print(kopf)
    for k, x in erg.items():
        eff = "  ".join((f'x{x["effekte"][c][0]:.2f}' if c in x["effekte"] else "  -  ").ljust(len(c)) for c in ("regen_0_5", "regen_2", "temp_10c", "nacht", "ferien"))
        print(f'{k[:52]:52} {x["geprueft"]:5} {x["nachgewiesen"]:6} {x["quote"] if x["quote"] is not None else "-":>5} '
              f'{x["anteil_median"] if x["anteil_median"] is not None else "-":>6} {x["korrelation_referenz"] if x["korrelation_referenz"] is not None else "-":>6}  {eff}')
    print()
    print("Lokal nachgewiesen (nach Anteil):")
    for z in sorted((z for z in lst if z["nachgewiesen"]), key=lambda z: -(z["anteil"] or 0)):
        r5 = z["d"].get("regen_0_5")
        print(f'  {z["auswertung"][:48]:48} {z["geraeteseite"]:6} A{z["nr"]} Tempo {z["limit"]} {z["fz_je_stunde"]:6.1f}/h '
              f'{z["km_innenstadt"] if z["km_innenstadt"] is None else round(z["km_innenstadt"], 1)} km  Anteil {100 * z["anteil"]:.1f} %'
              + (f'  Regen 0,5-2 mm x{math.exp(r5):.2f}' if r5 is not None else ""))
    if a.json:
        with open(a.json, "w", encoding="utf-8", newline="\n") as fh:
            json.dump({"referenz": ref["id"], "schichten": erg, "abschnitte": [{k: v for k, v in z.items() if k not in ("d", "se")} for z in lst]},
                      fh, ensure_ascii=False, indent=1)


if __name__ == "__main__":
    main()
