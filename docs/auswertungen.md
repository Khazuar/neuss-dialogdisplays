# Auswertungen: Auslesungen, städtische und eigene Auswertungen

> Eigene Auswertung, nicht amtlich. Fehler im Verfahren und in der Auswertung können nicht ausgeschlossen werden (ohne Gewähr). Keine der
> Zuordnungen ist von der Verwaltung bestätigt, solange das nicht ausdrücklich dasteht.

## Wie die Daten entstehen

Das Verfahren der Verwaltung, soweit es uns geschildert wurde:

- **Auslesen:** Eine Mitarbeiterin oder ein Mitarbeiter der Stadt geht regelmäßig zu den Displays und liest sie per Bluetooth aus. Jede
  Auslesung ergibt eine DSD-Datei. Danach löscht das Gerät normalerweise seine Daten. Manchmal misslingt das Löschen; dieselben Fahrzeuge
  stehen dann auch in der nächsten Auslesung (im Gesamtstrom zählen sie einmal, siehe unten).
- **Umhängen:** Unabhängig davon hängt eine beauftragte Firma die Geräte um. Sie bekommt dafür nur einen ungefähren Zeitpunkt; wann genau, ist
  Teil ihrer Personalplanung. Seit August 2026 arbeitet eine neue Firma, die bisher deutlich genauer arbeitet und Fotos sowie die ungefähre
  Uhrzeit des Aufhängens meldet.
- **Auswerten:** Die Verwaltung erstellt aus den Auslesungen in der Software des Herstellers eine Auswertung mit eigenem Beginn und Ende. An
  die Politik gehen daraus einzelne Zahlen (Mitteilungen an die Bezirksausschüsse, [metadaten.md](metadaten.md)).

Eine Datei beschreibt darum nicht immer genau einen Standort:

- **Erst auslesen, dann umhängen:** Meist wurde das Gerät an einem Tag ausgelesen (neue Datei) und erst Tage oder Wochen später umgehängt. Der
  Anfang einer Datei gehört dann noch zum vorigen Standort, das Ende manchmal schon zum nächsten.
- **Zurückgesetzte Uhr:** Einige Geräte haben 2023 nach dem Einschalten mit der Werkszeit 01.01.2020 12:00 weitergezählt. Diese Daten verwirft
  die Auswertung je Auslesung.
- **Defekte Auswertungen:** Mehrere Auswertungen hat die Verwaltung selbst als „defekt“ oder „fehlerhaft“ bezeichnet.

## Drei Ebenen

| Ebene | ID | Bedeutung | Rechnet |
|---|---|---|---|
| **Auslesung** | `a-…` | eine DSD-Datei, ganz ausgewertet, wie geliefert | `dsd2csv.py`, je Datei |
| **Städtische Auswertung** | `s-…` | Standort und Zeitraum, wie die Verwaltung sie angibt | `einsaetze.py`, aus dem Gesamtstrom |
| **Eigene Auswertung** | `e-…` | der Zeitraum, in dem das Gerät nach unserer Zuordnung tatsächlich an einem Standort gemessen hat | `einsaetze.py`, aus dem Gesamtstrom |

Die IDs folgen der Auslesung, auf der die Auswertung beruht: `a-116-martinstrasse-dsd16734-tempo30-8`, `s-116-…` und `e-116-…` gehören
zusammen. Hat eine Auslesung mehrere städtische Auswertungen, heißen die weiteren `s-…-2`, `s-…-3`.

Die **Hauptauswertung folgt den eigenen Auswertungen** (oben auf den Detailseiten, auf Karte und Startseite, erste Ansicht der großen Tabellen). Die städtischen
Auswertungen sind die Sicht der Verwaltung; mit ihnen vergleichen wir die Mitteilungen. Die Auslesungen sind die Rohsicht je Datei.

Weitere Begriffe:

| Begriff | Bedeutung |
|---|---|
| **Standort** | physischer Ort (dieselbe Straße, ungefähr derselbe Streckenabschnitt; eine Detailseite) |
| **Gesamtstrom** | alle Fahrzeuge eines Geräts aus allen Auslesungen, in Ortszeit, ohne Doppelte |
| **Bewegung** | Unterbrechung mit minutengenauem Beginn und Ende, nach der sich der Verkehr ändert (Umhängen, Inbetriebnahme) |
| **Aufenthalt** | Zeitraum zwischen zwei Bewegungen: Das Gerät hing an einem Ort |
| **Bruch** | jede andere dauerhafte Änderung des Verkehrs (Tagesauflösung, [abschnitte.md](abschnitte.md)) |
| **Teil** | Stück eines Aufenthalts zwischen zwei Brüchen (oder Dateigrenzen) |

## Städtische Auswertungen

Eine städtische Auswertung ist ein Standort mit dem Zeitraum, den die Verwaltung dafür angibt. Woher der Zeitraum kommt (`zeitraum_quelle`
in `auswertungen-stadt.csv`):

1. **`mitteilung`:** aus einer Mitteilung der Verwaltung im Ratsinformationssystem ([metadaten.md](metadaten.md)).
2. **`pdf`:** nennt die Mitteilung keinen Zeitraum, aus der Auswertung der Verwaltung (PDF der Herstellersoftware). Diese Zeiträume trägt
   `belege/auswertungen-pdf.json` von Hand ein, mit dem Vermerk „von der Verwaltung so angegeben“; die PDFs selbst veröffentlichen wir nicht.
3. **`nicht_angegeben`:** gibt es eine Mitteilung, aber weder dort noch im PDF einen Zeitraum, gilt die ganze Auslesung.

Eine Auslesung ohne Mitteilung und ohne Eintrag in `belege/auswertungen-pdf.json` hat keine städtische Auswertung.

