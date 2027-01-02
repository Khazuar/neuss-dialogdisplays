# Dialogdisplay-Messdaten (IFG-Anfrage)

Rohdaten (`.dsd`) der Geschwindigkeits-Dialogdisplays der Stadt Neuss, dazu Skripte, die sie in lesbare Formate umwandeln
und je Messstelle auswerten. Einen Teil der Daten hat die Stadt nach dem Informationsfreiheitsgesetz (IFG) herausgegeben,
einen Teil stellt die zuständige Stelle direkt bereit. Auswertung, Technik und Veröffentlichung sind ein privates Projekt,
unabhängig von der Stadt.

**Nachrechnen statt glauben:** Niemand muss den Ergebnissen einfach vertrauen. Deshalb liegen neben den Auswertungen auch die
Messdaten und die Skripte offen. So lässt sich jede Zahl nachrechnen, jede Schlussfolgerung prüfen und Eigenes auswerten.

> **Hinweis:** Die Auswertungen (CSV, YAML und Kennzahlen wie V85 oder Einhaltungsquote) sind meine
> eigenen Berechnungen aus den Rohdaten. Sie stammen weder von der Stadt Neuss noch vom Hersteller der
> Geräte, sind nicht amtlich und nicht für Bußgeld- oder Gerichtsverfahren gedacht. **Fehler in der Auswertung
> (Skripte, Annahmen, Zuordnung der Angaben zu den Auslesungen) können nicht ausgeschlossen werden; alle Angaben
> sind ohne Gewähr.** Gefährdung, Lärm und Ereignisse pro Nacht sind Schätzungen und kein Gutachten. – Fabian Grewing

**Fertige, bereinigte Daten** (je eigener und städtischer Auswertung, nicht nur je Datei) liegen unter <https://neuss.verkehrsmessungen.de/daten/>,
beschrieben in [DATEN.md](DATEN.md). Hinweise für KI-Assistenten: [AGENTS.md](AGENTS.md).

**Drei Ebenen** ([docs/auswertungen.md](docs/auswertungen.md)): Eine DSD-Datei ist eine **Auslesung** (das Gerät wurde vor Ort
ausgelesen). Die **städtische Auswertung** ist ein Standort mit dem Zeitraum, den die Verwaltung angibt. Die **eigene Auswertung** ist der
Zeitraum, in dem das Gerät nach unserer Zuordnung tatsächlich dort hing; ihr folgt die Hauptauswertung.

