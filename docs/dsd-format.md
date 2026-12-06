# DSD-Dateiformat

> Eigene Analyse; Fehler in der Beschreibung und in der Auswertung können nicht ausgeschlossen werden (ohne Gewähr).

Das Format der `.dsd`-Dateien (Dialogdisplay / Geschwindigkeitsanzeigetafel) ist nicht offiziell
dokumentiert. Die folgende Beschreibung wurde durch Analyse der Dateien ermittelt und mit den
Kennzahlen aus DataCollect-Auswertungen gegengeprüft (Tempolimit, V85). Sie kann unvollständig sein.
Die Referenzimplementierung ist `dsd2csv.py` (Funktion `parse`).

## Gerät laut Hersteller

Die Geräte sind DSD-Geschwindigkeitsanzeigen der DataCollect Traffic Systems GmbH (Kerpen). Das Benutzerhandbuch (Ausgabe 8.4,
Kapitel 18 „Technische Daten des DSD“) und das Produktblatt nennen:

| Angabe | Handbuch | Produktblatt |
| --- | --- | --- |
| Sensor | Mikrowelle, 24,125 GHz, 5 mW | Mikrowelle, typ. 24,125 GHz, 5 mW |
| Reichweite | min. 80 m, typ. 100 m, max. 120 m („@ Standard Testing Conditions for passenger cars“) | min. 80 m, typ. 100 m, max. 250 m |
| Messbereich | 3–199 km/h, Auflösung 1 km/h | Anzeige 3–199 km/h, Messung 3–255 km/h |
| Installationswinkel | – | horizontal 0°–5°, vertikal 0° |
| Daten | – | V-Eintritt, V-Austritt (optional), Datum, Uhrzeit je Fahrzeug |

Den Öffnungswinkel der Radarkeule nennen beide nicht. Das Handbuch beschreibt die Einstellungen `V(min)` („Geschwindigkeit ab der
erfasste Fahrzeuge abgespeichert und angezeigt werden“, in den Dateien `capture_min_speed`) und `V-Korrektur` (fester Zu- oder Abschlag,
„sollte der Messort keine einwandfreie Montage ermöglichen“).

Ein Radar misst nur den Anteil der Bewegung auf das Gerät zu oder von ihm weg: v · cos(Winkel zwischen Fahrtrichtung und Sichtlinie).
Der vorgesehene Installationswinkel von 0–5° hält diesen Fehler unter 0,4 %. Fahrzeuge, die schräg durch das Radarfeld fahren (etwa auf
einer kreuzenden Straße), erscheinen deutlich langsamer: bei 70° mit einem Drittel ihres Tempos, bei 85° mit weniger als einem Zehntel.

## Aufbau

| Teil    | Inhalt |
|---------|--------|
| Kopf    | 6 Byte `004DSD` |
| Konfig  | Folge von Key/Value-Records: `[Typ 1B][0x00][Wertlänge 1B][Namenslänge 1B][Name][Wert][2 Byte Prüfsumme]`. Ein `0xFF`-Byte trennt Blöcke (Konfiguration, Aktiv-Flags, Signatur). |
| Daten   | Folge von Records, jeweils mit CRC-8/MAXIM (Poly 0x31 reflektiert, Init 0) über alle Bytes davor als letztem Byte. |

### Datenrecords

| Typ    | Länge | Aufbau | Bedeutung |
|--------|-------|--------|-----------|
| `0x0F` | 9 Byte  | `0F v YY MM DD hh mm ss crc` | Fahrzeug, Richtung **kommend**, `v` = Geschwindigkeit in km/h |
| `0x11` | 9 Byte  | `11 v YY MM DD hh mm ss crc` | Fahrzeug, Richtung **gehend** (Gegenverkehr), sonst wie `0x0F` |
| `0x33` | 9 Byte  | `33 YY MM DD hh mm ss x crc` | Status |
| `0x20` | 10 Byte | `20 YY MM DD hh mm ss x1 x2 crc` | Status (ältere Firmware) |