**Rechnung:** Wie die eigenen Auswertungen aus den Stunden des Gesamtstroms (Rauschboden und Regenanteil je Abschnitt, Kennzahlen, Gefährdung,
Lärm; keine Verhaltensgruppen, kein Einschwingen). Das Zeitfenster ist der angegebene Zeitraum (ganze Tage in Ortszeit), begrenzt auf die
Daten der Auslesungen, zu denen die Angabe gehört. Nennt dieselbe Angabe einer Mitteilung mehrere Auslesungen desselben Geräts, ist es eine
Auswertung über alle. Innerhalb des Fensters wird an den Grenzen des Gesamtstroms (Bewegungen, Brüche, Dateigrenzen) in Abschnitte geteilt.

**Abgleich mit den eigenen Auswertungen:** Je Abschnitt steht, zu welcher eigenen Auswertung seine Daten gehören (`abschnitte` in
`auswertungen-stadt.csv`). `fahrzeuge_ohne_eigene_auswertung_dieses_standorts` zählt die Fahrzeuge im Zeitraum, die nach unserer Zuordnung
zu einem anderen Standort oder zu keinem gehören; `fahrzeuge_der_eigenen_auswertung_ausserhalb` die Fahrzeuge der eigenen Auswertung derselben
Auslesung, die außerhalb des Zeitraums liegen. Beides sind Näherungen (nach Stunden gezählt, vor Abzug des Rauschbodens). Bewegungen des
Geräts im Zeitraum stehen in `bewegungen_im_zeitraum`.

**Ortszeit:** Die Software der Verwaltung rechnet in Gerätezeit, ohne Sommerzeit. Wir rechnen in Ortszeit; im Sommer liegen die Grenzen
darum eine Stunde verschoben.

**Zeitraum über mehrere Auslesungen:** Die Software des Herstellers nimmt offenbar je Auswertung eine Datei. Ein Zeitraum über mehrere Dateien
ist darum nicht zu erwarten. Stand Dezember 2026 nennen zwölf Angaben einen Zeitraum, der über die Daten ihrer Datei hinausreicht. In zehn
Fällen liegen in diesem Überhang keine Daten des Geräts; bei der Thywissenstraße nur Daten mit unbrauchbarer Uhr.
Ein Fall reicht über zwei Dateien: Villestraße, FR Norf (Mitteilung vom 14.11.2024, verdeckte Messung) nennt 11.01. bis 24.07.2024; das
umfasst `Ville Norf_4.dsd` (11.01. bis 19.03.2024) und `Ville Norf 30.dsd` (ab 27.03.2024). Die städtische Auswertung umfasst beide.

## Ablauf

1. **Je Auslesung** (`dsd2csv.py`): Parsen, Uhr, Brüche, Kennzahlen der ganzen Datei ([abschnitte.md](abschnitte.md)).
2. **Gesamtstrom und Bewegungen** (`bewegungen.py`, `uhr_rekonstruktion.py`):
   1. Gesamtstrom aus den Uhr-Segmenten mit gültiger Uhr;
   2. erster Durchgang der Bewegungserkennung;
   3. Rekonstruktion der zurückgesetzten Uhren mit den Montagetagen des ersten Durchgangs als Anker;
   4. zweiter Durchgang mit den rekonstruierten Daten;
   5. Aufenthalte, je Aufenthalt die Bruchsuche wie je Auslesung ([abschnitte.md](abschnitte.md)).

   Das Ergebnis liegt im Zwischenspeicher (Ebene „bewegungen“); ein Lauf ohne ihn dauert einige Minuten.
3. **Zuordnung** (`einsaetze.py`): Teile den Standorten der Auslesungen zuordnen, eigene Auswertungen bilden, Brüche erklären; städtische
   Auswertungen aus den Angaben der Verwaltung bilden.
4. **Je Auswertung** (`einsaetze.py`, Durchgang C): Je Abschnitt Rauschboden und Regenanteil (Wetterstation des Standorts), Kennzahlen,
   Gefährdung, Lärm, Nächte, Zellen der Auswahl und (nur eigene Auswertungen) Verhaltensgruppen. Grundlage sind die Stunden des Gesamtstroms
   (Stunde × km/h, vor jedem Abzug). Für die Richtung gehend dasselbe ohne Verhaltensgruppen, getrennt von der Richtung kommend.
5. `stadtgruppen.py` bildet Standort- und Stadtgruppen aus den Gruppen der eigenen Auswertungen; `daten_bauen.py` schreibt
   `auswertungen-eigen.csv`, `auswertungen-stadt.csv`, `brueche.csv`, `bewegungen.csv` und die Stundendaten.

## Gesamtstrom

- **Gültige Uhr:** Uhr-Segmente mit gültiger Uhr (`dsd2csv.bewerte_segmente`) gehen ein, wenn sie mindestens 200 Fahrzeuge haben und ihre
  Zeiten zwischen 2019 und dem Tag der Rechnung liegen. Kleinere „gültige“ Segmente sind fast immer Uhr-Müll, etwa die Thywissenstraße 2022.
- **Zurückgesetzte Uhr:** Diese Segmente gehen nur ein, wenn die Rekonstruktion ihre Lage „belegt“ oder „wahrscheinlich“ macht.
- **Doppelte Fahrzeuge** (gleiche Zeit und Geschwindigkeit aus zwei Dateien) zählen einmal. So entsteht etwa, wenn das Löschen nach dem
  Auslesen misslang. Ein Beispiel sind die Dateien `_7.dsd` der Rosellener Schulstraße und der Lanzerather Dorfstraße: Sie sind byteweise gleich.

### Zwei Spuren: beide Richtungen

