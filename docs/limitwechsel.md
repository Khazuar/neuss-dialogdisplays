# Messungen an der Grenze zweier Tempolimits

> Eigene Auswertung, nicht amtlich. Fehler im Verfahren und in der Auswertung können nicht ausgeschlossen werden (ohne Gewähr).

Hängt ein Display nahe an einem Limitwechsel, misst es im Übergang: Die Fahrzeuge bremsen oder beschleunigen gerade. Als Hinweis an die Fahrenden kann
der Platz gut gewählt sein, für die Messung ist er ungünstig. Das Radar reicht typisch 100 m weit nach vorn ([dsd-format.md](dsd-format.md)), und je
Fahrzeug steht nur ein Tempo in der Datei. Eintritts- und Austrittsgeschwindigkeit sind in keiner Datei dieses Bestands getrennt gespeichert. Die
Einhaltung beschreibt deshalb weder den Bereich vor noch den hinter der Grenze.

## Zwei Stufen

| Stufe | Grundlage | Folge |
| --- | --- | --- |
| `belegt` | von Hand in `belege/limitwechsel.json`, mit Quelle (Foto, Ortskenntnis) | zählt nicht in den [Stadtzahlen](stadtzahlen.md) (Median, Höchstwerte, Rangliste), auf der Karte grau, auf der Straßenseite Hinweis statt Einhaltung, in der Tabelle grau am Ende |
| `moeglich` | ebenda, oder OpenStreetMap (`belege/osm-limitwechsel.json`) | nur Hinweis und Warnzeichen |

Aus OpenStreetMap folgt `moeglich`, wenn die Messstraße ihr `maxspeed` wechselt (oder in einen verkehrsberuhigten Bereich übergeht) und die Stelle, abzüglich
der Unsicherheit der Lage, höchstens 100 m vom Display entfernt ist. Ist die Blickrichtung des Displays bekannt, zählt nur ein Wechsel vor dem Display, denn
nur dort misst das Radar: An der Lüttenglehner Straße (`122_…`) liegt ein Wechsel 73 m hinter dem Display und zählt deshalb nicht.
`tools/osm_limitwechsel.py` holt die Angaben, `python3 -I limitwechsel.py` listet alle Fälle. Die Messwerte bleiben in allen Dateien stehen.

## Richtung der möglichen Verfälschung

Bei der Stufe `moeglich` nennt der Hinweis, in welche Richtung der Übergang die Einhaltung verschieben kann, falls er sie verschiebt. Verglichen wird das
Limit der Messung mit dem anderen Limit am Wechsel:

| Nebenan gilt | Die Fahrzeuge fahren dort eher | Die Einhaltung erscheint eventuell | Beispiel |
| --- | --- | --- | --- |
| ein niedrigeres Limit | langsamer (noch nicht beschleunigt oder schon am Bremsen) | zu hoch | Lüttenglehner Straße (`82_…`): Tempo 50, nebenan Tempo 40 |
| ein höheres Limit | schneller (noch nicht gebremst oder schon am Beschleunigen) | zu niedrig | Im Tal: Tempo 30, nebenan Tempo 50 |

Nennt OpenStreetMap das Limit der Messung an der Stelle gar nicht, bleibt die Richtung offen. Das ist eine Überlegung zum Fahrverhalten, keine Messung:
Größe und Vorhandensein des Effekts sind nicht bekannt.

## Nievenheimer Straße, August bis November 2026

Das Foto der Verwaltung vom 12.08.2026 zeigt das Schild „Tempo 30“ am Mast unmittelbar vor dem Display. In OpenStreetMap wechselt das Limit an der Einmündung
Thomas-Mann-Straße, etwa 23 m vor dem Display: aus Nordnordwesten kommend 50 (Weg 1469846348), danach 30 (Weg 24739138), beide seit 23.01.2026 so geteilt. Das
passt zusammen; die genaue Stelle des Schilds belegt das Foto. In OpenStreetMap ist das Schild selbst nicht eingetragen.

## Grenzen

- Geprüft sind nur Ordner mit einer Lage bis ±100 m (51 von 102). Kein Hinweis heißt deshalb nicht, dass es keinen Wechsel gibt.
- Es gilt der Stand von OpenStreetMap am Tag der Abfrage. Wurde die Angabe nach der Messung bearbeitet, sagt der Hinweis das; das Limit kann zur Messzeit ein
  anderes gewesen sein.
- Ändert die Straße am Wechsel ihren Namen, fällt er nicht auf.
