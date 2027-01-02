# SPDX-License-Identifier: MIT
# Copyright (c) 2026 Fabian Grewing
"""Oberer Teil einer Straßenseite (seiten_bauen.py): Satz, Lage, zwei Diagramme mit Einhaltung und Aufprall 30, weitere Werte und die Liste der Messungen.

Je Messung (eigene Auswertung) ein Block; ohne JavaScript stehen alle untereinander, mit JavaScript zeigt site/seite.js den gewählten und
wechselt die Tageszeit. Alle Zahlen kommen aus den Kennzahlen der Auswertung (einsaetze.py, dsd2csv.py), nur der Tagesverlauf aus den Zellen
(<datei>.zellen.json): dort stehen auch die aufgezeichneten Stunden je Tagesstunde.
"""
import collections
import math

import farbskala
import gruppen
import karten
import limitwechsel
import ohne_daten
import rahmen
import saettigung
import verkehrsfluss
from dsd2csv import GEFAEHRDUNG, anhaltestrecke_m, aufprall_marke, eingehalten_bis
from einhaltung import erfasst_ab, unbekannt
from stadtzahlen import MIN_STUNDEN, MIN_TAGE, V95_ABSTAND, aufgezeichnet, tage
from startseite_bauen import DOKU, MONATE, e, ganz, json_script, klasse_ohne, prozent, punkt, richtung_text, zeitraum_monate

ZEITEN = (("alle", "Ganzer Tag", "Alle Tage, rund um die Uhr", range(24)), ("nacht", "Nachts", "22 bis 6 Uhr", (22, 23, 0, 1, 2, 3, 4, 5)),
          ("schulweg", "Schulweg", "Montag bis Freitag, 7 bis 8 Uhr", (7,)), ("abend", "Abends", "19 bis 22 Uhr", (19, 20, 21)))
TOLERANZ = 3  # km/h Messtoleranz unter 100 km/h, wie in dsd2csv.py; die einzige Toleranz der Seite (docs/stufen.md)
AUFPRALL = GEFAEHRDUNG["aufprall_ab_kmh"]
LANGSAM_AB = 15  # zeichnet das Gerät unter diesem Wert auf, erklärt die Seite die langsamen Messwerte
MIN_FAHRZEUGE = 30  # weniger Fahrzeuge geben kein Bild
WENIGE = 300  # darunter sagt die Seite, dass die Werte unsicher sind (wie in site/seite.js)
B, H, UNTEN, OBEN = 480, 236, 210, 34  # Diagramm: Breite, Höhe, Grundlinie, oberster Balken
GEGENVERKEHR = "Gegenverkehr, sieht die Anzeige nicht"
FLUSS_DOKU = "https://github.com/Khazuar/neuss-verkehrsmessungen/blob/main/docs/verkehrsfluss.md"


def tag_lang(s, mit_jahr=True):
    return f"{int(s[8:10])}. {MONATE[int(s[5:7]) - 1]}" + (f" {s[:4]}" if mit_jahr else "")


def zeitraum_lang(von, bis):
    """12. August bis 19. November 2026; das Jahr steht zweimal da, wenn es wechselt."""
    return f"{tag_lang(von, von[:4] != bis[:4])} bis {tag_lang(bis)}"


def kennwerte(d):
    """Kennzahlen eines Zeitraums aus einem Block von dsd2csv.py; None ohne Fahrzeuge."""
    if not d or not d.get("anzahl_fahrzeuge"):
        return None
    g, h, r = d.get("geschwindigkeit_kmh") or {}, d.get("einhaltung") or {}, d.get("raten") or {}  # quote: qualifizierte Einhaltung
    return {"n": d["anzahl_fahrzeuge"], "v85": g.get("v85"), "v95": g.get("v95"), "v99": g.get("v99"), "mittel": g.get("mittel"), "quote": h.get("qualifizierte_einhaltungsquote_prozent"),
            "zu_schnell": r.get("ueber_limit_plus_toleranz_je_stunde"), "je_stunde": r.get("fahrzeuge_je_stunde"), "histogramm": d.get("histogramm")}


def tempo_art(v, limit):
    """Farbe eines Tempos in den Diagrammen: „ok“ bis Limit + 3 km/h, „auf“ ab Aufprall 30, dazwischen „ueber“. Ohne Limit ist alles „ok“."""
    if not limit or v <= eingehalten_bis(limit):
        return "ok"
    return "auf" if v >= aufprall_marke(limit) else "ueber"


def aufprall_anteil(h, limit):
    """Anteil der Fahrzeuge ab Aufprall 30 in Prozent aus einem Histogramm; None ohne Limit oder Fahrzeuge."""
    n = sum(h["anzahl"]) if h else 0
    if not limit or not n:
        return None
    return 100.0 * sum(c for v, c in enumerate(h["anzahl"], h["ab_kmh"]) if v >= aufprall_marke(limit)) / n


def tagesverlauf(zellen, limit):
    """[(Fahrzeuge je Stunde, davon bis Limit + 3 km/h)] je Tagesstunde aus den Zellen, ohne Regen, wo es das gibt; None ohne Daten."""
    d = (zellen or {}).get("trocken") or zellen
    if not d or not d.get("z"):
        return None
    summe, stunden, bis = [[0, 0] for _ in range(24)], [0.0] * 24, eingehalten_bis(limit) if limit else 0
    for k, dauer in d["tage"].items():
        stunden[int(k.split("|")[1])] += dauer
    for k, z in d["z"].items():
        paar = summe[int(k.split("|")[1])]
        for v, n in zip(z[::2], z[1::2]):
            paar[0] += n
            if limit and v <= bis:
                paar[1] += n
    if not sum(p[0] for p in summe):
        return None
    return [(p[0] / t, p[1] / t) if t >= 1 else None for p, t in zip(summe, stunden)]


def schulweg_mit_ferien(zellen):
    """Ob die Messung den Schulweg (Montag bis Freitag, 7 bis 8 Uhr) in und außerhalb der Schulferien enthält, je mit genug Fahrzeugen für ein Bild."""
    d = (zellen or {}).get("trocken") or zellen or {}
    n = [sum(sum((d.get("z") or {}).get(f"{t + ab}|7", ())[1::2]) for t in range(5)) for ab in (0, gruppen.FERIEN)]
    return min(n) >= MIN_FAHRZEUGE