Der Gesamtstrom hat zwei Spuren, wenn das Gerät auch den Gegenverkehr aufgezeichnet hat ([dsd-format.md](dsd-format.md), „Richtung kommend und
Richtung gehend“). Die **Richtung kommend** (Fahrzeuge auf die Anzeige zu) ist die Hauptspur: Auf ihr werden Bewegungen und Brüche gesucht, ihre Teile
werden den Standorten zugeordnet. Die **Richtung gehend** (Gegenverkehr, sieht die Anzeige nicht) folgt diesen Grenzen; ein Umhängen oder ein
Ortswechsel betrifft beide Richtungen zugleich.

- **Gleiche Segmente:** Die Richtung gehend nimmt dieselben Uhr-Segmente wie die Richtung kommend, mit derselben Rekonstruktion zurückgesetzter Uhren.
  Doppelte Fahrzeuge zählen auch hier einmal.
- **Eigene Spannen:** Die Gegenrichtung lässt sich am Gerät ein- und ausschalten, auch mitten in einer eigenen Auswertung. Die aufgezeichnete Zeit der
  Richtung gehend kommt aus ihren eigenen Fahrzeugen; mehr als 3 Tage ohne Fahrzeug gelten als aus.
- **Gleiche Grenzen:** Jeder Abschnitt einer Auswertung in Richtung kommend hat einen Abschnitt der Richtung gehend mit denselben Grenzen. Fahrzeuge der
  Richtung gehend vor dem ersten und nach dem letzten Fahrzeug eines Aufenthalts der Richtung kommend gehören zu keiner Auswertung, ebenso die in der
  Lücke einer Bewegung.
- **Probe der Bewegungen:** `bewegungen.csv` zählt je Bewegung die Fahrzeuge der Richtung gehend in der Lücke (`gehend_in_luecke`). Ein
  Gerät, das umgehängt wird, zählt in keine Richtung. Fahrzeuge der Richtung gehend in der Lücke heißen: Das Gerät war in dieser Zeit in Betrieb.
  Die Lücke beginnt mit dem letzten Fahrzeug der Richtung kommend und endet mit dem ersten danach; an ruhigen Straßen kann die Richtung gehend darin
  noch einige Fahrzeuge zählen, bevor das Gerät abgebaut wird.
- **Je Abschnitt** schätzt die Richtung gehend Rauschboden und Regenanteil selbst und hat eigene Kennzahlen, Zellen, ein eigenes
  Aggregat und ein eigenes Einschwingen (gleicher Beginn wie in Richtung kommend). Verhaltensgruppen und die Art der Änderung an der Grenze gibt es nur
  für die Richtung kommend.

### Uhr-Rekonstruktion (`uhr_rekonstruktion.py`)

**Hypothese** je Segment mit zurückgesetzter Uhr: Die Uhr begann beim Einschalten bei 01.01.2020 12:00 und lief gleichmäßig weiter, ohne
Sommerzeit. Echte Zeit = Gerätezeit + Delta. Gesucht ist Delta.

**Anker** legen die Lage unabhängig voneinander fest:

| Anker | Bedingung |
|---|---|
| Beginn an Montagetag | Das Einschalten fällt auf einen Tag, an dem ein Gerät sicher montiert wurde (erster Durchgang der Bewegungserkennung). |
| Ende an Auslese-Runde | Das Ende fällt auf einen Tag, an dem mindestens drei Geräte eine Dateigrenze haben. |
| Ende am Exportdatum | Das Ende fällt auf das Datum im Dateinamen (±1 Tag). |
| Ende an nächster Aufzeichnung | Die nächste gültige Aufzeichnung desselben Geräts beginnt direkt nach dem letzten Fahrzeug (±3 Stunden). |
| Zeitumstellung | Der Tagesgang springt in Gerätezeit am amtlichen Umstellungstag (±1 Tag) um eine Stunde. |
| Feiertag | Die Werktage mit auffällig wenig Verkehr (unter 80 % des Medians der Werktage) sind genau die gesetzlichen Feiertage im Segment; mindestens 10 volle Werktage. |

**Proben** dürfen nicht widersprechen: Das Wochenmuster (ohne Ferien und Feiertage) muss auf den richtigen Wochentagen liegen. Der
Werktags-Tagesgang darf höchstens 60 Minuten neben dem typischen Verlauf liegen.

**Kandidaten:** Phase (Wochentag und Uhrzeit des Beginns) aus Wochenmuster und Tagesgang in der ersten Woche nach dem Abbau, dann je 7 Tage
weiter bis zur nächsten Aufzeichnung. Der Endanker ist immer ein Kandidat.

**Entscheidung:**

- **belegt:** mindestens zwei Anker, und kein anderer Kandidat hat ebenso viele.
- **wahrscheinlich:** ein Anker, Wochenmuster und Tagesgang bestätigt, und kein anderer Kandidat hat einen Anker mit bestätigtem Wochenmuster.
- **offen:** sonst.

Segmente unter zwei Tagen oder 500 Fahrzeugen werden nicht rekonstruiert. Das betrifft Uhren, die täglich neu gestartet sind, etwa die
Weinstockstraße mit 48 solchen Segmenten.

## Bewegungen (`bewegungen.py`)

### Kandidaten

- **Pause:** mindestens 3 Stunden ohne Fahrzeug, davon mindestens eine Stunde zwischen 7 und 19 Uhr an einem Werktag, oder länger als
  48 Stunden. Nachts ist an ruhigen Straßen oft stundenlang nichts los.
- **Lücke:** die längste Lücke eines Werktags zwischen 7 und 19 Uhr, wenn sie länger ist als an jedem anderen Werktag im Umkreis von 21 Tagen
  (mindestens 15 Minuten).