Jahr = 2000 + YY. Records mit falscher CRC werden übersprungen (Byte für Byte weitersuchen); mit den vier Typen bleibt in keiner der
109 Dateien ein Byte übrig. Die Bedeutung der Statuswerte ist unbekannt; `--status` schreibt sie roh als Hex.

## Zwei Richtungen: kommend und gehend

Geräte mit `two_directions_on = 01` messen auch den Gegenverkehr, also Fahrzeuge, die sich vom Display entfernen. Diese stehen als
eigener Record-Typ `0x11` in der Datei. Die DataCollect-PDFs zeigen sie als „Gehend“ neben „Kommend“ (`0x0F`) und „Querschnitt“
(beide zusammen).

| | Dateien |
|---|---|
| `two_directions_on = 01` | 35, alle mit `0x11`-Records |
| `two_directions_on = 00`, trotzdem `0x11`-Records | 1 (`11_Thywissenstraße/2022_11_Thywissen_FR_Preussenstr.dsd`, 21.738 Records) |
| zusammen | 36 Dateien, 2.855.501 Fahrzeuge der Richtung gehend |

In der Thywissenstraße-Datei verteilen sich die `0x11`-Records über die ganze Aufzeichnung (vom dritten bis zum letzten Fahrzeug), obwohl die
Konfiguration die Gegenrichtung als ausgeschaltet führt. Warum, ist offen; die Uhr dieser Datei ist ohnehin nicht nutzbar.

**Abgleich mit den PDFs.** Für 32 Dateien gibt es ein PDF mit „Kommend“ und „Gehend“. Im Zeitfenster des PDFs gezählt, stimmen `0x0F` und
„Kommend“ sowie `0x11` und „Gehend“ bei mehreren Dateien bis auf wenige Fahrzeuge überein, etwa `08_Kruppstraße` (kommend 100.759 im PDF,
100.760 in der Datei; gehend 102.409 und 102.414), `19_Bataverstraße` (105.697/105.698; 98.995/98.998) und `50_Norfer Kirchstraße` (genau
51.490 und 53.704). Auch die Höchstwerte je Richtung stimmen überein (z. B. `38_Konrad-Adenauer-Ring`: Vmax kommend 139, gehend 167 km/h). Wo
die Zahlen weiter auseinanderliegen, fehlen im PDF langsame Fahrzeuge (siehe „Abweichung zu DataCollect“ unten).

**Richtung kommend und gehend.** Ein Radar misst beide Richtungen im selben Feld vor dem Display (siehe „Ein Sensor, zwei Vorzeichen“
unten). **Kommend** sind die Fahrzeuge, die auf das Display zufahren und die Anzeige sehen. **Gehend** sind die Fahrzeuge, die sich vom Display
entfernen: der Gegenverkehr, nachdem er am Gerät vorbeigefahren ist; er sieht die Anzeige nicht. Beide Richtungen werden getrennt ausgewertet
und nie zusammengelegt (anders als der „Querschnitt“ der PDFs). Die Richtung kommend ist die Hauptauswertung; an ihr hängen die Fahrtrichtung
aus dem Ordnernamen und der Mitteilung sowie die Übersicht. Bis Dezember 2026 hießen die beiden Richtungen hier „Vorderseite“ und „Rückseite“
(Ordner `/daten/rueckseite/`); die Namen unterstellten einen zweiten Sensor nach hinten, den es nicht gibt. Für die Richtung gehend gilt:

- **Uhr:** Die Richtung gehend hat keine eigene Uhrprüfung. Beide Richtungen stehen in derselben Datei mit derselben Geräteuhr. Jedes Fahrzeug der
  Richtung gehend gehört über seine Position in der Datei zum Uhr-Segment der Richtung kommend, zwischen deren Fahrzeugen es steht
  (`dsd2csv.gehend_einordnen`). Passt seine Zeit nicht zu diesem Segment (mehr als 2 Minuten vor dem Fahrzeug davor oder nach dem Ende des
  Segments), gilt das Segment danach; passt keins, hat es keine nutzbare Zeit. Außer in der Thywissenstraße-Datei mit unbrauchbarer Uhr
  passen so bis auf 31 Fahrzeuge alle Fahrzeuge der Richtung gehend zu einem Segment (Stand Dezember 2026).
