# Zusätzlich erhobene Metadaten

> Eigene Zusammenstellung, nicht amtlich. Fehler beim Zerlegen der Mitteilungen und bei der Zuordnung zu den DSD-Dateien
> können nicht ausgeschlossen werden (ohne Gewähr); die verlinkten Originaldokumente sind maßgeblich.

Die DSD-Dateien enthalten nur Zeit und Geschwindigkeit je Fahrzeug und die Gerätekonfiguration. Wo genau
gemessen wurde, in welcher Fahrtrichtung und was die Verwaltung dazu mitgeteilt hat, steht nicht darin. Diese
Angaben stammen aus den **Mitteilungen der Verwaltung** („Ergebnisse von Verkehrsmessungen durch Dialog Displays“)
im öffentlichen Ratsinformationssystem der Stadt Neuss und liegen als `metadaten.yaml` in jedem Standortordner,
neben den DSD-Dateien.

Die Mitteilungen sind amtliche Dokumente der Stadt. Übernommen werden nur kurze Angaben (Zahlen, Bezeichnungen,
Daten), keine Texte. Zu jeder Angabe steht der Link auf das Dokument.

## Inhalt von `metadaten.yaml`

Je DSD-Datei im Ordner:

| Feld | Inhalt | Quelle |
|------|--------|--------|
| `geraet` | Konfiguration, Name, Tempolimit der Anzeige (Smiley/Frowny), „Erfassung ab“ in km/h, verdeckte Messung | DSD |
| `verwaltung` | Liste der Angaben der Verwaltung zu dieser Auslesung (kann leer sein, siehe unten; jede Angabe ist eine städtische Auswertung, [auswertungen.md](auswertungen.md)) | Mitteilungen |
| `verwaltung[].bezeichnung` | Messstelle wie in der Mitteilung („Mühlenstraße, FR Windmühlengasse (Wiederholungsmessung)“) | Mitteilung |
| `verwaltung[].fahrtrichtung`, `beidseitig`, `wiederholungsmessung` | aus der Bezeichnung | Mitteilung |
| `verwaltung[].zeitraum` | Erfassungszeitraum, wenn genannt | Mitteilung |
| `verwaltung[].tempolimit_kmh` | vorgeschriebene Geschwindigkeit, wenn genannt | Mitteilung |
| `verwaltung[].fahrzeuge_je_tag`, `fahrzeuge_im_zeitraum` | Fahrzeugbewegungen, gesamt oder `kommend`/`gehend` | Mitteilung |
| `verwaltung[].v85_kmh`, `mittel_kmh` | V85 und mittleres Tempo | Mitteilung |
| `verwaltung[].anteil_unter`, `anteil_ueber` | Anteil der Fahrzeuge unter bzw. über einer Geschwindigkeit | Mitteilung |
| `verwaltung[].einstufung_verwaltung`, `massnahmen_verwaltung` | Einstufung („unkritisch“, „noch akzeptabel“ …) und ob Maßnahmen genannt werden | Mitteilung |
| `verwaltung[].hinweise_verwaltung` | feste Formulierungen zu genannten Besonderheiten (z. B. Radfahrende, Baustelle, verdeckte Messung) | Mitteilung |
| `verwaltung[].quellen` | Vorlage, Gremium, Sitzung und Link auf das Dokument (mehrere, wenn dieselbe Messung mehrfach berichtet wurde) | Mitteilung |
| `verwaltung[].zuordnung` | warum die Angabe zu dieser Datei gehört (`methode`, siehe unten) | berechnet |
| `verwaltung[].abgleich_dsd` | V85, mittleres Tempo und Fahrzeuge je Tag, aus der DSD berechnet, und die Abweichung zur Verwaltung | berechnet |

Eine Angabe, die die Mitteilung nicht enthält, fehlt auch hier. Die Zahlen der Verwaltung stehen so wie
mitgeteilt (gerundet), sie werden nicht korrigiert.

Je Ordner steht außerdem `standort`: **geschätzte Koordinaten und ein Radius der Unsicherheit** aus Straße, Hausnummer und Ortsangaben
(Ordnername, Mitteilungen, Berichte der Messsoftware, Anträge), mit allen herangezogenen Hinweisen und ihrer Quelle. Verfahren, Annahmen
und Grenzen: [standorte.md](standorte.md).

## Zuordnung

Die Mitteilungen nennen weder Dateinamen noch Gerät. Die Zuordnung zu den DSD-Dateien macht `metadaten.py`
nach festen Regeln (Schwellen in `SCHWELLEN`), in dieser Reihenfolge:

