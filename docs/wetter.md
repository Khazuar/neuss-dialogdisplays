# Wetterdaten

> Eigene Auswertung; Fehler können nicht ausgeschlossen werden (ohne Gewähr). Das ist keine Rechtsberatung.

Die Geschwindigkeitsmessungen hängen vom Wetter ab, auf zwei Arten: Das Radar der Geräte reagiert auf Regen (Störsignal), und
die Verkehrsteilnehmer reagieren auf das Wetter (Verkehrsmittelwahl, Tempo). `wetter.py` erzeugt aus öffentlichen Daten des
Deutschen Wetterdienstes (DWD) eine kleine Tabelle, `belege/wetter.json`, die diese Zusammenhänge zu untersuchen erlaubt.

## Quelle und Lizenz

**Quelle:** Deutscher Wetterdienst (DWD), Climate Data Center, <https://opendata.dwd.de/climate_environment/CDC/>:
stündlicher Niederschlag (`hourly/precipitation`) und Tageswerte der Klimastation Düsseldorf (`daily/kl`).

**Lizenz: CC BY 4.0, nicht CC0.** Der DWD schreibt auf seiner Seite „Rechtliche Hinweise“
(<https://www.dwd.de/DE/service/rechtliche_hinweise/rechtliche_hinweise_node.html>, abgerufen am 12.10.2026): Die vom DWD veröffentlichten
Inhalte unterliegen dem Urheber- und Leistungsschutzrecht, eine Weiterverwendung ist „ausschließlich unter den Bedingungen der
Creative-Commons-Lizenz BY 4.0 sowie unter Angabe einer ordnungsgemäßen Quellenkennzeichnung zulässig“. „Alle frei zugänglichen
Geodaten […] dürfen unter den Bedingungen der Lizenz Creative Commons BY 4.0 unter Beigabe eines Quellenvermerks
weiterverwendet werden. Zu den Geodaten zählen alle bereitgestellten meteorologischen Wetter- und Klimainformationen mit
Ortsbezug.“ Die Beschreibung des Datensatzes selbst nennt dieselbe Lizenz („Es gelten die Bedingungen der Lizenz Creative Commons BY
4.0“) und sagt, die Daten stammen von Stationen des DWD „und rechtlich sowie qualitativ gleichgestellten Partnernetzen“. Ob
Messwerte für sich genommen geschützt sind, ist deshalb hier nicht zu entscheiden: Die Lizenz erlaubt die Weiterverwendung und
Wiederveröffentlichung, auch geändert, mit Quellenvermerk.

Was das für dieses Repository heißt:

- `belege/wetter.json` steht unter **CC BY 4.0**, nicht unter CC0 (Ausnahme zur Lizenz der übrigen Daten, siehe README). Die Datei trägt
  Quelle, Lizenz, Vermerk und Änderungshinweis im eigenen Kopf.
- **Quellenvermerk** nach den Vorgaben des DWD (<https://www.dwd.de/DE/service/rechtliche_hinweise/vorlagen_quellenangabe.html>):
  „Quelle: Deutscher Wetterdienst“. Er steht unmittelbar an der verwendeten Information; bei Änderungen („Datenbasis: Deutscher
  Wetterdienst, …“) und bei weitergehender Bearbeitung mindestens in einem zentralen Quellenverzeichnis oder im Impressum.
  Auswertungen, die Wetterdaten verwenden, nennen den DWD deshalb ebenfalls.
- Der DWD-Server muss nicht mehr abgefragt werden: Die Tabelle liegt im Repository, der Build lädt nichts herunter.

## Inhalt von `belege/wetter.json`

Je Kalendertag (Ortszeit) von 2022-03-01 bis 2026-09-01 (1 646 Tage; die nutzbaren Messungen liegen zwischen 2022-03-31 und 2026-08-01):

| Feld | Inhalt |
|---|---|
| `st` | Station des Niederschlags |
| `mm` | Niederschlag des Tages (Summe der Ortszeit-Stunden), mm |
| `std` | Niederschlag je Ortszeit-Stunde 0 bis 23, mm; `null` = fehlt; nur an Tagen mit mindestens 0,1 mm (854 Tage) |
| `tmk`, `tnk`, `txk`, `tgk` | Tagesmittel, -minimum, -maximum der Temperatur, Minimum in 5 cm Höhe (Bodenfrost), °C |
| `fx`, `fm` | Windspitze und mittlere Windgeschwindigkeit, m/s |
| `shk` | Schneehöhe, cm |

Temperatur, Wind und Schnee sind die Tageswerte der DWD-Station Düsseldorf (11,7 km von Neuss, die nächste mit diesen Werten). Der
DWD-Tageswert des Niederschlags (`RSK`) gilt nicht für den Kalendertag (06 bis 06 Uhr UTC); der Niederschlag des Tages ist deshalb aus den
Stundenwerten gebildet.

**Station je Messstelle.** Seit Oktober 2026 rechnet `dsd2csv.py` den Regen einer Datei nicht mehr mit der Tabelle für Neuss, sondern mit der
Station, die der geschätzten Lage des Standortordners am nächsten liegt ([standorte.md](standorte.md), `belege/standorte.json`). Dazu enthält
`belege/wetter.json` unter `reihen` den Niederschlag jeder Station einzeln (Tage mit mindestens 22 gültigen Stunden, Felder `mm` und `std` wie
unten, dazu Name und Lage). Je Tag gilt die nächste Station, die für den Tag Werte hat; vor August 2024, als es in Neuss noch keine Stationen
gab, und bei Lücken ist das der Rückfall auf Düsseldorf, Dormagen-Zons oder eine weiter entfernte Station. Die Station steht in der
Auswertung unter `rauschen.regen.wetterstation` (nächste Station und die beiden nächsten danach). Ob eine Stunde trocken ist, entscheiden
seit Dezember 2026 die drei nächsten Stationen mit Wert zusammen (Abschnitt „Regen am Standort“). Das Ergebnis: Von 99 Dateien mit Regenblock
sind 65 belegt (vorher mit der Stadtmitte als Bezug 64). Einen Vorteil gegenüber der Stadtmitte belegt das nicht; die Stationen in Neuss liegen
höchstens 8 km auseinander, der Regen fällt nicht überall gleich, die Entscheidung folgt aber der Lage.

**Station je Tag (Tabelle `tage`, Bezugsort Neuss).** Für den Niederschlag nimmt `wetter.py` je Tag die nächstgelegene Station (Abstand zur Stadtmitte Neuss; die
Messstellen haben im Datenbestand keine Koordinaten), die für den Tag mindestens 22 gültige Stunden hat. Seit August 2024 gibt es in Neuss
sieben Stationen (Kennungen 19833 bis 19839); vorher und bei Lücken dienen Düsseldorf (01078, 11,7 km) und Dormagen-Zons (01024, 15,0 km)
als Rückfall. Berücksichtigt werden nur Stationen mit „Abgabe: Frei“ im Umkreis von 25 km (Grevenbroich und Korschenbroich stehen in
der Stationsliste, haben aber keine frei abgegebenen Stundenwerte). In der Tabelle kommen vor: Düsseldorf 889 Tage, Neuss Steinhausstraße
(19839) 720, Neuss Kläranlage Ost (19834) 29, Dormagen-Zons 6, Neuss Mühlenbachstraße (19836) und Neuss Am Blankenwasser (19833) je 1.
Die Station wechselt an 18 Stellen (9-mal zwischen Neusser Stationen, 3-mal von Düsseldorf oder Dormagen auf eine Neusser Station,
2-mal zurück, 4-mal zwischen Düsseldorf und Dormagen); der Wechsel ist im Feld `st` ablesbar und soll auf den Seiten ausgezeichnet werden.
Die Daten des Teils `recent` haben die Qualitätsprüfung des DWD noch nicht abgeschlossen.

**Zeitangabe.** Die DWD-Stundenwerte tragen UTC, der Zeitstempel ist das **Ende** der Stunde. Der Niederschlag der Ortszeit-Stunde
[h, h+1) ist der Wert zum Zeitstempel UTC(h) + 1 Stunde. Das ist an den Daten selbst nachgeprüft (nicht nur der DWD-Beschreibung geglaubt): Der
Anteil langsamer Datensätze (bis 0,3 × Tempolimit) je Stunde ist dann am höchsten, wenn man die Regenreihe um genau eine Stunde gegen
die Ortszeit verschiebt (bei 53 von 87 Dateien mit Düsseldorf, bei 18 von 30 mit einer Neusser Station).

## Tageslicht

`tageslicht.py` berechnet Sonnenaufgang, Sonnenuntergang, bürgerliche Dämmerung und Tageslänge für Neuss nach den NOAA-Formeln, ohne
Daten von außen (Genauigkeit einige Minuten). Gebraucht wird es, um tageszeitabhängige von tageslichtabhängigen Effekten zu trennen: Im
Frühling und Herbst verschiebt sich Sonnenauf- und -untergang innerhalb einer dreimonatigen Messung um Stunden (Tageslänge im Oktober
etwa zwei Stunden kürzer pro Monat).

## Befund: Regen stört das Radar

Die Messungen enthalten bei Regen sehr viele langsame Datensätze, die nicht von Fahrzeugen stammen (ohne Abzug gemessen). Verhältnis der Datensätze je Stunde
in Regenstunden zur selben Tageszeit bei Trockenheit (Mittel über alle Dateien, Düsseldorf; Referenz: Stunde und die drei davor unter 0,1 mm;
87 Dateien, 190 699 Stunden, davon 21 001 mit mindestens 0,1 mm):

| Regen je Stunde | bis 6 km/h | 7–9 | 10–12 | 13–17 | 18–25 | 26–40 | ab 41 km/h |
|---|---|---|---|---|---|---|---|
| 0,1–0,5 mm | 6,3 | 3,6 | 1,7 | 1,03 | 0,92 | 0,99 | 0,98 |
| 0,5–1 mm | 11,9 | 6,3 | 2,6 | 1,15 | 0,90 | 0,99 | 0,97 |
| 1–2 mm | 20,5 | 9,0 | 3,2 | 1,28 | 0,91 | 0,99 | 0,92 |
| 2–5 mm | 26,4 | 11,0 | 3,9 | 1,28 | 0,84 | 0,96 | 0,87 |
| ab 5 mm | 17,7 | 8,2 | 3,2 | 1,18 | 0,82 | 0,91 | 0,90 |

- Das Störsignal reicht bis etwa 12 bis 17 km/h und wächst mit der Regenmenge; bei sehr starkem Regen sinkt es wieder (vermutlich
  Sättigung). Es beginnt in der Stunde vor dem Regen (2,7-fach bei Datensätzen bis 12 km/h) und ist in der Regenstunde am höchsten (6-fach). Nach
  Regenende fällt es innerhalb von ein bis zwei Stunden fast auf den Normalwert (1,7-fach, dann 1,2-fach).
- Mit der näheren Station werden die Verhältnisse steiler: Auf denselben 32 Dateien ab September 2024 sind es bei 1–5 mm und 7–9 km/h
  14- bis 17-fach mit den Neusser Stationen gegen 10- bis 11-fach mit Düsseldorf.
- Bei den Fahrzeugen ab halbem Tempolimit ändert sich das Tempo bei Regen nicht (+0,0 km/h bei Regentagen, −0,03 km/h bei Regenstunden); das
  scheinbar langsamere Fahren (Tag −1,1 km/h, Regenstunde −3,1 km/h, bei Dateien mit abgezogenem Rauschboden −2,0 bzw. −4,6 km/h) ist das
  Störsignal. Der frühere Rauschboden-Abzug kannte keinen Regen und fing das nicht auf: Der abgezogene Rauschboden war bei Regen im Median
  2,8-fach (Regentag) bzw. 6,4-fach (Regenstunde) so hoch, in 38 von 39 bis 40 Dateien. Das ist jetzt berücksichtigt (nächster Abschnitt).
- Ab 18 km/h sinken die Zahlen bei stärkerem Regen um 10 bis 25 %. Möglicherweise verdecken die Stördatensätze Fahrzeuge, weil jeder Datensatz
  das Gerät für einige Sekunden sperrt: In 100 von 106 Dateien kommt kein Abstand unter 2 bis 8 s zwischen zwei Datensätzen vor (bei
  80 Dateien 5 s, passend zu `ar_timeout = 05` bzw. `dead_time` in der Gerätekonfiguration). Ob die Stördatensätze Fahrzeuge so verdecken,
  ist nicht geprüft; es kann auch ein echter Rückgang sein. Die Verkehrsmenge in Regenstunden ist deshalb nicht verlässlich.

## Regenmodell im Rauschboden

`rauschen.py` schätzt mit diesen Wetterdaten für jede Regenklasse einen Regenanteil und rechnet ihn heraus; Verfahren, Schwellen und Grenzen
in [rauschen.md](rauschen.md). Ergebnis auf den 109 Dateien (99 geprüft): Regenanteil **belegt bei 64**, bei 51 davon als einziger Abzug
(kein trockener Rauschboden belegt). Der trockene Rauschboden ist nur noch bei 14 Dateien belegt (vorher 41; der Rest war zu großen Teilen Regen). Abgezogen
wird im Median 4,2 % der Fahrzeuge je Datei (Quartile 1,1 und 10,0 %), am meisten bei `02_2024_Bauerbahn` (40 %: 344 Regenstunden mit im
Mittel 55 Stördatensätzen bis 8 km/h bei Tempo 20 und wenig Verkehr), `53_Feldstraße` (29 %) und `54-2023_Holunderweg` (21 %).

Kontrolle an den Daten (Regenstunden gegen trockene Stunden, gleiche Tagesart, Tageszeit und gleicher Monat): Der Tempo-Unterschied der
bereinigten Fahrzeuge fällt im Median von −3,13 auf −0,24 km/h, bei Regentagen von −1,06 auf −0,29 km/h; bei den Dateien mit belegtem Regenanteil
von −4,5 auf −0,4 km/h (Regenstunden). Das Tempo der Fahrzeuge ab halbem Limit wird nicht verändert (−0,01 km/h), die Menge ab halbem Limit auch
nicht (0,965). Die Verzerrung bleibt bei den Dateien ohne belegten Regenanteil, bei etwa einem Drittel von ihnen über 1 km/h. Fahrzeuge ohne
nutzbare Uhrzeit sind nicht korrigiert (Gesamtwerte): Ohne Uhrzeit weiß man nicht, ob es regnete.

## Regen am Standort

Seit Dezember 2026 gilt eine Stunde nicht mehr nach einer einzelnen Station als trocken, sondern nach dem Regen am Standort
(`rauschen.klassen_am_standort`, `dsd2csv.regenstationen`). Grundlage sind zwei Prüfungen an den Daten.

**Wie ähnlich ist der Regen an zwei Stationen?** Stundenwerte aller Stationen in `reihen`, je Paar ausgewertet und nach Abstand gemittelt
(`tools/regen_stationen.py`; die sieben Neusser Stationen ab August 2024, die übrigen ab 2022):

| Abstand | Korrelation der Stundenmengen | nass an der einen → nass an der anderen | ab 0,5 mm an der einen, obwohl die andere nach der früheren Regel trocken war |
| --- | --- | --- | --- |
| bis 4 km | 0,87 | 84 % | 0,03 % der Stunden |
| 4–8 km | 0,75–0,80 | 78–80 % | 0,06–0,09 % |
| 8–12 km | 0,74 | 77 % | 0,11 % |
| 12–20 km | 0,62 | 71 % | 0,17 % |
| 20–40 km | 0,44 | 68 % | 0,24 % |

Um zu prüfen, welche Regel einen Standort gut trifft, dient jede Neusser Station als Ersatz für einen Standort, und die übrigen Stationen sagen
ihren Regen vorher. Vor August 2024 gab es in Neuss keine Station; dafür stehen die Stationen außerhalb (die nächste im Median 10,8 km weit).

| Regel | ab August 2024: behalten / verpasst ab 0,1 mm / ab 0,5 mm | vor August 2024: behalten / verpasst ab 0,1 mm / ab 0,5 mm |
| --- | --- | --- |
| nächste Station, diese Stunde, drei davor, eine danach (frühere Regel) | 77,2 % / 0,90 % / 0,033 % | 80,2 % / 1,42 % / 0,101 % |
| **drei nächste Stationen, diese Stunde, eine davor, eine danach** (jetzige Regel) | 77,8 % / 0,64 % / 0,015 % | 78,7 % / 0,94 % / 0,036 % |

Die drei nächsten Stationen zusammen gleichen eine ferne Station aus: Vor August 2024 verpasst die jetzige Regel stärkeren Regen etwa so selten
wie die frühere mit einer Station in Neuss. Ein längerer Vorlauf (drei Stunden) bringt weniger als eine weitere Station.

**Zeigt das Gerät selbst, wann es regnet?** Regen erzeugt Datensätze bei 0 bis 6 km/h (oben). Geräte, die ab 3 bis 5 km/h aufzeichnen, sehen
sie, Geräte ab 7 km/h zum Teil, Geräte ab 9 oder 10 km/h kaum. Eine Stunde zählt als Regen am Gerät (`rauschen.radarregen`), wenn sie mehr
langsame Datensätze hat (bis 6 km/h bzw. 7 bis 12 km/h), als in trockenen Stunden derselben Zelle (Tagtyp, Stunde) mit 99,9 % Wahrscheinlichkeit
vorkommen (Poisson, mindestens 3). Die Erfassungsgrenze ist die kleinste gemessene Geschwindigkeit. `tools/regen_phantome.py` prüft das an allen
Dateien (Stunden mit mindestens 0,5 mm an einer Station bis 5 km; „sicher trocken“: alle Stationen bis 12 km in den drei Stunden davor und
danach unter 0,1 mm):

| Erfassung ab | Dateien | Regenstunden ab 0,5 mm gemeldet | sicher trockene Stunden gemeldet |
| --- | --- | --- | --- |
| 3–5 km/h | 22 | 96 % | 2,5 % |
| 7 km/h | 17 | 56 % | 1,5 % |
| 9–10 km/h | 69 | 15 % | 0,8 % |

Bei 9 bis 10 km/h sind die gemeldeten Stunden eher langsamer Verkehr als Regen; dort entscheidet allein die Station.

**Die Regel.** Trocken (Klasse 0) ist eine Stunde, wenn die drei nächsten Stationen mit Wert in ihr, der Stunde davor und der danach unter
0,1 mm haben und das Gerät (bei Erfassung ab höchstens 7 km/h) in diesen drei Stunden keinen Regen zeigt. Die Regenklasse 1 bis 3 folgt der
nächsten Station. Eine Stunde ohne Wert bekommt keine Klasse. Ob die behaltenen Stunden sauber sind, zeigt die Zahl der Fahrzeuge ab 18 km/h
gegen sicher trockene Stunden derselben Zelle (`tools/regen_phantome.py`):

| Erfassung ab | frühere Regel behält | jetzige Regel behält | nur die frühere behält | nur die jetzige behält |
| --- | --- | --- | --- | --- |
| 3–5 km/h | 30 386 h, Fahrzeuge ×0,998 | 27 941 h, ×1,000 | 3 649 h, ×0,987 | 1 204 h, ×0,989 |
| 7 km/h | 24 690 h, ×0,991 | 23 688 h, ×1,000 | 2 231 h, ×0,894 | 1 229 h, ×0,976 |
| 9–10 km/h | 114 820 h, ×0,997 | 112 640 h, ×1,000 | 7 762 h, ×0,964 | 5 582 h, ×1,004 |

Die jetzige Regel behält 2 bis 8 % weniger Stunden; in den behaltenen fehlen keine Fahrzeuge mehr. Die Stunden, die nur die frühere Regel
behielt, haben bis zu 11 % zu wenig Fahrzeuge (gestört, ohne dass die nächste Station Regen meldete).

**Regentage und trockene Tage.** Für die Auswahl unter „Eigene Auswahl“ der eigenen Auswertungen ist ein Regentag ein Tag mit mindestens 2 mm an der
nächsten Station mit Tageswert, ein trockener Tag einer mit weniger als 0,1 mm (`dsd2csv.tagesregen`). Gezählt werden auch dort nur die Zeiten
ohne Regen. Tempo und Einhaltung unterscheiden sich zwischen Regentagen und trockenen Tagen kaum (`tools/regentage_vergleich.py`, 95 eigene
Auswertungen mit mindestens 8 Regentagen, angeglichen an Tagtyp und Stunde: V85 in 72 gleich, sonst ±1 km/h; Einhaltung bei 80 % der
Auswertungen zwischen −1,8 und +1,9 Prozentpunkten; Fahrzeuge je Stunde im Median −1,3 %). Zwei zufällige Gruppen trockener Tage unterscheiden
sich etwa ebenso (V85 in 80 % gleich, Einhaltung −1,4 bis +1,4). Die Zahl der Regentage ist klein (im Median 23 je Auswertung); die Auswahl
nennt sie.

**Wirkung auf die Kennzahlen der eigenen Auswertungen** (Vorschau vom 13.12.2026 gegen den Stand davor, 108 Auswertungen, ganztags): V85 in 94
gleich, sonst ±1 km/h; Einhaltung im Median unverändert (80 % zwischen −0,8 und +0,6 Prozentpunkten); gezählte Fahrzeuge im Median −25 %,
weil etwa ein Viertel der Stunden wegfällt, Fahrzeuge je Stunde +0,3 %. Größer ist der Unterschied nachts (V85 bei 9 Auswertungen ±2 bis 3 km/h,
Einhaltung bis −28 Prozentpunkte): Dort war der Regenanteil nicht überall belegt und herausgerechnet, und die Regenphantome zählten als langsame
Fahrzeuge (Schluchenhausstraße: nachts in den weggelassenen Stunden 74 % der Datensätze bis 12 km/h, in den übrigen 10 %).

**10-Minuten-Fenster.** Die eigenen Auswertungen schneiden den Regen seit Dezember 2026 in 10-Minuten-Schritten heraus statt in ganzen
Stunden (`rauschen.fenster_ohne_regen`). Grundlage sind die 10-Minuten-Werte des DWD für dieselben Stationen (`belege/regen10.json`,
`dsd2csv.regenfenster`). Ein Fenster gilt als ohne Regen, wenn die drei nächsten Stationen mit Wert in ihm, dem Fenster davor und dem danach
0 mm melden und das Gerät in zwei Fenstern davor und danach keine Regenphantome zeigt (wie oben, aber je 10 Minuten; Erwartung je Zelle aus
den Fenstern ohne Regen an den Stationen). Geräte mit Erfassung ab 7 km/h sehen den Regen je Fenster nur zum Teil; bei ihnen gilt zusätzlich
das Radar je Stunde (die Stunde, die davor und die danach). Fehlen 10-Minuten-Werte, gilt die Stunde nach der Stundenregel ganz oder gar
nicht. Eine Stunde zählt mit ihrem Teil ohne Regen; „Fahrzeuge je Stunde“ teilt durch diese Teilstunden.

Prüfung wie oben an allen Dateien (`tools/regen_phantome.py`, Teil 3; Fahrzeuge in der behaltenen Zeit gegen sicher trockene Stunden
derselben Zelle):

| Erfassung ab | Stundenregel behält | Fensterregel behält | Fensterregel ohne Radar je Stunde |
| --- | --- | --- | --- |
| 3–5 km/h | 27 941 h, Fahrzeuge ×1,000 | 32 044 h, ×0,999 | 32 044 h, ×0,999 |
| 7 km/h | 23 688 h, ×1,000 | 25 576 h, ×1,000 | 26 985 h, ×0,990 |
| 9–10 km/h | 112 640 h, ×1,000 | 127 973 h, ×0,999 | 127 973 h, ×0,999 |

Am meisten gewinnen die Regentage, an denen die Stundenregel mehr als die Hälfte der Zeit wegließ:

| Erfassung ab | Regentage: Stundenregel / Fensterregel | übrige Tage mit Regen | trockene Tage |
| --- | --- | --- | --- |
| 3–5 km/h | 39,8 % / 55,8 % | 62,5 % / 77,1 % | 91,4 % / 95,5 % |
| 7 km/h | 42,2 % / 54,5 % | 68,5 % / 78,9 % | 93,7 % / 93,3 % |
| 9–10 km/h | 43,4 % / 62,8 % | 69,6 % / 85,1 % | 95,1 % / 97,6 % |

**Wirkung der Fenster auf die Kennzahlen** (Vorschau vom 13.12.2026 gegen die Stundenregel, 108 eigene Auswertungen, ganztags): gezählte
Fahrzeuge im Median +12 %; V85 in 96 gleich, sonst ±1 km/h; Einhaltung im Median −0,06 Prozentpunkte (80 % zwischen −0,4 und +0,2);
Fahrzeuge je Stunde im Median unverändert (80 % zwischen −2,1 und +1,8 %). In den Tageszeiten ebenso (V85 in 93 bis 96 gleich).

**Wo es gilt.** Ohne Regen (in 10-Minuten-Fenstern) rechnen die Kennzahlen der eigenen Auswertungen (`kennzahlen.csv` mit `bereich` =
`eigen`, die Seiten, auch wo eine eigene Auswertung mit ihrer Auslesung zusammenfällt) und ihre Auswahl „Wetter“ unter „Eigene Auswahl“. Die
städtischen Auswertungen und die Kennzahlen je Auslesung (`bereich` = `auslesung`, `abschnitt`) zählen alle Stunden; die Auswahl „Nur
trockene Stunden“ der Auslesungen nimmt ganze Stunden nach der Regenklasse. Die Stundendateien enthalten alle Stunden mit ihrer
`regenklasse`, die der Auswertungen dazu `minuten_ohne_regen` und `anzahl_ohne_regen` (DATEN.md). Die Regenklassen der Stunden gelten
überall gleich, auch für den Regenanteil im Rauschboden (rauschen.md).

**Grenzen.** Beginn und Ende eines Schauers sind auf 10 Minuten genau, wo 10-Minuten-Werte da sind, sonst auf die Stunde. Die Lage der
Standorte ist geschätzt (standorte.md); bei Stationen in einigen Kilometern Abstand regnet es am Standort nicht immer gleichzeitig, das deckt nur
der Puffer und bei Geräten mit niedriger Erfassungsgrenze das Radar ab.

## Erzeugen

```sh
python3 -I wetter.py --von 2022-03-01 --bis 2026-09-01 --laden ROHDATEN -o belege/wetter.json
python3 -I wetter.py --von 2022-03-01 --bis 2026-09-01 --roh ROHDATEN -o belege/wetter.json    # ohne Download
python3 -I wetter.py --von 2022-03-01 --bis 2026-12-01 --roh ROHDATEN --nur-zehn -o belege/wetter.json  # nur belege/regen10.json
```

Neben `belege/wetter.json` entsteht `belege/regen10.json`: die 10-Minuten-Werte des Niederschlags für die Stationen der Stundenreihen
(`10_minutes/precipitation`, historical und recent), auf Ortszeit-Fenster umgerechnet (Zeitstempel UTC, Ende des Intervalls, wie bei den
Stunden). Gespeichert sind nur Fenster mit Niederschlag und Lücken; alle anderen Fenster im Zeitraum haben 0 mm.

`--laden` lädt die DWD-Dateien (Stationen im Umkreis von 25 km) in den angegebenen Ordner. Die Dateien sind Fremddaten: eigener Ordner,
nur die Produktdatei der Archive wird gelesen, mit `-I` starten. Ist die Zertifikatsprüfung nicht möglich (unter Windows fehlte dem hier
verwendeten Python das Zwischenzertifikat des DWD-Servers), hilft `SSL_CERT_FILE` mit einem CA-Bündel; die Prüfung wird nicht abgeschaltet.

Tests: `test_wetter.py` (Einlesen, Umrechnung auf Ortszeit, Stationsauswahl, Tabelle, Tageslicht).