- **Aufgezeichnete Zeit:** Die Gegenrichtung lässt sich am Gerät ein- und ausschalten. Die Spannen der Richtung gehend (Grundlage der Raten und der
  vollständig aufgezeichneten Stunden) kommen darum aus ihren eigenen Fahrzeugen. Mehr als 3 Tage ohne Fahrzeug der Richtung gehend gelten als
  nicht aufgezeichnet (`dsd2csv.spannen_aus_zeiten`, wie die Lücken der Uhr-Segmente). Erstes und letztes Fahrzeug der Richtung gehend liegen in
  allen 36 Dateien höchstens 70 Minuten neben denen der Richtung kommend, und keine Datei hat eine Lücke der Richtung gehend über 3 Tage. Kürzere
  Lücken gibt es, auch tagsüber: `47_Bonner Straße` hat am 27.07.2023 acht Stunden ohne Fahrzeug der Richtung gehend, in denen die Richtung kommend
  1.266 zählte. Ob die Gegenrichtung dort aus war, ist offen; solche Stunden zählen als aufgezeichnet.
- **Abschnitte, Bewegungen, Auswertungen:** Ein Umhängen oder ein Ortswechsel betrifft beide Richtungen zugleich. Brüche und Bewegungen werden darum
  nur in Richtung kommend gesucht und gelten für beide ([auswertungen.md](auswertungen.md)).
- **Eigene Schätzungen:** Rauschboden und Regenanteil schätzt jede Richtung selbst (je Abschnitt einer Auslesung bzw. Auswertung). Das Tempolimit ist das
  der Richtung kommend.
- **Verhaltensgruppen:** Die Richtung gehend hat je Abschnitt einer eigenen Auswertung ein eigenes Modell ([verhalten.md](verhalten.md)); ihre
  Gruppen gehen wie die der Richtung kommend in die Stadtgruppen ein. Die Hauptgruppe ist dabei die der Richtung gehend, nicht die der Richtung kommend.
- **Nicht für die Richtung gehend:** die Art der Änderung an einer Grenze (Einschwingen) gibt es nur für die Richtung kommend.

**Ein Sensor, zwei Vorzeichen.** Das Handbuch nennt einen Sensor (Mikrowelle 24,125 GHz) und unterscheidet im Online-Betrieb Fahrzeuge,
„die sich dem DSD nähern“, und solche, „die sich vom DSD entfernen“. Die Dateien passen dazu, dass ein Radar nach vorn misst und nach dem
Vorzeichen der Dopplerverschiebung trennt, nicht zu einem zweiten Sensor nach hinten (Stand Dezember 2026, alle 36 Dateien mit Richtung gehend):

- **Einbahnstraßen:** Wo die Messstraße eine Einbahnstraße ist oder getrennte breite Richtungsfahrbahnen hat, ist die Richtung gehend klein:
  `38_Konrad-Adenauer-Ring` 6,5 %, `41_Breite Straße` 8,6 %, `115_Breite Straße` 15,8 % der Richtung kommend. Ein Sensor nach hinten sähe dort die
  Fahrzeuge der Richtung kommend davonfahren und käme auf etwa gleich viele. An den übrigen Stellen liegt die Richtung gehend meist bei 70–140 %.
  Offen ist `55_Alte Uferstraße` (Einbahnstraße für Kraftfahrzeuge, Richtung gehend 65 %); die Blickrichtung ist dort nicht bekannt.