def messung(m):
    """Was der Kopf der Seite von einem Eintrag (seiten_bauen.py) braucht."""
    row = m["row"]
    ein = m.get("einsatz") or m.get("einsatz_daten") or {}
    ganze = row.get("bereinigt") if (row.get("bereinigt") or {}).get("anzahl_fahrzeuge") else row
    zeiten = {"alle": kennwerte(dict(row, **ganze) if ganze is not row else row)}
    for z in ("nacht", "schulweg", "abend"):
        zeiten[z] = kennwerte((row.get("teilzeitraeume") or {}).get(z))
    bz = (row.get("bereinigt") or {}).get("messzeitraum") or row.get("messzeitraum") or {}
    von, bis = ((ein.get(a) or bz.get(b) or "")[:19].replace(" ", "T") for a, b in (("von_zeit", "start"), ("bis_zeit", "ende")))
    st = (((m.get("metadaten") or {}).get("standorte") or {}).get(m["rel"]) or {}).get("standort") or {}
    out = {"id": m["id"], "eigen_id": ein.get("id"), "limit": row.get("tempolimit_kmh"), "zeiten": {k: v for k, v in zeiten.items() if v}, "von": von, "bis": bis,
           "tage": tage(von, bis) if von and bis else None, "richtung": richtung_text(ein.get("fahrtrichtung")) or None, "status": ein.get("status"),
           "verdeckt": bool(((m.get("meta_messung") or {}).get("geraet") or {}).get("verdeckte_messung")), "breite": st.get("breite"),
           "laenge": st.get("laenge"), "verkehr_grad": (st.get("ausrichtung") or {}).get("verkehr_grad"), "unsicherheit_m": st.get("unsicherheit_m"), "strasse": st.get("strasse"), "verlauf": tagesverlauf(m.get("zellen"), row.get("tempolimit_kmh")),
           "eigene": bool(ein), "rauschen": bool((m.get("zellen") or {}).get("r"))}
    out["schulweg_ferien"] = schulweg_mit_ferien(m.get("zellen"))
    z = m.get("zellen") or {}  # Auswahl „Ampelphase“: nur wo eine Grünphase geschätzt ist (ampelphasen.py), je Richtung
    out["ampel"] = any(t.get("ampel") for d in (z, z.get("gehend") or {}) for t in [d] + list(d.get("abschnitte") or ()))
    alle = out["zeiten"].get("alle") or {}
    out["erfasst_ab"] = erfasst_ab(alle.get("histogramm"))
    out["einhaltung_unbekannt"] = unbekannt(out["erfasst_ab"], out["limit"])
    out["limitwechsel"] = limitwechsel.pruefe(m["rel"], out["limit"])
    out["verkehrsfluss"] = dict(verkehrsfluss.pruefe(m["rel"]), gruen=[
        verkehrsfluss.gruenphase_text(g, wer)
        for wer, g in (("", verkehrsfluss.gruenphase(z, out["limit"])), (" im Gegenverkehr", verkehrsfluss.gruenphase(z.get("gehend"), out["limit"]))) if g and not out["einhaltung_unbekannt"]])
    paare = bedenken(out)
    out["bedenken_titel"], out["bedenken"] = [t for t, _ in paare], [b for _, b in paare]
    grenze = (out["limitwechsel"] or {}).get("stufe") == "belegt"
    out["belastbar"] = len(paare) == int(grenze)  # an einer Limitgrenze fehlt nur der Vergleich mit dem Limit, gemessen ist ordentlich
    if grenze:
        out["limit"] = None  # kein Limit gilt für die ganze Messung: keine Einhaltung, keine Farben
        out["einhaltung_unbekannt"] = False
    return out


def bedenken(x):
    """[(Titel, Text)]: Gründe, die Zahlen einer Messung vorsichtig zu lesen, dieselben Regeln wie in stadtzahlen.ausschluss."""
    alle, z = x["zeiten"].get("alle") or {}, []
    if x["status"] == "unsicher":
        z.append(("Ort oder Zeitraum unsicher", "Ort oder Zeitraum dieser Messung sind unsicher: Das Gerät wurde umgehängt, und der Wechsel lässt sich in den Daten nicht sicher bestimmen."))
    if (x["limitwechsel"] or {}).get("stufe") == "belegt":
        z.append((limitwechsel.titel(x["limitwechsel"]), x["limitwechsel"]["text"]))
    if alle.get("v95") and x["limit"] and alle["v95"] - x["limit"] >= V95_ABSTAND:
        z.append(("Geschwindigkeiten nicht plausibel", "Die Geschwindigkeiten sind nicht plausibel, vermutlich hat das Gerät falsch gemessen."))
    if x["tage"] is not None and x["tage"] < MIN_TAGE:
        z.append(("Zu kurz gemessen", f'Nur {x["tage"]} {"Tag" if x["tage"] == 1 else "Tage"} gemessen: Einzelne Tage bestimmen das Ergebnis.' if x["tage"] else "Weniger als einen Tag gemessen."))
    stunden = aufgezeichnet(alle.get("n") or 0, alle.get("je_stunde"))
    if stunden is not None and stunden < MIN_STUNDEN and (x["tage"] or 0) >= MIN_TAGE:
        z.append(("Zu wenige Stunden aufgezeichnet", f'Das Gerät hat in {x["tage"]} Tagen nur etwa {int(round(stunden))} Stunden vollständig aufgezeichnet. Die Zahlen sind deshalb nicht belastbar.'))
    return z


def begruende(x, start):
    """Trägt aus start.json ein, warum die Messung in den Zahlen über alle Messstellen fehlt: kurz (ausschluss) und in Sätzen statt des allgemeinen Hinweises."""
    m = next((m for m in (start or {}).get("messungen") or () if m["id"] == x["eigen_id"]), {}) if x["eigen_id"] else {}
    x["ausschluss"] = m.get("ausschluss")
    if m.get("begruendung") and x["status"] == "unsicher" and x["bedenken"]:
        x["bedenken"][0] = m["begruendung"]
    return x


