# Hinweise für KI-Assistenten

Dieses Repository enthält die Rohdaten (DSD-Dateien) der Dialogdisplays in Neuss und die Skripte, die daraus die Seite
<https://neuss.verkehrsmessungen.de/> bauen. Für Fragen zu einem Standort oder zu Geschwindigkeiten gilt:

## 1. Fertige Daten laden, nicht selbst rechnen

Die bereinigten Daten liegen fertig unter <https://neuss.verkehrsmessungen.de/daten/> (per `curl` erreichbar,
Spalten in [DATEN.md](DATEN.md)). Sie sind in Ortszeit, mit geprüfter Uhr, ohne Rauschboden und nach Einsätzen zugeordnet.
`dsd2csv.py` auf eine einzelne DSD-Datei anzuwenden, liefert dagegen die rohe Sicht der Datei: Gerätezeit, Rauschen und
Fahrzeuge anderer Standorte. Die ganze Pipeline lokal nachzurechnen (`.github/workflows/pages.yml`) dauert über zehn Minuten
und ist nur nötig, wenn Skripte oder Belege geändert werden.

## 2. Eigene Auswertungen, nicht Auslesungen

Eine DSD-Datei ist eine **Auslesung** (`a-…`): Das Gerät wurde vor Ort ausgelesen, kein Standort. Meist wurde es danach erst Tage oder
Wochen später umgehängt: **Der Anfang einer Datei gehört oft noch zum vorigen Standort**, das Ende manchmal schon zum nächsten. Ein Bruch
in der Mitte einer Datei ist darum oft ein Ortswechsel und kein Effekt am Standort. Die **städtische Auswertung** (`s-…`) ist der Zeitraum,
den die Verwaltung angibt; auch er kann Daten eines anderen Standorts enthalten.

Die Hauptauswertung folgt den **eigenen Auswertungen** (`e-…`: wann ein Gerät tatsächlich wo gemessen hat,
[docs/auswertungen.md](docs/auswertungen.md)):

| Frage | Datei unter /daten/ |
| --- | --- |
| Zeitraum, Gerät, Status einer eigenen Auswertung; welche Teile anderer Dateien dazugehören | `auswertungen-eigen.csv` |
| Einhaltung, Raten, Mittel, V85 eines Standorts, auch nach Tageszeit (nur Zeiten ohne Regen am Standort, in 10-Minuten-Schritten) | `kennzahlen.csv` mit `bereich` = `eigen` und `id` = `eigen_id` |
| eigene Zeitfenster, Verteilungen | `auswertungen-eigen-stunden.csv.gz` |
| Zeitraum und Zahlen der Verwaltung | `auswertungen-stadt.csv`, `kennzahlen.csv` mit `bereich` = `stadt` |
| Zahlen über alle Messstellen (Median, Höchstwerte) und Regel, was mitzählt | `../start.json`, [docs/stadtzahlen.md](docs/stadtzahlen.md) |
| Umhängen, Inbetriebnahme (minutengenau) | `bewegungen.csv` |
| Gegenverkehr (sieht die Anzeige nicht) | dieselben Dateien unter `gehend/`; nie mit der Richtung kommend zusammenzählen |

Die ID steht in der Adresse der Detailseite: `standorte/martinstrasse.html#e-116-martinstrasse-dsd16734-tempo30-8/daten`
gehört zu `eigen_id` = `e-116-martinstrasse-dsd16734-tempo30-8`. Zeilen mit `bereich` = `auslesung` oder `abschnitt` und die
Dateien `summary.csv` und `auslesungen.yaml` sind die Sicht je Datei; sie nur nehmen, wenn ausdrücklich danach gefragt ist.

## 3. Lage

Die Koordinaten der Standorte sind meist Schätzungen aus dem Straßennamen ([docs/standorte.md](docs/standorte.md)). `sicherheit`
= `manuell korrigiert` heißt: von Hand angegeben, in `belege/standort-hinweise.json` mit Quelle. Neue Ortsangaben kommen dorthin,
danach `python3 -I metadaten.py .` und die erzeugten Dateien (`*/metadaten.yaml`, `belege/metadaten.json`, `belege/standorte.json`)
mit committen.