1. **Name:** Der Straßenname der Mitteilung passt zum Ordnernamen (Nummer, Jahr und Hausnummer abgezogen). Nennt die
   Mitteilung eine Fahrtrichtung und steht eine im Ordner- oder Dateinamen („FR Norf“, „FR GV“, „FR Speck“), müssen
   sie übereinstimmen.
2. **`name_zeitraum`:** Die Mitteilung nennt einen Erfassungszeitraum, und die Tage, an denen die Datei Fahrzeuge mit
   nutzbarer Zeit enthält, liegen zu mindestens 80 % im Zeitraum (siehe [uhr-bewertung.md](uhr-bewertung.md)).
   Das ist die verlässlichste Zuordnung, unabhängig von den Messwerten.
3. **`name_werte`:** Ohne Zeitraum entscheiden V85 (höchstens 2 km/h Abweichung) und mittleres Tempo (höchstens
   3 km/h) sowie das Sitzungsdatum: Die Messung darf höchstens 15 Monate vor der Sitzung geendet haben und nicht
   danach. Gibt es mehrere gleich gute Dateien, bleibt die Angabe offen.
4. **`name_werte_zeitraum_abweichend`:** Der genannte Zeitraum passt nicht, die Werte aber (V85 ±1, Tempo ±2 km/h).
5. **`name_einzige_datei`:** Die Mitteilung nennt keinen verwendbaren Zeitraum, und nur eine Datei kommt nach Name,
   Richtung und Sitzungsdatum in Frage. Die Werte können stärker abweichen, das zeigt `abgleich_dsd`.

Ein Zeitraum, der **nach der Sitzung** endet, in der er berichtet wurde, wird nicht verwendet (vermutlich Tippfehler,
`zeitraum_in_mitteilung` hält ihn fest). Bei den Methoden 3 bis 5 stützt sich die Zuordnung (teilweise) auf die DSD-Werte;
der Abgleich ist dann nicht unabhängig. Alles, was sich nicht eindeutig zuordnen lässt, steht in
`belege/ris-zuordnung.json` unter `nicht_zugeordnet`.

## Abdeckung

Die Verwaltung berichtet Ergebnisse je Messstelle seit Februar 2024. Zu Messungen davor (Ende 2022 bis Sommer 2023)
gibt es im Ratsinformationssystem keine Mitteilung je Messstelle, nur einen allgemeinen Bericht (30.01.2024) zum
Stand der Geräte. Für die Dateien aus dieser Zeit ist `verwaltung` daher leer. Auch später fehlen Messungen, wenn die
Verwaltung nicht darüber berichtet hat. Fünf Messstellen der Mitteilungen haben keine Daten: `Further Straße`,
`Kreuzstraße`, `Elisabeth-Kadow-Straße` und `Rheinfährstraße` (technischer Defekt; die letzten drei laut Mitteilungen
vom November 2026) sowie `Berghäuschensweg, Nebenstraße Hausnummer 323` (Messung auf der Nebenfahrbahn nicht möglich,
das Gerät erfasst auch die Hauptfahrbahn). Sie stehen in `belege/ris-zuordnung.json` unter `nicht_ausgewertet`.

## Abgleich mit der DSD

`abgleich_dsd` rechnet V85, mittleres Tempo und Fahrzeuge je Tag aus der DSD über denselben Zeitraum, nur mit Fahrzeugen
mit nutzbarer Zeit, aber mit **allen** Geschwindigkeiten und ohne Abzug des Rauschbodens ([rauschen.md](rauschen.md)). So
ist der Vergleich unabhängig davon, wie die Auswertung des Repositories sehr langsame Werte behandelt. Bei den 39 Zuordnungen
über den Zeitraum (`name_zeitraum`, unabhängig von den Werten) gilt:

- **V85:** In 34 von 39 Fällen weicht die DSD höchstens 1 km/h von der Mitteilung ab, in 5 Fällen um 2 bis 3 km/h. Wo sie
  abweicht, liegt die DSD meist niedriger (17 von 19 Fällen).
- **Mittleres Tempo:** Die DSD liegt in 32 von 38 Fällen niedriger (Median −1,5 km/h), in Einzelfällen um mehr als
  10 km/h (`Villestraße (FR Norf)`: DSD 45 bis 47 km/h, Mitteilung 58 km/h, siehe unten).
