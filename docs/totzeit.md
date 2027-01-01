# Gerätesperre (Totzeit): Wie viele Fahrzeuge die Geräte verpassen (Forschungsstand)

> Eigene Berechnung, ohne Gewähr. Keine Kennzahl ist um die Sperre korrigiert. Seit Dezember 2026 schätzt die Seite je Messung, wie viele Fahrzeuge fehlen,
> und weist darauf hin, wo es viele sind ([Sättigung](#sättigung)). Diese Schätzung ersetzt die älteren „etwa 3 %“ aus den Versuchen 2 und 5.
> Die Zahlen der Versuche 1 bis 6 stammen aus den Skripten `tools/totzeit_regen.py`, `tools/totzeit_eichung.py` und `tools/totzeit_doppelt.py` (Stand Oktober 2026, 109 Dateien, Ergebnis
> von `lokal_bauen.py` als Eingabe).

## Sättigung

**Befund:** Nach einer Messung ist ein Gerät meist deutlich länger eingeschränkt als die eingestellte Sperre. Im Median der Messungen fehlen dadurch
schätzungsweise mindestens 15 % der Fahrzeuge der Richtung kommend (10 % der Messungen unter 4 %, 10 % über 26 %, höchstens 30 %), in der verkehrsreichsten Werktagsstunde
21 % (höchstens 37 %). Stand Dezember 2026, 105 von 108 eigenen Auswertungen; bei dreien reichen die Daten nicht.

**Verfahren** (`saettigung.py`): Für jede Messung wird gezählt, wie oft s Sekunden später wieder eine folgt, nicht nur die nächste. Geteilt durch dieselbe Häufigkeit
bei 60 bis 120 s Abstand ergibt das g(s). Bei freiem Verkehr und einem Gerät ohne Blindzeit wäre g(s) etwa 1, in Kolonnen größer. Tatsächlich ist g(s) während der Sperre 0 und
steigt danach oft erst über mehrere Sekunden auf 1. Die Summe dieser Lücke ist die **wirksame Blindzeit T**. Bei c Messungen je Stunde ist das Gerät den Anteil
c · T / 3600 der Zeit blind, und so viele Fahrzeuge fehlen, wenn sie unabhängig davon ankommen.

| Eingestellte Sperre (kleinster Abstand) | Messungen | T im Median | Verhältnis |
| --- | --- | --- | --- |
| 1 bis 2 s | 8 | 4,2 s | 2,1 |
| 5 bis 6 s | 51 | 7,6 s | 1,5 |
| 8 bis 9 s | 9 | 12,0 s | 1,5 |

(nur Geräte, die eine Richtung aufzeichnen)

- **Die Richtungen sperren einander nicht.** Zwischen Fahrzeugen verschiedener Richtung kommen alle Abstände vor, auch 0 bis 2 s. Darum wird je Richtung gerechnet.
- **T hängt nicht von der Verkehrsdichte ab.** Von elf geprüften Messungen, nach Verkehrsdichte geteilt, bleibt T ab 30 Messungen je Stunde bei zehn innerhalb von 2 s
  (Ausnahme: Himmelgeister Straße, kurze Sperre und dichte Gruppen).
  Die Lücke ist also kein Merkmal des Berufsverkehrs. Dass sie vom Gerät kommt, zeigt der Nixhütter Weg: Das Gerät dort sperrt kurz, und schon nach 3 bis 4 s ist g(s) etwa 1.
- **Das erklärt den Faktor aus Versuch 1.** Eine Störung bei Regen kostet dort 1,7-mal (5 s Sperre) und 1,9-mal (1 bis 2 s) so viel Verkehr wie die eingestellte Sperre. Das
  passt zum Verhältnis in der Tabelle.
- Warum die Geräte so langsam wieder aufnehmen, ist nicht belegt. Vielleicht verfolgt das Radar das erste Fahrzeug weiter, solange es im Strahl ist, und übersieht das nächste.

**Probe mit zusätzlicher Sperre:** Auf Messungen mit kurzer Sperre wurde eine feste Sperre gelegt. „Entfernt“ ist der Anteil der dabei gestrichenen Messungen, also ein bekannter Verlust.
Das Ausgangsgerät verpasst aber schon selbst Fahrzeuge, und wie viele, ist nur mit demselben Verfahren geschätzt. „Zusammen“ enthält beides.

| Messung, Sperre | Messungen je Stunde | entfernt (bekannt) | Ausgangsgerät (geschätzt) | zusammen | Schätzung |
| --- | --- | --- | --- | --- | --- |
| Villestraße, 5 s | 25 bis 75 | 3 % | 5 % | 8 % | 7 % |
| | 75 bis 125 | 4 % | 11 % | 14 % | 13 % |
| | 125 bis 250 | 5 % | 20 % | 24 % | 24 % |
| Villestraße, 8 s | 25 bis 75 | 8 % | 6 % | 13 % | 11 % |
| | 75 bis 125 | 12 % | 12 % | 22 % | 22 % |
| | 125 bis 250 | 18 % | 22 % | 36 % | 36 % |
| Nixhütter Weg, 5 s | 25 bis 75 | 3 % | 4 % | 7 % | 7 % |
| | 75 bis 125 | 4 % | 6 % | 10 % | 11 % |
| | 125 bis 250 | 15 % | 15 % | 28 % | 23 % |
| Nixhütter Weg, 8 s | 25 bis 75 | 8 % | 4 % | 13 % | 12 % |
| | 75 bis 125 | 13 % | 7 % | 19 % | 18 % |
| | 125 bis 250 | 33 % | 19 % | 45 % | 39 % |

Die Probe zeigt, dass das Verfahren einen zusätzlichen Verlust etwa richtig mitnimmt. Ob der Verlust der Ausgangsgeräte stimmt, zeigt sie nicht. Dafür bräuchte es eine unabhängige Zählung.

**Probe auf echtem Verkehr mit Kolonnen** (`tools/totzeit_sdr.py`): An der Kaarster Straße hat die Stadt vom 26.09. bis 09.10.2023 mit einem Gerät eines anderen Typs gemessen (SDR Traffic+,
ein Seitenradar ohne Anzeige). Seine Rohdatei enthält jedes Fahrzeug mit Sekunde und Tempo, in Richtung Viersener Straße 67.211 (V85 61 km/h, wie im Bericht der Verwaltung). Sie liegt nicht im Repository.
Auf diesen Verkehr wurden Displays mit verschiedenen Sperren simuliert, die nach der Sperre erst allmählich wieder alle Fahrzeuge aufnehmen. Hier ist bekannt, was fehlt:

| Fahrzeuge je Stunde | Sperre 2 s, Anstieg 3 s | 5 s, ohne Anstieg | 5 s, Anstieg 4 s | 5 s, Anstieg 8 s | 8 s, Anstieg 4 s |
| --- | --- | --- | --- | --- | --- |
| 25 bis 75 | 13 % (geschätzt 3) | 15 % (5) | 18 % (6) | 20 % (7) | 21 % (9) |
| 75 bis 150 | 15 % (6) | 19 % (11) | 24 % (13) | 28 % (14) | 30 % (18) |
| 150 bis 300 | 21 % (11) | 29 % (20) | 37 % (21) | 42 % (23) | 44 % (29) |
| 300 bis 450 | 27 % (18) | 36 % (30) | 46 % (31) | 51 % (32) | 55 % (40) |
| 450 bis 700 | 31 % (22) | 41 % (37) | 51 % (37) | 57 % (38) | 60 % (47) |

- **Die Schätzung ist hier immer zu niedrig,** weil Fahrzeuge in Kolonnen kommen: 2 bis 4 s nach einem Fahrzeug folgt dort etwa 1,5-mal so oft das nächste wie bei zufälliger Ankunft. Nahe an Ampeln ist
  das ebenso zu erwarten. Darum steht auf der Seite „mindestens“. Geprüft ist das nur an dieser einen Straße. Eine Obergrenze lässt sich daraus nicht ableiten.
- **Die verpassten Fahrzeuge fahren etwas langsamer** als die erfassten derselben Stunde, im Mittel um etwa 2 km/h. Das simulierte Display misst deshalb eine V85, die 0,7 bis 1,3 km/h zu hoch ist, und der
  Anteil bis 50 km/h (wahr 31,7 %) fällt um 3 bis 5 Prozentpunkte zu niedrig aus. Fehlende Fahrzeuge mit dem Tempo der erfassten derselben Stunde hinzuzurechnen, behebt davon nur einen kleinen Teil.

**Vergleich der Zählungen:** Das Seitenradar kam in der Spitze auf über 500 Fahrzeuge je Stunde, das Display an der Kaarster Straße im Januar und Februar 2025 in Richtung Kaarst nie über 223. Nachts
liegen beide nah beieinander. Richtung und Zeit sind verschieden, die genaue Stelle des Seitenradars ist nicht bekannt. Ein Beweis ist das nicht, es passt aber zu einem größeren Verlust als den geschätzten 29 %.

**Der Hinweis auf der Straßenseite** („Viele Fahrzeuge vermutlich nicht erfasst“) steht, wo in der verkehrsreichsten Werktagsstunde gerundet mindestens 25 % fehlen: bei 45 der 105
Messungen, beim Gegenverkehr bei 10 von 34. Die Grenze ist gesetzt, nicht gemessen. Die Schätzung jeder Messung steht unter „Datenqualität, Lage und Downloads“ und in
[`saettigung.csv`](../DATEN.md). Es zählen nur vollständig aufgezeichnete Stunden ohne Regen.

**Was daraus folgt:** Fahrzeugzahlen und Raten (auch „zu schnelle Fahrzeuge pro Stunde“) sind Untergrenzen, und das auf verkehrsreichen Straßen stärker als auf ruhigen. Der Abstand
zwischen beiden ist also größer, als die Zahlen zeigen. Die Werte zur Einhaltung auf dieser Seite gelten für den Anteil ohne Toleranz
(Stand Dezember 2026), nicht für die qualifizierte Einhaltung der Webseite. Zur Wirkung auf V85 und Einhaltung siehe die Probe auf echtem Verkehr und Versuch 3.
Zählt man in jeder trockenen Stunde die fehlenden Fahrzeuge mit dem Tempo der erfassten hinzu, ändert sich die V85 je Messung um höchstens 0,3 km/h und die Einhaltung um höchstens
1,2 Prozentpunkte (Median +0,1; 105 Messungen, Dezember 2026). Dass die fehlenden etwas langsamer fahren, erfasst diese Rechnung nicht. Keine Messung wird deshalb ausgeschlossen, keine Zahl hochgerechnet.

**Grenzen:** Fahren die Fahrzeuge in Kolonnen, fehlen mehr als geschätzt. Störungen und Fahrzeuge, die nur kurz im Strahl
sind, lassen sich nicht trennen. In sehr dichten Stunden ist die Schätzung am unsichersten; die Seite rundet auf 5 %.
Umgekehrt halten Fahrzeuge auf einem Fahrstreifen immer etwas Abstand. Bis zu etwa eine Sekunde der Lücke könnte daher echt sein (bei 160 Messungen je Stunde etwa
4 Prozentpunkte). Auf dem Verkehr der Kaarster Straße wiegen die Kolonnen das mehr als auf.

## Frage

Nach jedem Datensatz nimmt ein Gerät für einige Sekunden keinen neuen auf. In 100 von 106 Dateien kommt kein Abstand unter 2 bis 8 s vor,
bei 68 der geprüften Dateien sind es 5 s (passend zu `ar_timeout`/`dead_time` in der Gerätekonfiguration, [wetter.md](wetter.md)). Fahrzeuge
in dieser Zeit fehlen. Zwei Quellen:

- **Regenphantome** sperren das Gerät ebenfalls. Die echten Fahrzeuge in dieser Zeit fehlen, auch wenn die Phantome später herausgerechnet
  werden ([rauschen.md](rauschen.md)).
- **Dichter Verkehr:** Folgt ein Fahrzeug dem anderen innerhalb der Sperre, wird es nicht gemessen. Bei zufälligen (Poisson-)Ankünften und
  einer festen Sperre τ nach jedem Datensatz fehlt der Anteil m·τ (m: Datensätze je Sekunde), bei 200 Datensätzen je Stunde und 5 s also 28 %.

Wenn ein Teil fehlt und die Fehlenden den Gemessenen ähneln, stünde jeder Datensatz für etwas mehr als ein Fahrzeug, mit einem Faktor, der mit
der Dichte wächst. Im Histogramm wären das gebrochene Zuschläge je Stunde und Geschwindigkeit.

## Versuch 1: Verdecken Regenphantome Fahrzeuge?

Phantome kommen unabhängig vom Verkehr. Der Anteil der Zeit, den sie sperren (Phantome je Regenstunde mal τ), sagt deshalb den Anteil
verdeckter Fahrzeuge voraus, ohne Annahme darüber, wie die Fahrzeuge ankommen. Je Datei und Regenklasse: Fahrzeuge (Datensätze ab der
Verkehrsschwelle) in Regenstunden gegen die trockenen Stunden derselben Zelle (Tagtyp, Stunde); Phantome = langsame Datensätze über der
trockenen Erwartung. 97 Dateien, 290 Paare aus Datei und Regenklasse, 33.171 Regenstunden.

| Sperranteil durch Phantome | Regenstunden | Sperre im Mittel | Rückgang der Fahrzeuge |
| --- | --- | --- | --- |
| unter 0,2 % | 12.570 | 0,02 % | 0,5 % |
| 0,2 bis 1 % | 9.102 | 0,50 % | 1,5 % |
| 1 bis 3 % | 6.785 | 1,77 % | 3,7 % |
| 3 bis 10 % | 4.543 | 5,74 % | 11,7 % |
| über 10 % | 171 | 11,42 % | 30,6 % |

Gerade über alle Paare (gewichtet nach Regenstunden): **Rückgang = 0,4 % + 2,0 × Sperranteil** (95-%-Bereich der Steigung 1,2 bis 2,8,
Bootstrap über Dateien).

- **Der Rückgang des Verkehrs bei Regen ist fast ganz ein Messeffekt.** Wo keine Phantome sperren, fährt bei Regen kaum weniger Verkehr
  (0,5 %; dort sind alle drei Regenklassen gemischt). Der Rückgang wächst mit der Sperrzeit durch die Phantome und erreicht bei den stärksten Dateien 30 %.
  Damit ist der vermutete Mechanismus aus [wetter.md](wetter.md) (Rückgang um 10 bis 25 % bei starkem Regen) belegt.
- **Aber jede gesperrte Sekunde kostet etwa doppelt so viel Verkehr wie erwartet.** Erwartet war eine Steigung von 1. Geprüft und nicht bestätigt:
  - Langsame Ziele sperren länger (sie bleiben länger im Radarfeld)? Nein, siehe Versuch 4.
  - Echos unter der Erfassungsgrenze (9 bis 10 km/h), die nicht gespeichert werden, sperren mit? Dann müsste die Steigung bei Geräten mit
    niedriger Erfassungsgrenze kleiner sein. Bis 5 km/h: 1,79 (1,17 bis 2,87, 18 Dateien); 6 bis 9 km/h: 2,14 (0,83 bis 3,19, 71 Dateien).
    Kein Unterschied nachweisbar.
  - Offen: Ein nasses Gerät erfasst schlechter, die Sperre verlängert sich bei dichter Folge von Echos (die Phantome kommen in Schüben, siehe
    [rauschen.md](rauschen.md)), oder die Phantome sind mit der verwendeten Schätzung (langsame Datensätze über der trockenen Erwartung)
    untergezählt.
- Nach Gerätesperre getrennt: 1 bis 2 s 1,89 (1,18 bis 3,59), 5 s 1,72 (0,34 bis 2,63); die Geräte mit 8 s haben kaum Phantome.

**Folge:** Die Verkehrsmenge in Regenstunden ist zu niedrig, im Mittel um etwa das Doppelte des Sperranteils (Regenklasse 3: Sperre 3,5 %,
Rückgang 8,3 %). Für Tempo und Einhaltung spielt das kaum eine Rolle, solange die Verpassten so schnell fahren wie die Gemessenen; für Mengen
(Fahrzeuge je Tag) schon. Eine Korrektur wäre möglich (Faktor 1 + 2 × Sperranteil je Regenstunde), ist aber ohne Erklärung des Faktors 2
nicht belastbar.

## Versuch 2: Eichung an Geräten mit kurzer Sperre

18 Dateien haben eine Sperre von 1 oder 2 s (10 davon die stationären Messungen an der Villestraße, dazu Bauerbahn, Nierenhofstraße,
Kruppstraße, Weckhovener Straße, zweimal Berghäuschensweg, Matthiasstraße, Hochstadenstraße). Auf ihre Datensätze wurde eine feste Sperre
von 5 s (und 8 s) gelegt; das ergibt, was ein Gerät mit längerer Sperre verpasst hätte, nach Verkehrsdichte (Datensätze je Stunde, wie das
Gerät mit langer Sperre sie sähe):

| Datensätze je Stunde | verpasst bei 5 s | Poisson bei 5 s | verpasst bei 8 s | Poisson bei 8 s |
| --- | --- | --- | --- | --- |
| bis 25 | 2,0 % | 2,1 % | 3,5 % | 3,4 % |
| 25 bis 50 | 2,1 % | 5,2 % | 4,7 % | 8,4 % |
| 50 bis 100 | 2,5 % | 10,7 % | 6,7 % | 17,2 % |
| 100 bis 150 | 4,3 % | 17,6 % | 11,3 % | 27,6 % |
| 150 bis 200 | 4,3 % | 24,6 % | 16,3 % | 37,6 % |
| 200 bis 300 | 8,2 % | 31,2 % | 32,9 % | 51,6 % |
| über 300 | 20,1 % | 46,3 % | 42,2 % | 67,1 % |

- **Die Poisson-Rechnung überschätzt den Verlust stark.** Bei dünnem Verkehr stimmt sie, ab 50 Datensätzen je Stunde liegt der gemessene
  Verlust bei einem Viertel bis einem Fünftel. Die Fahrzeuge kommen also nicht zufällig: Knapp hinter einem gemessenen Fahrzeug folgen
  seltener weitere, als Poisson erwarten lässt.
  *Überholt (Dezember 2026):* Der größte Teil davon liegt nicht am Verkehr, sondern an den Vergleichsgeräten. Sie übersehen selbst Fahrzeuge in den ersten etwa 4 s, die
  simulierte Sperre nimmt deshalb kaum noch etwas weg. Siehe [Sättigung](#sättigung).
- **Vorbehalt:** Auch die Geräte mit kurzer Sperre sind nicht die Wahrheit. Was sie selbst verpassen (dicht folgende Fahrzeuge, die das Radar
  nicht trennt), fehlt auch hier. Die Zahlen sind deshalb eine **Untergrenze**. Und 10 der 18 Dateien stammen von einer einzigen Straße
  (Villestraße, Landesstraße mit Tempo 50).

## Versuch 3: Fahren die Verpassten anders?

Verpasste gegen behaltene Fahrzeuge derselben Stunde (simulierte Sperre, 18 Dateien):

- Bei 5 s Sperre sind die Verpassten im Median 1,0 km/h langsamer (Spanne der Dateien −5,6 bis +17,0 km/h), bei 8 s 1,2 km/h. Dicht
  folgende Fahrzeuge fahren etwas langsamer, wohl weil dichter Verkehr langsamer ist.
- Folge für die Kennzahlen eines Geräts mit 5 s Sperre gegenüber dem mit kurzer: Mittel im Median +0,3 km/h, Einhaltung −0,7 Prozentpunkte
  (höchstens 1,5), V85 in 4 von 18 Dateien um 1 km/h höher. Bei 8 s: +0,7 km/h, −1,2 Prozentpunkte (höchstens 2,8), V85 in 6 von 18 um 1 höher.
- Die Sperre verschiebt die Kennzahlen also leicht in Richtung „schneller“. Der Effekt ist klein und reicht für keine andere Einstufung der
  Verwaltung, außer an der Grenze einer Stufe.

## Versuch 4: Sperrt das Gerät nach langsamen Zielen länger?

Je Datensatz: Anteil kurzer Abstände (unter τ + 5 s) danach gegen davor. Danach wirkt die Sperre dieses Datensatzes, davor die des Vorgängers
bei gleicher Verkehrslage. Bei fester Sperre ist das Verhältnis R von der Geschwindigkeit unabhängig.

| Geschwindigkeit des Datensatzes | 0–10 | 10–20 | 20–30 | 30–40 | 40–60 | ab 60 km/h |
| --- | --- | --- | --- | --- | --- | --- |
| R, Geräte mit 5 s Sperre (Median über Dateien) | 1,11 | 1,07 | 0,87 | 0,97 | 1,25 | 2,30 |
| R, Geräte mit 1 bis 2 s Sperre | 1,13 | 1,09 | 1,21 | 0,94 | 0,93 | 1,77 |

- Nach langsamen Datensätzen folgen nicht seltener kurze Abstände: **keine längere Sperre nach langsamen Zielen.** Damit erklärt das den
  Faktor 2 aus Versuch 1 nicht.
- Nach schnellen Datensätzen (ab 60 km/h) folgen **mehr als doppelt so oft** kurze Abstände wie davor. Das führte zu Versuch 6.

## Versuch 5: Wie viel fehlt insgesamt?

Die Eichkurve aus Versuch 2 auf die 68 Dateien mit 5 s Sperre angewandt (je Stunde nach Dichte): Faktor im Median **1,027**, 90 % der Dateien
unter 1,041, höchstens 1,042. Nach Poisson wären es im Median 1,105, höchstens 1,247. Die Geräte verpassen also im Median etwa 3 % der Fahrzeuge
durch die Sperre (Untergrenze, siehe Vorbehalt in Versuch 2), nicht 10 %. Regenstunden kommen hinzu (Versuch 1).

## Versuch 6: Doppelmessungen?

- **Schnelle Fahrzeuge:** Der Datensatz nach einem schnellen (ab 60 km/h) hat binnen 10 s nicht dieselbe, sondern eine deutlich kleinere
  Geschwindigkeit (Median −36 km/h; fast gleich schnell nur 2,9 % gegen 7,4 % bei unabhängigen Paaren). Keine Doppelmessung desselben
  Fahrzeugs. Ein schneller Wert mit einem um mindestens 15 km/h langsameren Nachfolger binnen 10 s kommt bei 4,3 % der schnellen Datensätze
  vor, gespiegelt (langsamerer Vorgänger) bei 2,1 %. Der Überschuss von **2,2 %** (Median je Datei 1,3 %, höchstens 7,1 % am Berghäuschensweg)
  könnte ein Fehlwert sein, den ein normales Fahrzeug auslöst, bevor es nach der Sperre richtig gemessen wird. Das betrifft V99 und die
  Nachtereignisse höchstens am Rand.
- **Langsame Objekte:** Nach Datensätzen unter 30 km/h ist der Nachfolger binnen 5 bis 10 s in 38,6 % der Fälle fast gleich schnell
  (höchstens 2 km/h Unterschied), bei Abständen von 30 bis 120 s nur in 22,3 %. Eine Wiedermessung desselben Objekts nach Ablauf der Sperre
  müsste sich bei genau 5 s häufen. Bei Paaren unter 20 km/h tut sie das nicht: Von den fast gleich schnellen Paaren mit 5 bis 9 s Abstand
  liegen 14 % bei 5 s, von den verschieden schnellen 10 %, sonst sind beide flach über 6 bis 9 s verteilt. Eher Gruppen (Kolonnen, Rad- oder
  Fußgängergruppen) als Doppelmessungen. Bisher also weiterhin kein Hinweis auf Doppelmessungen in nennenswertem Umfang.

## Was daraus folgt (Stand der Versuche 1 bis 6)

**Umgesetzt (Oktober 2026):** Statt zu korrigieren, lassen sich Regenstunden weglassen. Die Auswahl „Wetter: nur trockene Stunden“ in der Auswertung mit allen Filtern
(Straßenseiten, „Mehr Filter“) und die Spalte `regenklasse` der Stundendaten ([DATEN.md](../DATEN.md)) beschränken auf Stunden ohne Regen. Der
Vergleich mit allen Stunden zeigt, wie stark Regen die Zahlen einer Messung bewegt.

**Seit Dezember 2026** zählen die Kennzahlen der eigenen Auswertungen nur noch Stunden ohne Regen am Standort; was „Regen am Standort“ heißt
(drei nächste Stationen, Störungen am Gerät), steht in [wetter.md](wetter.md#regen-am-standort). Unter „Mehr Filter“ der eigenen Auswertungen
heißt die Auswahl jetzt „Alle Tage (ohne Regenstunden)“, „Regentage“, „Trockene Tage“ und zum Vergleich „Alle Stunden, auch mit Regen“. Die Zahlen
unten beziehen sich auf die frühere Regel (nächste Station, drei Stunden davor und eine danach).

Über alle Messungen (`tools/trocken_vergleich.py`; 94 Messungen mit mindestens 200 trockenen und 50 Regenstunden, Regenstunden im Median 17 %
der Stunden): Nur trockene Stunden haben im Median **0,6 % mehr Fahrzeuge je Stunde** als alle Stunden (10 % der Messungen unter −2,4 %,
10 % über +3,8 %, höchstens +10,7 % am Kuhweg). V85 bleibt in 83 von 94 Messungen gleich (je 5-mal ±1 km/h, einmal +2), die Einhaltung im Median
auch (größter Unterschied 2,2 Prozentpunkte). Vorbehalt: Trockene Stunden verteilen sich anders auf Tageszeiten und Jahreszeiten als alle
Stunden; ein Teil der Unterschiede, auch die negativen, kommt daher und nicht vom Regen.

- **Regenstunden:** Die Verkehrsmenge ist dort messbar zu niedrig, abhängig von der Zahl der Phantome. Für Mengen in Regenstunden (Stunden-
  und Tageswerte) wäre eine Korrektur sinnvoll; sie scheitert vorerst am unerklärten Faktor 2. Ein nächster Versuch: die Sperre je
  Regenstunde aus der beobachteten Folge der Datensätze statt aus der Zahl der Phantome schätzen.
- **Allgemeine Sperre:** Nach Versuch 5 klein (im Median etwa 3 %, Untergrenze). Überholt: Die Vergleichsgeräte aus Versuch 2 sind selbst etwa 4 s blind, siehe
  [Sättigung](#sättigung). Für Tempo und Einhaltung kaum wichtig, für Fahrzeuge
  je Tag spürbar, aber dieselbe Verzerrung haben die Zahlen der Verwaltung (gleiche Geräte).
- **Gewichte im Aggregat:** Eine gebrochene Gewichtung je Stunde wäre technisch einfach. Für die allgemeine Sperre ist die Eichung aber zu
  unsicher (Untergrenze, eine Straße dominiert). Deshalb noch keine Korrektur in den Daten.
- **Eine bessere Wahrheit** wären unabhängige Zählungen (Zählstellen, Video) an einem Messort, oder zwei Geräte mit verschiedener Sperre am
  selben Ort zur selben Zeit.

## Nachrechnen

```sh
python3 -I lokal_bauen.py                    # _vorschau/auswertung.json, saettigung.json
python3 -I tools/totzeit_regen.py            # Versuch 1
python3 -I tools/totzeit_eichung.py          # Versuche 2 bis 5
python3 -I tools/totzeit_doppelt.py          # Versuch 6
python3 -I tools/trocken_vergleich.py        # alle gegen nur trockene Stunden (braucht _vorschau/daten von lokal_bauen.py)
```