**Grenze zweier Tempolimits:** Hängt ein Display nahe an einem Limitwechsel, sagt die Messung über keinen der beiden Bereiche viel aus
([docs/limitwechsel.md](docs/limitwechsel.md), Spalte `limitwechsel` in `auslesungen.csv`). Die Einhaltung dort nicht deuten. Fällt ein
solcher Fall auf (Foto, Mitteilung, Ortskenntnis), gehört er mit Quelle nach `belege/limitwechsel.json`.

**Freier Verkehrsfluss:** Nahe an Ampeln und Kreuzungen ohne Vorfahrt bremsen Fahrzeuge oder fahren an ([docs/verkehrsfluss.md](docs/verkehrsfluss.md), Spalte
`verkehrsfluss` in `auslesungen.csv`). Eine gute Einhaltung oder ein niedriges mittleres Tempo dort nicht ohne diesen Vorbehalt deuten. Die Stufe
beschreibt das Umfeld, nicht die Größe des Fehlers. Bekannte Vorfahrtregelungen gehören nach `belege/vorfahrt.json`.

**Nicht erfasste Fahrzeuge:** Nach jeder Messung sind die Geräte einige Sekunden fast blind. Auf einigen verkehrsreichen Straßen fehlen geschätzt mindestens 30 % der Fahrzeuge
([docs/totzeit.md](docs/totzeit.md#sättigung), `saettigung.csv`). Fahrzeugzahlen und Raten sind Untergrenzen. In Versuchen mit großem Verlust lag die V85 etwa 1 km/h zu hoch, die Einhaltung (ohne Toleranz gerechnet) bis zu 5 Punkte zu niedrig.

## 4. Nüchtern auswerten, nicht Partei ergreifen

Die Seite soll sichtbar machen, was in den Daten steckt: Analysen, Vergleiche, Zeitachsen, Erklärungen und Schlussfolgerungen aus den Daten
(etwa die Einhaltung über alle Messstellen oder der Unterschied zwischen Tag und Nacht) sind erwünscht. Dabei gilt:

- **Belegt:** Eine Aussage nennt Zahl der Messungen, Zeitraum und Rechenweg und reicht nur so weit wie die Daten. „Alle“, „überall“ und
  „immer“ nur, wenn es ohne Ausnahme stimmt; „stadtweit“ heißt: an den Messstellen, nicht in ganz Neuss.
- **Eigener Maßstab:** Bewertet wird nur mit der qualifizierten Einhaltung: Anteil der Fahrzeuge bis Tempolimit + 3 km/h ([docs/stufen.md](docs/stufen.md)).
  Die 3 km/h sind die einzige Toleranz und stehen dabei, wo eine Quote genannt wird. Die Quote ohne Toleranz steht nur in den Dateien. Die V85 ist eine Kennzahl
  ohne Farbe und wird nicht mit dem Limit verrechnet. Einstufungen der Verwaltung („noch akzeptabel“) nur dort,
  wo ihre Mitteilung wiedergegeben wird, und als ihre gekennzeichnet.
- **Vorsichtige Deutung ist erlaubt,** wenn sie als solche erkennbar ist („könnte“, „passt zu“) und einen Grund nennt, zum Beispiel:
  Langsame Messwerte könnten im unteren Bereich von Menschen zu Fuß stammen, im mittleren von Fahrrädern und abbiegenden Fahrzeugen.
  Schwer haltbare Deutungen gehören nicht auf die Seite; ist eine Ursache nicht belegt, steht das dabei.
- **Keine Seite für oder gegen das Auto,** keine Appelle und keine wertenden Namen für Straßen oder Fahrende. Die Gefährdung ist eine
  Auswertung unter mehreren, nicht der Schwerpunkt.