- **Unerwartete Lücke:** eine Lücke ab 10 Minuten zwischen 7 und 19 Uhr an einem Werktag, in der nach dem Verkehr der Stunde davor oder danach
  mindestens 20 Fahrzeuge zu erwarten waren. Beim Wechsel von einer lauten an eine ruhige Straße sind die natürlichen Lücken am neuen Ort länger
  als die Transportlücke; das Längenkriterium allein übersieht dann das Umhängen. Beispiel: Konradstraße, 15.05.2025, 08:52 bis 09:35.
  Diese Kandidaten erben nie die Änderung eines benachbarten Kandidaten (siehe unten).

Kandidaten weniger als 2 Tage auseinander, zwischen denen höchstens 50 Fahrzeuge liegen, sind ein Umbau (etwa abends abgebaut, morgens
aufgehängt). Liegt dazwischen Verkehr, bleiben sie getrennt.

### Änderung über den Kandidaten

Verglichen werden bis zu 7 Werktage davor mit bis zu 7 Werktagen danach, jeweils 7 bis 19 Uhr. Beide Richtungen haben denselben Ferienstatus.
Die Fenster reichen höchstens 21 Tage weit und nicht über andere Montagen hinweg.

- **Tempoverteilung:** totale Variation ab 15 km/h.
- **Verkehrsmenge:** |ln| des Verhältnisses der Fahrzeuge je Stunde.
- **z:** robuster z-Wert (Median, MAD) gegen dieselben Größen an den Tagesgrenzen desselben Geräts im Umkreis von 45 Tagen. Tage näher als
  10 Tage an einem Kandidaten bleiben dabei weg. Es zählt der größere der beiden Werte.

### Stufen

| Stufe | Bedingung | trennt Aufenthalte |
|---|---|---|
| **umhaengen** | Lücke oder Pause bis 48 h mit z ≥ 8, oder z ≥ 4 an einem Aktionstag (±1 Tag), oder mit Foto-Beleg und z ≥ 2,5 | ja |
| **inbetriebnahme** | Pause über 48 h mit z ≥ 2,5; montiert spätestens beim ersten Fahrzeug danach | ja |
| **inbetriebnahme_ungeprueft** | Pause über 48 h ohne Vergleich (zu wenige Werktage davor oder danach) | ja |
| **aktionstag** | an einem Aktionstag ändert sich der Verkehr über den Tag (z ≥ 2,5), mit einer Lücke von mindestens 10 Minuten | ja |
| **eingriff** | Lücke am Tag mit Änderung, aber ohne stimmige Tagesprobe (Wartung, Neuausrichtung?) | nein |
| **pause_gleicher_ort** | Pause über 48 h ohne Änderung (Akku leer?) | nein |
| **moeglich** | z von 4 bis 8 außerhalb eines Aktionstags, oder z von 2,5 bis 4 | nein |

- **Aktionstag:** ein Werktag, an dem ein Gerät mit z ≥ 8 umgehängt oder in Betrieb genommen wurde. Die Annahme dahinter ist, dass ein Trupp an
  einem Tag mehrere Displays umhängt. Die Lücken eines Tages liegen nacheinander, und die Wege dazwischen passen zur Entfernung.
- **Tagesprobe** (für jedes Umhängen und jeden Aktionstag innerhalb eines Tages): Sie sucht den Wechselpunkt im Tagesverlauf aus Tempoverteilung
  und Verkehrsmenge (Poisson-Prozess mit dem Tagesgang der Tage davor und danach).
  - Signifikanz: 300 Vertauschungen, p ≤ 0,01.
  - Die Richtung muss passen.
  - Der Wechselpunkt liegt höchstens 30 Minuten neben der Lücke.

  Ohne stimmige Probe fällt ein Aktionstag weg, und ein Umhängen wird zum Eingriff. Fällt ein Kandidat weg, ist er keine Grenze der
  Vergleichsfenster mehr, und die übrigen werden neu geprüft.
- **Foto-Beleg** (`belege/fotos.json`, Fotos der Verwaltung mit Ort, Datum und Uhrzeit im Bild): Ein Foto belegt, dass das Gerät zur Aufnahmezeit
  an diesem Standort hing und lief. Eine Lücke oder Pause am selben Tag, die höchstens 30 Minuten nach der Aufnahme und höchstens 6 Stunden davor
  endet und nach der sich der Verkehr ändert (z ≥ 2,5), ist dann ein **Umhängen** (Pause über 48 h: Inbetriebnahme), ohne Tagesprobe und ohne
  Aktionstag; `bewegungen.csv` nennt das Foto in `beleg`. Ein Beweis geht der Erkennung vor: Die Bewegung trennt die Aufenthalte, bevor die
  Bruchsuche läuft, die Ferientage ausnimmt und einen Wechsel mitten in den Ferien erst am ersten Schultag sähe (Brücke, 13.08.2026: Lücke
  08:50–09:34, Foto 10:00; ohne Foto fand die Bruchsuche den Wechsel erst am 02.09.). Das Foto sagt nur, wo das Gerät nach der Lücke hing; wo es vorher
  hing, folgt aus der Zuordnung der Messungen. Passt keine Lücke, steht das Foto als `keine_bewegung` im Ergebnis (widerspricht der Erkennung
  nicht, belegt aber kein Umhängen); widersprechen sich zwei Fotos, ist das ein Fall für die Hand. Ein Foto mit bloßem Datum (ohne Uhrzeit)
  belegt nur den Standort an diesem Tag und zählt hier nicht.

### Brüche in den Aufenthalten und ihre Verfeinerung