- **Sperrzeit je Richtung:** Innerhalb einer Richtung folgen Fahrzeuge selten weniger als 5 Sekunden aufeinander (Summe aller Dateien,
  Abstand 0, 1, 2, 3, 4, 5 s: gehend 20.221, 1.377, 59, 31, 30, 14.330; kommend 29.293, 2.280, 39, 22, 21, 20.383). Zwischen den
  Richtungen gibt es diese Sperre nicht: Der Abstand eines Fahrzeugs der Richtung gehend zum nächsten der Richtung kommend ist ab 2 Sekunden so verteilt
  wie in einer Gegenprobe mit um 300 Sekunden verschobener Richtung kommend.
- **Kurze gegenseitige Lücke:** Innerhalb von etwa einer Sekunde nach einem Fahrzeug der anderen Richtung stehen weniger Fahrzeuge als in der
  Gegenprobe (Abstand unter 1 s: 60.456 gegen 63.855; 1–2 s: 95.862 gegen 124.844). Das passt zu einer gemeinsamen Auswertung beider Richtungen.
- **Offen:** In `47_Bonner Straße` und `46_Matthiasstraße` folgen 4–9 Sekunden nach einem Fahrzeug der Richtung kommend gehäuft Fahrzeuge der
  Richtung gehend (bei 6 Sekunden 1,8- bzw. 1,7-mal so viele wie in der Gegenprobe). Es sind nicht dieselben Fahrzeuge: Die Paare haben in
  Richtung kommend im Median 12, in Richtung gehend 33 km/h, die Geschwindigkeiten hängen kaum zusammen (Korrelation 0,16–0,23). In
  `116_Martinstraße` und `115_Breite Straße` gibt es diese Häufung nicht.

Wo sie stehen: in der YAML je Datei als Block `gehend` (gleicher Aufbau wie die Kennzahlen der Richtung kommend), in `einsaetze.json` je
eigener und städtischer Auswertung unter `gehend`, in den bereinigten Daten unter `/daten/gehend/` ([DATEN.md](../DATEN.md)) und auf den Detailseiten über die
Auswahl „Richtung“. In der CSV je Datei steht sie mit `richtung` = `gehend`. `summary.csv` enthält nur die Richtung kommend.
`parse(buf, gehend)` in `dsd2csv.py` liefert die Fahrzeuge der Richtung gehend mit ihrer Position in der Datei.

**Bis Dezember 2026** kannte der Parser `0x11` nicht. Die Records wurden Byte für Byte übersprungen. Dabei entstanden in den 36 Dateien
zufällige Treffer mit gültiger CRC: netto 215 Schein-Fahrzeuge (teils mit Zeitstempeln wie 2012 oder 2055 und Geschwindigkeiten bis über
200 km/h), 325 Schein-Heartbeats und 367 Schein-`0x20`-Records. In einigen Dateien gingen außerdem echte Fahrzeuge verloren, weil ein
Schein-Record den Anfang eines echten überdeckte (`19_Bataverstraße`: 64). Beispiel `116_Martinstraße`: Vmax 218 statt 88 km/h, Messzeitraum
der Rohdaten 2012 bis 2055 statt 29.03. bis 02.08.2026; V85 und Einhaltungsquoten blieben gleich.

## Eintritts- und Austrittsgeschwindigkeit (Vin, Vout, Vred)

Die DataCollect-PDFs haben eine Tabelle „DSD SAFETY Erfolg“ mit Vin (durchschnittliche Eintrittsgeschwindigkeit), Vout (durchschnittliche
Austrittsgeschwindigkeit), Vred und Vred % (durchschnittliche Reduktion zwischen Eintritt und Austritt). In den Dateien dieses Bestands steht
keine Austrittsgeschwindigkeit:

- Der Konfigurationswert `exit_speed_saving_on` (und `exit_speed_saving_active`) ist in allen 109 Dateien `00`. Der Name legt nahe, dass das
  Gerät die Austrittsgeschwindigkeit nur mit dieser Einstellung speichert.