def vorauswahl(liste):
    """Index der Messung, mit der die Seite beginnt: die jüngste, deren Ort, Zeitraum und Dauer gesichert sind (auch an der Grenze
    zweier Tempolimits), sonst die jüngste mit Fahrzeugen."""
    return max(range(len(liste)), key=lambda i: (bool(liste[i]["zeiten"].get("alle")), liste[i]["belastbar"], liste[i]["bis"], liste[i]["id"]))


def vergleich(x, start):
    """Einordnung der Einhaltung je Tageszeit: {Tageszeit: Median aller Messungen, die mitzählen (start.json)}; leer, wo der Vergleich nicht trägt."""
    if not start or not start.get("zeitraeume") or not x["limit"] or x["bedenken"] or x["einhaltung_unbekannt"]:
        return {}
    return {z: start["zeitraeume"][z] for z in x["zeiten"] if (start["zeitraeume"].get(z) or {}).get("qualifiziert_median") is not None}


def vergleich_text(x, zeit):
    v = (x.get("vergleich") or {}).get(zeit)
    return f'Median aller Messungen{"" if zeit == "alle" else " zu dieser Zeit"}: {prozent(v["qualifiziert_median"])} %' if v else ""


def quote_text(x, k):
    """Qualifizierte Einhaltung als Text, „–“, wo sie sich nicht bestimmen lässt oder kein Limit für die ganze Messung gilt."""
    return "–" if not x["limit"] or x["einhaltung_unbekannt"] or k["quote"] is None else prozent(k["quote"]) + " %"


def aufprall_text(x, k):
    """Anteil ab Aufprall 30 als Text; „–“ unter denselben Bedingungen wie bei der Einhaltung und ohne Histogramm."""
    a = None if quote_text(x, k) == "–" else aufprall_anteil(k["histogramm"], x["limit"])
    return "–" if a is None else prozent(a) + " %"


def rate(x):
    return "–" if x is None else ganz(x) if x >= 9.5 else f"{x:.1f}".replace(".", ",")


def satz(x):
    k, limit = x["zeiten"]["alle"], x["limit"]
    if limit and k["quote"] is not None and not x["einhaltung_unbekannt"]:
        return f'<strong>{prozent(k["quote"])} von 100</strong> Fahrzeugen hielten Tempo {limit} ein (mit {TOLERANZ} km/h Toleranz).'
    if limit:
        return f"Erlaubt sind {limit} km/h. Wie viele Fahrzeuge das einhielten, lässt sich hier nicht bestimmen."
    z = f'Die Fahrzeuge fuhren im Mittel <strong>{rate(k["mittel"])} km/h</strong>.'
    return z + (" Gemessen wurde an der Grenze zweier Tempolimits." if (x.get("limitwechsel") or {}).get("stufe") == "belegt" else "")


# ------------------------------------------------------------------ Diagramme

def hist_rahmen(x):
    """Kleinster und größter Wert der Achse, auf Zehner; wie seiten_bauen.hist_svg ohne die seltenen Ausreißer. Beide Richtungen teilen sich die Achse,
    damit sich ihre Bilder vergleichen lassen."""
    if x.get("gehend") and x["gehend"]["zeiten"]["alle"]["histogramm"]:
        return 0, max(hist_rahmen(dict(x, gehend=None))[1], hist_rahmen(dict(x["gehend"], limit=x["limit"]))[1])
    h = x["zeiten"]["alle"]["histogramm"]
    n, kum, oben = sum(h["anzahl"]), 0, h["ab_kmh"] + len(h["anzahl"]) - 1
    for i, c in enumerate(h["anzahl"]):
        kum += c
        if kum >= 0.999 * n:
            oben = h["ab_kmh"] + i + 3
            break
    oben = max(oben, (x["limit"] or 0) + 15)
    return 0, int(math.ceil(oben / 10.0)) * 10


def hist_werte(h, von, bis):
    """Anteil je km/h in Promille der Fahrzeuge (ganzzahlig genug für das Bild und die Anzeige)."""
    n = sum(h["anzahl"])
    da = {h["ab_kmh"] + i: c for i, c in enumerate(h["anzahl"])}
    return [round(1000.0 * da.get(v, 0) / n, 1) for v in range(von, bis + 1)]


def _x(v, von, bis):
    return (v - von) * B / float(bis - von + 1)


def _hoehen(werte):
    m = max(werte) or 1
    return [round((UNTEN - OBEN) * w / m, 1) for w in werte]


def hist_bild(x):
    """Verteilung: je km/h ein Balken, blau bis Limit + 3 km/h, orange darüber, rot ab Aufprall 30 (tempo_art). site/seite.js ändert die Höhen bei anderer
    Tageszeit. Die blaue Fläche ist die angezeigte Einhaltung."""
    k, limit = x["zeiten"]["alle"], x["limit"]
    von, bis = hist_rahmen(x)
    werte = hist_werte(k["histogramm"], von, bis)
    w = B / float(bis - von + 1)
    z = [f'<svg class="hist bild" viewBox="0 0 {B} {H}" role="img" aria-label="Balken je km/h. Häufigster Wert: '
         f'{von + werte.index(max(werte))} km/h{f", Tempolimit {limit} km/h" if limit else ""}." data-hist data-von="{von}" data-bis="{bis}">']
    for v, h in zip(range(von, bis + 1), _hoehen(werte)):
        z.append(f'<rect class="hist-{tempo_art(v, limit)}" x="{_x(v, von, bis) + 0.4:.1f}" y="{UNTEN - h:.1f}" width="{w - 0.8:.1f}" height="{h}"/>')
    z.append(f'<path class="hist-vergleich" d=""/><line class="hist-grund" x1="0" y1="{UNTEN}" x2="{B}" y2="{UNTEN}"/>')
    schritt = 10 if bis <= 80 else 20
    for v in range(von + schritt, bis, schritt):
        z.append(f'<text class="hist-text" x="{_x(v + 0.5, von, bis):.1f}" y="229" text-anchor="middle">{v}</text>')
    if limit:
        px = _x(limit + 1, von, bis)
        z.append(f'<line class="hist-limit" x1="{px:.1f}" y1="12" x2="{px:.1f}" y2="{UNTEN}"/><text class="hist-text marke-limit" x="{px - 6:.1f}" y="22" '
                 f'text-anchor="end">Limit {limit}</text>')
    return "".join(z) + "</svg>"