Die Bruchsuche ([abschnitte.md](abschnitte.md)) läuft je Aufenthalt. Sie liefert nur den Tag eines Bruchs und braucht auf jeder Seite
mindestens **7 volle Tage** (24 Stunden mit Daten, ohne Ferien und Feiertage). Diese Mindestlänge ist eine Festlegung, keine Eigenschaft der
Daten: Jeder Abschnitt soll jeden Wochentag einmal enthalten, damit Werktag und Wochenende sich ausgleichen und der Mittelwert stabil ist. Die
Folgen:

- Ein Wechsel in den ersten 7 vollen Tagen eines Aufenthalts kann nicht am richtigen Tag stehen. Er wird übersehen oder auf den 8. Tag
  geschoben (der angebrochene Montagetag zählt nicht).
- Eine Episode unter 7 Tagen kann kein eigener Abschnitt sein. Episoden bis 21 Tage, nach denen der Verkehr zum alten Niveau zurückkehrt, gelten
  als Ausschlag.

Darum wird jeder Bruch **auf Fahrzeugebene verfeinert**: im Fenster von 9 Tagen vor bis 2 Tagen nach dem Bruchtag der Wechselpunkt der
Log-Likelihood aus Tempoverteilung und Verkehrsmenge (Poisson mit dem Tagesgang je Werktag, Samstag, Sonntag) der Seiten davor und danach. Die
Seiten werden einmal mit dem neuen Zeitpunkt neu geschätzt. Liegt das Ergebnis am Rand des Fensters, bleibt es beim Bruchtag. Die Teile werden am
verfeinerten Zeitpunkt getrennt.

**Ohne Bruchsuche trennen die Dateigrenzen.** Ist die Bruchsuche in einem Aufenthalt nicht möglich (weniger als 14 volle Tage) oder sieht sie
den Verkehr am Tag nicht (weniger als die Hälfte der Werktagsstunden von 9 bis 17 Uhr mit Fahrzeugen), wird der Aufenthalt an den
Dateigrenzen geteilt. Diese Grenzen heißen „ungeprüft“: Dort ist die Angabe der Verwaltung der einzige Hinweis, es gibt keinen Schnitt.
Beispiel: Das Gerät an Krupp- und Berghäuschensweg zählte von Oktober 2022 bis März 2023 werktags zwischen etwa 9 und 18 Uhr keine Fahrzeuge,
während die Uhr weiterlief. Beispiel: Viersener Straße, Bruch am 14.05.2025 (Bruchsuche) → 14.05.2025, 07:18 (verfeinert); dort wurde das
Tempolimit auf 30 gesenkt.

Die Uhrzeiten sind das letzte Fahrzeug vor und das erste nach der Lücke. An ruhigen Straßen kann die Arbeit am Mast etwas früher oder später
gewesen sein. Bei einer Inbetriebnahme ist das erste Fahrzeug nur „spätestens“.

## Zuordnung der Teile zu den Auslesungen (`einsaetze.py`)

Jedes Teil gehört zum Standort einer Auslesung desselben Geräts oder zu keinem. Die **Reihenfolge der Auslesungen** gilt als richtig: Sortiert
wird nach dem ersten Fahrzeug ihrer Datei im Gesamtstrom. Jede Auslesung bekommt einen zusammenhängenden Block von Teilen.

| Beleg | Punkte |
|---|---|
| Anteil der Tage des Teils in der Datei der Auslesung | × 3 × Größe (Tage / 14, höchstens 1) |
| Anteil des Teils im Erfassungszeitraum der Mitteilung (`belege/korrekturen.json`) | × 3; ohne Überlappung −1 |
| Beginn bzw. Ende gleich dem des Erfassungszeitraums (±1 Tag) | je +1 |
| V85 passt nicht zum Limit (Limit ab 50: V85 unter 35; Limit bis 30: V85 über Limit + 20) | −1 |
| Foto der Verwaltung belegt die Montage, mit der der Aufenthalt beginnt (`beleg` der Bewegung): erstes Teil des Aufenthalts zur Auslesung im Ordner des Fotos | +6 |
| Teil eines früheren Aufenthalts zur Auslesung im Ordner dieses Fotos (das Gerät hing vor der Montage woanders) | −6 |
| Teil keiner Auslesung zugeordnet | −0,5 × Größe |
| Zwei Aufenthalte nacheinander in derselben Auslesung, deutlich verschieden (TVD über 0,1 oder Menge außerhalb 0,7–1,4) | −3 |
| Ein Aufenthalt auf zwei Auslesungen verteilt (Wechsel an einem Bruch, ohne Bewegung) | −2 |
| Auslesung, deren Datei Daten im Gesamtstrom hat, bekommt kein Teil | −2 |

Die beste Gesamtzuordnung findet eine dynamische Programmierung. **Sicherheit** je Teil: Abstand der besten Lösung zur besten, in der das Teil
woanders hingehört. Ab 1,5 Punkten gilt die Zuordnung als sicher. Der Datei-Anteil ist ein Hinweis, kein Beweis: Nach dem Muster „erst
auslesen, dann umhängen“ beginnt eine Datei oft noch am vorigen Standort. Ein Foto ist ebenfalls ein Datum, aber eines mit hohem Vertrauen:
Es wiegt mehr als jeder einzelne andere Beleg, mehrere unabhängige Gegenbelege zusammen können es noch überstimmen. Seine Uhrzeit ist ein
Richtwert (siehe Foto-Beleg oben). Beispiel: Die Datei der Himmelgeister Straße (Gerät 17385, nach einer Wartung auf Werkseinstellung) enthält
vor der Montage am 12.08.2026 vier Tage im Juli mit ganz anderem Verkehr (V85 45 statt 10–28 km/h); sie gehören zu keiner Auslesung.