- In allen 99 PDFs mit dieser Tabelle sind Vout, Vred und Vred % leer („-“).
- Vin ist in allen 32 PDFs mit Richtungen gleich Vavg „Kommend“, also die mittlere Geschwindigkeit der Richtung kommend, die die Geräte
  ohnehin messen (`0x0F`).
- Mit den vier bekannten Record-Typen bleibt kein Byte unerklärt; es gibt keine leeren oder ungenutzten Felder in den Fahrzeugrecords.

Wie ein Gerät mit eingeschalteter Einstellung die Austrittsgeschwindigkeit speichert (eigener Record-Typ oder zweites Byte im Fahrzeugrecord),
ist aus diesem Bestand nicht zu erkennen. Ein unbekannter Record-Typ würde als übersprungene Bytes in den Warnungen auffallen.

## Tempolimit

Die Anzeige schaltet Smiley/Frowny anhand des Konfigurationswerts **`safety_speed`**. Das ist eine
**Anzeige-Schwelle** des Geräts. Sie stimmt bei den meisten Messungen mit dem vorgeschriebenen Tempolimit überein (20, 30,
40, 50 km/h), aber nicht immer. Gegen die Mitteilungen der Verwaltung ([metadaten.md](metadaten.md)) weichen sechs
Dateien ab:

| Messung | `safety_speed` | Mitteilung | Beobachtung |
|---|---|---|---|
| `15_2024_Martinusstraße` | 10 | 30 | Profil „325er“ für verkehrsberuhigte Bereiche, gemessen wurde vor dem Beginn des Bereichs |
| `46_Matthiasstraße` | 50 | 30 | Gerät ohne Namen, kein PDF der Stadt zum Vergleich |
| `Stationär_Villestraße/FR GV/L 142 FR Speck20_3` | 20 | 50 | Im Gerät steht „verdeckte Messung“, die Mitteilung nennt für die Villestraße eine verdeckte Messung |
| `Stationär_Villestraße/FR Norf/Ville Norf 30` | 30 | 50 | wie oben |
| `36_Lanzerather Buschweg` | 10 | 12 | verkehrsberuhigter Bereich, kleine Abweichung |
| `60_Mühlenstraße` | 10 | „deutlich unter 20“ | verkehrsberuhigter Bereich |

Alle vier Messungen mit dem Gerätenamen „325er“ (Martinusstraße, Lanzerather Buschweg, zweimal Mühlenstraße) haben 10 km/h
und liegen in verkehrsberuhigten Bereichen; dazu passt, dass die PDFs der Stadt dort ebenfalls 10 km/h als „Vmax StVO“ führen.
Die beiden Villestraße-Dateien sind die einzigen mit `hidden_measurement_on = 01`. `dsd2csv.py` verwendet für die
Kennzahlen deshalb das Limit der Mitteilung, wo es mindestens 5 km/h abweicht und die Zuordnung belastbar ist
(`belege/korrekturen.json`, vier Dateien); bei den verkehrsberuhigten Bereichen bleibt es bei der DSD-Konfiguration.

Fallstrick: Einbyte-Werte werden vom Parser als Text gelesen, wenn das Byte druckbar ist. Das Limit
50 km/h (Byte `0x32`) erscheint daher als Zeichen `2`, 30 km/h (`0x1e`) als Hex `1e`.
`byte_wert()` in `dsd2csv.py` löst beide Fälle auf.

Weitere nützliche Konfigurationswerte: `name` (Messstellenname, oft mit Tempolimit), `capture_min_speed`
(Erfassung ab km/h), `configuration_number` (Gerät).