def _schritt(m):
    for s in (1, 2, 5, 10, 20, 50, 100, 200, 500, 1000):
        if m / s <= 4:
            return s
    return 2000


def verlauf_bild(x):
    """Fahrzeuge je Stunde über den Tag, unten bis Limit + 3 km/h, darauf die schnelleren; Stunden außerhalb der gewählten Tageszeit blendet seite.js ab."""
    std, geteilt = x["verlauf"], bool(x["limit"]) and not x["einhaltung_unbekannt"]
    m = max(p[0] for p in std if p)
    s = _schritt(m)
    oben, links = float(UNTEN - 16), 34
    f, sp = oben / m, (B - links) / 24.0
    z = [f'<svg class="hist bild" viewBox="0 0 {B} {H}" role="img" aria-label="Fahrzeuge je Stunde im Tagesverlauf, am meisten zwischen '
         f'{max(range(24), key=lambda h: std[h][0] if std[h] else -1)} und {max(range(24), key=lambda h: std[h][0] if std[h] else -1) + 1} Uhr." data-verlauf>']
    for i in range(1, int(m // s) + 1):
        y = UNTEN - i * s * f
        z.append(f'<line class="hist-gitter" x1="{links}" y1="{y:.1f}" x2="{B}" y2="{y:.1f}"/><text class="hist-text" x="{links - 6}" y="{y + 4:.1f}" text-anchor="end">{i * s}</text>')
    for h, p in enumerate(std):
        if not p:
            continue
        hg, hu = p[0] * f, (p[1] if geteilt else p[0]) * f
        px = links + h * sp + 1.5
        luecke = 1.5 if geteilt and hg - hu > 3 and hu > 0 else 0
        z.append(f'<g data-std="{h}">' + (f'<rect class="hist-ueber" x="{px:.1f}" y="{UNTEN - hg:.1f}" width="{sp - 3:.1f}" height="{max(0, hg - hu - luecke):.1f}"/>' if geteilt else "")
                 + f'<rect class="hist-ok" x="{px:.1f}" y="{UNTEN - hu:.1f}" width="{sp - 3:.1f}" height="{hu:.1f}"/></g>')
    z.append(f'<line class="hist-grund" x1="{links}" y1="{UNTEN}" x2="{B}" y2="{UNTEN}"/>')
    for h in (0, 6, 12, 18):
        z.append(f'<text class="hist-text" x="{links + (h + 0.5) * sp:.1f}" y="229" text-anchor="middle">{h} Uhr</text>')
    return "".join(z) + "</svg>"


def mit_achsen(bild, y, x):
    """Diagramm mit Namen beider Achsen; als Text daneben, damit sie auf schmalen Bildschirmen lesbar bleiben."""
    return f'<p class="achsentitel"><span aria-hidden="true">↑</span> {y}</p>{bild}<p class="achsentitel unten">{x} <span aria-hidden="true">→</span></p>'


def bilder(x):
    """Beide Diagramme als Karten nebeneinander; leer bei zu wenigen Fahrzeugen."""
    k, limit = x["zeiten"].get("alle"), x["limit"]
    if not k or not k["histogramm"] or sum(k["histogramm"]["anzahl"]) < MIN_FAHRZEUGE:
        return ""
    farben = farblegende(limit) if limit else ""
    linie = '<p class="farblegende" data-vergleichslinie hidden><span><i class="farbe linie"></i>zum Vergleich: <span data-wert="bezug"></span></span></p>'
    text = "Ein Balken je km/h. Antippen zeigt den Wert."
    z = [f'<div class="bilder"><section class="tafelbild"><h2>So schnell wurde gefahren</h2><p class="ablesen muted" aria-live="polite" data-text="{text}">'
         f'{text}</p>{mit_achsen(hist_bild(x), "Anteil der Fahrzeuge", "Geschwindigkeit in km/h")}{farben}{linie}{zahlen(x)}{langsam(x)}</section>']
    if x["verlauf"]:
        text = "Ein Balken je Stunde, im Mittel aller Tage. Antippen zeigt den Wert."
        z.append(f'<section class="tafelbild"><h2>So viel Verkehr war zu welcher Uhrzeit</h2><p class="ablesen muted" aria-live="polite" data-text="{text}">{text}</p>{mit_achsen(verlauf_bild(x), "Fahrzeuge je Stunde", "Uhrzeit")}'
                 + ("" if x["einhaltung_unbekannt"] or not limit else farblegende(limit, False)) + "</section>")
    return "".join(z) + "</div>"


def farblegende(limit, mit_aufprall=True):
    """Was die Farben bedeuten, mit den Grenzen dieses Limits; ohne Aufprall für den Tagesverlauf, der nur zwei Farben hat."""
    bis, marke = eingehalten_bis(limit), aufprall_marke(limit)
    orange = f"ab {bis + 1} km/h" if not mit_aufprall else f"{bis + 1} km/h" if marke == bis + 2 else f"{bis + 1} bis {marke - 1} km/h"
    teile = [("ok", f"eingehalten (bis {bis} km/h, mit {TOLERANZ} km/h Toleranz)"), ("ueber", f"zu schnell ({orange})")]
    if mit_aufprall:
        teile.append(("auf", f"Aufprall {AUFPRALL} (ab {marke} km/h)"))
    return '<p class="farblegende">' + "".join(f'<span><i class="farbe {k}"></i>{t}</span>' for k, t in teile) + "</p>"


def einhaltung_zahl(x):
    """Die qualifizierte Einhaltung als große Zahl, mit Einordnung neben dem Median aller Messungen."""
    k, limit = x["zeiten"]["alle"], x["limit"]
    z = (f'<div><strong data-wert="quote">{quote_text(x, k)}</strong><span>halten Tempo {limit} ein (bis {eingehalten_bis(limit)} km/h, mit {TOLERANZ} km/h Toleranz)</span>'
         f'<p class="muted" data-wert="unbekannt">{unbekannt_text(x)}</p><p class="muted" data-wert="bezug_quote"></p>')
    if vergleich_text(x, "alle") and k["quote"] is not None:
        z += (f'<div data-median><p class="muted" data-wert="vergleich">{vergleich_text(x, "alle")}</p><details class="frage"><summary>Womit wird verglichen?</summary><p>Bei der Hälfte der '
              f'{x["vergleich"]["alle"]["qualifiziert_messungen"]} Messungen, die mitzählen, halten mehr Fahrzeuge das Limit ein, bei der anderen Hälfte weniger. Displays hängen nur an '
              f'ausgewählten Straßen, der Wert gilt also nicht für ganz Neuss (<a href="{DOKU}stadtzahlen.md">Regeln</a>).</p></details></div>')
    return z + "</div>"


def zahlen(x):
    """Unter der Verteilung: Einhaltung und Anteil ab Aufprall 30, dazu die Erklärung; leer ohne Tempolimit."""
    k, limit = x["zeiten"]["alle"], x["limit"]
    if not limit:
        return ""
    marke, a = aufprall_marke(limit), aufprall_text(x, k)
    return (f'<div class="zweizahlen">{einhaltung_zahl(x)}<div><strong data-wert="aufprall">{a}</strong><span>fahren {marke} km/h oder schneller (Aufprall {AUFPRALL})</span>'
            '<p class="muted" data-wert="bezug_aufprall"></p></div></div>'
            f'<details class="frage"><summary>Was bedeutet „Aufprall {AUFPRALL}“?</summary><p>Ein Kind tritt auf die Straße, genau dort, wo ein Auto mit Tempo {limit} gerade noch anhalten kann '
            f'(nach rund {int(round(anhaltestrecke_m(limit)))} Metern). Wer schneller fährt, schafft das nicht mehr. Ab {marke} km/h trifft das Auto dort noch mit mindestens {AUFPRALL} km/h auf.'
            f'<span data-aufprall-satz{" hidden" if a == "–" else ""}> In dieser Messung<span data-wert="aufprall_auswahl"></span> fuhren <span data-wert="aufprall">{a}</span> der Fahrzeuge {marke} km/h oder schneller.</span></p>'
            f'<p>Der Wert ist gerechnet, nicht gemessen: 1 Sekunde Reaktionszeit, Vollbremsung auf trockener Straße. Die Faustformeln aus der Fahrschule führen zum selben Ergebnis. Die {AUFPRALL} km/h sind ein '
            'Orientierungswert und keine Grenze zwischen harmlos und gefährlich. Ob an dieser Stelle Menschen die Straße queren, sagt die Messung nicht. '
            f'(<a href="{DOKU}gefaehrdung.md">Rechenweg</a>)</p></details>')


def langsam(x):
    if x["erfasst_ab"] is None or x["erfasst_ab"] > LANGSAM_AB or (x["limit"] or 0) < 20:
        return ""
    return ('<details class="frage"><summary>Was sind die langsamen Werte?</summary><p>Der Radar unterscheidet nicht, was an ihm vorbeikommt. Ganz unten könnten '
            'Menschen zu Fuß, Tiere und Störungen durch Regen dabei sein, darüber Fahrräder und Fahrzeuge, die abbiegen, einparken oder bremsen. '
            'Im einzelnen Messwert steht das nicht, es ist eine Deutung aus Tempo, Tageszeit und Wetter. Wo sich ein gleichmäßiges Rauschen belegen lässt, ist es '
            'herausgerechnet (<a href="https://github.com/Khazuar/neuss-verkehrsmessungen/blob/main/docs/rauschen.md">Verfahren</a>).</p></details>')


# ------------------------------------------------------------------ Block je Messung

def weitere_werte(k):
    """Kennzahlen für den Aufklapper „Weitere Kennzahlen“."""
    return {"n": ganz(k["n"]), "je_stunde": rate(k["je_stunde"]), "mittel": "–" if k["mittel"] is None else f'{k["mittel"]:.1f}'.replace(".", ","),
            "v85": "–" if k["v85"] is None else k["v85"], "v95": "–" if k["v95"] is None else k["v95"], "v99": "–" if k["v99"] is None else k["v99"]}


def richtung_js(x, von, bis):
    """Eine Richtung: je Tageszeit fertige Texte und das Histogramm, dazu die Stundenwerte des Tagesverlaufs."""
    z = {}
    for name, _, zeit, stunden in ZEITEN:
        k = x["zeiten"].get(name)
        if not k or k["v85"] is None:
            continue
        z[name] = dict({"zeit": zeit, "quote": quote_text(x, k), "aufprall": aufprall_text(x, k), "rate": rate(k["zu_schnell"]), "std": list(stunden),
                        "vergleich": vergleich_text(x, name), "wenige": k["n"] < WENIGE}, **weitere_werte(k))
        if k["histogramm"] and sum(k["histogramm"]["anzahl"]) >= MIN_FAHRZEUGE:
            z[name]["h"] = hist_werte(k["histogramm"], von, bis)
    return {"zeiten": z, "geteilt": bool(x["limit"]) and not x["einhaltung_unbekannt"], "unbekannt": unbekannt_text(x),
            "verlauf": [[round(p[0], 1), round(100.0 * p[1] / p[0], 1) if p[0] else 0] if p else None for p in x["verlauf"]] if x["verlauf"] else None}


def daten_js(x):
    """Werte für site/seite.js: die Richtung zum Display, dazu der Gegenverkehr ("gehend"), wo das Gerät ihn aufzeichnet; nie zusammengezählt."""
    von, bis = hist_rahmen(x) if x["zeiten"]["alle"]["histogramm"] else (0, 0)
    return dict(richtung_js(x, von, bis), limit=x["limit"], **({"gehend": richtung_js(x["gehend"], von, bis)} if x.get("gehend") else {}))


def unbekannt_text(x):
    return f'Nicht bestimmbar: Das Gerät zeichnete erst ab {x["erfasst_ab"]} km/h auf, langsamere Fahrzeuge fehlen.' if x["einhaltung_unbekannt"] else ""


def werte(x, mit_einhaltung=False):
    """Karte unter den Diagrammen: Rate und weitere Kennzahlen. mit_einhaltung: auch die Quote, wenn es kein Diagramm gibt, unter dem sie steht."""
    k, limit = x["zeiten"]["alle"], x["limit"]
    w, z = weitere_werte(k), []
    if limit:
        bis = eingehalten_bis(limit)
        z.append('<div class="werte" aria-live="polite">' + (einhaltung_zahl(x) if mit_einhaltung else "")
                 + f'<div><strong data-wert="rate">{rate(k["zu_schnell"])}</strong><span>Fahrzeuge pro Stunde fahren mehr als {bis} km/h</span>'
                 '<p class="muted" data-wert="bezug_rate"></p>'
                 f'<details class="frage"><summary>Warum {bis} und nicht {limit}?</summary><p>Die Displays sind nicht geeicht. {TOLERANZ} km/h sind deshalb abgezogen, wie bei einer amtlichen Messung '
                 f'unter 100 km/h (<a href="{DOKU}stufen.md">Begründung</a>). Gezählt sind nur vollständig aufgezeichnete Stunden.</p></details></div></div>')
    z.append('<details class="frage weitere"><summary>Weitere Kennzahlen</summary><dl class="facts">'
             + "".join(f'<dt>{t}</dt><dd><span data-wert="{n}">{w[n]}</span>{einheit}</dd>' for n, t, einheit in (
                 ("n", "Fahrzeuge", ""), ("je_stunde", "Fahrzeuge je Stunde", ""), ("mittel", "Durchschnitt", " km/h"),
                 ("v85", "V85", " km/h"), ("v95", "V95", " km/h"), ("v99", "V99", " km/h")))
             + '</dl><p class="muted">V85: 85 von 100 Fahrzeugen fahren höchstens so schnell.</p></details>')
    return "".join(z)


def leiste(x):
    """Eine Bedienung für alle Werte und Diagramme: Tageszeit, Richtung, weitere Filter. site/seite.js zeigt sie; ohne JavaScript gilt der ganze Tag."""
    da = [(n, t) for n, t, _, _ in ZEITEN if x["zeiten"].get(n) and x["zeiten"][n]["v85"] is not None]
    z = ['<div class="leiste" hidden><div class="knoepfe" role="group" aria-label="Tageszeit">'
         + "".join(f'<button type="button" data-zeit="{n}" aria-pressed="{"true" if n == "alle" else "false"}">{t}</button>' for n, t in da) + "</div>"]
    if x.get("gehend"):
        z.append('<div class="knoepfe" role="group" aria-label="Richtung"><button type="button" data-richtung="kommend" aria-pressed="true">Zum Display</button>'
                 '<button type="button" data-richtung="gehend" aria-pressed="false">Gegenverkehr</button></div>')
    z.append('<div class="knoepfe"><button type="button" data-mehrfilter aria-expanded="false">Mehr Filter</button></div></div>'
             '<div class="filterfeld" hidden><div class="controls"></div>' + ('<p class="muted" data-ampelhinweis></p>' if x.get("ampel") else "") + '<p class="muted">Mit diesen Filtern zählen nur vollständig aufgezeichnete Stunden. '
             + ("Rauschboden und einzelne Tempobereiche" if x.get("rauschen") else "Einzelne Tempobereiche") + ' gibt es im <a data-werkzeug>Werkzeug für Fachleute</a>.</p></div>')
    return "".join(z)


def farbquote(x, k):
    """Quote für die Farbe auf Karte und in Listen; None (grau) ohne Quote und bei Messungen mit Bedenken."""
    return k["quote"] if k and x["limit"] and not x["bedenken"] and not x["einhaltung_unbekannt"] else None


def lagekarte(x, tiefe="../"):
    if not x["breite"]:
        return ""
    k = x["zeiten"].get("alle")
    return karten.lagekarte(x["breite"], x["laenge"], x["unsicherheit_m"], farbquote(x, k), tiefe=tiefe,
                            strasse=x["strasse"], richtung=x["verkehr_grad"], gehend=bool(x.get("gehend")))


def klapphinweis(titel, inhalt, attribute=""):
    """Hinweis als eine Zeile, zugeklappt (Liste der Titel: docs/hinweise.md); inhalt ist fertiges HTML, ein Satz oder Blöcke."""
    return (f'<details class="notice"{attribute}><summary>{e(titel)}</summary>'
            + (inhalt if inhalt.startswith(("<p", "<ul")) else f"<p>{inhalt}</p>") + "</details>")


def saettigung_html(s):
    return f'{e(saettigung.text(s))} {e(saettigung.FOLGE)} <a href="{saettigung.DOKU}">Mehr dazu</a>'


def ansicht(x, anzahl=1, ohne=()):
    """Der Block einer Messung: Satz, Zeitraum, Karte, Werte und Diagramme. anzahl: Messungen in dieser Straße; ohne: laufende Messungen darin."""
    k = x["zeiten"].get("alle")
    titel = "" if anzahl == 1 else f'<h2 class="ansicht-titel" data-ohne-skript>{e(zeitraum_monate(x["von"], x["bis"]))}</h2>' if x["von"] else ""
    z = [f'<article class="ansicht" id="{e(x["id"])}" data-ansicht="{e(x["id"])}">{titel}<div class="ansicht-kopf"><div>']
    if not k or k["v85"] is None:
        return z[0] + '<p class="vorspann">Diese Messung enthält keine auswertbaren Fahrzeugdaten.</p></div>' + lagekarte(x) + "</div></article>"
    z.append(f'<p class="vorspann">{satz(x)}</p>')
    angaben = [zeitraum_lang(x["von"], x["bis"])] if x["von"] else []
    angaben += [f'{ganz(k["n"])} Fahrzeuge', f'Fahrtrichtung {e(x["richtung"])}' if x["richtung"] else "Fahrtrichtung zum Display"]
    z.append(f'<p class="muted">{" · ".join(angaben)}</p>')
    if anzahl > 1:
        z.append(f'<p><a href="#messungen">Alle {anzahl} Messungen in dieser Straße</a></p>')
    z += [f'<p><a href="#{e(o["id"])}">{"In dieser Straße läuft eine weitere Messung" if o["laeuft"] else "Von einer weiteren Messung in dieser Straße stehen die Daten aus"}</a></p>'
          for o in ohne]
    for i, b in enumerate(x["bedenken"], 1):
        mehr = (f' Die Messung zählt deshalb in den Zahlen über alle Messstellen nicht mit (<a href="../nicht-gezaehlt.html#{e(x["eigen_id"])}">alle Ausnahmen</a>).'
                if x.get("ausschluss") and i == len(x["bedenken"]) else "")
        z.append(klapphinweis(x["bedenken_titel"][i - 1] + (", zählt nicht mit" if x.get("ausschluss") else ""), e(b) + mehr))
    if x["verdeckt"]:
        z.append(klapphinweis("Anzeige abgeschaltet oder verdeckt", "Bei dieser Messung war die Anzeige abgeschaltet oder verdeckt: Das Gerät hat gemessen, aber kein Tempo angezeigt."))
    if (x["limitwechsel"] or {}).get("stufe") == "moeglich":
        z.append(klapphinweis(limitwechsel.titel(x["limitwechsel"]), e(x["limitwechsel"]["text"])))
    fluss = x["verkehrsfluss"]
    if fluss["titel"]:
        z.append(klapphinweis(fluss["titel"], f'{e(" ".join([fluss["text"]] + (fluss["gruen"] if fluss["stufe"] == "stark" else [])))} <a href="{FLUSS_DOKU}">Mehr dazu</a>'))
    if saettigung.gesaettigt((x.get("saettigung") or {}).get("kommend")):
        z.append(klapphinweis(saettigung.TITEL, saettigung_html(x["saettigung"]["kommend"])))
    if not x["eigene"]:
        z.append(klapphinweis("Zuordnung zur Straße nicht geklärt", "Die Zahlen gelten für die ganze Datei, wie die Stadt sie geliefert hat. Ob alle Daten von dieser Straße stammen, ist nicht geklärt."))
    z.append(f"</div>{lagekarte(x)}</div>")
    bild = bilder(x)
    z.append(f'<div class="tafel">{leiste(x)}<p class="stand"><span data-stand>Alle Tage, rund um die Uhr</span> <button type="button" data-zurueck hidden>Zurücksetzen</button></p>'
             + ('<p class="stand vorschlag" data-ferienwahl hidden><span>Enthält auch Schulferien.</span> <button type="button" data-ferien="nein" aria-pressed="false">Nur Schulzeit</button> '
                '<button type="button" data-ferien="ja" aria-pressed="false">Nur Ferien</button></p>' if x.get("schulweg_ferien") else "")
             + (klapphinweis(GEGENVERKEHR, x["gehend_text"], " data-gegenverkehr hidden") if x.get("gehend") else "")
             + (klapphinweis(saettigung.TITEL + " (Gegenverkehr)", saettigung_html(x["saettigung"]["gehend"]), " data-gegenverkehr hidden")
                if x.get("gehend") and saettigung.gesaettigt((x.get("saettigung") or {}).get("gehend")) else "")
             + f'{bild}<div class="wertekarte">{werte(x, not bild)}</div></div>')
    z.append(json_script(daten_js(x), "d-" + x["id"]).replace("<script ", '<script class="ansicht-daten" ', 1))
    return "".join(z) + "</article>"


def hausnummer(x):
    return f'Höhe Nr. {x["hausnummer"]}' if x["hausnummer"] else ""


def liste(xs, gewaehlt, ohne=()):
    """Alle Messungen der Straße mit den wichtigsten Werten; ab zwei. Laufende Messungen (ohne) stehen zuerst und führen zu ihrem Block (laufend)."""
    if len(xs) + len(ohne) < 2:
        return ""
    z = ['<section class="messungen" id="messungen"><h2>Messungen in dieser Straße</h2><ul class="messreihe">']
    z += [f'<li><a href="#{e(o["id"])}"><strong>{ohne_daten.foto_vom(o)}</strong><span>{e(hausnummer(o))}</span><span>{"Tempo " + str(o["limit"]) if o["limit"] else ""}</span>'
          f'<span class="stufentext"><span class="punkt {klasse_ohne(o)}"></span>{e(o["status"])}</span></a></li>' for o in ohne]
    for i in sorted(range(len(xs)), key=lambda j: (xs[j]["bis"], xs[j]["id"]), reverse=True):
        x, k = xs[i], xs[i]["zeiten"].get("alle")
        quote = quote_text(x, k) if k else "–"
        z.append(f'<li><a href="#{e(x["id"])}" data-messung-link="{e(x["id"])}"{" aria-current=true" if i == gewaehlt else ""}><strong>'
                 f'{e(zeitraum_monate(x["von"], x["bis"])) if x["von"] else "ohne Zeitangabe"}</strong><span>{"Richtung " + e(x["richtung"]) if x["richtung"] else ""}'
                 f'{" (ohne Anzeige)" if x["verdeckt"] else ""}</span><span>{"Tempo " + str(x["limit"]) if x["limit"] else "Grenze zweier Limits" if x["limitwechsel"] else ""}</span>'
                 f'<span class="stufentext">{punkt(farbquote(x, k))}{"Einhaltung nicht bestimmbar" if quote == "–" else quote + " halten das Limit ein"}</span>'
                 + (f'<small>Zählt in der Übersicht nicht mit: {e(x["ausschluss"])}</small>' if x.get("ausschluss") else "") + '</a></li>')
    z.append(f'</ul><p class="muted">Das Limit einhalten heißt: höchstens {TOLERANZ} km/h darüber.</p>')
    if any(x.get("ausschluss") for x in xs):
        z.append('<p class="muted"><a href="../nicht-gezaehlt.html">Welche Messungen nicht mitzählen, und warum</a></p>')
    if len({x["limit"] for x in xs if x["limit"]}) > 1:
        z.append('<p class="muted">Das Tempolimit war verschieden. Die Einhaltung lässt sich deshalb nicht direkt vergleichen.</p>')
    if len(collections.Counter((x["breite"], x["laenge"]) for x in xs if x["breite"])) > 1:
        z.append('<p class="muted">Die Messungen stammen von verschiedenen Stellen der Straße.</p>')
    return "".join(z) + "</section>"


# ------------------------------------------------------------------ laufende Messungen (ohne_daten.py)

HIMMELSRICHTUNGEN = {"N": "Norden", "NO": "Nordosten", "O": "Osten", "SO": "Südosten", "S": "Süden", "SW": "Südwesten", "W": "Westen", "NW": "Nordwesten"}


def blick_text(a):
    """Blickrichtung des Displays in Worten, wo sie von Hand angegeben ist."""
    if a.get("blick_zu"):
        return f'Display blickt Richtung {a["blick_zu"]}'
    return f'Display blickt nach {HIMMELSRICHTUNGEN[a["blick_himmelsrichtung"]]}' if a.get("blick_himmelsrichtung") in HIMMELSRICHTUNGEN else ""


def laufend_satz(x):
    if not x["laeuft"]:
        return "Die Messung ist beendet, die Daten liegen noch nicht vor."
    return (f'{"Hier" if x["neu"] else "In dieser Straße"} misst gerade ein Display der Stadt Neuss. Die Ergebnisse stehen hier, sobald das Gerät ausgelesen ist und die '
            "Daten vorliegen.")


def laufend(x):
    """Block einer laufenden Messung: Satz, Karte und Foto, keine Werte."""
    angaben = [ohne_daten.foto_vom(x), hausnummer(x), f'Tempo {x["limit"]}' if x["limit"] else "", f'Fahrtrichtung {richtung_text(x["richtung"])}' if x["richtung"] else "",
               blick_text(x["ausrichtung"])]
    if x["unsicherheit_m"] > karten.UNGENAU_M:
        angaben.append("Lage ungenau: Bekannt ist nur die Straße, nicht die Stelle")
    bild = f'../foto/{e(x["kopie"])}'
    korrektur = ohne_daten.korrektur_text(x)
    karte_ = karten.lagekarte(x["breite"], x["laenge"], x["unsicherheit_m"], None, art=klasse_ohne(x), tiefe="../", strasse=x["name"], richtung=x["ausrichtung"].get("verkehr_grad"))
    return (f'<section class="laufend" id="{e(x["id"])}"><h2>{e(x["status"])}</h2><div class="ansicht-kopf"><div><p class="vorspann">{e(laufend_satz(x))}</p>'
            f'<p class="muted">{" · ".join(e(a) for a in angaben if a)}</p>'
            f'<figure><a class="foto" href="{bild}"><img src="{bild}" width="1080" height="1440" loading="lazy" '
            f'alt="{e(x["name"])} mit dem Display an seinem Mast, Aufnahme vom {ohne_daten.tag_de(x["tag"])}"></a>'
            f'<figcaption>{f"<p>{e(korrektur)}</p>" if korrektur else ""}<p class="muted">Beschriftung der Verwaltung im Bild: <q>{e(x["beschriftung"])}</q></p>'
            f'<p class="muted">{e(x["rechte"])}</p></figcaption></figure></div>{karte_}</div></section>')


def neue_seite(slug, start, ohne):
    """Seite einer Straße, in der es noch keine Messung mit Daten gibt: nur laufende Messungen und die Straßen in der Nähe. Kommen die Daten, baut
    seiten_bauen.standortseite dieselbe Adresse."""
    xs = [x for x in ohne if x["seite"] == slug]
    name = xs[0]["name"]
    return "".join([rahmen.anfang(f"{name}: Tempomessung", f"standorte/{slug}.html", tiefe="../", aktiv="karte.html", klasse="detail strasse",
                                  beschreibung=f"{name} in Neuss: {xs[0]['status']}. {laufend_satz(xs[0])}",
                                  mehr_head='<script src="../labor.js"></script>\n' + rahmen.krumen(("Karte und Liste", "karte.html"), (name, f"standorte/{slug}.html"))),
                    f'<p class="pfad"><a href="../karte.html">Karte und Liste</a></p>\n<h1>{e(name)}</h1>\n'] + [laufend(x) for x in xs]
                   + [nachbarn_html(slug, start, ohne), rahmen.ende("../", (), '<script src="../karte.js" defer></script>\n<script src="../seite.js" defer></script>')])


# ------------------------------------------------------------------ andere Straßen

def nachbarn(slug, start, n=4, ohne=()):
    """Die nächstgelegenen Messstellen aus start.json (stadtzahlen.py), die auf der Karte mitzählen: zuerst andere Stellen derselben Straße.
    Laufende Messungen (ohne) verdrängen keine davon: Liegt eine näher als die n-te, kommt sie dazu."""
    je = {m["id"]: m for m in start["messungen"]}
    hier = (je.get(start["karte"].get(slug)) or next((m for m in start["messungen"] if m["seite"] == slug and m["breite"]), None)
            or next((x for x in ohne if x["seite"] == slug), None))
    if not hier or not hier["breite"]:
        return []

    def rang(m):
        ost = (m["laenge"] - hier["laenge"]) * math.cos(math.radians(hier["breite"]))
        return m["name"].split(" (")[0] != hier["name"].split(" (")[0], math.hypot(ost, m["breite"] - hier["breite"]), m["seite"]
    mit = sorted((je[i] for s, i in start["karte"].items() if s != slug and je[i]["breite"]), key=rang)[:n]
    return sorted(mit + [x for x in ohne if x["seite"] != slug and (len(mit) < n or rang(x) < rang(mit[-1]))], key=rang)


def nachbarn_html(slug, start, ohne=()):
    """Weiter zu anderen Straßen: Tempolimit und Einhaltung ihrer jüngsten Messung oder „Messung läuft“; leer ohne Lage."""
    ms = nachbarn(slug, start, ohne=ohne) if start and start.get("karte") else []  # ohne „karte“: Probelauf, in dem keine Messung mitzählt
    if not ms:
        return ""
    z = ['<section class="nachbarn"><h2>Messstellen in der Nähe</h2><ul class="treffer">']
    for m in ms:  # eine Zeile je Straße: Der Abschnitt steht auf jeder Seite und soll nur weiterführen
        if "laeuft" in m:
            z.append(f'<li><a href="{e(ohne_daten.adresse(m)[len("standorte/"):])}"><span class="name"><span class="punkt {klasse_ohne(m)}"></span><strong>{e(m["name"])}</strong></span>'
                     f'<span>{e(m["status"])}</span></a></li>')
            continue
        q = m["zeiten"]["alle"].get("qualifiziert") if m["limit"] else None
        z.append(f'<li><a href="{e(m["seite"])}.html"><span class="name">{punkt(q)}<strong>{e(m["name"])}</strong></span>'
                 f'<span>{"Tempo " + str(m["limit"]) if m["limit"] else ""}{f", {prozent(q)} % halten es ein" if q is not None else ""}</span></a></li>')
    return "".join(z) + f'</ul><p class="muted">Mit {TOLERANZ} km/h Toleranz.</p><p><a href="../karte.html">Alle Straßen auf der Karte</a></p></section>'