- **Fahrzeuge je Tag:** Sie weichen in beide Richtungen ab, bei 23 von 30 um mehr als 5 % (15 nach oben, 8 nach unten). Bei
  Messungen, für die die Mitteilung zwei Richtungen nennt, gibt es eine Erklärung, siehe unten.
- **Bauerbahn:** Hier stimmt alles überein, wenn man alle Fahrzeuge zählt: V85 17 gleich 17, mittleres Tempo 8,5 gegen 8 km/h,
  527 Fahrzeuge je Tag gleich 527. Rund die Hälfte der Werte dieser Datei liegt unter 5 km/h, die Verwaltung zählt sie also mit.
- **Nicht überall:** Bei `Quinheimer Straße`, `Ruhrstraße` (109 und 118), `Martinstraße` (116) und `Lupinen` liegt das
  mittlere Tempo der Verwaltung 5 bis 11 km/h über dem der DSD bei ähnlicher V85. Dort hat die Verwaltung das Mittel vermutlich ohne die langsamen Werte
  gerechnet. Die Software der Verwaltung behandelt sehr langsame Werte also nicht überall gleich.

Wo die Abweichung groß ist, kann auch die Mitteilung selbst Fehler enthalten: Bei `Villestraße (FR Norf)` nennt sie als
mittleres Tempo 58 km/h bei einer V85 von ebenfalls 58 km/h, was nicht zusammenpasst. Die Fahrzeuge je Tag rechnet die
Verwaltung vermutlich als Fahrzeuge geteilt durch (Ende minus Beginn) des Erfassungszeitraums: 47.453 Fahrzeuge (alle der
Datei) geteilt durch 90 Tage sind die 527 der Mitteilung zur Bauerbahn, `metadaten.py` teilt deshalb ebenso durch die Tage.

## Widersprüche zwischen DSD und Mitteilung

Beim Abgleich fallen fünf Arten von Widersprüchen auf. Sie stehen in `metadaten.yaml` und auf den Detailseiten.

**1. Tempolimit.** Die Anzeige-Schwelle `safety_speed` in der DSD stimmt nicht immer mit dem vorgeschriebenen Limit überein
(sechs Dateien, Tabelle in [dsd-format.md](dsd-format.md)). Alle vier Messungen mit dem Gerätenamen „325er“ haben 10 km/h und
liegen in verkehrsberuhigten Bereichen; offenbar ist das ein Geräteprofil für solche Bereiche. In der Martinusstraße wurde
laut Mitteilung „vor dem Beginn des verkehrsberuhigten Bereiches“ gemessen, dort gilt Tempo 30. Das Profil blieb im Gerät,
obwohl die Messstelle davor lag. Die Daten bestätigen das: Die V85 beträgt dort 28 km/h und das mittlere Tempo 21 km/h,
wie bei normalem Verkehr in einer 30er-Zone, nicht wie in einem Bereich mit Schrittgeschwindigkeit.
`metadaten.py` verwendet das Limit der Mitteilung, wenn es mindestens 5 km/h abweicht, eine feste Zahl ist (nicht „deutlich
unter 20 km/h“) und die Zuordnung über den Zeitraum oder die Werte läuft. Das trifft vier Dateien (Martinusstraße 30,
Matthiasstraße 30, Villestraße FR Speck 50, Villestraße FR Norf 50); sie stehen mit Begründung und Quelle in
`belege/korrekturen.json`, `dsd2csv.py` liest sie und nennt die DSD-Konfiguration weiter als `tempolimit_dsd_kmh`. Bei den
verkehrsberuhigten Bereichen (Lanzerather Buschweg, Mühlenstraße) bleibt es bei 10 km/h. Wer die Korrektur nicht will, löscht
den Eintrag in `belege/korrekturen.json` oder startet `dsd2csv.py` mit `--limit`.