**Auslesezeit.** `date` und `time` sind die Zeit der Auslesung in Gerätezeit, mit rückwärts geschriebenen Ziffern: `date`
`321161` ist der 16.11.23, `time` `034551` ist 15:54:30 (TT.MM.JJ hh:mm:ss). Bei 78 von 108 Dateien liegt diese Zeit 0 bis 15
Minuten nach dem letzten Eintrag (Median 0,7 Minuten); bei den übrigen ist die Uhr verstellt oder zurückgesetzt, oder die
Aufzeichnung endete lange vor der Auslesung. Auch bei einer im Sommer gestellten Uhr, die im Winter ausgelesen wird, ist es die
Gerätezeit (`47_Bonner Straße/_12.dsd`: 15:54:30, Ortszeit war 14:54). Die Uhr des Auslesegeräts steht nicht in der Datei;
ob und wie genau die Uhr bei der Auslesung gestellt wurde, lässt sich nur aus dem Verkehr ablesen ([uhr-bewertung.md](uhr-bewertung.md),
Abschnitt „Gang der Uhr“).

## Geräteuhr, Zeitumstellung und Tageszeit-Auswertung

Für Auswertungen nach Tageszeit (Nacht, Vormittag, Nachmittag, Abend, Schulweg) muss bekannt sein, welche Ortszeit ein
Zeitstempel bedeutet. Die Rohdaten tragen keine Zeitzone. Das hier beschriebene Zeitmodell stammt aus
einer Analyse der Dateien, nicht aus Herstellerangaben.

**Heartbeat.** Records vom Typ `0x33` erscheinen bei laufendem Gerät im exakten 10-Minuten-Takt
(`hh:00`, `hh:10`, …). Sie zeigen Uhrsprünge und Aufzeichnungslücken, auch wenn kein Fahrzeug vorbeikommt.
Records vom Typ `0x20` (ältere Firmware) haben diesen Takt nicht und werden dafür nicht verwendet.

**Keine Sommerzeitumstellung.** Die Geräte stellen ihre Uhr nicht um, auch nicht mit der Einstellung
`dst_on=01` und den hinterlegten Umstelldaten (`dst_time_reach_*`). Belege:

- Im Heartbeat zeigt sich bei keiner der 27 geprüften Umstellungen (25 Messungen, 6 davon mit `dst_on=01`)
  der Sprung von +70 bzw. −50 Minuten, den eine Umstellung hinterlassen würde. Zwei Unregelmäßigkeiten im
  Zeitfenster sind eine nächtliche Stromlücke und eine Lücke von 20 Minuten, keine Stundensprünge.
- Der Tagesgang des Verkehrs (Werktage, 35 Tage vor und nach dem Stichtag, 15-Minuten-Auflösung) verschiebt
  sich in Gerätezeit bei allen 28 geprüften Umstellungen in 26 Messungen um etwa eine Stunde (45 bis 105
  Minuten, im Frühjahr früher, im Herbst später). Der Berufsverkehr bleibt in Ortszeit zur selben Zeit,
  die Geräteuhr läuft weiter. Das gilt auch für Geräte mit `dst_on=01`.

**Modell.** Die Uhr wird bei der Inbetriebnahme auf die gültige Ortszeit gestellt und läuft dann
durch. Die Ortszeit eines Fahrzeugs ist die Gerätezeit plus der Unterschied zwischen dem Versatz zu UTC
am Fahrzeugzeitpunkt (MEZ 1 h, MESZ 2 h, Regel: letzter Sonntag im März/Oktober, 01:00 UTC) und dem Versatz
beim Stellen der Uhr. Eine im Sommer gestellte Uhr geht im Winter eine Stunde vor, eine im Winter gestellte
im Sommer eine Stunde nach. Siehe `geraet_zu_ortszeit()`.

**Prüfung des Modells.** Nach der Umrechnung liegt der Versatz des Tagesgangs vor und nach der Umstellung
bei 0 Minuten (13 von 16 prüfbaren Umstellungen), 15 Minuten (2) bzw. einmal bei 105 Minuten. Der letzte
Fall (`08_Kruppstraße`) liegt in den Herbstferien, die den Tagesgang verändern. Die Prüfung läuft pro
Auswertung mit und steht in der YAML unter `uhr.segmente[].zeitumstellung_abweichung_min`.

**Uhr-Segmente.** Eine Aufzeichnung wird in Abschnitte mit zusammenhängender Uhr zerlegt:

- ein Rückwärtssprung um mehr als 2 Minuten oder eine Lücke von mehr als 3 Tagen beginnt ein neues Segment;
- einzelne Zeitstempel, die mehr als einen Tag vom gleitenden Median ihrer 100 Nachbarn abweichen
  (Ausreißer wie das Jahr 2255), bilden kein Segment;
- nach einem Rückwärtssprung (Uhr nachgestellt) gilt die Uhr als neu gestellt. Nach einer reinen Lücke
  läuft sie mit dem alten Versatz weiter. Die Uhr behält also über eine Lücke hinweg ihre Sommer- oder
  Winterzeit.

Ein Segment ist **nicht nutzbar**, wenn

- es mit dem Standarddatum `2020-01-01 12:00` beginnt (Uhr nach Stromausfall zurückgesetzt und nicht neu
  gestellt; die Fahrzeuge sind echt, ihre Uhrzeit ist unbekannt),
- sein Beginn außerhalb von 2020 bis 2030 liegt oder mehr als einen Tag vor dem vorigen Segment (versprungenes
  Datum mitten in der Aufzeichnung),
- mehr als 15 % seiner Fahrzeuge in Ortszeit zwischen 0 und 5 Uhr liegen (Median über alle Segmente: 3,6 %).
  Das zeigt eine um Stunden verstellte Uhr, etwa bei `Stationär_Villestraße/FR GV/…_5` (Tagesgang um
  etwa 8 Stunden gegenüber den Nachbarmessungen verschoben). Diese Uhren werden nicht korrigiert, weil der
  Fehler nicht belegbar ist.

Die Nutzbarkeit je Datei (`uhr.nutzbarkeit`) ist `nutzbar` (mindestens 99 % der Fahrzeuge nutzbar, kein
Hinweis auf eine verrutschte Uhr), `teilweise_nutzbar` oder `nicht_nutzbar` (unter 50 % nutzbar). Das ist eine formale
Prüfung der Zeitstempel und **kein Urteil, ob die Uhrzeit stimmt**: Eine nutzbare Uhr kann um eine Stunde danebenliegen.
Ob die Zeit belegt ist, entscheidet `uhr_belege.py` (`plausibel`, `eingeschraenkt`, `unbrauchbar`, siehe
[uhr-bewertung.md](uhr-bewertung.md)). Beide Prüfungen können abweichen: Bei 34 von 108 Dateien mit Fahrzeugen widersprechen
sie sich: 25 sind nutzbar, die Belege reichen aber nur für `eingeschraenkt`, 9 sind nicht nutzbar (meist zurückgesetzte
Uhr), die Belege sagen `eingeschraenkt`. Die Auswertung nach Tageszeit nutzt die Nutzbarkeit.

**Teilzeiträume.** `teilzeitraeume` und `bereinigt` in der YAML verwenden nur Fahrzeuge aus nutzbaren
Segmenten, umgerechnet auf Ortszeit:

| Zeitraum | Definition |
|----------|------------|
| `nacht` | 22:00 bis 06:00 Uhr, alle Tage |
| `vormittag` | 06:00 bis 12:00 Uhr, alle Tage |
| `nachmittag` | 12:00 bis 19:00 Uhr, alle Tage |
| `abend` | 19:00 bis 22:00 Uhr, alle Tage |
| `schulweg` | 07:00 bis 08:00 Uhr, Montag bis Freitag |

Die Grenzen der Zeitscheiben folgen dem Tagesgang (Begründung in [gruppen.md](gruppen.md)). Schulferien und Feiertage sind nicht herausgerechnet. `bereinigt` umfasst alle Tageszeiten.
Die Gesamtwerte (oberste Ebene der YAML) enthalten weiterhin alle Fahrzeuge der Datei, abzüglich des Rauschbodens
(siehe unten; `fahrzeuge_in_datei` ist die Zahl davor).