**Von Hand festgelegt:** Wo die Punktwertung nachweislich falsch liegt, ordnet `belege/zuordnung.json` einzelne Teile einer Auslesung zu, mit
Begründung und Quelle. Die Festlegung geht allen Punkten vor; `sicher` steht im Eintrag und wird nicht berechnet. Trifft ein Eintrag kein Teil
oder keine Auslesung mehr, bricht `einsaetze.py` ab. Bisher gilt das nur für die Viersener Straße (siehe offene Fälle).

## Eigene Auswertungen

Je Auslesung gibt es eine eigene Auswertung aus den ihr zugeordneten Teilen. Jedes Teil ist ein **Abschnitt**. Rauschboden, Regenanteil und
Verhaltensgruppen werden je Abschnitt geschätzt. Gegenüber der städtischen Auswertung bestimmen wir Beginn und Ende selbst: Die Verwaltung
kennt den Zeitpunkt des Umhängens oft nur ungefähr. Ein zu kurzer Zeitraum lässt Daten des Standorts aus; ein zu langer nimmt Daten des
vorigen oder nächsten Standorts auf.

| Grenze | Bedeutung | ausgenommen |
|---|---|---|
| Bewegung | Umhängen oder Inbetriebnahme, minutengenau | die Lücke selbst (keine Daten) |
| Bewegung ohne Wechsel der Auslesung | gleicher Standort laut Zuordnung; ungeklärt (anderer Mast, andere Richtung, Neuausrichtung?) | die Lücke |
| Bruch | bleibt in der Auswertung; erklärt durch Ereignis oder unerklärt | nichts |
| Ortswechsel ohne Bewegung | Wechsel der Auslesung an einem Bruch, ohne erkennbare Transportlücke | Tag des verfeinerten Wechsels (ohne Verfeinerung: Bruchtag und Vortag) |
| Wechsel der Auslesung am selben Standort | etwa neues Tempolimit kurz vor dem Auslesen (Viersener Straße) | wie beim Ortswechsel ohne Bewegung |
| Dateigrenze, ungeprüft | ohne Bruchsuche: die Datei der Verwaltung entscheidet | nichts |

| Status | Bedeutung |
|---|---|
| `identisch` | nur Daten der eigenen Datei, alle Daten der Datei in der Auswertung (eigene Auswertung = Auslesung) |
| `ergaenzt` | wie identisch, aber mit rekonstruierter Uhr |
| `gekuerzt` | ein Teil der eigenen Datei gehört zu einem anderen Standort oder zu keinem |
| `abgeleitet` | enthält Daten aus Dateien anderer Auslesungen desselben Geräts |
| `unsicher` | wie abgeleitet oder gekürzt, aber eine der Grenzen beruht auf einer unsicheren Zuordnung |

Der **Zeitraum der Mitteilung** ist für die eigenen Auswertungen nur ein Beleg der Zuordnung. Daten außerhalb gehören zur eigenen Auswertung,
wenn das Gerät dort hing. Maßgeblich ist er für die städtische Auswertung.

**Nicht zugeordnete Teile** (`nicht_zugeordnet` in `einsaetze.json`) und **Auslesungen ohne eigene Auswertung** (`messungen_ohne_einsatz`)
sind offene Fragen. Ein Beispiel ist die Kreitzweg-Datei: Sie setzt nach unserer Zuordnung nur die Nievenheimer Straße fort.

## Brüche der Auslesungen

Die Brüche je Auslesung (`dsd2csv.py`) werden in dieser Rangfolge erklärt:

1. **Angabe der Verwaltung** (`belege/brueche-verwaltung.json`): bestätigt.
2. **Bewegung:** Eine trennende Bewegung desselben Geräts liegt kurz vor dem Bruch, höchstens 8 gewöhnliche Tage davor oder einen Tag danach.
   Ferien und Feiertage zählen dabei nicht. Die Bruchsuche braucht auf jeder Seite mindestens 7 Tage und lässt Ferien aus; darum liegt der
   Bruch oft einige Tage nach dem Umhängen. Beispiel: Die Brüche am ersten Schultag nach den Osterferien 2025 (27.04.) gehen auf das
   Umhängen am 14./15.04.2025 zurück.
3. **Ereignis, plausibel:** erster Schultag nach Ferien oder erster Ferientag (±1 Tag), Beginn oder Ende eines länger dauernden Ereignisses
   (`belege/ereignisse.json`). Kurze Ereignisse werden nur als zeitliche Nähe genannt.
4. **Unerklärt:** Diese Brüche sind Fragen an die Verwaltung.

Die Brüche in den Aufenthalten (Bruchsuche auf dem Gesamtstrom) werden genauso erklärt, ohne Schritt 2. Sie stehen als Grenzen der
Abschnitte der eigenen Auswertungen in `einsaetze.json`. Auslesung und Gesamtstrom finden nicht immer dieselben Brüche: Die Fenster sind
verschieden. Die Brüche der Auslesungen aus denen des Gesamtstroms abzuleiten, ist der nächste Schritt.

## Defekte Auswertungen

Für einige Auslesungen von 2023 hat die Verwaltung ein PDF beigelegt, das sie selbst „defekt“ oder „fehlerhaft“ nennt. Ein solches PDF liegt im
Ordner der Auslesung oder im obersten Ordner darüber; trägt sein Name ein Datum, ist es das Datum im Namen der Datei. Diese Auslesungen führen
wir nicht als Auslesung auf: Zeitraum und Zuordnung der Verwaltung sind dort nach ihrer eigenen Angabe falsch. Ihre Daten gehen in die eigenen
Auswertungen ein, soweit die Zuordnung sie trägt. Auf der Detailseite steht dann nur die eigene Auswertung, mit einem Hinweis. (Die PDFs liegen
nicht im Repository; ohne sie greift diese Regel nicht.)

