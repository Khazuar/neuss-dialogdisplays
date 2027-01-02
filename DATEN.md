# Datenwörterbuch: bereinigte Daten der Dialogdisplays in Neuss

> Eigene Berechnung aus den Rohdaten der Stadt Neuss, nicht amtlich. Fehler in der Auswertung (Skripte, Annahmen, Zuordnung der Angaben)
> können nicht ausgeschlossen werden; alle Angaben ohne Gewähr. Lizenz: [CC0 1.0](https://creativecommons.org/publicdomain/zero/1.0/deed.de).

Diese Dateien sind für Auswertungen gedacht, auch durch Sprachmodelle: Sie enthalten dieselben Fahrzeuge wie die Kennzahlen auf den
Detailseiten, aber **in Ortszeit, mit geprüfter Uhr, ohne Rauschboden und in Abschnitte geteilt**. Die rohen CSV-Dateien aus dem Release sind
dagegen nur ein exaktes Parsing der DSD-Dateien.

**Maßgeblich für die Bewertung ist `qualifizierte_einhaltungsquote_prozent` (Tempolimit + 3 km/h)**, in `kennzahlen.csv` und `tage.csv` kurz `qualifiziert_prozent`.
Die Werte ohne Toleranz dienen nur der Nachprüfung: Die Geräte sind nicht geeicht, Abweichungen von 1 bis 3 km/h sind nicht aussagekräftig. Wer eine Einhaltungsquote
nennt, sollte die Toleranz dazusagen.

## Änderungen an Spalten und Feldern

Januar 2027 (wer Skripte hat, muss sie anpassen):

| früher | jetzt | Dateien |
| --- | --- | --- |
| `einhaltungsquote_prozent` | `einhaltungsquote_ohne_toleranz_prozent` | `summary.csv`, YAML |
| `einhaltung_prozent` | `einhaltungsquote_ohne_toleranz_prozent` | `kennzahlen.csv`, `tage.csv` |
| `anzahl_ueber_limit` | `anzahl_ueber_limit_ohne_toleranz` | `summary.csv`, YAML |
| `ueber_limit_je_stunde` | `ueber_limit_ohne_toleranz_je_stunde` | `summary.csv`, YAML |
| `aufprall_ueber_30_kmh_je_stunde` (mehr als 30) | `aufprall_ab_30_kmh_je_stunde` (mindestens 30) | `summary.csv`, YAML |
| `aufprall_mittel_der_aufprallenden_kmh` | entfallen | `summary.csv`, YAML |
| `zusatzrisiko_je_stunde` mit Bezug Tempolimit | gleicher Name, Bezug Tempolimit + 3 km/h | überall; **alte und neue Werte sind nicht vergleichbar** |
| `einhaltung_…`, `stufen` und Abstand der V85 | nur noch `qualifiziert_…` und `unter_haelfte` | `start.json` |

Die Spalten der qualifizierten Einhaltung heißen wie bisher und stehen jetzt vor denen ohne Toleranz.

## Wo liegt was

| Ort | Inhalt |
| --- | --- |
| <https://neuss.verkehrsmessungen.de/daten/> | die Dateien dieses Wörterbuchs, bei jedem Push neu erzeugt |
| Release (ZIP, Ordner `bereinigt/`) | dieselben Dateien zum Archivieren und Zitieren eines festen Stands |
| `start.json` (Wurzel der Seite) | Zahlen über alle Messstellen und je eigener Auswertung die Kennzahlen je Tageszeit, wie Startseite, Karte und Befunde sie zeigen ([Regeln](https://github.com/Khazuar/neuss-verkehrsmessungen/blob/main/docs/stadtzahlen.md)) |
| `summary.csv`, `auslesungen.yaml` (Wurzel der Seite) | Kennzahlen je Auslesung und alle Blöcke der YAML (Rauschboden, Uhr, Gefährdung, Lärm …) |

## Welche Datei für welche Frage

Es gibt drei Ebenen ([docs/auswertungen.md](https://github.com/Khazuar/neuss-verkehrsmessungen/blob/main/docs/auswertungen.md)):

- **Auslesung** (`auslesung_id`, `a-…`): eine DSD-Datei, ganz ausgewertet. Ihr Anfang gehört oft noch zum vorigen Standort, weil das Gerät erst
  ausgelesen und später umgehängt wurde; ihr Ende manchmal schon zum nächsten.
- **Städtische Auswertung** (`stadt_id`, `s-…`): Standort und Zeitraum, wie die Verwaltung sie angibt (Mitteilung, sonst ihre Auswertung).
- **Eigene Auswertung** (`eigen_id`, `e-…`): der Zeitraum, in dem ein Gerät nach unserer Zuordnung tatsächlich an einem Standort gemessen hat.

**Für Fragen zu einem Standort die eigenen Auswertungen nehmen.** Kennzahlen stehen in `kennzahlen.csv` mit `bereich` = `eigen` (dort ist
`id` die `eigen_id` aus `auswertungen-eigen.csv`), Stunden in `auswertungen-eigen-stunden.csv.gz`. Die ID steht auch in der Adresse der
Detailseite (`#e-…`). `bereich` = `stadt` ist die Sicht der Verwaltung, `auslesung` und `abschnitt` die Sicht je Datei.

| Frage | Datei |
| --- | --- |
| Wie schnell wird an einem Standort gefahren (Einhaltung, Raten, V85, nach Tageszeit)? | `kennzahlen.csv` mit `bereich` = `eigen` |
| Eigene Zeitfenster und Verteilungen für einen Standort | `auswertungen-eigen-stunden.csv.gz` |
| Wann hat ein Gerät tatsächlich wo gemessen (unsere Zuordnung)? | `auswertungen-eigen.csv` |
| Welchen Zeitraum nennt die Verwaltung, und was liegt darin? | `auswertungen-stadt.csv`, Kennzahlen mit `bereich` = `stadt` |
| Welche Auslesungen gibt es, wo, mit welchem Tempolimit und wie verlässlich ist die Uhr? | `auslesungen.csv` |
| Einhaltung, Mittel, V85 je Auslesung oder Abschnitt, auch nach Tageszeit | `kennzahlen.csv` mit `bereich` = `auslesung` oder `abschnitt` |
| Wurde ein Gerät umgehängt (Brüche), wann beginnt ein Abschnitt? | `abschnitte.csv` |
| Warum gibt es einen Bruch (Umhängen, Ferien, unerklärt)? | `brueche.csv` |
| Wann wurde ein Gerät umgehängt oder in Betrieb genommen (minutengenau)? | `bewegungen.csv` |
| Wie schnell spielt sich der Verkehr nach einer Montage oder Änderung ein, und was hat sich geändert? | `einschwingen.csv`, `einschwingen-schritte.csv` |
| Wie viele Fahrzeuge fehlen, weil das Gerät nach jeder Messung kurz blind ist? | `saettigung.csv` |
| Kennzahlen je Kalendertag (Ferien, Feiertage, Wochentag) | `tage.csv` |
| Eigene Zeitfenster (zum Beispiel 7–8 Uhr, nur Dienstage, nur Ferien), Verteilungen, jede andere Frage nach Stunde und Geschwindigkeit | `auswertungen-eigen-stunden.csv.gz`; je Auslesung `stunden/<standort_seite>.csv.gz` oder `stunden.csv.gz` |
| War in einer Stunde nichts los oder wurde nichts aufgezeichnet? | `luecken.csv` zusammen mit den Stundenzeilen |
| Wie fährt der Gegenverkehr (Richtung gehend, vom Display weg, sieht die Anzeige nicht)? | dieselben Dateien unter `gehend/` (siehe unten) |

**Für Fragen nach Datum, Tageszeit oder Stunde nicht die rohen CSV-Dateien verwenden:** Sie haben die Gerätezeit (ohne Sommerzeit, bei vielen
Geräten zurückgesetzt oder verstellt), keine Prüfung der Uhr und enthalten Rauschen, das keine Fahrzeuge sind.

## Was bereinigt ist

1. **Ortszeit.** Die Geräte stellen nie auf Sommerzeit um. Die Zeitstempel sind auf Ortszeit (Europe/Berlin, mit Sommerzeit) umgerechnet
   ([dsd-format.md](https://github.com/Khazuar/neuss-verkehrsmessungen/blob/main/docs/dsd-format.md)).
2. **Nutzbare Uhr.** Nur Fahrzeuge aus Zeitabschnitten, deren Uhr formal nutzbar ist (kein Reset auf 2020-01-01, keine Sprünge, kein Versatz um
   Stunden). Fahrzeuge ohne nutzbare Zeit fehlen. Ob die Uhrzeit wirklich stimmt, sagt nur `uhr_bewertung` in `auslesungen.csv`
   (plausibel, eingeschränkt, unbrauchbar; [uhr-bewertung.md](https://github.com/Khazuar/neuss-verkehrsmessungen/blob/main/docs/uhr-bewertung.md)).
   **Bei 13 von 109 Auslesungen ist die Uhr nur teilweise oder nicht nutzbar** (`uhr_nutzbarkeit`); ihre Datumsangaben sind nicht belastbar (einzelne
   Zeilen tragen dort Jahre wie 2020 oder 2030). Für Fragen nach Datum und Tageszeit zuerst auf `uhr_nutzbarkeit` = `nutzbar` filtern.
3. **Rauschboden und Regenanteil.** Sehr langsame Messwerte, die kein Verkehr sind (Fußgänger, Tiere, Echos, Regen), sind herausgerechnet, wo
   sich das belegen lässt ([rauschen.md](https://github.com/Khazuar/neuss-verkehrsmessungen/blob/main/docs/rauschen.md),
   [wetter.md](https://github.com/Khazuar/neuss-verkehrsmessungen/blob/main/docs/wetter.md)). Das ist ein statistischer Abzug je Gruppe von Fahrten,
   keine Entscheidung über einzelne Fahrzeuge. `rauschen_abgezogen` und `regenanteil_abgezogen` in `auslesungen.csv` nennen die Zahl.
4. **Abschnitte.** Eine Auslesung ist an statistisch erkannten Brüchen geteilt (etwa weil das Gerät umgehängt wurde;
   [abschnitte.md](https://github.com/Khazuar/neuss-verkehrsmessungen/blob/main/docs/abschnitte.md)). `abschnitt_nr` ordnet jede Zeile zu; ohne
   erkannten Bruch ist alles Abschnitt 1. **Brüche sind nicht von der Verwaltung bestätigt.** Ferien und Feiertage sind bei der Suche ausgenommen.

Nicht enthalten: Wetterdaten und die Verhaltensgruppen (Forschungsstand). Der Niederschlag je Stunde und Station liegt in
[`belege/wetter.json`](https://github.com/Khazuar/neuss-verkehrsmessungen/blob/main/belege/wetter.json) im Repository (CC BY 4.0, Quelle: Deutscher
Wetterdienst); welche Station zu einer Auslesung gehört, steht in `auslesungen.csv` (`wetterstation`, `wetterstation_abstand_km`). Die Regenklasse
je Stunde folgt daraus nach der Regel in `rauschen.regenklassen`.

## Dateien und Spalten

Alle Dateien: UTF-8, Komma als Trenner, Punkt als Dezimaltrenner, Zeilenende LF, leere Zelle = kein Wert, Zeiten in Ortszeit (Europe/Berlin; in den Stundendateien mit `utc_versatz_h`, in `luecken.csv` in UTC),
Reihenfolge deterministisch. `auslesung_id` ist die Kennung einer DSD-Datei (`a-<ordner>-<datei>`; bis Dezember 2026 hieß sie `messung_id` und
begann mit `m-`), `eigen_id` (`e-…`) und `stadt_id` (`s-…`) die Kennungen der Auswertungen, `standort_seite` der Name der Standortseite
(`standorte/<standort_seite>.html`; mehrere Ordner und Auslesungen am selben Ort liegen unter einer Seite).

### `auslesungen.csv` (eine Zeile je DSD-Datei)

`auslesung_id`, `standort_seite`, `standort_name` (Name der Standortseite, meist die Straße), `ordner` (Ordner in der Lieferung der Stadt), `datei`,
`geraet` (Konfigurationsnummer), `tempolimit_kmh` und `tempolimit_quelle` (`dsd_konfiguration`, `mitteilung_verwaltung` aus `belege/korrekturen.json`,
`parameter`), `strasse`, `lage_breite`, `lage_laenge` (WGS 84), `lage_unsicherheit_m` und `lage_sicherheit` (`benannt`, `berichtet`, `vermutet`, `widersprüchlich`,
`manuell korrigiert`), `fahrtrichtung` (aus Ordnername und Mitteilung der Verwaltung), `verdeckte_messung` (1 = das Display zeigte nichts an, DSD-Flag; nur an der Villestraße, siehe docs/verdeckt.md),
`beidseitige_messung` (1 = laut Mitteilung in beide
Richtungen, leer = unbekannt), `messzeitraum_von`/`_bis`
(erstes und letztes Fahrzeug mit nutzbarer Zeit), `fahrzeuge_in_datei` (Richtung kommend), `fahrzeuge_gehend_in_datei`
(Richtung gehend: Gegenverkehr, den 36 Geräte zusätzlich gemessen haben; seine Daten stehen unter `gehend/`, siehe unten; 0 = nicht aufgezeichnet),
`fahrzeuge_ohne_nutzbare_zeit`, `rauschen_abgezogen`,
`regenanteil_abgezogen` (Anzahl; der Regenanteil ist in `rauschen_abgezogen` nicht enthalten), `wetterstation` und `wetterstation_abstand_km`
(Station, deren Niederschlag für den Regenanteil gilt; leer ohne Regenanteil), `fahrzeuge_im_aggregat` (Summe aller
Stundenzeilen der Auslesung), `uhr_nutzbarkeit` (formale Prüfung: `nutzbar`, `teilweise_nutzbar`, `nicht_nutzbar`), `uhr_bewertung`,
`abschnitte` (Zahl), `bezeichnung_verwaltung` (Name der Messstelle in den Mitteilungen der Verwaltung, mehrere mit ` | ` getrennt),
`limitwechsel` (`belegt` = das Display hing nachweislich an der Grenze zweier Tempolimits, die Einhaltung sagt dort wenig aus; `moeglich` = Anhaltspunkt
aus OpenStreetMap oder einer Mitteilung; leer = nichts bekannt, siehe [docs/limitwechsel.md](docs/limitwechsel.md)),
`verkehrsfluss` (mögliche Störungen des freien Verkehrsflusses im Umfeld: `gering`, `mehrere` Kreuzungen und Einmündungen, `stark` = Ampel oder keine
Vorfahrt nahe am Display, `unbekannt` = Lage zu ungenau, siehe [docs/verkehrsfluss.md](docs/verkehrsfluss.md)).

### `abschnitte.csv` (eine Zeile je Abschnitt)

`auslesung_id`, `abschnitt_nr`, `von`, `bis` (erster und letzter Tag der Fahrzeuge), `tage`, `fahrzeuge`, `bruch_wahrscheinlichkeit`
(Wahrscheinlichkeit des Bruchs vor diesem Abschnitt, leer bei Abschnitt 1), `anmerkung` (`Beginn der Auslesung`, `Bruch davor`,
`kein Bruch erkannt`, `nicht prüfbar`). Die Abschnitte einer Auslesung zusammen sind die ganze Datei.

### `kennzahlen.csv` (je Auswertung, Auslesung, Abschnitt und Zeitraum)

`id` (`auslesung_id`, `eigen_id` oder `stadt_id`, je nach Bereich), `bereich` (`auslesung` = ganze Datei, `abschnitt` = Abschnitt einer Auslesung,
`eigen` = eigene Auswertung, `stadt` = städtische Auswertung), `abschnitt_nr` (nur bei `abschnitt`), `zeitraum`, `fahrzeuge`, `mittel_kmh`, `v85_kmh`,
`v95_kmh`, `v99_kmh`, `qualifiziert_prozent` (qualifizierte Einhaltung bis Tempolimit + 3 km/h, **maßgeblich**), `einhaltungsquote_ohne_toleranz_prozent` (nur zur Nachprüfung; beide nur mit Tempolimit, leer auch, wenn das Gerät erst ab dem
Tempolimit aufzeichnete, siehe [Definitionen](#kennzahlen-aus-den-stundenzeilen-berechnen)), dazu die **Raten**
`fahrzeuge_je_stunde`, `ueber_limit_plus_toleranz_je_stunde` (Fahrzeuge über Limit plus Messtoleranz je Stunde) und `zusatzrisiko_je_stunde`
(Summe von max(0, (v / (Tempolimit + 3))⁴ − 1) je Stunde, Potenzmodell nach Nilsson). Die Raten zählen absolut statt anteilig und nur aus
vollständig aufgezeichneten Stunden; alle Raten gelten je Stunde der Auswahl und sind für Teilzeiträume vergleichbar (ganztägig mal 24 ergibt je Tag),
ohne Tempolimit leer (Begründung und Grenzen: [docs/raten.md](docs/raten.md)).

Zeiträume (Ortszeit, alle Tage, außer Schulweg): `alle` (ganze Datei, Abschnitt oder Auswertung), `nacht` 22–6 Uhr, `vormittag` 6–12, `nachmittag` 12–19,
`abend` 19–22, `schulweg` Montag bis Freitag 7–8 Uhr. „bis 6 Uhr“ heißt: Stunden 22, 23, 0 bis 5.

### `tage.csv` (je Auslesung, Abschnitt und Kalendertag)

`auslesung_id`, `abschnitt_nr`, `datum`, `wochentag` (1 Montag bis 7 Sonntag), `ferien` (1 = Schulferien in NRW), `feiertag` (1 = gesetzlicher Feiertag in
NRW), dazu dieselben Kennzahlen wie oben. Auch angebrochene Tage (Beginn und Ende der Auslesung) stehen drin.

### `stunden/<standort_seite>.csv.gz` und `stunden.csv.gz` (je Tag, Stunde und km/h)

Eine Zeile je Kombination mit mindestens einem Fahrzeug (nichts mit 0). `stunden.csv.gz` enthält alle Standorte (3,7 Mio. Zeilen, etwa 12 MB gzip,
rund 280 MB entpackt), die Dateien je Standortseite jeweils nur deren Auslesungen. Die Zeilen folgen den Auslesungen: Eine Stunde, die in zwei Dateien steht (Löschen nach dem Auslesen misslungen), steht hier zweimal; in `auswertungen-eigen-stunden.csv.gz` einmal.

| Spalte | Bedeutung |
| --- | --- |
| `auslesung_id` | Kennung der DSD-Datei |
| `abschnitt_nr` | Abschnitt der Auslesung, 1, 2, … |
| `datum` | Kalendertag in Ortszeit (ISO 8601) |
| `wochentag` | 1 Montag bis 7 Sonntag |
| `stunde` | 0–23, Ortszeit |
| `utc_versatz_h` | Versatz der Ortszeit zu UTC in dieser Stunde: 1 (Winterzeit) oder 2 (Sommerzeit). UTC-Stunde = `datum` + `stunde` − `utc_versatz_h`. Die doppelte Stunde im Herbst („2A“ und „2B“) sind zwei Zeilen mit Versatz 2 und 1; im Frühjahr fehlt die Stunde 2. Schlüssel einer Stunde ist (`auslesung_id`, `datum`, `stunde`, `utc_versatz_h`). |
| `zeitraum` | `nacht`, `vormittag`, `nachmittag` oder `abend` (ergibt sich aus der Stunde); Schulweg: `stunde` = 7 und `wochentag` ≤ 5 |
| `ferien` | 1 = Schulferien NRW (nur 2022 bis 2026 bekannt, sonst 0) |
| `feiertag` | 1 = gesetzlicher Feiertag NRW (ein Feiertag in den Ferien zählt in beiden Spalten) |
| `voll` | 1 = die Stunde ist vollständig in einem Zeitabschnitt mit nutzbarer Uhr aufgezeichnet; 0 = angebrochen (Anfang, Ende, Lücke) |
| `regenklasse` | Regen am Standort in dieser Stunde ([wetter.md](https://github.com/Khazuar/neuss-verkehrsmessungen/blob/main/docs/wetter.md#regen-am-standort)): 0 = trocken (an den drei nächsten Wetterstationen mit Wert diese Stunde, die davor und die danach unter 0,1 mm, und keine Regenstörungen am Gerät), 1 = 0,1 bis 0,5 mm, 2 = 0,5 bis 2 mm, 3 = ab 2 mm (nächste Station: Niederschlag der Stunde plus je die Hälfte der Nachbarstunden), 9 = Vor- oder Nachlauf eines Regens, Regen nur an einer der anderen nahen Stationen, Regenstörungen am Gerät oder eine Nachbarstunde ohne Wert; leer ohne Wetterwert. Abgeleitet aus Daten des Deutschen Wetterdienstes (Quelle: Deutscher Wetterdienst, CC BY 4.0). |
| `kmh` | gemessene Geschwindigkeit in ganzen km/h (Auflösung der Geräte) |
| `anzahl` | Fahrzeuge dieser Geschwindigkeit in dieser Stunde |
| `eigen_id` | eigene Auswertung, zu der die Stunde nach unserer Zuordnung gehört (`auswertungen-eigen.csv`; liegt eine Stunde in zweien, die mit dem größeren Anteil); leer, wenn sie zu keiner gehört (ausgenommene Tage, keinem Standort zugeordnet) |

### `auswertungen-eigen-stunden.csv.gz` (je eigener Auswertung, Tag, Stunde und km/h)

Wie `stunden.csv.gz`, aber je eigener Auswertung und mit deren eigenem Abzug von Rauschboden und Regenanteil (geschätzt je Abschnitt, mit der
Wetterstation des Standorts). Grundlage ist der Gesamtstrom des Geräts (alle Auslesungen, doppelt ausgelesene Fahrzeuge einmal), also auch
Abschnitte mit rekonstruierter Geräteuhr: `eigen_id`, `eigen_abschnitt_nr` (Abschnitt der Auswertung; Grenzen sind Bewegungen und Brüche,
nicht Dateigrenzen), `datum`, `wochentag`, `stunde`, `utc_versatz_h`, `zeitraum`, `ferien`, `feiertag`, `voll`, `regenklasse`,
`minuten_ohne_regen`, `kmh`, `anzahl`, `anzahl_ohne_regen`. Für Auswertungen nach dem tatsächlichen Standort ist das die bessere Grundlage;
`stunden.csv.gz` bleibt die Sicht je Auslesung.

Die Kennzahlen der eigenen Auswertungen zählen nur Zeiten ohne Regen am Standort, in 10-Minuten-Schritten
([wetter.md](https://github.com/Khazuar/neuss-verkehrsmessungen/blob/main/docs/wetter.md#regen-am-standort)). Dafür stehen zwei Spalten mehr da:

| Spalte | Inhalt |
| --- | --- |
| `minuten_ohne_regen` | Minuten der Stunde ohne Regen am Standort (0 bis 60 in Schritten von 10); leer ohne Wetterwerte |
| `anzahl_ohne_regen` | Fahrzeuge dieser Geschwindigkeit in den Minuten ohne Regen; leer ohne Wetterwerte |

`anzahl` zählt alle Fahrzeuge der Stunde. Wer wie die Kennzahlen rechnen will, nimmt `anzahl_ohne_regen` und als Stunden
`minuten_ohne_regen / 60` (nur Zeilen mit `voll` = 1, je Stunde einmal).

### `auswertungen-stadt-stunden.csv.gz` (je städtischer Auswertung, Tag, Stunde und km/h)

Dasselbe für die städtischen Auswertungen: `stadt_id`, `stadt_abschnitt_nr` (Abschnitt im Zeitraum der Verwaltung; Grenzen sind Bewegungen,
Brüche und Dateigrenzen), dann dieselben Spalten.

### `auswertungen-eigen.csv` (eine Zeile je eigener Auswertung)

Eine **eigene Auswertung** umfasst den Zeitraum, in dem ein Gerät nach unserer Zuordnung an einem Standort in eine Fahrtrichtung gemessen hat
([docs/auswertungen.md](docs/auswertungen.md)). Sie beginnt und endet meist mit einer Bewegung (Umhängen, Inbetriebnahme). Hing ein Gerät nach
dem Auslesen noch am alten Ort, gehört dieser Teil der neuen Datei zur eigenen Auswertung des alten Standorts.

`eigen_id`, `auslesung_id` (Auslesung, auf der sie beruht: Standort, Fahrtrichtung, Tempolimit), `standort_seite`, `standort_name`, `geraet`,
`fahrtrichtung`, `tempolimit_kmh`, `von`, `bis` (erstes und letztes Fahrzeug, minutengenau), `status` (`identisch` = nur und alle Daten der
eigenen Datei, `ergaenzt` = dazu Daten mit rekonstruierter Uhr, `gekuerzt` = Daten der Datei gehören zu einem anderen Standort oder zu keinem,
`abgeleitet` = enthält Daten aus Dateien anderer Auslesungen, `unsicher` = wie abgeleitet oder gekürzt, aber mit unsicherer Zuordnung; alles
nicht bestätigt), `beginn`, `ende` (Bewegung mit Stufe und Zeit, oder `bruch`, `datenbeginn`, `datenende`, `ortswechsel_ohne_bewegung`,
`messungswechsel_am_bruch`), `teile` (Auslesung#Abschnitt von..bis, Herkunft `eigen` oder `andere_messung`, Zuordnung `sicher` oder
`unsicher`), `abgegeben` (Zeiträume der eigenen Datei in anderen eigenen Auswertungen), `nicht_beruecksichtigt` (Zeiträume der eigenen Datei
ohne Auswertung), `ausgenommene_tage` (Wechsel am Bruch ohne Transportlücke), `fahrzeuge_rekonstruierte_uhr`, `auslesung_defekt` (PDF, mit
dem die Verwaltung die Auswertung selbst als defekt bezeichnet), `gehend` (1 = Kennzahlen der Richtung gehend unter `gehend/kennzahlen.csv`),
`stadt_ids` (städtische Auswertungen derselben Auslesung, mit Leerzeichen getrennt).

### `auswertungen-stadt.csv` (eine Zeile je städtischer Auswertung)

Eine **städtische Auswertung** ist ein Standort mit dem Zeitraum, den die Verwaltung angibt. Nur Auslesungen mit Mitteilung der Verwaltung
oder mit einem eingetragenen Zeitraum aus ihrer Auswertung haben eine. Gerechnet wird wie bei den eigenen Auswertungen aus dem Gesamtstrom.

`stadt_id`, `auslesung_ids` (die Auslesungen, zu denen die Angabe gehört; mit Leerzeichen getrennt), `standort_seite`, `standort_name`, `geraet`,
`fahrtrichtung`, `tempolimit_kmh`, `zeitraum_quelle` (`mitteilung` = Mitteilung der Verwaltung, `pdf` = von der Verwaltung in ihrer Auswertung so
angegeben, von Hand übernommen, die Auswertung ist nicht veröffentlicht; `nicht_angegeben` = kein Zeitraum genannt, es gilt die ganze
Auslesung), `zeitraum_von`, `zeitraum_bis` (Tage einschließlich, leer ohne Angabe), `daten_von`, `daten_bis` (erstes und letztes Fahrzeug im
Zeitraum, Ortszeit), `bezeichnung_verwaltung`, `v85_verwaltung_kmh`, `mittel_verwaltung_kmh`, `fahrzeuge_je_tag_verwaltung` (Zahlen der
Mitteilung; je Richtung als `kommend 123 | gehend 456`), `abschnitte` (je Abschnitt Zeitraum und die eigenen Auswertungen, zu denen seine Daten gehören, mit ungefährer Zahl der
Fahrzeuge; `keine` = keiner zugeordnet), `eigen_ids` (eigene Auswertungen derselben Auslesungen),
`fahrzeuge_ohne_eigene_auswertung_dieses_standorts` (Fahrzeuge im Zeitraum, die nach unserer Zuordnung zu einem anderen Standort oder zu
keinem gehören), `fahrzeuge_der_eigenen_auswertung_ausserhalb` (Fahrzeuge der eigenen Auswertung, die außerhalb des Zeitraums liegen),
`bewegungen_im_zeitraum` (trennende Bewegungen des Geräts im Zeitraum), `gehend`. Die Fahrzeugzahlen dieser Spalten sind nach Stunden
gezählt und vor Abzug des Rauschbodens, also Näherungen. Die Software der Verwaltung rechnet in Gerätezeit ohne Sommerzeit; die Grenzen hier sind
in Ortszeit.

### `brueche.csv` (eine Zeile je Bruch einer Auslesung)

`auslesung_id`, `abschnitt_nr` (Abschnitt nach dem Bruch), `datum`, `wahrscheinlichkeit`, `zuordnung` (`bewegung`, `ereignis`, `verwaltung`,
`unerklaert`), `stufe` (`belegt`, `plausibel`, `bestaetigt`, `offen`), `erklaerung`, dazu die erklärende Bewegung: `bewegung_stufe`,
`bewegung_von`, `bewegung_bis`, `bewegung_z`; `ereignisse` in der Nähe und `gleicher_tag` (Auslesungen mit einem Bruch ±1 Tag).

### `bewegungen.csv` (eine Zeile je Bewegung eines Geräts)

Aus dem Gesamtstrom aller Dateien eines Geräts ([docs/auswertungen.md](docs/auswertungen.md)): `geraet`, `stufe` (`umhaengen`, `aktionstag`,
`inbetriebnahme`, `inbetriebnahme_ungeprueft` trennen Auswertungen; `eingriff`, `pause_gleicher_ort`, `moeglich` nicht), `art` (`luecke`, `pause`,
`aktionstag`), `von`, `bis` (letztes Fahrzeug davor, erstes danach), `z` (Stärke der Änderung des Verkehrs), `fahrzeuge_je_stunde_vorher`,
`fahrzeuge_je_stunde_nachher`, `tempo_diff_kmh`, `tvd` (Unterschied der Tempoverteilungen, Werktage 7–19 Uhr), `wechsel_im_tagesverlauf`
(Zeitpunkt aus der Tagesprobe), `beleg` (Foto der Verwaltung, das das Umhängen belegt, `docs/auswertungen.md`), `aktionstag_mit` (Geräte, die am selben Tag sicher umgehängt wurden), `gehend_in_luecke` (Fahrzeuge der
Richtung gehend zwischen `von` und `bis`; leer, wenn die Richtung gehend um diese Zeit nicht aufgezeichnet hat. Beim Umhängen zählt das Gerät in keine
Richtung; Fahrzeuge der Richtung gehend heißen, dass es in dieser Zeit lief).

### `einschwingen.csv` (eine Zeile je Abschnitt einer eigenen Auswertung)

Wie sich der Verkehr nach dem Beginn eines Abschnitts (Montage, Bruch) einspielt, und welche Art von Änderung an seiner Grenze
wahrscheinlich ist ([docs/einschwingen.md](docs/einschwingen.md)): `eigen_id`, `abschnitt_nr`, `beginn` (erste volle Stunde),
`zeit_genau` (Montage oder verfeinerter Bruch), `grenze` (Art der Grenze davor wie in `auswertungen-eigen.csv`), `aenderung` (`standortwechsel`,
`fahrtrichtung`, `ausrichtung`, `ort_genau`, `strasse`, `keine`, `unklar`; ein Hinweis, kein Beweis), die Merkmale dazu aus den Werktagen davor
und danach: `menge_ln` (ln des Verhältnisses der Fahrzeuge je Stunde), `tagesgang_tvd`, `spitze_vorher`, `spitze_nachher` (ln morgens 6–9 Uhr /
abends 15–18 Uhr), `tempo_median_diff_kmh`, `tempo_faktor`, `anteil_sofort` (Anteil der Tempoänderung, der im ersten Schritt schon da ist),
`werktage_vorher`, `werktage_nachher`; dann `schritt_tage`, `fahrzeuge_je_tag`, `urteil` (`einschwingen`, `sofort`, `zu_kurz`), `stabil_tage`
(3τ) und je Größe (`mittel`, `v85`, `v95`) `stand` und `schwankung` ab Tag 21, `abweichung_erster` (erster Schritt gegen den Stand), `a`,
`tau`, `dbic` (Einschwing-Kurve und ihr Vorteil gegenüber einem gleichbleibenden Stand; belegt ab 6).

### `einschwingen-schritte.csv` (eine Zeile je Schritt)

`eigen_id`, `abschnitt_nr`, `von_tag`, `bis_tag` (Tage nach dem Beginn), `von`, `bis`, `fahrzeuge`, `mittel_kmh`, `v85_kmh`, `v95_kmh`
(Werktag, Samstag und Sonntag herausgerechnet, Quantile in der km/h-Klasse interpoliert), `abdeckung` (Anteil vollständig aufgezeichneter
Stunden).

### `saettigung.csv` (eine Zeile je eigener Auswertung und Richtung)

Schätzung, wie vollständig die Zählung ist ([docs/totzeit.md](docs/totzeit.md#sättigung)), aus vollständig aufgezeichneten Stunden ohne Regen: `eigen_id`, `richtung` (`kommend`, `gehend`),
`blindzeit_s` (wirksame Blindzeit nach einer Messung), `verpasst_prozent` (geschätzter Anteil nicht erfasster an allen Fahrzeugen; eher eine Untergrenze, in Kolonnen fehlt mehr), `spitzenstunde` (Beginn der
verkehrsreichsten Stunde an Werktagen), `messungen_spitzenstunde` (Mittel je Stunde), `verpasst_spitzenstunde_prozent`, `stunden` (ausgewertete Stunden). Keine andere Zahl
ist damit hochgerechnet. Fahrzeugzahlen und Raten verschiedener Messungen deshalb nicht ohne diesen Vorbehalt vergleichen. Fehlt eine Auswertung, reichen die Daten nicht.

### `gehend/`: die Richtung gehend (Gegenverkehr)

Alle Dateien oben zählen die **Richtung kommend**: Fahrzeuge, die auf das Display zufahren und die Anzeige sehen (Richtung „kommend“ in den
PDFs). 36 Auslesungen haben zusätzlich die **Richtung gehend** aufgezeichnet: den Gegenverkehr, der vom Gerät wegfährt und die Anzeige nicht sieht
(„gehend“). Sie steht getrennt unter `gehend/`, mit **denselben Dateinamen und Spalten**, nur für Auslesungen und Auswertungen, in denen sie aufgezeichnet ist:
`kennzahlen.csv`, `tage.csv`, `luecken.csv`, `stunden.csv.gz`, `stunden/<standort_seite>.csv.gz`, `auswertungen-eigen-stunden.csv.gz`,
`auswertungen-stadt-stunden.csv.gz`,
`einschwingen.csv` und `einschwingen-schritte.csv`. Jede Auswertung, die mit den Dateien oben läuft, läuft so auch mit der Richtung gehend.
Derselbe Radar misst beide Richtungen im selben Feld vor dem Display ([dsd-format.md](https://github.com/Khazuar/neuss-verkehrsmessungen/blob/main/docs/dsd-format.md)).
Bis Dezember 2026 hieß der Ordner `rueckseite/` und die Spalten `rueckseite` und `rueckseite_in_luecke`.

- **Nie zusammenlegen.** Beide Richtungen sind verschiedene Verkehre an derselben Stelle (andere Fahrtrichtung; die eine sieht die
  Anzeige, die andere nicht). Die „Querschnitt“-Zeile der DataCollect-PDFs fasst beide zusammen; hier gibt es keine solche Zeile.
- **Gleiche Grenzen.** Uhr, Abschnitte, Brüche, Bewegungen und Auswertungen kommen von der Richtung kommend ([dsd-format.md](https://github.com/Khazuar/neuss-verkehrsmessungen/blob/main/docs/dsd-format.md)):
  die IDs und Abschnittsnummern bedeuten dasselbe wie oben, `auslesungen.csv`, `abschnitte.csv`, `auswertungen-eigen.csv`,
  `auswertungen-stadt.csv`, `brueche.csv` und `bewegungen.csv` gelten für beide Richtungen und stehen nur einmal da.
- **Eigene Schätzungen.** Rauschboden und Regenanteil sind für die Richtung gehend eigens geschätzt; die aufgezeichnete Zeit (`voll`,
  `luecken.csv`, Raten) kommt aus ihren eigenen Fahrzeugen, weil die Gegenrichtung sich am Gerät abschalten lässt.
- **Tempolimit** ist das der Auslesung (`tempolimit_kmh` in `auslesungen.csv`); für die Gegenrichtung ist es nicht eigens belegt.
- **Einschwingen** hat denselben Beginn wie in Richtung kommend; die Art der Änderung (`aenderung` und ihre Merkmale) gibt es nur für die Richtung kommend,
  diese Spalten sind leer.

### `luecken.csv`

`auslesung_id`, `von_utc`, `bis_utc` (erste und letzte Stunde in **UTC**, `JJJJ-MM-TTTHH:00Z`), `stunden`: Stunden zwischen dem ersten und letzten Fahrzeug einer
Auslesung, die **nicht vollständig** aufgezeichnet sind (Anfang und Ende, Lücken, Uhrsprünge). Daraus folgt:

- Eine Stunde mit Zeilen in den Stundendateien und `voll` = 1 hat die Fahrzeuge der Zeilen.
- Eine Stunde im Messzeitraum, die weder in den Stundendateien noch in `luecken.csv` steht, war vollständig aufgezeichnet und hatte **0 Fahrzeuge**
  (die UTC-Stunde einer Zeile ist `datum` + `stunde` − `utc_versatz_h`).
- Eine Stunde in `luecken.csv` ist **unbekannt**, nicht null: Dort fehlen Daten (angebrochene Stunden haben trotzdem Zeilen, mit `voll` = 0).

## Kennzahlen aus den Stundenzeilen berechnen

Definitionen (wie in `dsd2csv.py`): **V85** (ebenso V95, V99) ist die kleinste Geschwindigkeit, bei der mindestens 85 % der Fahrzeuge
höchstens so schnell fahren. **Qualifizierte Einhaltungsquote** = Anteil der Fahrzeuge mit
v − Toleranz ≤ Tempolimit; die Toleranz beträgt 3 km/h unter 100 km/h und ab 100 km/h 3 % (aufgerundet). **Einhaltungsquote ohne Toleranz** = Anteil mit
v ≤ Tempolimit, nur zur Nachprüfung.

Beide Quoten bleiben in `kennzahlen.csv` und `tage.csv` **leer, wenn die kleinste aufgezeichnete Geschwindigkeit bei Tempolimit − 1 km/h oder darüber liegt**, ab 100 Fahrzeugen
(bei Tempo 10 in der Mühlenstraße und am Lanzerather Buschweg): Die langsameren Fahrzeuge fehlen dann in den Daten, die Quote käme auf wenige Prozent und
sagte nichts über die Straße. Wer selbst rechnet, sollte das ebenso prüfen. `summary.csv` und die YAML-Dateien je Auslesung zeigen die Quote der Datei
unverändert.

```python
import math
import pandas as pd

basis = "https://neuss.verkehrsmessungen.de/daten/"
eigene = pd.read_csv(basis + "auswertungen-eigen.csv")
stunden = pd.read_csv(basis + "auswertungen-eigen-stunden.csv.gz")
stunden = stunden.merge(eigene[["eigen_id", "standort_seite", "tempolimit_kmh"]], on="eigen_id")
stunden = stunden[stunden.standort_seite == "bonner-strasse"]  # Name der Standortseite

def kennzahlen(g):
    h = g.groupby("kmh", as_index=False)["anzahl"].sum().sort_values("kmh")
    n = h["anzahl"].sum()
    kum = h["anzahl"].cumsum()
    limit = g["tempolimit_kmh"].iloc[0]
    tol = h["kmh"].map(lambda v: 3 if v < 100 else math.ceil(0.03 * v))
    return pd.Series({
        "fahrzeuge": n,
        "v85": h["kmh"][kum >= math.ceil(0.85 * n)].iloc[0],
        "qualifiziert_prozent": round(100 * h["anzahl"][h["kmh"] - tol <= limit].sum() / n, 2),
        "einhaltungsquote_ohne_toleranz_prozent": round(100 * h["anzahl"][h["kmh"] <= limit].sum() / n, 2),
    })

# Beispiel: Werktage, 7 bis 8 Uhr, ohne Ferien, je eigener Auswertung und Abschnitt
w = stunden[(stunden.wochentag <= 5) & (stunden.stunde == 7) & (stunden.ferien == 0) & (stunden.feiertag == 0)]
print(w.groupby(["eigen_id", "eigen_abschnitt_nr"]).apply(kennzahlen))

# Nur Zeiten ohne Regen am Standort (wie die Kennzahlen der eigenen Auswertungen): Bei Regen verdecken Störungen Fahrzeuge (docs/totzeit.md)
ohne = stunden.assign(anzahl=stunden.anzahl_ohne_regen.fillna(stunden.anzahl))
ohne_stunden = (stunden[stunden.voll == 1].drop_duplicates(["eigen_id", "datum", "stunde", "utc_versatz_h"])
                .minuten_ohne_regen.fillna(60).sum() / 60)

# Zeitreihen und Verknüpfung mit UTC-Daten (zum Beispiel Wetter): UTC-Stunde aus Datum, Stunde und Versatz
stunden["utc"] = pd.to_datetime(stunden.datum) + pd.to_timedelta(stunden.stunde - stunden.utc_versatz_h, unit="h")
```

Für ganze Auslesungen, Auswertungen, Abschnitte und die üblichen Zeiträume ist `kennzahlen.csv` schon fertig gerechnet.

## Grenzen

- **Beide Richtungen getrennt.** Die Dateien im Hauptordner zählen nur Fahrzeuge, die auf das Display zufahren (Richtung kommend). Den
  Gegenverkehr (Richtung gehend) haben nur 36 Auslesungen aufgezeichnet; er steht unter `gehend/` und in den rohen CSV-Dateien (Spalte
  `richtung`). Die erste Zeile der DataCollect-PDFs („Querschnitt“) fasst bei diesen Geräten beide Richtungen zusammen
  ([dsd-format.md](https://github.com/Khazuar/neuss-verkehrsmessungen/blob/main/docs/dsd-format.md)). Eintritts- und Austrittsgeschwindigkeit
  (Vin, Vout in den PDFs) gibt es in keiner Datei; die Geräte haben sie nicht gespeichert.
- **Keine Einzelfahrzeuge.** Zeitlücken zwischen Fahrzeugen, Pulks, minutengenaue Spitzen und die Nächte mit Fahrten ab doppeltem Tempolimit
  (`nacht_ereignisse` in der YAML) sind aus diesen Dateien nicht zu beantworten. Dafür gibt es die rohen CSV-Dateien im Release (mit den
  Einschränkungen oben) und die YAML.
- **Statistischer Abzug.** Rauschboden und Regenanteil sind Schätzungen. Der Regenanteil gilt je Regenklasse und Geschwindigkeit für die ganze
  Datei und wird nach den beobachteten Fahrten auf die Stunden verteilt
  ([rauschen.md](https://github.com/Khazuar/neuss-verkehrsmessungen/blob/main/docs/rauschen.md), Abschnitt „Verteilung des Regenabzugs auf Stunden“).
  Einzelne Regenstunden sind deshalb weniger verlässlich als Tage, Zeiträume oder ganze Auslesungen: Der Abzug kann in einer Stunde zu viel oder
  zu wenig entfernen, über viele Stunden gleicht es sich aus. Alle Dateien (Stunden, Tage, Zeiträume, Abschnitte, ganze Auslesung) beruhen auf
  demselben Abzug und stimmen exakt überein (seit Oktober 2026; vorher wichen die Zeiträume bei Auslesungen mit Regenanteil ab).
- **Lage.** Die Koordinaten sind eine Schätzung aus Straßenname, Hausnummer und Ortsangaben, kein Messprotokoll; `lage_unsicherheit_m` nennt die
  Spanne (im Median einige hundert Meter, bei ganzen Straßen bis über 1 km; [standorte.md](https://github.com/Khazuar/neuss-verkehrsmessungen/blob/main/docs/standorte.md)).
- **Zeitumstellung.** Datum und Stunde sind Ortszeit; `utc_versatz_h` macht sie eindeutig. Im Frühjahr (letzter Sonntag im März) gibt es die
  Stunde 2 nicht, im Herbst (letzter Sonntag im Oktober) kommt sie zweimal vor (Versatz 2 und 1). Wer nach `(datum, stunde)` allein sortiert oder
  gruppiert, wirft die beiden zusammen. Die UTC-Zeit je Fahrzeug ist eindeutig, weil die Geräteuhr UTC plus ein fester Versatz ist
  (`test_aggregat.py`, Klasse `Zeitumstellung`). `tage.csv` zählt Ortszeit-Tage (der Herbsttag hat 25, der Frühjahrstag 23 Stunden).
- **Regenstunden.** Bei Regen erzeugen die Geräte Störungen, und jede sperrt das Gerät für einige Sekunden. In Regenstunden fehlen deshalb
  Fahrzeuge, im Mittel etwa doppelt so viel wie die Sperrzeit der Störungen ([totzeit.md](https://github.com/Khazuar/neuss-verkehrsmessungen/blob/main/docs/totzeit.md)).
  Die Daten sind darum nicht korrigiert. **Die Kennzahlen der eigenen Auswertungen** (`kennzahlen.csv` mit `bereich` = `eigen`) zählen deshalb
  nur Zeiten ohne Regen am Standort, in 10-Minuten-Schritten; die Stundendateien der Auswertungen enthalten alle Fahrzeuge und dazu
  `minuten_ohne_regen` und `anzahl_ohne_regen`. Die Zahlen der Verwaltung (`bereich` = `stadt`) und je Auslesung zählen alle Stunden; die
  Stundendateien je Auslesung haben nur `regenklasse` (ganze Stunden).
- **Abschnitte** sind erkannte Brüche mit Wahrscheinlichkeit, keine bestätigten Ereignisse.
- **Messdauer.** Eine Auslesung dauert im Median 11 Wochen (die kürzesten 10 % unter 2, die längsten 10 % über 19 Wochen). Aussagen zum
  Jahresverlauf oder zu Zeiten außerhalb des Messzeitraums sind nicht möglich. Messzeiträume über viele Monate oder Jahre entstehen nur bei
  nicht oder teilweise nutzbarer Uhr und bei den stationären Auslesungen an der Villestraße (rund 10 Monate).
- **Tempolimit.** Das Limit stammt aus der DSD-Konfiguration, bei vier Auslesungen aus der Mitteilung der Verwaltung (`tempolimit_quelle`).