**2. Fahrzeuge außerhalb des Erfassungszeitraums.** Zwei Dateien enthalten Fahrzeuge vor dem Zeitraum der Mitteilung, die
sich statistisch deutlich unterscheiden: `10_Holzbüttgener Straße` 19.198 Fahrzeuge vom 19.07. bis 12.09.2023 (V85 32 km/h,
Ø 20,6) gegenüber 40.659 Fahrzeugen im genannten Zeitraum (V85 40, Ø 29,8; die Mitteilung nennt 39.628), und
`07_Lupinen_Nierenhofstraße` 20.721 Fahrzeuge vom 16.11. bis 17.12.2023 (V85 30, Ø 15,4) gegenüber V85 32 und Ø 21,7 im
Zeitraum. Woher sie stammen, lässt sich aus den Daten nicht belegen; ein früherer Einsatz des Geräts ist möglich. Die
Verwaltung hat sie offenbar bewusst nicht berücksichtigt. `metadaten.py` schreibt deshalb die Erfassungszeiträume aller über den
Zeitraum zugeordneten Mitteilungen (`name_zeitraum`, 38 Dateien) nach `belege/korrekturen.json` (Teil `zeitraum`); dort dienen sie
der Zuordnung der eigenen Auswertungen. Die **städtische Auswertung** rechnet genau den Zeitraum der Mitteilung, aus allen Auslesungen des
Geräts; mit ihr vergleicht der Abschnitt „Was die Verwaltung mitgeteilt hat“. Die Auslesung selbst wird ganz ausgewertet ([auswertungen.md](auswertungen.md)). Zeiträume, die nur
über die Werte zugeordnet sind (`name_werte_zeitraum_abweichend`) oder als Tippfehler gelten, verwendet das Verfahren nicht. Die
Abgleichszahlen in `abgleich_dsd` gelten wie bisher nur für den genannten Zeitraum. Bei neun
weiteren Auslesungen decken die Daten nur einen Teil des genannten Zeitraums ab (Beginn 18 bis 38 Tage später oder Ende 26 bis 71
Tage früher), vermutlich Ausfälle der Geräte. Die beiden Dateien `Villestraße/FR Norf` teilen sich einen Zeitraum der
Mitteilung und sind hier nicht mitgezählt.

**3. Eine statt zwei Richtungen.** Nennt die Mitteilung Fahrzeuge je Tag für „kommend“ und „gehend“, liegt die DSD bei
11 von 16 Messungen zwischen 41 und 63 % der Summe beider Richtungen, also etwa bei einer Richtung. Dort enthält die Datei
offenbar nur eine Richtung, die Datei der Gegenrichtung liegt nicht vor; die Seiten weisen darauf hin. Ausnahmen:
`84_Am Alten Bach` 88 %, `115_Breite Straße` 96 %, `116_Martinstraße` 112 %, `110_Rosellener Kirchstraße` 147 % und
`118_Ruhrstraße` 240 % (ohne Werte unter 8 km/h noch 184 %). Zur Breiten Straße schreibt die Verwaltung, sie sei Einbahnstraße
für Kraftfahrzeuge, der Radverkehr aus der Gegenrichtung werde mitgemessen.

**4. Doppelte Dateien.** `06_Rosellener Schulstraße/_7.dsd` und `48_Lanzerather Dorfstraße/_7.dsd` enthalten dieselben 34.609
Fahrzeuge, `12_Berghäuschensweg/DSD_16735_7.dsd` ist vollständig in `_8.dsd` enthalten. Wohin die Daten tatsächlich gehören, ist
offen; die Auswertungen zählen beide Dateien.

**5. Widersprüche innerhalb der Mitteilungen.** Bei `Villestraße (FR Norf)` steht als mittleres Tempo 58 km/h bei einer V85 von
ebenfalls 58 km/h. Dieselbe Mitteilung nennt dort 2.029 Fahrzeuge je Tag, eine ältere (15.03.2023 bis 11.01.2024) 899.118
Fahrzeuge in 302 Tagen, also rund 2.980 je Tag; die DSD liegt bei etwa 3.160 bis 3.330.

## Reproduktion

```sh
# Mitteilungen holen und auswerten (Netz, ca. 5 Minuten; pypdf wird nur hierfür gebraucht)
python3 -I tools/ris_sammeln.py ris_roh
PYPDF_PFAD=<Ordner mit pypdf> python3 -I tools/ris_messstellen.py ris_roh belege/ris-messstellen.json

# Messstellen den DSD-Dateien zuordnen und metadaten.yaml schreiben, mit den geschätzten Standorten (nur Standardbibliothek)
python3 -I metadaten.py .
```

Für den Standort braucht `metadaten.py` `belege/neuss-adressen.csv` (`tools/adressen_laden.py`) und liest `belege/standort-hinweise.json`;
fehlt die Adressdatei, fehlt der Block `standort`.

`ris_roh/` steht nicht im Repository. Die Zerlegung (`tools/ris_messstellen.py`) und die Zuordnung (`metadaten.py`)
sind in `test_metadaten.py` getestet, auch mit den Trennfehlern aus dem PDF-Text der Mitteilungen.
