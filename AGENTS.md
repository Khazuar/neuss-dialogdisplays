# Hinweise für KI-Assistenten

Dieses Repository enthält die Rohdaten (DSD-Dateien) der Dialogdisplays in Neuss und die Skripte, die daraus die Seite
<https://khazuar.github.io/neuss-dialogdisplays/> bauen. Für Fragen zu einem Standort oder zu Geschwindigkeiten gilt:

## 1. Fertige Daten laden, nicht selbst rechnen

Die bereinigten Daten liegen fertig unter <https://khazuar.github.io/neuss-dialogdisplays/daten/> (per `curl` erreichbar,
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
| V85, Mittel, Einhaltung, Raten eines Standorts, auch nach Tageszeit (nur Zeiten ohne Regen am Standort, in 10-Minuten-Schritten) | `kennzahlen.csv` mit `bereich` = `eigen` und `id` = `eigen_id` |
| eigene Zeitfenster, Verteilungen | `auswertungen-eigen-stunden.csv.gz` |
| Zeitraum und Zahlen der Verwaltung | `auswertungen-stadt.csv`, `kennzahlen.csv` mit `bereich` = `stadt` |
| Umhängen, Inbetriebnahme (minutengenau) | `bewegungen.csv` |
| Gegenverkehr (sieht die Anzeige nicht) | dieselben Dateien unter `gehend/`; nie mit der Richtung kommend zusammenzählen |

Die ID steht in der Adresse der Detailseite: `standorte/martinstrasse.html#e-116-martinstrasse-dsd16734-tempo30-8/allgemein`
gehört zu `eigen_id` = `e-116-martinstrasse-dsd16734-tempo30-8`. Zeilen mit `bereich` = `auslesung` oder `abschnitt` und die
Dateien `summary.csv` und `auslesungen.yaml` sind die Sicht je Datei; sie nur nehmen, wenn ausdrücklich danach gefragt ist.

## 3. Lage

Die Koordinaten der Standorte sind meist Schätzungen aus dem Straßennamen ([docs/standorte.md](docs/standorte.md)). `sicherheit`
= `manuell korrigiert` heißt: von Hand angegeben, in `belege/standort-hinweise.json` mit Quelle. Neue Ortsangaben kommen dorthin,
danach `python3 -I metadaten.py .` und die erzeugten Dateien (`*/metadaten.yaml`, `belege/metadaten.json`, `belege/standorte.json`)
mit committen.

## 4. Keine Deutung

Repository und Seite beschreiben die Daten, sie bewerten keine Standorte. Deutungen gehören nicht in Commits, Doku oder Seiten.