## Ergebnis (Stand November 2026, Uhr-Rekonstruktion Dezember 2026)

**Gesamtstrom:** 11,4 Millionen Fahrzeuge an 12 Geräten.

- **Uhr-Rekonstruktion:** Von den Segmenten mit zurückgesetzter Uhr sind 9 belegt, zusammen rund 294.000 Fahrzeuge aus
  2023. Davon betroffen sind Cyriakusstraße, Lanzerather Dorfstraße, Rosellener Schulstraße, Buscherhofstraße, Weinstockstraße,
  Holzheimer Weg 109 und Kuhweg.
- **Nicht rekonstruiert:** 57 sehr kurze Segmente; das sind meist Uhren, die täglich neu gestartet sind.
- **Kuhweg:** Das erste Segment (77.317 Fahrzeuge) beginnt am 13.09.2023 gegen 20:30 Uhr. Das ist ein Montagetag, und der einzige schwache Werktag
  fällt auf den 3. Oktober. Zwei Proben gehen nicht in die Entscheidung ein und passen dazu: Ein Beitrag vom 18.09.2023 zeigt das Display dort
  „seit vergangenem Freitag“ (also spätestens am 15.09.), und vor und nach der Pause vom 15. bis 19.10.2023 ist der Verkehr gleich (z = 1,0).

**Bewegungen:**

| Stufe | Anzahl |
|---|---|
| Umhängen mit Transportlücke | 39 |
| Umhängen am Aktionstag | 1 |
| Inbetriebnahme nach Pause | 39 |
| Inbetriebnahme ohne Vergleich | 13 |
| Eingriff, Pause am selben Ort, möglich (trennen nichts) | 55 |

Es gibt 52 Aktionstage. **99 eigene Auswertungen** in 112 Abschnitten; 87 davon beginnen mit einer erkannten Bewegung.

| Status | Anzahl |
|---|---|
| identisch | 25 |
| abgeleitet | 43 |
| gekürzt | 21 |
| unsicher | 10 |

**Befunde 2023:**

- **19.07.2023:** Das war nur eine Auslese-Runde. Umgehängt wurde erst vom 06. bis 13.09.2023.
- **Kuhweg, Holzbüttgener Straße, Nierenhofstraße:** Diese Dateien beginnen mit sieben Wochen Daten vom jeweils vorigen Standort.
- **Defekte Auswertungen:** Hinter den Auswertungen, die die Verwaltung „defekt“ nennt, stecken meist zurückgesetzte Uhren. Die Daten gehören zum
  Standort, an dem das Gerät nach dem Auslesen hing.

**Brüche der Auslesungen:** Von 34 Brüchen sind

- 29 durch eine Bewegung belegt;
- 2 durch eine Inbetriebnahme ohne Vergleich plausibel;
- 3 unerklärt: Schluchenhausstraße 10.02.2023, Hermannstraße 06.09.2023, Ruhrstraße 09.07.2026.

Darunter sind auch die früher nur mit den Ferien erklärten Brüche nach Ostern und den Sommerferien 2025. Dort wurde am 14./15.04. bzw. am
17.07.2025 umgehängt.

**Offene Fälle:**

- **Kreitzweg 2023:** Die Datei setzt die Nievenheimer Straße fort, ohne Bewegung und ohne Bruch. Sie hat keine eigene Auswertung.
- **Krupp- und Berghäuschensweg (2022/23):** Das Gerät zählte werktags tagsüber nichts; die Bruchsuche sieht nur Nächte und Wochenenden.
  Getrennt wird an den Dateigrenzen (ungeprüft).
- **Gerät 17385, 04. bis 08.05.2023:** Fünf Tage an einem Ort ohne Auslesung (68 Fahrzeuge je Stunde, V85 34).
- **Gerät 16734, 09. bis 15.05.2025:** Sechs Tage an einem lauten Ort ohne Auslesung (rund 1.400 Fahrzeuge am Tag, V85 47), dann Umhängen am
  15.05.2025 zwischen 08:52 und 09:35 an die Konradstraße. Die Datei der Konradstraße beginnt am 09.05.
- **Liedberger Straße:** Am 28.11.2025 wurde umgehängt. Davor zählte das Gerät 841 Fahrzeuge am Tag bei V85 44, danach 126 bei V85 32.
  Beides liegt im Erfassungszeitraum der Mitteilung, die V85 44 nennt. Welcher Ort ist die Liedberger Straße?