**Im Repository liegen nur die DSD-Rohdaten und die Skripte.** Die abgeleiteten Daten (CSV und YAML)
werden aus den DSDs erzeugt und separat veröffentlicht, siehe [Abgeleitete Daten](#abgeleitete-daten).

## Inhalt

- `<Nr>_<Straße>/*.dsd` – je Ordner eine oder mehrere Auslesungen; die Ordner ab `119_` hat der Betreiber dieses Repositories angelegt
  (die Lieferung vom Dezember 2026 kam ohne Ordner, Messstelle und Gerätenummer standen im Begleitschreiben)
- `belege/fotos.json` – Fotos der Verwaltung von den Displays (Kontrolle der Geräte; Ort, Datum und Uhrzeit im Bild): Aufnahmezeit, Gerät
  und Beschriftung, Beleg für Aufhängeort, Blickrichtung und den Zeitpunkt des Umhängens. Die Angaben daraus sind von Hand eingetragen.
  Verkleinerte Kopien liegen mit Zustimmung der Stadt Neuss in `site/foto/` (die Fotos vom 21.12.2026 stehen in `belege/ohne-daten.json`), Kennzeichen und Personen sind unkenntlich gemacht; sie sind nicht CC0.
  Weitere Fotos (Herkunft `privat`, etwa `Stationär_Villestraße/FR Norf/foto-2026-12-13.jpg`) sind mit Erlaubnis des Urhebers im Repository,
  mit eigenen Angaben zu Urheber und Rechten; sie sind nicht CC0
- `belege/ohne-daten.json`, `ohne_daten.py` – laufende Messungen: gemeldete Displaystandorte, zu denen noch keine DSD-Datei vorliegt, mit Foto. Sie stehen in
  Suche, Karte, Liste und auf den Straßenseiten als „Messung läuft“, in keiner Zahl und nicht unter `/daten/` ([docs/standorte.md](docs/standorte.md#laufende-messungen))
- `dsd2csv.py` – DSD → CSV und YAML-Auswertung
- `uhr_belege.py` – prüft für jeden Abschnitt einer Aufzeichnung, ob man der Geräteuhr glauben darf
  (`plausibel`, `eingeschraenkt`, `unbrauchbar`), mit Belegen
- `rauschen.py` – schätzt je Datei den Rauschboden (sehr langsame Messwerte, deren Rate nicht vom Verkehr abhängt) und rechnet
  ihn heraus, wo das belegt ist
- `<Standortordner>/uhr-analyse.md` – je Standort eine lesbare Fassung der Urteile mit allen Belegen
- `metadaten.py` – ordnet die Angaben der Verwaltung (Messstelle, Fahrtrichtung, Zeitraum, Tempolimit, V85 …) den
  DSD-Dateien zu und schreibt je Standort eine `metadaten.yaml` mit Quellen
- `<Standortordner>/metadaten.yaml` – zusätzlich erhobene Metadaten, siehe [docs/metadaten.md](docs/metadaten.md), darunter der
  geschätzte Standort mit Koordinaten und Unsicherheit ([docs/standorte.md](docs/standorte.md))
- `standorte.py` – schätzt aus Straße, Hausnummer und Ortsangaben die Koordinaten der Messstellen (`python3 -I standorte.py` zeigt die Tabelle)
- `belege/` – Ergebnisse der Prüfung (`uhr-bewertung.json`) und der Auswertung der Mitteilungen der
  Verwaltung (`ris.json`, `ris-messstellen.json`, `ris-zuordnung.json`, `metadaten.json`) sowie die
  Korrekturen des Tempolimits, wo die Mitteilung ein anderes Limit nennt als die DSD (`korrekturen.json`), und die
  Wetterdaten des Deutschen Wetterdienstes je Tag (`wetter.json`, **CC BY 4.0**, siehe [Lizenz](#lizenz)), die Hauskoordinaten der
  Stadt Neuss (`neuss-adressen.csv`, Geobasis NRW, dl-de/zero-2-0), die Ortshinweise zu den Messstellen (`standort-hinweise.json`),
  die Vorfahrtregelung an Kreuzungen nahe den Displays aus Ortskenntnis, wo OpenStreetMap kein Schild nennt (`vorfahrt.json`),
  die geschätzte Lage der Standortordner (`standorte.json`, bestimmt auch die Wetterstation je Messstelle) und das Register der
  Verhaltensgruppen der Stadt (`verhaltensgruppen-register.json`: feste Namen, Deutung mit Stufe, Vorlagen; Forschungsstand) und die
  stündlichen Zählungen zweier Radzählstellen (`zaehlstellen.json`, **CC BY-SA 4.0**, siehe [Lizenz](#lizenz))
- `tools/osm_belege.py` – prüft die Einträge in `belege/osm.json` gegen die Versionsgeschichte von OpenStreetMap (Version zur Messzeit und
  heute, Änderungen der Verkehrsführung)
- `tools/osm_kreuzungen.py` – Kreuzungen einer Messstraße aus OpenStreetMap (Entfernung und Winkel zum Display, Ströme je Richtung nach
  `docs/kreuzungen.md`, Ampeln, Wartepflicht, abknickende Messstraße, getrennte Richtungsfahrbahnen), Hilfe für Standorthinweise
- `tools/osm_umfeld.py` – Kreuzungen und Einmündungen bis 150 m um jedes genau genug bekannte Display, Stand OpenStreetMap zur Messzeit
  (`belege/osm-umfeld.json`, ODbL; Abschnitt „Lage“ der Detailseite)
- `tools/verhalten/ampeltakt.py` – Ampeltakt fester Signalprogramme je Abschnitt (Programmplan, Phase je Tag, Phasenbild, Zeitfenster) und
  Gang der Geräteuhr je Datei (`ampeltakt.json` der Seite, gerechnet von `ampelphasen.py`; Abschnitt „Verkehrstaktung“)
- `tools/verhalten/takt.py` – zeitliche Muster auf die Sekunde je Abschnitt: Ampeltakt und wie langsame Werte zum schnellen Verkehr liegen
  (`docs/kreuzungen.md`, Abschnitt „Zeitliche Muster“)
- `tools/osm_limitwechsel.py` – Wechsel des Tempolimits auf der Messstraße nahe am Display (`belege/osm-limitwechsel.json`, ODbL)
- `tools/kartengrund.py` – Kartengrund von Neuss mit Straßennamen als SVG aus OpenStreetMap (`site/karte/`, ODbL), damit die Seite keine Kacheln von
  fremden Servern lädt
- `tools/ort_hausnummer.py` – bildet Ortsangaben ohne Hausnummer („Höhe Kita“, „Ortseinfahrt“) über OpenStreetMap auf die Hausnummern der
  Straße ab; ergibt einen Standorthinweis ohne Koordinaten aus OpenStreetMap (`docs/standorte.md`)
- `tools/` – holt die Mitteilungen der Verwaltung aus dem Ratsinformationssystem und zerlegt sie
  (`ris_sammeln.py`, `ris_auswerten.py`, `ris_messstellen.py`) und die Hauskoordinaten von Geobasis NRW (`adressen_laden.py`)
- `docs/uhr-bewertung.md` – wie über die Zuverlässigkeit der Uhren entschieden wird, mit Grenzen
- `docs/metadaten.md` – Herkunft, Zuordnung und Abdeckung der Metadaten
- `docs/standorte.md` – Standort der Messstellen: Quellen, Verfahren, Annahmen für die Unsicherheit, Ergebnis und Grenzen
- `docs/kreuzungen.md` – Ströme an einer Kreuzung (G, Einbieger L+/R+, Abbieger L−/R−, Querverkehr Q) und welche davon das Gerät
  in Richtung kommend und gehend sieht
- `docs/rauschen.md` – Modell, Regeln und Grenzen des Rauschbodenabzugs
- `docs/gruppen.md` – Zeitscheiben, Zellen und die Auswahl auf den Detailseiten (dazu die früheren Formgruppen)
- `docs/abschnitte.md` – Brüche in einer Auslesung (Geräte umgehängt?) und die getrennte Auswertung der Abschnitte
- `docs/verhalten.md` – Verhaltensgruppen (Gruppen mit eigener Reaktion auf Tageszeit, Licht, Wetter, Ferien und Verkehrsmenge) mit Placebo-Prüfung,
  drei Ebenen (Abschnitt, Standort, Stadt), Namen, Deutungen und Stadt-Vorlagen; Forschungsstand
- `docs/auswertungen.md` – Auslesungen, städtische und eigene Auswertungen: Verfahren der Verwaltung, Bewegungen der Geräte, Brüche erklären (Umhängen, Ereignisse), Zuordnung zum tatsächlichen Standort
- `docs/einschwingen.md` – Einschwingen nach Montage und Brüchen (spielt sich der Verkehr erst ein?) und Art der Änderung an jeder Grenze
- `docs/verdeckt.md` – Villestraße: offene gegen verdeckte Messung (Display ohne Anzeige), Befund und Grenzen
- `docs/stufen.md` – Maßstab der Seite: qualifizierte Einhaltung (Limit + 3 km/h), Farbskala, Farben der Diagramme, Stufen der Verwaltung
- `ortsverzeichnis.py`, `tools/ortsteile_holen.py`, [docs/ortsverzeichnis.md](docs/ortsverzeichnis.md) – alle Straßen, Stadtteile, Stadtbezirke und Ortslagen für die Suche (`suche.json`), aus
  `belege/neuss-adressen.csv`, `belege/neuss-stadtteile.json` (Rhein-Kreis Neuss, dl-de/zero-2-0), `belege/neuss-stadtbezirke.json` und `belege/osm-orte.json` (ODbL)
- `limitwechsel.py`, `belege/limitwechsel.json`, `docs/limitwechsel.md` – Messungen an der Grenze zweier Tempolimits: belegte Fälle, Hinweise aus OpenStreetMap und was daraus folgt
- `verkehrsfluss.py`, `docs/verkehrsfluss.md` – mögliche Störungen des freien Verkehrsflusses nahe am Display (Ampel, Vorfahrt, Einmündungen) und Vergleich mit der Grünphase
- `docs/hinweise.md` – einheitliche Kurztitel der zugeklappten Hinweise auf den Straßenseiten
- `saettigung.py`, `docs/totzeit.md` – schätzt je Messung, wie viele Fahrzeuge bei dichtem Verkehr fehlen (Blindzeit des Geräts nach jeder Messung), Hinweis auf der Straßenseite
- `docs/raten.md` – Raten statt Anteile: warum zu schnelle Fahrzeuge je Tag gezählt werden und was daraus folgt
- `docs/gefaehrdung.md` – Modelle und Annahmen für Gefährdung (Nilsson, Restgeschwindigkeit), Lärm und Ereignisse pro Nacht
- `docs/wetter.md` – Wetterdaten des DWD (Quelle, Lizenz, Stationswahl, Zeitangabe) und der Befund, dass Regen das Radar stört
- `docs/zaehlstellen.md` – Radzählstellen als Reihen mit belegtem Radverkehr (Quelle, Lizenz, Zeitangabe, Verwendung)
- `seiten_bauen.py` – baut je Standort (gleiche Straße, sich überlappende Lage; alle Auslesungen, Auswertungen und Fahrtrichtungen zusammen) eine Detailseite für die GitHub Pages (`standorte/<name>.html`) und den Abschnitten unter „Genauer hinsehen“ (Einspielen, Verkehrstaktung, Angaben der Verwaltung, Gefährdung und Lärm, Datenqualität) als kleine Dateien unter `standorte/teile/`, die erst beim Aufklappen geladen werden (dazu die Auswertung mit allen Filtern und der Gegenverkehr, die oben in der Leiste über den Diagrammen stecken), dazu Weiterleitungen von den alten Seiten je Ordner, `uebersicht.json` für die Übersicht und die Übersicht der Verhaltensgruppen (`verhaltensgruppen.html`);
  Geschwindigkeits-Histogrammen als Inline-SVG
- `strassenseite.py` – oberer Teil der Detailseiten: Satz, Lage, Verteilung und Tagesverlauf, drei Werte je Tageszeit (auf dem Handy die Lagekarte zuletzt), Liste der Messungen in der Straße
- `stadtzahlen.py` – Zahlen über alle Messstellen (`start.json`, [docs/stadtzahlen.md](docs/stadtzahlen.md)); `startseite_bauen.py` – baut daraus Startseite, Karte mit Liste, Befunde, Datenseite, die Liste der nicht mitgezählten Messungen und die Seite zum Vorschlagen einer Messung; `farbskala.py` – Farbskala der Einhaltung für Karte, Listen und Tabellen; `einhaltung.py` – lässt die Einhaltung leer, wo ein Gerät erst ab dem Tempolimit aufzeichnete; `karten.py` – Stadtkarte und Lagekarten der Straßenseiten aus dem eigenen Kartengrund
- `DATEN.md` – Datenwörterbuch der bereinigten Daten (welche Datei für welche Frage, Spalten, Bereinigung, Berechnung von V85 und Einhaltung, Grenzen); `site/llms.txt` verweist darauf
- `aggregat.py` – fasst die Fahrzeuge einer Datei je Tag, Stunde und km/h zusammen (Ortszeit, nutzbare Zeit, Rauschboden abgezogen, Abschnitte); `daten_bauen.py` schreibt daraus und aus der Auswertung die CSV-Dateien unter `daten/` (`auslesungen.csv`, `auswertungen-eigen.csv`, `auswertungen-stadt.csv`, `abschnitte.csv`, `kennzahlen.csv`, `tage.csv`, `luecken.csv`, `stunden/<standort>.csv.gz`, `stunden.csv.gz`)
- `kalender.py` – Schulferien und Feiertage in NRW
- `verhalten.py` – Verhaltensgruppen je Abschnitt (Modell, Placebo, Stadt-Vorlagen; braucht numpy, rechnet jeden Abschnitt einzeln mit Zwischenspeicher);
  `einsaetze.py` – ordnet die Brüche zu und bildet die eigenen und städtischen Auswertungen (`einsaetze.json`, `brueche.html`);
  `ampelphasen.py` – rechnet den Ampeltakt je Abschnitt (`ampeltakt.json`, mit Zwischenspeicher je Abschnitt) und daraus die Zeitscheiben für die Auswahl „Ampelphase“ (`belege/osm-umfeld.json`);
  `stadtgruppen.py` – fasst sie zu Gruppen je Standort (MS) und der Stadt (S) zusammen, vergibt Namen aus dem Register und schreibt `verhaltensgruppen.json`
- `tools/verhalten/` – Forschungsskripte der Verhaltensanalyse (brauchen numpy, nicht Teil der Auswertung)
- `bruch.py` – erkennt Brüche in der Reihe einer Datei (Verhalten des Verkehrs ändert sich dauerhaft) und zerlegt sie in Abschnitte mit Begründung und Wahrscheinlichkeit; `dsd2csv.py` wertet jeden Abschnitt einzeln aus (YAML-Block `abschnitte`)
- `gruppen.py` – Zeitscheiben und die Zellen für die Auswahl nach Tageszeit, Tagen und Schulferien auf den Detailseiten
- `wetter.py` – erzeugt `belege/wetter.json` aus den Daten des Deutschen Wetterdienstes (Niederschlag je Stunde und Tag, Tageswerte von Temperatur, Wind und Schnee); `zaehlstellen.py` – erzeugt `belege/zaehlstellen.json` aus dem Open-Data-Portal des Rhein-Kreises Neuss; `tageslicht.py` – Sonnenaufgang, Sonnenuntergang und Dämmerung für Neuss, rein rechnerisch
- `zwischenspeicher.py` – Zwischenspeicher für Ergebnisse je Datei (nur geänderte Dateien oder Skripte werden neu gerechnet)
- `rahmen.py` – gemeinsamer Rahmen aller Seiten (Angaben im `<head>`, Kopfzeile mit Navigation, Fuß) und Kopieren der festen Dateien aus `site/`
- `lokal_bauen.py` – baut die GitHub-Pages-Seite lokal nach `_vorschau/` und startet auf Wunsch einen lokalen Server, um sie vor dem Push im Browser anzusehen (`docs/betrieb.md`)
- `test_dsd2csv.py`, `test_uhr_belege.py`, `test_metadaten.py`, `test_seiten.py`, `test_rauschen.py`, `test_gruppen.py`, `test_filter.py`, `test_lokal.py`, `test_wetter.py`, `test_standorte.py`, `test_bruch.py`, `test_verhalten.py`, `test_aggregat.py`, `test_zaehlstellen.py`, `test_zeitumstellung.py`, `test_rahmen.py`, `test_stadtzahlen.py`, `test_startseite.py`, `test_strassenseite.py`, `test_kartengrund.py`, `test_einhaltung.py`, `test_limitwechsel.py`, `test_verkehrsfluss.py`, `test_saettigung.py`, `test_ortsverzeichnis.py`, `test_ohne_daten.py` – Tests (`python3 -m unittest -v`; die Modelltests brauchen numpy)
- `docs/dsd-format.md` – Beschreibung des (undokumentierten) DSD-Formats und bekannte Datenprobleme
- `site/` – GitHub Pages: große Tabellen aller Auswertungen (`tabelle.html`), Datenschutz und Impressum (Vorlage ohne Anschrift), dazu `filter.js` (Auswahl nach Tageszeit, Tagen, Schulferien, Abschnitt und Gruppe auf den Detailseiten, liest nur die Daten der eigenen Seite) und `seite.js` (Wahl der Messung und Tageszeit, Nachladen der Abschnitte; ohne JavaScript stehen alle Messungen untereinander und die Abschnitte hinter Verweisen), `start.js` (Startseite, Karte und Liste), `karte.js` (Karten verschieben und vergrößern), `labor.js` (Labor-Modus mit `?labor`: blendet den Forschungsstand, derzeit die Verhaltensgruppen, für alle anderen aus). Die Übersicht zeigt wahlweise eigene Auswertungen (`eigen-uebersicht.json`), städtische Auswertungen (`stadt-uebersicht.json`), Auslesungen oder Abschnitte (`abschnitte.json`)
- `docs/betrieb.md` – Einrichtung von GitHub Pages und Impressum
- `LICENSE`, `LICENSE-DATEN` – Lizenzen für Software bzw. Daten und Dokumentation, siehe [Lizenz](#lizenz)
- `.github/workflows/` – erzeugt die abgeleiteten Daten und veröffentlicht sie

## Abgeleitete Daten

Die CSV- und YAML-Dateien liegen nicht im Repository, sondern werden von GitHub Actions aus den DSDs
erzeugt:

- **Webseite:** <https://neuss.verkehrsmessungen.de/> – Startseite, Karte, Befunde, je Straße eine Seite und Tabellen mit allen Auswertungen
  und Auslesungen, außerdem `summary.csv` und `auslesungen.yaml` mit allen
  Auslesungen. Die Seite wird bei jedem Push auf `main` neu gebaut. Die einzelnen CSV-Dateien (ein Fahrzeug
  pro Zeile, zusammen rund 270 MB) stehen dort bewusst nicht.
- **Bereinigte Daten:** unter `daten/` auf der Seite (und im Release unter `bereinigt/`), erklärt im [Datenwörterbuch](DATEN.md):
  Kennzahlen je Auswertung, Auslesung, Abschnitt, Zeitraum und Tag als CSV sowie die Fahrzeuge je Tag, Stunde und km/h (gzip, rund 12 MB). Im
  Unterschied zu den rohen CSV-Dateien in Ortszeit, nur mit nutzbarer Uhr, ohne Rauschboden und nach Abschnitten geteilt.
- **ZIP-Archiv:** unter [Releases](https://github.com/Khazuar/neuss-verkehrsmessungen/releases) gibt es zu
  jedem Tag `v*` ein ZIP mit allen Ergebnissen inklusive der CSV-Dateien, zum Archivieren und Zitieren
  eines festen Stands.

Wer die Daten selbst erzeugen will, nutzt dazu das Skript (siehe unten).

## Benutzung

Python 3.7 oder neuer, nur Standardbibliothek. Nur die Verhaltensgruppen (`verhalten.py`) brauchen zusätzlich numpy; ohne numpy
fehlen sie in der Auswertung, alles andere bleibt gleich.

```sh
python3 -I dsd2csv.py .                     # alle DSDs rekursiv: .csv + .yaml neben jeder DSD,
                                            # dazu auslesungen.yaml und summary.csv im Ordner
python3 -I dsd2csv.py datei.dsd             # eine Datei
python3 -I dsd2csv.py . -o ausgabe          # Ergebnisse unter ausgabe/ (Ordnerstruktur bleibt)
```

Optionen: `--limit N` (Tempolimit erzwingen), `--min-kmh N` (Standard 0, zusätzlich; Werte unter N km/h aus der Auswertung
nehmen), `--meta`, `--status`, `--keine-csv` (keine CSV je Datei), `--cache ORDNER` (Zwischenspeicher, siehe `docs/gruppen.md`), `--jobs N` (N Dateien gleichzeitig). Mit `-I` startet Python isoliert; das ist bei Dateien aus fremder Quelle
sinnvoll.

### Ausgabe

- `<name>.csv` – ein Fahrzeug pro Zeile in der Reihenfolge der Datei: `zeitstempel` (Gerätezeit), `geschwindigkeit_kmh`, `richtung`
  (`kommend` = auf das Display zu; `gehend` = vom Display weg, Gegenverkehr, nur bei Geräten mit zwei Richtungen; beide Richtungen
  werden getrennt ausgewertet, siehe `docs/dsd-format.md`)
- `<name>.yaml` – Auswertung je Auslesung (ganze Datei): Standort (relativer Ordnerpfad), Tempolimit samt Quelle,
  Anzahl Fahrzeuge, Messzeitraum, mittlere/maximale Geschwindigkeit, V85/V95/V99, qualifizierte
  Einhaltungsquote (Limit + 3 km/h) und zur Nachprüfung die Quote ohne Toleranz, außerdem
  - `uhr` – formale Prüfung der Zeitstempel (`nutzbarkeit`: `nutzbar`, `teilweise_nutzbar`, `nicht_nutzbar`) mit
    Hinweisen und den Uhr-Segmenten. Sie sagt nicht, ob die Uhrzeit stimmt; das belegt `uhr_belege.py`
    (`plausibel`, `eingeschraenkt`, `unbrauchbar`, `belege/uhr-bewertung.json`),
  - `rauschen` – Rauschboden: `belegt`, `abgezogen_fahrzeuge`, Anteil, Mittel und Obergrenze in km/h, Stabilität und das
    `spektrum` (Fahrten je 1000 Stunden, verkehrsunabhängig und insgesamt) und `regen` (zusätzliche langsame Datensätze bei Regen,
    siehe `docs/wetter.md`); `fahrzeuge_in_datei` ist die Zahl vor dem Abzug (Richtung kommend),
    `fahrzeuge_gehend_in_datei` die Zahl der Gegenrichtung,
  - `gehend` – nur bei Geräten mit zwei Richtungen: dieselben Kennzahlen und Blöcke für den Gegenverkehr (sieht
    die Anzeige nicht), getrennt gerechnet, mit Uhr und Abschnitten der Richtung kommend und eigenem Rauschboden; nicht in `summary.csv`,
  - `bereinigt` – dieselben Kennzahlen nur für Fahrzeuge mit nutzbarer Zeit,
  - `teilzeitraeume` – dieselben Kennzahlen für `nacht` (22–6 Uhr), `vormittag` (6–12), `nachmittag` (12–19), `abend` (19–22)
    und `schulweg` (Mo–Fr 7–8 Uhr), jeweils in Ortszeit,
  - `verhalten` – Verhaltensgruppen je Abschnitt: Zahl der Gruppen, Vorhersagegewinn, je Gruppe Art, Anteil, Profil, Stabilität, Verhalten
    (Effekte mit Standardfehler) und Tagesgang, dazu der Placebo-Durchgang und die geprüften Stadt-Vorlagen (`docs/verhalten.md`),
  - `raten` – absolute Kennzahlen je Stunde statt Anteile: Fahrzeuge, Überschreitungen und Zusatzrisiko
    (`docs/raten.md`; gelten für vollständig aufgezeichnete Stunden),
  - `gefaehrdung` und `laerm` – Schätzungen je Zeitraum: Aufprallgeschwindigkeit und Fahrzeuge je Stunde, die mit mindestens 30 bzw.
    mehr als 50 km/h aufträfen, lautere Vorbeifahrten je Stunde gegenüber dem Tempolimit (`docs/gefaehrdung.md`),
  - `nacht_ereignisse` – Nächte (22–6 Uhr) mit Fahrten ab doppeltem Tempolimit, 100 und 120 km/h,
  - `histogramm` – Anzahl Fahrzeuge je ganzem km/h (`ab_kmh`, `anzahl`), auch je Zeitraum; steht nur in der YAML, nicht
    in `summary.csv`. Die Detailseiten zeichnen daraus die Verteilung: eine Klasse je km/h (Auflösung der Geräte), bei
    wenigen Fahrzeugen breitere Klassen nach Freedman-Diaconis (2 · Quartilsabstand · n^(−1/3), höchstens 5 km/h),
    und die Höhe ist der Anteil der Fahrzeuge je km/h. Die Skala endet beim 99,99-%-Perzentil; schnellere Fahrzeuge
    (meist Messfehler) werden unter dem Bild gezählt
- `<name>.zellen.json` – Histogramme je Wochentag und Stunde (Schulferien getrennt), je Abschnitt, und die Verhaltensgruppen (Profile und erwartete Fahrzeuge je
  Wochentag und Stunde); daraus rechnet die Detailseite die Auswahl nach Tageszeit, Tagen, Schulferien, Abschnitt und Gruppe
- `verhaltensgruppen.json` – Verhaltensgruppen auf allen drei Ebenen mit Namen und Beziehungen (`stadtgruppen.py`)
- `auslesungen.yaml`, `summary.csv` – alle Auslesungen zusammengefasst

Die Geräte stellen ihre Uhr nicht auf Sommerzeit um und sind teils zurückgesetzt oder verstellt. Die
Auswertungen nach Tageszeit rechnen deshalb auf Ortszeit um und lassen Fahrzeuge ohne nutzbare Zeit aus (zurückgesetzte Uhr, Datumssprünge, Versatz um Stunden). Nutzbar heißt nicht
belegt: Ob die Uhrzeit stimmt, zeigen die Belege je Abschnitt auf den Detailseiten.
Das Verfahren und die Belege dafür stehen in `docs/dsd-format.md`. Die Kennzahlen auf der obersten Ebene der
YAML enthalten weiterhin alle Fahrzeuge der Datei, abzüglich des **Rauschbodens**: Sehr langsame Messwerte (Fußgänger,
Tiere, Echos, Störungen), deren Rate nicht vom Verkehr abhängt, schätzt `rauschen.py` je Datei und rechnet sie heraus, wo das
belegt ist (Modell und Regeln in `docs/rauschen.md`). Eine feste Mindestgeschwindigkeit gibt es nicht mehr; `--min-kmh` ist
optional. Die CSV-Dateien bleiben vollständig.

Das **Tempolimit** wird aus der DSD gelesen (`safety_speed`, eine Anzeige-Schwelle des Geräts), siehe `docs/dsd-format.md`.
Nennt die Mitteilung der Verwaltung ein deutlich anderes Limit, gilt dieses (`belege/korrekturen.json`, vier Auslesungen,
siehe `docs/metadaten.md`).
**Qualifizierte Einhaltungsquote** = Anteil der Fahrzeuge mit v − Toleranz ≤ Limit; die Toleranz beträgt 3 km/h unter 100 km/h und
ab 100 km/h 3 % (aufgerundet). Nur damit bewertet die Seite ([docs/stufen.md](docs/stufen.md)). Der Anteil mit v ≤ Limit
(`einhaltungsquote_ohne_toleranz_prozent`) dient der Nachprüfung.

## Bekannte Einschränkungen

Einzelne Dateien enthalten fehlerhafte Zeitstempel und Ausreißer, und die berechneten Überschreitungs-
quoten weichen bei manchen Auslesungen von den Auswertungen der Software des Geräteherstellers ab.
Details in `docs/dsd-format.md`. Die Auswertungen sind daher vor einer Interpretation je Messstelle zu
prüfen.

## Lizenz

In diesem Repository gelten sechs Lizenzen (für Besucher der Webseite: [Lizenzen und Quellen](https://neuss.verkehrsmessungen.de/lizenzen.html), beide Stellen zusammen ändern):

| Was | Lizenz |
|-----|--------|
| Software: `dsd2csv.py`, `ampelphasen.py`, `rauschen.py`, `gruppen.py`, `zwischenspeicher.py`, `limitwechsel.py`, `verkehrsfluss.py`, `saettigung.py`, `uhr_belege.py`, `metadaten.py`, `standorte.py`, `bruch.py`, `kalender.py`, `verhalten.py`, `stadtgruppen.py`, `zaehlstellen.py`, `aggregat.py`, `daten_bauen.py`, `rahmen.py`, Tests, `tools/`, `site/` (außer `site/schrift/`), `.github/` | [MIT](LICENSE) |
| Daten und Dokumentation: `.dsd`-Dateien, abgeleitete CSV- und YAML-Dateien, `metadaten.yaml`, `uhr-analyse.md`, `belege/` (außer `belege/wetter.json`, `belege/zaehlstellen.json` und `belege/osm*.json`), `README.md`, `DATEN.md`, `docs/` | [CC0 1.0](LICENSE-DATEN) (Public Domain Dedication) |
| Wetterdaten: `belege/wetter.json` (Daten des Deutschen Wetterdienstes, ausgewählt, auf Ortszeit-Tage umgerechnet und zusammengefasst) | [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/deed.de), **Quelle: Deutscher Wetterdienst** |
| Angaben aus OpenStreetMap: `belege/osm.json` (Verkehrsführung und Kreuzungen an den Messstellen, mit Versionen der OSM-Elemente), `belege/osm-umfeld.json` (Kreuzungen im Umfeld), `belege/osm-limitwechsel.json` (Wechsel des Tempolimits), `belege/osm-orte.json` (kleine Ortslagen, auch in `suche.json`) und der Kartengrund in `site/karte/` | [ODbL 1.0](https://opendatacommons.org/licenses/odbl/1-0/), **© OpenStreetMap-Mitwirkende** |
| Radzählungen: `belege/zaehlstellen.json` (Zählstelle RS5 der Stadt Neuss und Zählstation Meerbusch des Rhein-Kreises Neuss, ausgewählt und auf Ortszeit-Stunden umgerechnet) | [CC BY-SA 4.0](https://creativecommons.org/licenses/by-sa/4.0/deed.de), **Quelle: Stadt Neuss, Rhein-Kreis Neuss** |
| Schrift der Webseite: `site/schrift/` (Barlow, unverändert als Webschrift) | [SIL Open Font License 1.1](site/schrift/OFL.txt), © The Barlow Project Authors |

Die Wetterdaten sind **nicht** CC0: Der Deutsche Wetterdienst gibt seine frei zugänglichen Wetter- und Klimadaten unter CC BY 4.0 mit
Quellenvermerk frei (<https://www.dwd.de/DE/service/rechtliche_hinweise/rechtliche_hinweise_node.html>). Wer `belege/wetter.json` oder
Auswertungen verwendet, die darauf beruhen (zum Beispiel die Einteilung in Regentage), muss den Deutschen Wetterdienst nennen und
Änderungen kenntlich machen; Einzelheiten in `docs/wetter.md`.

Die Angaben aus OpenStreetMap sind **nicht** CC0: Sie sind aus der Datenbank von OpenStreetMap abgeleitet, die unter der Open
Database License steht (<https://www.openstreetmap.org/copyright>). Darum stehen sie getrennt in `belege/osm.json`, die als Ganzes unter der ODbL
steht; die übrigen Dateien verweisen nur auf ihre Einträge. Wer `belege/osm.json` verändert weitergibt, muss sie wieder unter der ODbL
freigeben. Die Detailseiten zeigen die Angaben mit Quellenvermerk. Einzelheiten in `docs/standorte.md`.

Die Radzählungen sind **nicht** CC0: Die Zählstelle am Radschnellweg RS5 veröffentlicht die Stadt Neuss unter CC BY-SA 4.0
(Namensnennung, Weitergabe unter gleichen Bedingungen), deshalb steht die ganze Datei `belege/zaehlstellen.json` unter dieser Lizenz; die
Reihe aus Meerbusch (Rhein-Kreis Neuss) ist für sich CC0. Einzelheiten in `docs/zaehlstellen.md`.

Die Fotos der Verwaltung von den Displays (`site/foto/`) stehen **nicht** unter CC0 oder MIT: Die Stadt Neuss hat sie zur Verfügung gestellt, alle Rechte bleiben
vorbehalten. Der Veröffentlichung der Fotos vom August 2026 hat sie ausdrücklich zugestimmt. `belege/fotos.json` enthält Aufnahmezeit, Gerät und die Beschriftung im Bild. Fotos anderer Herkunft, die im Repository liegen, stehen **nicht** unter CC0: Die Rechte liegen beim Urheber, der der Veröffentlichung
hier zugestimmt hat (`urheber` und `rechte` am Foto in `belege/fotos.json`).

`belege/neuss-adressen.csv` enthält Hauskoordinaten der Stadt Neuss aus den Gebäudereferenzen von Geobasis NRW. Sie stehen unter der
Datenlizenz Deutschland – Zero – Version 2.0 (<https://www.govdata.de/dl-de/zero-2-0>), also ohne Einschränkung und Bedingung und damit
vereinbar mit CC0; die Quelle wird trotzdem genannt (Geobasis NRW, <https://www.opengeodata.nrw.de/produkte/geobasis/lk/akt/gebref_txt/>).

Die Quelldateien der Software tragen zusätzlich eine `SPDX-License-Identifier`-Zeile. Die Angaben in
`metadaten.yaml` und `belege/` stammen aus öffentlichen Mitteilungen der Verwaltung im Ratsinformationssystem der Stadt
Neuss und nennen jeweils ihre Quelle.

Die Rohdaten stammen aus Messungen der Stadt Neuss. Der Betreiber dieses Repositories ist nicht ihr
Urheber, beansprucht keine Rechte daran und geht davon aus, dass an reinen Messwerten keine Schutzrechte
bestehen. Mit CC0 verzichtet er auf alle Rechte, die er selbst an den hier veröffentlichten Dateien haben
könnte. Das ist keine Rechtsberatung.

## Kontakt, Impressum und Datenschutz

Fabian Grewing, <fabian.grewing@proton.me>

- [Impressum](https://neuss.verkehrsmessungen.de/impressum.html)
- [Datenschutzerklärung](https://neuss.verkehrsmessungen.de/datenschutz.html)
