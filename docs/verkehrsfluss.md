# Freier Verkehrsfluss an der Messstelle

> Eigene Auswertung, nicht amtlich. Fehler im Verfahren und in der Auswertung können nicht ausgeschlossen werden (ohne Gewähr).

Eine saubere Messung erfasst frei fließenden Verkehr: Fahrzeuge, die ihr Tempo selbst wählen. An Ampeln, vor Kreuzungen ohne Vorfahrt und an Einmündungen
bremsen sie, fahren an oder folgen anderen. Mittleres Tempo und Einhaltung sehen dann günstiger aus als bei freier Fahrt. `verkehrsfluss.py` stuft das Umfeld
jedes Displays ein.

## Stufen

| Stufe | Grundlage | Folge |
| --- | --- | --- |
| `stark` | Ampel auf der Messstraße, oder die Messstraße hat an einer Kreuzung keine Vorfahrt (Schild oder belegtes rechts vor links), nach Abzug der Unsicherheit der Lage höchstens 100 m entfernt | Hinweis auf der Straßenseite (zugeklappt), Warnzeichen in der Tabelle |
| `mehrere` | mindestens 3 Punkte, siehe unten | Hinweis auf der Straßenseite (zugeklappt) |
| `gering` | weniger als 3 Punkte | Hinweis nur direkt an einer Kreuzung oder Einmündung, sonst Angabe unter „Datenqualität, Lage und Downloads“ |
| `unbekannt` | Lage ungenauer als ±100 m oder Messstraße in OpenStreetMap nicht gefunden | Angabe unter „Datenqualität, Lage und Downloads“ |

Punkte: Jede Kreuzung oder Einmündung zählt bis 100 m einen Punkt, bis 50 m zwei. Wartet dort nachweislich nur die Querstraße, zählt sie die Hälfte. Eine kleine
nachrangige Einmündung stört also wenig, mehrere zusammen stören mehr. Die Gewichte und die Grenzen sind gesetzt, nicht gemessen.

Grundlage sind `belege/osm-umfeld.json` (OpenStreetMap, ODbL) und `belege/vorfahrt.json` (Ortskenntnis). `python3 -I verkehrsfluss.py` listet alle Ordner mit
Gründen. Stand Dezember 2026: 14 stark, 12 mehrere, 25 gering, 51 unbekannt (Ordner, nicht Messungen).

**Nichts wird ausgeschlossen.** Störungen bremsen in der Regel. Eine Überschreitung trotz Störung bleibt aussagekräftig, eine gute Einhaltung nur mit
Vorbehalt. Das unterscheidet diese Fälle von Messungen an der [Grenze zweier Tempolimits](limitwechsel.md), wo gar kein Limit für die ganze Messung gilt.

„Direkt an“ heißt: auch bei ungünstigster Lage höchstens 50 m entfernt. Sonst steht „In der Nähe“.

## Vergleich mit der Grünphase

Wo sich eine Grünphase schätzen lässt ([kreuzungen.md](kreuzungen.md#verkehrstaktung)), nennt die Straßenseite V85 und Einhaltung in der Grünphase ohne die ersten
10 und die letzten 5 Sekunden, daneben die Werte aller Phasen derselben Stunden (ab 200 Fahrzeugen). Die V85 ändert sich wenig (0 bis 2 km/h), das mittlere Tempo
zum Teil stark: An der Bonner Straße (`47_…`) steigt der Median in Richtung kommend von 19 auf 34 km/h.

Ob ein Fahrzeug nach dem Anfahren schon wieder sein volles Tempo hatte, zeigen die Daten nicht: Je Fahrzeug steht nur ein Wert in der Datei.

## Warum keine Punktzahl auf der Seite

Ein Probemaß aus Zahl, Art und Entfernung der Kreuzungen hing bei 46 Messungen nicht erkennbar mit dem Verhältnis von mittlerem Tempo zu V85 zusammen
(Rangkorrelation −0,03, p = 0,86). Lagen bis ±100 m und die Verschiedenheit der Straßen können einen Zusammenhang verdecken. Die Stufe sagt deshalb, was in der Nähe
liegt, nicht, um wie viele km/h eine Messung verfälscht ist.

Auch über den Abstand zum vorausfahrenden Fahrzeug lässt sich freier Verkehr hier nicht auswählen: Die meisten Geräte nehmen nach jedem Datensatz einige Sekunden lang
keinen neuen auf ([totzeit.md](totzeit.md)). Dichtes Folgen steht nicht in den Daten, und ein Filter ab 6 s ändert die V85 in 111 von 114 Dateien nicht.

## Literatur

Die Angaben stammen aus Auszügen und Zusammenfassungen, die Originale sind nicht im Volltext geprüft. Einen fertigen Index für die Güte einer Messstelle haben wir
nicht gefunden, ebenso keine Stelle in den deutschen Empfehlungen für Verkehrserhebungen (EVE).

- Highway Capacity Manual (USA): Das Grundtempo innerörtlicher Abschnitte sinkt mit der Dichte der Zufahrten,
  [f_A = −0,078 · D_a / N_th](https://www.nationalacademies.org/read/27895/chapter/14) (mph, Zufahrten je Meile, Fahrstreifen je Richtung). Umgerechnet sind das bei einem
  Fahrstreifen etwa 2 km/h bei 10 Zufahrten je km. Der Ampelabstand ist ein eigener Faktor.
- [Speed Limit Setting Handbook](https://highways.dot.gov/sites/fhwa.dot.gov/files/Speed-Limit-Setting-Handbook.pdf) (FHWA, nach MUTCD): Tempo außerhalb des Einflusses von Ampeln
  messen, etwa eine halbe Meile (800 m) entfernt. Nach diesem Maßstab wären in Neuss kaum Messungen frei.
- Vogel 2002, [What characterizes a “free vehicle” in an urban area?](https://www.sciencedirect.com/science/article/abs/pii/S1369847802000037): Innerorts gilt ein Fahrzeug ab etwa 6 s
  Zeitlücke als frei.

## Grenzen

- Die Hälfte der Ordner hat keine genaue Lage. `unbekannt` heißt nicht ungestört.
- Bei großer Unsicherheit der Lage (bis ±100 m) kann eine als `stark` geführte Ampel auch weiter weg liegen.
- Rechts vor links ist in OpenStreetMap meist nicht eingetragen und zählt nur, wo es in `belege/vorfahrt.json` steht. In Tempo-30-Zonen ist es die Regel; die Stufe ist
  dort eher zu günstig.
- Unbenannte Zufahrten, Engstellen, Bushaltestellen, Zebrastreifen und parkende Fahrzeuge fehlen.
