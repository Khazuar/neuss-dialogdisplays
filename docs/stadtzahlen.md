# Zahlen über alle Messstellen

> Eigene Auswertung, nicht amtlich. Fehler im Verfahren und in der Auswertung können nicht ausgeschlossen werden (ohne Gewähr).

Startseite, Karte und Befunde fassen viele Messungen zusammen. `stadtzahlen.py` rechnet diese Zahlen aus den Dateien unter `/daten/` und schreibt
sie nach `start.json`. Niemand wählt sie von Hand aus, auch die Höchst- und Tiefstwerte nicht.

## Welche Messungen zählen

Grundlage sind die [eigenen Auswertungen](auswertungen.md) (wann ein Gerät tatsächlich wo gemessen hat), Richtung kommend. Nicht mit zählt eine
Messung, wenn eines davon zutrifft; geprüft wird in dieser Reihenfolge:

1. Sie hat keine Fahrzeuge oder kein Tempolimit.
2. Ihr Ort oder Zeitraum ist unsicher (`status` = `unsicher`).
3. Das Display hing nachweislich an der Grenze zweier Tempolimits ([limitwechsel.md](limitwechsel.md)).
4. Ihre Geschwindigkeiten sind nicht plausibel (V95 mindestens 60 km/h über dem Limit).
5. Sie ist kürzer als 7 Tage, oder das Gerät hat weniger als 120 Stunden vollständig aufgezeichnet.

Laufende Messungen ([standorte.md](standorte.md#laufende-messungen)) stehen nicht in `start.json` und damit in keiner dieser Zahlen.

Beim Datenstand vom Dezember 2026 zählen 95 von 108 Messungen an 79 von 84 Standorten. Die übrigen bleiben in der [Tabelle](https://neuss.verkehrsmessungen.de/tabelle.html)
und auf den Seiten der Straßen. Jede steht mit ihrem Grund auf der Seite
[Was nicht mitzählt, und warum](https://neuss.verkehrsmessungen.de/nicht-gezaehlt.html); die Sätze dort bildet `stadtzahlen.py` (`begruendung`) aus den Daten, in
`start.json` stehen sie im Feld `begruendung`.

**Einhaltung nur, wo das Gerät langsam genug misst.** Drei der 95 Messungen (Mühlenstraße zweimal, Lanzerather Buschweg, jeweils Tempo 10) haben erst ab
9 bis 11 km/h aufgezeichnet. Wer dort das Limit einhielt, steht fast nie in den Daten, und die Einhaltung käme auf 0 bis 5 %. Beginnt die Aufzeichnung
erst bei Limit − 1 km/h oder darüber, zählt die Messung deshalb bei der Einhaltung nicht mit (92 statt 95), und die Quoten bleiben auch in `kennzahlen.csv`, in der Tabelle und auf den
Straßenseiten leer (`einhaltung.py`). Die V85 (24 km/h) ist dort eher zu hoch, die Stufe
aber robust: Sie bliebe erst dann unter +10 km/h, wenn etwa doppelt so viele Fahrzeuge fehlten, wie aufgezeichnet sind.

## Wie zusammengefasst wird

**Median der Messungen.** „X % halten das Limit ein“ ist die mittlere Messung: Die Hälfte liegt darüber, die Hälfte darunter. So zählt jede Messung gleich
viel. Zählt man stattdessen alle Fahrzeuge zusammen, kommt ein Viertel allein von der Villestraße, und die Zahl ist eine andere:

| Einhaltung | Median der Messungen | alle Fahrzeuge zusammen |
|---|---|---|
| ganzer Tag | 74,7 % | 63,1 % |
| 22–6 Uhr | 61,1 % | 51,8 % |
| 6–12 Uhr | 78,1 % | 65,5 % |

**Je Tagesstunde** gilt dasselbe, aber nur für Messungen mit mindestens 20 Fahrzeugen in dieser Stunde (nachts um 3 sind es darum weniger). Gezählt werden wie in
`kennzahlen.csv` nur Fahrzeuge in Zeiten ohne Regen; das Skript prüft, dass Stundendatei und Kennzahlen dieselbe Zahl ergeben.

**Je Straße auf der Karte** steht die jüngste Messung, die mitzählt. Die Straßenseite selbst beginnt mit der jüngsten Messung, deren Ort, Zeitraum und Dauer gesichert
sind; das kann auch eine an der Grenze zweier Tempolimits sein, die hier nicht mitzählt. Die Farben sind die [Stufen der V85](stufen.md).

**„Jedes n-te Fahrzeug bei Tempo 30 schneller als 50 km/h“** zählt alle Fahrzeuge der mitzählenden Messungen mit Tempo 30 zusammen. Verkehrsreiche Straßen haben hier
mehr Gewicht.

**Höchst- und Tiefstwerte:** Bei Gleichstand (gerundet wie angezeigt) stehen alle Messungen da.

## Grenzen

- Die Displays hängen dort, wo Verwaltung und Bezirksausschüsse sie haben wollten. Die Zahlen gelten für die gemessenen Straßen, nicht für ganz Neuss.
- Wer gemessen wird, sieht sein Tempo (außer bei der [verdeckten Messung](verdeckt.md) auf der Villestraße). Ohne Display wird möglicherweise anders gefahren.
- Die Messungen stammen aus verschiedenen Jahren und Jahreszeiten.
- Einige Straßen sind mehrfach gemessen und zählen mehrfach.

Code: `stadtzahlen.py`, Tests: `test_stadtzahlen.py`.