**Grenzen.** Die Plausibilitätsprüfung erkennt zurückgesetzte, versprungene und um Stunden verstellte
Uhren. Eine Abweichung um wenige Minuten oder um genau eine Stunde, die bereits beim Stellen entstand,
ist mit dem Verkehrsgang allein nicht belegbar. Ob die Uhr beim Stellen richtig ging, ist eine
Annahme, die der Test an den Zeitumstellungen nur relativ bestätigt.

## Sehr langsame Messwerte: Rauschboden statt Mindestgeschwindigkeit

Die Geräte zeichnen je nach Konfiguration ab 3, 7, 9 oder 10 km/h auf (`capture_min_speed`; 24, 19, 58 bzw. 8 Dateien),
speichern aber teils auch Werte darunter: Werte unter 5 km/h stehen in 22 der 24 Dateien mit Erfassung ab 3 km/h, aber auch in
12 der 58 Dateien mit Erfassung ab 9 km/h. Von etwa 12,0 Millionen Messwerten sind 1,06 Millionen (8,8 %) langsamer als
10 km/h, bei einzelnen Messstellen über 60 %.

Früher nahm die Auswertung dafür Werte unter 5 km/h heraus (`--min-kmh`, Standard 5), vorher alle mit. Jetzt gilt kein fester
Grenzwert mehr: `rauschen.py` schätzt je Datei, welcher Teil der Messwerte nicht vom Verkehr abhängt (die Rate bleibt über den
Tag gleich, während der Verkehr schwankt), und rechnet ihn heraus. Die Begründung, das Modell, die Regeln für den Abzug und die
Grenzen stehen in [rauschen.md](rauschen.md). `--min-kmh` gibt es weiter (Standard 0) für eine zusätzliche Mindestgeschwindigkeit.
Die CSV-Dateien enthalten jeden Messwert.

Vergleich mit der früheren Grenze von 5 km/h (108 Dateien): Bei den meisten Dateien ändert sich nichts (mittleres Tempo und
V85 im Median 0, mittleres Tempo Quartile 0 bis +0,08 km/h). Bei 22 Dateien weicht das mittlere Tempo um mehr als 1 km/h ab
(Bereich −4,9 bis +1,9 km/h), die qualifizierte Einhaltungsquote um −3,2 bis +6,5 Prozentpunkte. Das sind Dateien, bei denen der
Rauschboden nicht belegt ist (Hälften nicht stabil, reicht über 15 km/h): Dort werden die langsamen Werte jetzt nicht mehr
pauschal herausgenommen, sondern bleiben drin und stehen mit dem Grund in der YAML. Wo erst ab 9 oder 10 km/h aufgezeichnet
wird, war die Grenze von 5 km/h wirkungslos, der Rauschboden bei 9 bis 13 km/h aber oft noch nachweisbar.

## Bekannte Datenprobleme

- **Fehlerhafte Zeitstempel:** Einzelne Records haben eine gültige CRC, aber ein unmögliches Datum
  (Monat/Tag außerhalb des Bereichs, Jahre bis 2255). Bei manchen Dateien beginnen die Daten außerdem
  viele Jahre vor der eigentlichen Messung (Geräteuhr nicht gestellt oder Altdaten im Speicher),
  siehe oben.
- **Ausreißer:** Vereinzelte Fahrzeugwerte weit über 150 km/h (bis 254 km/h), vermutlich Messfehler.
- **Abweichung zu DataCollect:** Die Überschreitungsquote (`Vexc %`) in den DataCollect-Auswertungen
  ist bei vielen Messungen höher als die aus den DSD-Rohdaten berechnete. Die Zahl der Überschreiter
  stimmt überein, im Nenner fehlen dort offenbar langsame Fahrzeuge. Das Verfahren ist noch nicht
  geklärt. Bei Geräten mit zwei Richtungen ist die erste Zeile der PDFs („Querschnitt“) beide Richtungen
  zusammen; vergleichbar mit den Kennzahlen hier ist die Zeile „Kommend“.