- **Viersener Straße:** drei Phasen, von Hand festgelegt (`belege/zuordnung.json`):
  1. 26.02. bis 14.04.2025, 13:53, Display auf Tempo 50: 1.736 bis 1.757 Fahrzeuge je Werktag (ab 20 km/h).
  2. 14.04.2025, 14:18, bis 13.05.2025, Display auf Tempo 50: nach den Osterferien 2.522 je Werktag, zwischen 5 und 6 Uhr 95 statt 35 bis 38.
  3. Ab 15.05.2025, Display auf Tempo 30: 2.353 bis 2.386 je Werktag, Tagesgang fast wie in Phase 2 (TVD 0,02; zwischen Phase 1 und 2: 0,04
     bis 0,06). Das Tempo sinkt schon am Bruch am 14.05., 07:18; ausgelesen wurde am 15.05. Der 14.05. ist ausgenommen.

  Phase 1 und 2 sind zwei Abschnitte der Tempo-50-Auswertung, Phase 3 ist die Tempo-30-Auswertung. Am 14.05. gibt es keine Lücke über gut 6
  Minuten; Phase 2 und 3 stammen darum vermutlich vom selben Mast mit derselben Ausrichtung. Am 14.04. wurde vermutlich die Fahrtrichtung gewechselt.

  **Fahrtrichtung (vermutlich):** Phase 1 nach Süden zur Autobahn, Phase 2 und 3 nach Norden zur Kaarster Straße. Das ist eine Hypothese aus dem
  Ampeltakt (werktags, Fahrzeuge ab 20 km/h). Ein Foto oder eine Angabe der Verwaltung geht vor.
  - Phase 1 hat denselben Tagesplan wie die Messung an der Kaarster Straße mit demselben Gerät davor (Januar und Februar 2025, FR Kaarst): 85 s von 9
    bis 12 Uhr, schwach 95 s von 12 bis 19 Uhr, 65 s und 85 s von 19 bis 22 Uhr. Die letzte Ampel vor jenem Display ist laut OpenStreetMap die
    Kreuzung Kaarster Straße/Viersener Straße. Der Verkehr der Phase 1 kam also vermutlich von dort.
    Der Plan ist nicht der übliche: An zehn anderen geprüften Dateien mit diesem Takt beginnen die 95 s am Nachmittag erst gegen 15:45 Uhr. Die Pulks der
    Phase 1 (bis 18.03.) kommen gegenüber der Kaarster Straße in beiden Programmen gleich versetzt an (72 s bei 85 s Umlauf, 73 s bei 95 s, je
    etwa ±3 s; gleiche, nicht neu gestellte Geräteuhr, Gang herausgerechnet). Beide hängen also an aufeinander abgestimmten Ampeln.
  - Phase 2 und 3 haben von 6 bis 22 Uhr einen Takt von 70 s. Er fehlt an der Kaarster Straße und ist an keiner anderen Messstelle der Takt. Er passt zu
    einer Ampel außerhalb des städtischen Programms, etwa an der Autobahnauffahrt rund 800 m südwestlich; ihr Umlauf ist nicht gemessen.
  - Entfernung aus dem Tempo: Langsame Fahrzeuge kommen nach einer Ampel später an, umso mehr, je weiter sie entfernt ist. Rechnet man
    jede Ankunft um Entfernung/Tempo zurück, sind die Pulks in Phase 2 bei 800 m am schärfsten (95 %: 750 bis 850 m, Bootstrap über 315
    Stunden). Das passt zur Auffahrt und nicht zur Kreuzung in rund 170 m. Mit vertauschten Tempi verschwindet der Effekt.
  - Gegen die Hypothese oder offen: Phase 3 ergibt nur 425 m (das Tempo am Display ist dort durch Tempo 30 vermutlich niedriger als auf dem Weg
    dahin), Phase 1 ergibt 1.000 m (790 bis 1.200 m) statt 170 m (vielleicht Pulks, die die Kreuzung ohne Halt passieren). An der Kaarster Straße
    ergibt die Methode 500 m (250 bis 800 m) bei gut 700 m. Sie ist noch nicht an weiteren Messstellen geprüft.
- **Villestraße (stationär):** Drei aufeinanderfolgende Dateien je Richtung (März 2023 bis März 2024) zeigen weder Bewegung noch Bruch. Sie
  bilden je eine eigene Auswertung.
- **Brüche kurz nach der Inbetriebnahme:** Norfer Kirchstraße 2023 hat einen Bruch, verfeinert auf den 20.09.2023, eine Woche nach der
  Inbetriebnahme. In der ersten Woche fuhren 32 bis 37 % schneller als erlaubt, danach 45 bis 55 %. Bei der Konradstraße 2025 war es dagegen
  ein übersehenes Umhängen (siehe oben).

## Grenzen und Gegenhypothesen

- **Eine Lücke ist nicht immer ein Umhängen.** Darum braucht ein Umhängen eine deutliche Änderung des Verkehrs (z ≥ 8, an Aktionstagen ≥ 4) und
  eine stimmige Tagesprobe. Eine Baustelle, die am selben Tag beginnt, an dem das Gerät gewartet wird, sähe genauso aus.
- **Verschiedene Orte gleichen Typs sehen sich ähnlich.** Ein Umhängen zwischen zwei ähnlichen Straßen ohne Lücke bleibt unentdeckt. Dann liegt
  es in einem Aufenthalt, und die Zuordnung kann es nur an einem Bruch trennen.
- **Die Uhr-Rekonstruktion ist eine Hypothese.** Sie beruht auf gleichmäßig laufender Uhr und unabhängigen Ankern. Jede Entscheidung steht mit
  ihren Ankern in `einsaetze.json` (`geraete[].rekonstruktion`).
- **Alle Schwellen sind Festlegungen, kein Befund.** Sie stehen als Konstanten in `bewegungen.py`, `uhr_rekonstruktion.py` und `einsaetze.py`.
- **Kennzahlen einer Auswertung** beruhen auf Stunden des Gesamtstroms (Stundenauflösung). Für Kennzahlen, Rauschboden und Verhaltensgruppen
  reicht das.
- **Die Auslesungen sind die Gegenprobe:** Sie bleiben ohne Zusammensetzen und zeigen, was die Verwaltung geliefert hat.

## Reproduktion

```sh
python3 -I einsaetze.py --auswertung _vorschau/auswertung.json --aggregat _vorschau-aggregat --cache .zwischenspeicher --jobs 8
python3 -I tools/einsatz_v85.py   # V85 der eigenen Auswertungen gegen Auslesung und Verwaltung
```

`lokal_bauen.py` und der Workflow rufen es nach `dsd2csv.py` auf. Tests: `test_bewegungen.py`, `test_einsaetze.py`.
