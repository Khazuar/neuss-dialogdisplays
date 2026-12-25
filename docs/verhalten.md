# Verhaltensgruppen (Forschungsstand)

> Eigene Berechnung, ohne Gewähr. Die Gruppen stehen auf den Seiten, fließen aber in keine Kennzahl ein. Die Abschnitte
> „Frage“ bis „Was daraus folgt“ beschreiben die Forschungsauswertung mit den Skripten in `tools/verhalten/`; die Auswertung auf
> den Seiten (`verhalten.py`, `stadtgruppen.py`) beschreibt der Abschnitt [In der Auswertung](#in-der-auswertung). Beide brauchen numpy.

## Frage

Die früheren Formgruppen (bis Oktober 2026, [gruppen.md](gruppen.md)) waren angepasste Kurven: Sie beschreiben die Form der Geschwindigkeitsverteilung. Ob dahinter etwas steckt,
das sich wie eine eigene Gruppe *verhält*, sagt die Form nicht; die Begründung ist zirkulär, denn die Geschwindigkeit ist zugleich das, worüber die
Auswertung etwas aussagen will. Eine **Verhaltensgruppe** ist hier dagegen ein Teil des Verkehrs mit

1. einem festen Geschwindigkeitsprofil, das in allen Stunden gleich bleibt, und
2. einer eigenen Reaktion seiner Menge auf Tageszeit, Wochentag, Tageslicht, Regen, Temperatur, Wind, Schnee, Schulferien und Feiertage.

Ob es solche Gruppen gibt, entscheidet nicht die Anpassung an die Daten, sondern die **Vorhersage ungesehener Wochen**, und jeder Befund wird gegen
einen **Placebo-Durchgang** geprüft, in dem Wetter, Licht und Ferien um Wochen gegen die Fahrzeuge verschoben sind.

## Verfahren

- **Daten** (`stunden.py`): je Datei und Abschnitt (siehe [abschnitte.md](abschnitte.md), Ferien und Feiertage bei der Bruchsuche ausgenommen)
  eine Tabelle der vollständig aufgezeichneten Stunden mit nutzbarer Uhr: Fahrzeuge je 2-km/h-Klasse von 0 bis 90 km/h (alle Fahrzeuge,
  ohne Abzug des Rauschbodens) und je Stunde: Niederschlag der nächsten DWD-Station zur Messstelle (Stunde und Nachbarstunden), Tagesmittel und
  -minimum der Temperatur, Windspitze, Schnee, Sonnenhöhe an der Messstelle (Tag über 15°, tiefe Sonne 0–15°, Dämmerung −6–0°, Dunkelheit unter
  −6°; Wolken sind nicht erfasst), Wochentag, Stunde, Schulferien und Feiertage in NRW (`kalender.py`).
- **Modell** (`modell.py`), je Abschnitt mit mindestens 14 Tagen und 5.000 Fahrzeugen:
  λ[Stunde, Klasse] = Σₖ exp(X[Stunde] · βₖ) · Hₖ[Klasse].
  Hₖ ist das Geschwindigkeitsprofil der Gruppe k, βₖ ihre Reaktion: 72 Werte für Stunde × Tagtyp (Werktag, Samstag, Sonn- und Feiertag), je ein
  Wert für Dämmerung, tiefe Sonne, Dunkelheit, drei Regenklassen, „nach Regen“, Temperatur, Frost, Wind, Schnee, Schulferien, Feiertag und ein
  langsamer Trend. Angepasst mit EM-Schritten (Profile) und Poisson-Regression (Mengen). K = 1 heißt: eine einzige Verteilung, nur die Menge ändert
  sich.
- **Zahl der Gruppen:** Anpassung auf den geraden Wochen, Vorhersage der ungeraden und umgekehrt; gewählt wird die kleinste Zahl (bis 5), die bis
  auf 0,002 nats je Fahrzeug an die beste Vorhersage herankommt.
- **Vergleich innerhalb des Ortes:** Jede Nebengruppe wird mit der Hauptgruppe (größter Anteil) desselben Abschnitts verglichen. Ort, Stunden und
  Wetter sind dann gleich; was bleibt, ist der Unterschied im Verhalten. Über die Abschnitte wird mit einer Random-Effects-Metaanalyse
  (DerSimonian-Laird) gemittelt (`stadtweit.py`).
- **Placebo:** derselbe Durchgang mit Wetter um 37 Tage, Sonnenhöhe um 45 Tage und Ferien/Feiertagen um 29 Tage gegen die Stunden verschoben
  (`VERHALTEN_PLACEBO=1`). Tageszeit und Wochentag bleiben echt.

## Ergebnisse

119 Abschnitte aus 99 Dateien.

**1. Das Verhalten macht mehrere Gruppen nötig.**

| | echte Daten | Placebo |
|---|---|---|
| Abschnitte mit mehr als einer Gruppe | 74 von 119 (62 %) | 37 von 119 (31 %) |
| Vorhersagegewinn mit 2 Gruppen (Median, nats je Fahrzeug) | +0,0065 | −0,0176 |
| Abschnitte, in denen 2 Gruppen besser vorhersagen | 61 % | 33 % |

Mit echtem Wetter, Licht und Ferien sagen Modelle mit mehreren Gruppen ungesehene Wochen besser voraus; mit verschobenen nicht. Die Gruppen sind
also nicht nur eine bessere Beschreibung der Verteilung, sondern beschreiben unterschiedliches Verhalten.

**2. Positivkontrolle: Der Rauschboden findet sich selbst.** In 45 Abschnitten an 34 Standorten gibt es eine sehr langsame Gruppe (Modus im Median
8 km/h, Anteil 9 %). Gegenüber der Hauptgruppe am selben Ort ist sie bei 0,5–2 mm Regen 19-mal (95 %-Bereich 11–34), ab 2 mm 55-mal (30–102)
so häufig; 43 von 46 Gruppen einzeln deutlich. Zwischen 0 und 3 Uhr ist sie im Verhältnis zur Hauptgruppe 16- bis 35-mal so stark wie im
Tagesmittel: Sie hängt nicht am Verkehr. Im Placebo
verschwindet der Regeneffekt (Faktor 0,78). Das ist der verkehrsunabhängige Rauschboden mit dem Regenanteil ([rauschen.md](rauschen.md),
[wetter.md](wetter.md)), hier ohne jede Annahme über ihn gefunden. Das Verfahren erkennt also ein bekanntes Phänomen von selbst.

**3. Eine stadtweite „schnelle Gruppe“.** In 48 Abschnitten an 38 Standorten gibt es eine Gruppe, die schneller ist als die Hauptgruppe (Modus im
Median 41 km/h, Anteil 23 %; im Placebo nur 25 Abschnitte an 22 Standorten). Ihr Verhalten gegenüber der Hauptgruppe:

| | Faktor auf die Menge (95 %) | Placebo |
|---|---|---|
| Schulferien | 1,22 (1,11–1,33) | 0,89 |
| Regen ab 2 mm | 0,81 (0,73–0,91) | 0,99 |
| Regen 0,5–2 mm | 0,92 (0,87–0,98) | 1,00 |
| Schnee | 0,73 (0,65–0,84) | 1,01 |
| Dämmerung | 0,91 (0,85–0,97) | 1,04 |

Im Tagesgang ist sie zwischen 0 und 3 Uhr im Verhältnis zur Hauptgruppe etwa 6- bis 12-mal so stark wie im Tagesmittel, um 7 und 8 Uhr nur
0,4-mal (Median über die Abschnitte; die Tageszeit ist im Placebo nicht verschoben und deshalb dort ähnlich).
Sie ist also dann da, wenn die Straße frei ist (nachts, in den Ferien), und weniger, wenn sie nass oder glatt ist. Das Muster kehrt wieder:
Die Effekte der schnellen Gruppen verschiedener Abschnitte sind im Mittel mit 0,23 korreliert (Placebo −0,02). Es nimmt mit der Entfernung nicht
ab (unter 0,3 km 0,38, 0,3–2 km 0,25, 2–4 km 0,16, 4–15 km 0,25; Mantel-Test r = −0,04, p = 0,24): Es ist ein stadtweites Verhalten, kein
örtliches. Gibt es in einem Abschnitt eine schnelle Gruppe, gibt es sie meist auch in den anderen Abschnitten desselben Ordners (74 % gleich,
52 % bei Unabhängigkeit; Placebo 68 gegen 66 %).

Ob das eine Gruppe von *Menschen* ist oder eine *Lage* (freie Fahrt bei wenig Verkehr), trennt das Modell nicht: Beides erzeugt dasselbe Muster.
Die Verkehrsdichte als eigenes Merkmal wäre der nächste Test.

**4. Eine langsame, regenscheue Gruppe in Tempo-30-Straßen.** In 11 Abschnitten an 10 Standorten (alle Tempo 30) gibt es eine Gruppe mit Modus
um 21 km/h (12–28 km/h, Anteil im Median 30 %), die bei 0,5–2 mm Regen seltener wird: Faktor 0,77 (0,65–0,91), Placebo 0,99. Ab 2 mm Regen und für
die Temperatur ist der Effekt nicht gesichert (0,91 und 1,07). Im Placebo entstehen nur 3 solche Gruppen. Das passt zu Radfahrenden, die bei
Regen fernbleiben; mehr als ein Kandidat ist es nicht. Rennradfahrer lassen sich nicht abtrennen.

**Nicht gesichert:** Die geringere Häufigkeit der sehr langsamen Gruppe bei Wärme (Faktor 0,71) tritt im Placebo ebenso auf (0,65): Die
Jahreszeit steckt darin, nicht das Wetter. Gleiches gilt für ihren Ferieneffekt. Die Einzeltests je Gruppe sind zu optimistisch (auch im Placebo
sind viele Gruppen einzeln „deutlich“); belastbar sind nur die Metaanalyse über viele Abschnitte und der Vergleich mit dem Placebo.

**5. Verkehrsdichte als Merkmal** (`VERHALTEN_DICHTE=1`): Als weiteres Merkmal kommt die Zahl der Fahrzeuge ab dem halben Tempolimit in der
Stunde dazu (Logarithmus). Damit wird die Geschwindigkeit teilweise mit sich selbst verglichen; das ist gewollt, denn es trennt „wer fährt“
von „wie voll ist die Straße“.

- Mehr Abschnitte brauchen dann mehrere Gruppen (81 statt 74 von 119), und der Vorhersagegewinn mit zwei Gruppen verdoppelt sich (Median
  +0,0135 statt +0,0065 nats je Fahrzeug).
- **Rauschboden:** Die sehr langsame Gruppe wird bei 2,7-mal so viel Verkehr gegenüber der Hauptgruppe auf das 0,26-Fache seltener
  (0,21–0,33; 47 von 53 Gruppen einzeln deutlich). Das heißt: Ihre Menge hängt nicht vom Verkehr ab; genau das nimmt das Rauschbodenmodell
  an ([rauschen.md](rauschen.md)). Ihr Regeneffekt bleibt (Faktor 43 ab 2 mm).
- **Schnelle Gruppe:** Ihr Ferieneffekt (vorher 1,22) und ihr Regeneffekt (vorher 0,81) verschwinden (1,02 und 0,97), Schnee (0,73) und
  Dämmerung (0,91) bleiben. In den Ferien und bei Regen ändert sich also vor allem die Verkehrsmenge, und die schnelle Gruppe folgt ihr; Schnee und
  Dämmerung wirken darüber hinaus. Bei gleicher Stunde und gleichem Wochentag hängt ihr Anteil kaum von der Verkehrsmenge ab (Faktor 0,97); die
  nächtliche Häufung steckt in Stunde und Wochentag und lässt sich von der Verkehrsmenge mit diesen Daten nicht trennen. Ob die schnelle Gruppe
  eine Gruppe von Menschen oder die Lage „freie Straße“ ist, bleibt damit offen; die Verkehrsmenge erklärt einen Teil ihres Verhaltens, nicht alles.

**6. Rauschboden zweimal** (`rauschboden.py`): In 47 von 97 Dateien gibt es die sehr langsame Gruppe. In 32 Dateien, in denen `rauschen.py`
keinen Regenanteil belegen kann, findet das Verhaltensmodell sie mit einem Regenfaktor (ab 2 mm, gegenüber der Hauptgruppe) von im Median 64;
in 28 davon über 3. Wo beide Verfahren den Regenanteil schätzen (15 Dateien), ordnen sie die Dateien ähnlich (Korrelation der Logarithmen der
zusätzlichen Datensätze je Regenstunde 0,78), die Höhe unterscheidet sich aber um den Faktor 10 im Median (Quartile 2,5–32). Diese Rechnung ist
grob: Die Grundrate der Gruppe enthält Regenstunden, und ihr Profil reicht über die Obergrenze des Abzugs hinaus. Bevor die Gruppe den Abzug
ergänzt oder ersetzt, muss dieser Unterschied geklärt sein.

## In der Auswertung

Seit Oktober 2026 rechnet die Auswertung selbst die Verhaltensgruppen (`verhalten.py`, `stadtgruppen.py` danach); die
Seiten zeigen sie statt der Formgruppen ([gruppen.md](gruppen.md)). **Seit dem 22.10.2026 je Abschnitt einer eigenen Auswertung statt je Abschnitt einer
Auslesung** ([auswertungen.md](auswertungen.md)): Daten verschiedener Orte, die in einer Datei stecken, werden nicht mehr zusammen modelliert. Der
Wechsel brachte bisher wenig: 130 Abschnitte, 109 mit Modell, davon 76 mit mehr als einer Gruppe, im Placebo 53 (vorher 143, 119, 81,
53); die Standortgruppen bleiben bei 6 an 5 Standorten. Die meisten eigenen Auswertungen sind gleich ihrer Auslesung, nur rund 20 haben sich geändert.
Regenphantome (S-R1) 55 Gruppen an 41 Standorten, S-F1 54 an 37, S-M1 jetzt gefunden (10 an 10, Dämmerung ×1,29, Nacht ×1,26), S-L1 6 an 6.
Die Tabelle unten ist der Stand vor dem Wechsel. Die Zahlen stammen aus `verhaltensgruppen.json` des jeweiligen Laufs und ändern sich mit neuen Daten.

**Unterschiede zur Forschungsauswertung.** Das Modell ist dasselbe (mit Verkehrsmenge), aber

- die Abschnitte kommen aus der Bruchsuche der Auswertung ([abschnitte.md](abschnitte.md), nach Abzug des Rauschbodens gesucht; die
  Forschungsskripte suchten vor dem Abzug),
- die Zahl der Gruppen wächst schrittweise: eine weitere Gruppe nur, wenn sie die Vorhersage ungesehener Wochen um mindestens
  0,002 nats je Fahrt verbessert (vorher: alle Zahlen bis 5 gerechnet, die kleinste nahe der besten gewählt),
- die Anpassung endet, sobald sich die Likelihood kaum noch ändert (relativ unter 10⁻⁵), statt nach fester Schrittzahl,
- die Merkmale (nicht Stunde × Tagtyp) sind schwach zu null geschrumpft (Ridge 1, etwa ein Vorwissen „Faktor zwischen e⁻² und e²“).
  Ohne diese Schrumpfung überschätzen kleine Gruppen mit wenigen Regenstunden ihren Regeneffekt so stark, dass die Vorhersage
  ungesehener Wochen zusammenbricht. Ein Vergleichslauf mit der alten, sehr schwachen Schrumpfung (0,01) ergab dasselbe Bild (81 von
  119 Abschnitten mit mehreren Gruppen, dieselben gesicherten Effekte) bei dreifacher Rechenzeit.

Die Faktoren der sehr langsamen Gruppe fallen dadurch kleiner aus als in der Forschungsauswertung (Regen ab 2 mm ×19 statt ×43), die
Richtungen bleiben. Zwei Befunde der Forschungsauswertung bestätigt die Auswertung je Abschnitt bisher nicht: den Ferieneffekt der
langsamen Gruppe und den Schneeeffekt der schnellen Gruppe (×0,78, 95-%-Bereich 0,70–0,88, aber nicht deutlich genug gegen das Placebo).

**Rechenzeit und Zwischenspeicher.** Jeder Abschnitt wird einzeln gerechnet und im Zwischenspeicher abgelegt: Ebene „verhalten“ (Modell
und Placebo; Schlüssel: Inhalt der Stundentabelle des Abschnitts, Tempolimit, `verhalten.py`) und Ebene „vorlagen“ (zusätzlich die
Vorlagen aus dem Register). Ändert sich die Bruchsuche an anderer Stelle der Messreihe oder kommen neue Dateien hinzu, rechnet nur, was
sich geändert hat. Lokal (8 Prozesse) dauert ein Lauf ohne Zwischenspeicher knapp 5 Minuten, mit vollem Zwischenspeicher 7 Sekunden.
Ändert sich `verhalten.py`, rechnet alles neu.

### Drei Ebenen und ihre Namen

- **A-Gruppen** (Abschnitt): das Ergebnis des Modells, benannt `A2·3` (Abschnitt 2, Gruppe 3 nach Tempo geordnet), seitenübergreifend
  mit der Auslesung davor (`a-…/A2·3`). Diese Namen sind nicht stabil: Neue Daten können Abschnitte und Gruppen verschieben.
- **MS-Gruppen** (Messstelle, eine Standortseite mit allen Auslesungen und Fahrtrichtungen): A-Gruppen derselben Seite aus verschiedenen
  Abschnitten oder Auswertungen, die sich entsprechen: gleiche Art, Profil-Kosinus mindestens 0,9 und Korrelation des Verhaltens
  (z-Werte der Unterschiede zur Hauptgruppe) mindestens 0,5. Name `MS-<Seite>-<Buchstabe der Stadtgruppe><Nummer>`, `x` statt des
  Buchstabens, wenn die Stadtgruppe nicht gefunden ist. Mit diesen strengen Schwellen gibt es 6 MS-Gruppen an 5 Standorten (5 sehr
  langsam, 1 schnell).
- **S-Gruppen** (Stadt): je Art alle belastbaren A-Gruppen (Anteil ab 2 %, Profil zwischen geraden und ungeraden Wochen stabil). Ihr
  Verhalten ist die Metaanalyse der Unterschiede zur Hauptgruppe am selben Ort, verglichen mit dem Placebo. **Gefunden** heißt: an
  mindestens 3 Standorten und mindestens ein gesicherter Effekt, der im Placebo geprüft ist (die Verkehrsmenge zählt dafür nicht, sie ist im
  Placebo nicht verschoben).

Die IDs der Stadtgruppen stehen im **Register** `belege/verhaltensgruppen-register.json` und werden nie wiederverwendet: Buchstabe der
Tempolage bei der Aufnahme (R sehr langsam, L langsam, M nahe der Hauptgruppe, F schneller) und eine laufende Nummer. Eine Art ohne
Eintrag bekommt mit `stadtgruppen.py --register-schreiben` eine neue ID; eine stillgelegte ID bleibt im Register und wird nicht neu
vergeben. Das Register enthält außerdem die von Hand gepflegte **Deutung** mit Stufe (Hypothese, gestützt, tragfähig), Kriterien und
Belegen. Ab „tragfähig“ ersetzt die Deutung den Namen in der Anzeige („Regenphantome (S-R1)“), sonst steht sie daneben
(„S-F1 (Hypothese: Freie Fahrt)“).

**Beziehungen** stehen neben dem Namen, nicht in ihm: „A2·1 – assoziiert mit MS-…-R1, korreliert mit S-R1 (77 %)“. Assoziiert heißt:
Mitglied der MS-Gruppe; korreliert nennt die Korrelation des Verhaltens mit dem der Stadtgruppe. Im Median korrelieren die sehr
langsamen Gruppen mit S-R1 zu 0,77, die schnellen mit S-F1 nur zu 0,18: S-F1 hat kaum ausgeprägtes Verhalten, die Korrelation ist dort
wenig aussagekräftig.

### Ergebnis

143 Abschnitte, 119 mit Modell (mindestens 14 Tage und 5.000 Fahrten in Stunden mit Wetterdaten), davon 81 mit mehr als einer Gruppe;
im Placebo 53.

| Stadtgruppe | Gruppen (Standorte) | Placebo | Modus, Anteil (Median) | Gesichert |
| --- | --- | --- | --- | --- |
| Regenphantome (S-R1), tragfähig | 60 (43) | 26 | 9 km/h, 10 % | Regen 0,1–0,5 mm ×3,3, 0,5–2 mm ×8,2, ab 2 mm ×19; Dunkelheit ×0,82; 10 Grad wärmer ×0,79; bei 2,7-mal so viel Verkehr ×0,29 (ohne Placebo-Vergleich) |
| S-F1 (Hypothese: Freie Fahrt) | 57 (39) | 36 | 39 km/h, 25 % | Dämmerung ×0,91; Verkehrsmenge ohne Einfluss (×1,02, 0,92–1,12) |
| S-M1 (ohne Deutung), nicht gefunden | 12 (12) | 12 | 42 km/h, 32 % | nur Verkehrsmenge ×0,60 (ohne Placebo-Vergleich) |
| S-L1 (Hypothese: Radfahrende), nicht gefunden | 8 (8) | 3 | 23 km/h, 31 % | nichts |

### Stadt-Vorlagen für Abschnitte ohne eigene Gruppe

Abschnitte, die eine Stadtgruppe nicht selbst als Gruppe haben, werden mit ihrem Profil geprüft (*partielles Poolen*): Die Form kommt
aus dem Register (sehr langsam in absoluten km/h, sonst relativ zum häufigsten Tempo des Abschnitts ab 12 km/h), Menge und Verhalten
schätzt der Abschnitt selbst. Die Vorlage gilt als **lokal nachgewiesen**, wenn sie die Vorhersage ungesehener Wochen um mindestens
0,002 nats je Fahrt verbessert und mindestens 2 % ausmacht. Mehrere Vorlagen werden nacheinander aufgenommen (die mit dem größten
Gewinn zuerst, die übrigen gegen das erweiterte Modell geprüft); sonst „gewinnt“ jede Vorlage, nur weil sie aufnimmt, was eine andere,
fehlende Gruppe erklären würde. Das geht auch in kürzeren Abschnitten (ab 7 Tagen und 1.000 Fahrten). Noch kürzere Abschnitte bekommen nur die
**Erwartung** nach der Stadtebene (Anteil im Median und Spanne der mittleren Hälfte), ausdrücklich keine Messung.

| Vorlage | geprüft | lokal nachgewiesen | nur erwartet |
| --- | --- | --- | --- |
| Regenphantome (S-R1) | 71 | 3 | 14 |
| S-F1 | 74 | 27 | 14 |
| S-M1 (nicht gefunden, nur zum Vergleich) | 117 | 9 | – |
| S-L1 (nicht gefunden, nur zum Vergleich) | 121 | 12 | – |

Von den 24 Abschnitten ohne eigenes Modell hat die Prüfung in 8 eine Stadtgruppe lokal nachgewiesen. Die Vorlagen nicht gefundener
Stadtgruppen zeigen, wie oft eine Vorlage ohne eigenes Verhalten „trägt“ (8–10 %); bei S-F1 sind es 36 %. Einen Placebo-Durchgang für die
Vorlagen gibt es noch nicht; „lokal nachgewiesen“ ist deshalb schwächer als eine eigene Gruppe.

### Richtung gehend, feste Deutungen, Vergleichsprofile und Reihen

**Richtung gehend.** Seit Dezember 2026 bekommt auch die Richtung gehend eines Geräts (Gegenverkehr, [dsd-format.md](dsd-format.md)) eigene
Verhaltensgruppen, getrennt von der Richtung kommend und mit eigener Hauptgruppe. Sie gehen in die Stadtgruppen ein wie jede andere Seite
(Schlüssel mit `|gehend`). Stand 04.12.2026: 156 Abschnitte, 141 mit Modell, davon 38 in Richtung gehend.

**Feste Deutung einer A-Gruppe** (`abschnittsdeutungen` im Register): Eine einzelne Gruppe bekommt von Hand eine Deutung mit Stufe
„belegt“, wenn Tatsachen außerhalb der Messung sie tragen. Bisher eine: die Hauptgruppe der Richtung gehend der Breiten Straße 2026
(`e-115-breite-strasse-20`, Abschnitt 1, 17 km/h, 77 %) als **Radverkehr**. Belege: Standort laut Beschluss des BZA I vom 05.03.2026
„in Höhe Kreuzschule, FR Innenstadt“; dort laut OpenStreetMap Einbahnstraße mit Freigabe für Räder in Gegenrichtung; die Verwaltung
schreibt in 69/0484/2026, dass der Radverkehr aus der Gegenrichtung mitgemessen wird. Die Deutung gilt nur für diese Gruppe.

**Vergleichsprofil** (`vergleichsprofile`, bisher VP1): das Profil einer gedeuteten A-Gruppe, in allen Abschnitten als Vorlage geprüft
wie die Stadt-Vorlagen. Wo es lokal nachgewiesen ist, gibt es dort Verkehr mit diesem Profil und eigenem Verhalten; die Deutung der
Quelle überträgt das nicht. Ein Placebo für Vorlagen fehlt; „gesichert“ heißt hier nur deutlich von 1 verschieden. VP1 ist in 18 von
143 geprüften Abschnitten nachgewiesen (15 Standorte, Anteil im Median 15 %), fast nur bei Tempo 30 (16 von 105; Tempo 40/50: 1 von 32),
an keinem der 10 Abschnitte mit Tempo 30, höchstens 2 km Abstand zur Innenstadt und ähnlicher Verkehrsmenge
(`tools/verhalten/radverkehr.py`). Wo die Vorlage nur wenige Prozent ausmacht, sind ihre Faktoren nicht verwertbar (etwa Regen ×0,02):
Sie überlappt mit Rauschen und Hauptgruppe.

**Reihen** (`reihen` im Register, Daten in `belege/zaehlstellen.json`, [zaehlstellen.md](zaehlstellen.md)): Radzählstellen, Deutung
„Radverkehr“, Stufe „belegt“. Sie haben kein Profil, nur Verhalten, und sind Bezug für das Verhalten von Gruppen im selben Zeitraum.

**Verkehrsdichte und absolutes Verhalten.** Das Merkmal `dichte_log` zählt die Fahrzeuge der eigenen Seite. Macht eine Gruppe den
Großteil davon aus, erklärt die Dichte ihre Schwankung, und ihr Wettereffekt verschwindet: Die Radgruppe der Breiten Straße hat im
Modell Regen 0,5–2 mm ×0,98. Für den Vergleich mit Zählstellen wird deshalb ohne Dichte gerechnet (feste Profile aus dem Modell, Mengen
neu geschätzt, `tools/verhalten/reihen.py`). Im selben Zeitraum:

| Reihe oder Gruppe | Zeitraum | Regen 0,1–0,5 mm | Regen 0,5–2 mm | Nacht | Werktag zu Sonntag |
| --- | --- | --- | --- | --- | --- |
| Breite Straße gehend, Hauptgruppe (17 km/h) | 15.04.–04.07.2026 | ×0,85 | ×0,69 (0,60–0,79) | ×1,03 | 2,3 |
| Z-MEE Meerbusch | 15.04.–04.07.2026 | ×0,48 | ×0,30 | ×0,29 | 0,7 |
| Breite Straße gehend, Hauptgruppe (17 km/h) | 03.07.–02.08.2026 | ×0,78 | ×0,45 (0,24–0,83) | ×0,86 | 2,4 |
| Z-RS5 Hammer Landstraße | 03.07.–02.08.2026 | ×0,75 | ×0,50 (0,46–0,55) | ×0,79 | 1,1 |
| Breite Straße gehend, Hauptgruppe (15 km/h) | 10.05.–18.07.2023 | ×0,97 | ×0,65 (0,52–0,82) | ×1,12 | 2,0 |
| Breite Straße kommend, langsame Gruppe (17 km/h) | 10.05.–18.07.2023 | ×0,96 | ×0,67 | ×0,94 | 1,9 |
| Z-MEE Meerbusch | 10.05.–18.07.2023 | ×0,69 | ×0,46 | ×0,39 | 0,5 |

Regen ab 2 mm ist nicht vergleichbar: Die Zählstellen sinken auf ×0,23–0,29, die Radgruppe der Breiten Straße nicht (×0,94 und ×1,03).
Dort wachsen zugleich die Regenphantome stark (2026 als Gruppe „langsam, 13 km/h“, weil das Gerät erst ab 8 km/h misst). Eine
zusätzliche Gruppe mit der Form von S-R1 senkt den Effekt der Radgruppe ab 2 mm (×0,77), verschlechtert aber die Vorhersage ungesehener
Wochen; sie wird deshalb nicht übernommen.

Wie stark eine Gruppe an den Kfz-Verkehr gekoppelt ist (Faktor auf die Kfz-Menge derselben Stunde, Gegenprobe um eine Woche verschoben),
trennt die Verkehrsmittel nicht: Auch die Hauptgruppen in Richtung gehend sind an den Kfz-Verkehr der Richtung kommend kaum gekoppelt (Median 0,08).
Gegenrichtungen haben keinen Grund, über ihren eigenen Tagesgang hinaus gemeinsam zu schwanken. Der passende Bezug für Teilgruppen
eines Stroms wäre dieselbe Fahrtrichtung, und dort verfälscht die Temposchwelle eines Kfz-Index das Ergebnis.

### Signalquellen und Fremdsignale

Eine Messung ist eine Mischung mehrerer Signalquellen, jede mit eigenem Profil, Tagesgang und Verhalten bei Wetter und Licht. Das
Register ordnet Gruppen, Deutungen und Reihen einer **Kategorie** zu (Feld `kategorie`, von Hand gepflegt wie die Deutung, `null` = offen):

| Kategorie | Quelle | Kennzeichen | Prüfung | Bisher |
| --- | --- | --- | --- | --- |
| 0 | Rauschen (Echos, Gerätefehler) | weder Tagesgang noch Wetter | gleichmäßige Rate aus trockenen Stunden ([rauschen.md](rauschen.md)) | Rauschboden, im Abzug |
| 1 | Wetterphänomene (Regen, vielleicht Wind) | Wetter erklärt die Menge | Placebo mit verschobenem Wetter | S-R1 (Regenphantome) |
| 2 | menschengemacht | folgt dem Kalender der Menschen: Uhrzeit statt Sonnenstand, Zeitumstellung, Ferien, Feiertage | Ferien- und Feiertagseffekt; Zeitumstellung ([Kalender](#menschlicher-kalender)) | – |
| 2A | Kraftfahrzeuge der Messstraße, geradeaus | Menge kaum wetterabhängig (das Tempo kann es sein) | absoluter Regeneffekt nahe 1 | Kfz-Hauptgruppen (ohne Beleg, dass sie rein sind) |
| 2B | Rad- und Fußverkehr | Menge hängt an Wetter und Licht | absoluter Regeneffekt deutlich unter 1 | Breite Straße gehend 2026 (Rad, belegt); Reihen Z-RS5, Z-MEE |
| 2C | Abbieger, Zufluss aus Nebenstraßen | eigener Tagesgang, Profil verzerrt (schräg, beschleunigend) | Geometrie: Kreuzung im Radarfeld ([kreuzungen.md](kreuzungen.md)) | Steinhausstraße, Rosellener Kirchstraße, Kaarster Straße, 8–12 km/h (Hypothesen) |
| 2D | Querverkehr (Fremdsignal) | wie 2C, aber nicht auf der Messstraße | Geometrie, Wochenmuster, Stufen unten | Bauerbahn 2024 unter 8 km/h (Hypothese); Martinstraße 2026, 8–12 km/h kommend (gestützt), gehend als Mischung mit 2C (Hypothese) |
| F | Messfilter: Sperrzeit, Erfassungsgrenze `V(min)`, Reichweite | entfernen Signale, abhängig von der Dichte | negative Kopplung an den Verkehr ([totzeit.md](totzeit.md)) | – |
| X | unbekannt | klares Verhalten, passt in keine Kategorie | – | – |

Zwei Unterscheidungen sind dabei wichtig:

- **Menge oder Tempo.** Wetter kann die Menge einer Quelle ändern (weniger Räder bei Regen, 2B) oder ihr Tempo (Kfz bei Nässe oder Glätte,
  2A). Im Gruppenmodell erscheint ein langsameres Tempo als Verschiebung zwischen Gruppen, nicht als eigene Quelle.
- **Absolut oder relativ.** Das Hauptmodell misst Wettereffekte bei gleicher Dichte, also relativ zum übrigen Verkehr derselben Seite. Für
  die Kategorien 2A und 2B zählt die absolute Menge ([Absolutes Verhalten](#absolutes-verhalten)).

Biegen Fahrzeuge im Radarfeld in die Straße ein, beginnt ihre Messung schon langsam und schräg (2C). Wer erst nach der Messung abbiegt,
wurde vorher mit normalem Tempo erfasst. Querverkehr erscheint schräg zur Sichtlinie stark verlangsamt (v · cos Winkel,
[dsd-format.md](dsd-format.md#gerät-laut-hersteller)).

Welche Gruppe zu welcher Quelle gehört, ist eine Deutung. Sie hängt an Lage und Blickrichtung des Geräts, an der Geometrie der Straßen
und am Verhalten der Gruppe. Besonders wertvoll sind gefilterte Messungen, in denen eine Quelle fehlt, wie die Richtung gehend der Breiten
Straße ohne Kraftfahrzeuge.

**Deutung eines Tempobereichs** (`abschnittsdeutungen` mit `bereich_kmh`): Trennt das Modell ein Signal nicht als eigene Gruppe ab
(weil es zusammen mit Phantomen und Verkehr in einer Gruppe steckt), gilt die Deutung für einen Tempobereich des Abschnitts statt für eine
Gruppe. Der Abschnitt „Verhaltensgruppen“ zeigt sie unter der Tabelle des Abschnitts.

**Fremdsignal, Stufen:**

| Stufe | Bedingungen |
| --- | --- |
| Fundstelle | Messwerte unter 8 km/h (bei `V(min)` ab 8 km/h: `V(min)` bis `V(min)` + 4 km/h), im Mittel mindestens 1 je trockener Tagesstunde; Nacht (0–4 Uhr) zu Tag (10–18 Uhr) in trockenen Stunden unter 0,5; Sonntag zu Werktag weicht vom eigenen Verkehr (ab 14 km/h) um mindestens den Faktor 1,25 ab; Faktor auf den eigenen Verkehr derselben Stunde höchstens 0,3 (Gegenprobe um eine Woche verschoben) |
| Hypothese | dazu eine benannte Quelle mit Mechanismus: eine Straße oder Kreuzung in Reichweite des Geräts, deren Verkehr im Tempobereich erscheinen kann |
| gestützt | dazu die Geometrie mit Quelle (Standort, Blickrichtung, Entfernung): die Quelle liegt im Blickfeld, Winkel und Tempo passen zum Tempobereich; und unter den Erklärungen vor Ort passt die Quelle am besten (siehe unten) |
| belegt | dazu eine gleichzeitige Messung auf der Quelle, deren Abweichungen vom üblichen Tagesgang (je Stunde und Tag) mit dem Signal mitgehen, gegen eine verschobene Gegenprobe |

**Ein Fremdsignal braucht eine Herkunft.** Ohne Mechanismus kann keine andere Straße im Stadtgebiet ein Signal am Gerät erzeugen. Die
Frage ist darum nie „welche Straße der Stadt hat diesen Tagesgang?“, sondern: Was erklärt das Signal vor Ort besser, die benannte Quelle
(2D), eine andere Kategorie der Messstraße selbst (2B Rad- und Fußverkehr, 2C Abbieger) oder keines davon (X)? Als Formen dienen der
Tagesgang einer Messung auf der Quelle (auch aus einer anderen Zeit), der eigene Verkehr (auch Stellvertreter für 2C, die nach dem
Abbiegen zum eigenen Verkehr gehören) und belegter Radverkehr (Reihen, Radgruppe der Breiten Straße).

Die Ähnlichkeit zweier Tagesgänge allein trägt wenig: Der Kfz-Verkehr hat an fast allen Messstellen eine ähnliche Form (Korrelation im
Median 0,86). Der Index des eigenen Verkehrs muss oberhalb des Ausläufers des langsamen Signals liegen; sonst zählt der Ausläufer mit
und erzeugt eine Scheinkopplung (Bauerbahn: 0,79 mit Index ab 8 km/h, −0,07 ab 14 km/h).

**Kreuzungen aus OpenStreetMap** (`tools/osm_kreuzungen.py`): listet für einen Standort und die Messstraße die Kreuzungen mit
Entfernung, Peilung und Winkel (Overpass API), dazu je Richtung die möglichen Ströme nach [kreuzungen.md](kreuzungen.md). Die Werte werden von Hand in `belege/osm.json` übernommen
(ODbL, getrennt von den übrigen Belegen; [standorte.md](standorte.md)). Brauchbar ist das nur bei genauem Standort: Bei „Mitte der Straße“ ist die Entfernung zur Kreuzung offen.

**Prüfung aller Abschnitte** (`tools/verhalten/fremdsignal.py`, Stand 05.12.2026): Misst ein Gerät erst ab `V(min)` von 8 km/h oder
mehr, prüft das Werkzeug statt „unter 8 km/h“ den Bereich `V(min)` bis `V(min)` + 4 km/h und nimmt den eigenen Verkehr ab `V(min)` + 8 km/h.
Von 141 Abschnitten haben 111 ein messbares Signal (63 davon ab `V(min)`). 109 haben einen Tagesgang, 67 ein anderes Wochenmuster als der
eigene Verkehr, 86 sind nicht an ihn gekoppelt. **51 sind Fundstellen** (alle Bedingungen erfüllt), 29 davon ab `V(min)`. Zur Hypothese
fehlt ihnen meist die benannte Quelle. Viele Fälle sind deutlich negativ an den eigenen Verkehr gekoppelt (bis −3,1): In vollen Stunden gibt es weniger langsame
Werte. Das passt zur Sperrzeit des Geräts, die Ziele verschluckt (Kategorie F). Mit einer Kopplung zwischen −0,3 und 0,3 bleiben 22.
Die Bedingungen trennen Querverkehr nicht von Fußverkehr (3–6 km/h, ebenfalls mit Tagesgang). Das bleibt eine Frage der Geometrie und
des Tagesgangs der Quelle.

Bisher als Deutung im Register: **Bauerbahn 2024, Messwerte unter 8 km/h, Fremdsignal, Hypothese** und **Martinstraße 2026, 8 bis 12 km/h, Fremdsignal, gestützt** (unten). Dazu als Hypothesen: Martinstraße 2026 in Richtung gehend, 8–12 km/h (Mischung aus Querverkehr und Verkehr der Martinstraße), sowie die Einmündungen an Steinhausstraße, Rosellener Kirchstraße und Kaarster Straße (Einbieger und Abbieger, 2C).

| | unter 8 km/h | ab 8 km/h |
| --- | --- | --- |
| je Stunde | 14,8 | 7,6 |
| Nacht zu Tag (trocken) | 0,10 | 0,02 |
| Sonntag zu Werktag | 0,77 | 1,05 |
| Regen 0,5–2 mm | ×8,8 (Phantome) | – |

Die Kreuzung mit der Rheydter Straße (L 381, Ampel) liegt rund 75–90 m vom vermuteten Standort, im Winkel von etwa 63–70°. Das ist
die Grenze der Reichweite laut Hersteller (min. 80 m, typ. 100 m). Bei diesem Winkel erscheinen 50 km/h als 17–22 km/h und 10–15 km/h
(Bremsen und Anfahren an der Ampel) als 3–7 km/h. Für „gestützt“
fehlen Blickrichtung und genauer Standort; Fußverkehr ist nicht ausgeschlossen. Der Rauschabzug nimmt an der Bauerbahn 54 % der
Messwerte heraus (gleichmäßiger Boden und Regen). Was mit dem Tagesgang des eigenen Verkehrs geht, bleibt als „echte langsame Fahrer“ drin.

**Martinstraße 2026** (`e-116-martinstrasse-dsd16734-tempo30-8`, kommend). Das Gerät misst ab 8 km/h. Bei 8–12 km/h liegt ein eigener
Gipfel, durch eine Senke vom Verkehr der Martinstraße (18–24 km/h) getrennt. Es ist das stärkste Signal dieser Art in allen
Abschnitten.

| | 8 bis 12 km/h | ab 16 km/h |
| --- | --- | --- |
| je trockener Tagstunde | 30,9 | 51,9 |
| Nacht zu Tag (trocken) | 0,13 | 0,04 |
| Sonntag zu Werktag | 0,80 | 0,49 |
| Kopplung an den Verkehr ab 16 km/h | 0,01 (Gegenprobe 0,01) | – |

Der Standort (Laterne) und die Blickrichtung zur Vereinsstraße sind von Hand angegeben. Laut OpenStreetMap liegt die Kreuzung 48 m vor
dem Display, die Straßen kreuzen sich im Winkel von 78° (© OpenStreetMap-Mitwirkende, `belege/osm.json`, `tools/osm_kreuzungen.py`). Bei 78°
erscheinen 30–50 km/h an der Kreuzung als 6–10 km/h, etwas neben der Sichtachse als mehr. Damit
ist die Stufe **gestützt** erreicht.

**Erklärungen vor Ort.** Das langsame Signal wird als Konstante plus Form des eigenen Verkehrs plus Kandidatenform angepasst (Poisson,
72 Zellen Stunde × Tagtyp, trockene Stunden ohne Ferien). Die Vereinsstraße wurde im September und Oktober 2024 gemessen
(`e-10-2024-vereinsstrasse-dsd14180-tempo40`, nicht gleichzeitig). Die Radformen stammen von anderen Orten.

| Kandidat | Gewinn gegenüber nur eigenem Verkehr | Anteile Konstante / eigen / Kandidat | Sonntag zu Werktag der Form |
| --- | --- | --- | --- |
| Vereinsstraße (2D) | 1.740 nats | 13 % / 0 % / 87 % | 0,70 |
| Radzählstelle RS5, Juli 2026 (2B) | 1.363 nats | 17 % / 13 % / 70 % | 0,92 |
| Radzählstelle Meerbusch, April bis Juli 2026 (2B) | 1.150 nats | 28 % / 24 % / 48 % | 1,39 |
| Breite Straße gehend 2026, Radverkehr (2B) | 291 nats | 31 % / 35 % / 34 % | 0,42 |
| Vereinsstraße und RS5 zusammen | 1.810 nats | 12 % / 0 % / 64 % / 24 % | – |
| Vereinsstraße und Meerbusch zusammen | 1.822 nats | 15 % / 0 % / 68 % / 17 % | – |

Das Signal selbst hat Sonntag zu Werktag 0,85. Die Vereinsstraße erklärt es allein am besten. Der eigene Verkehr, und mit ihm Abbieger
in die Martinstraße (2C), trägt daneben nichts bei. Eine Radform zusätzlich verbessert die Anpassung um 70–80 nats mit 17–24 % Anteil.
Querverkehr der Vereinsstraße ist damit die plausibelste Erklärung, ein kleinerer Anteil Rad- oder Fußverkehr ist möglich. Für „belegt“
fehlt eine gleichzeitige Messung auf der Vereinsstraße.

Die Richtung gehend hat bei 8–12 km/h sogar 74 Werte je Stunde. Sie folgen aber dem Wochenmuster des eigenen Verkehrs (Sonntag 0,58 gegen
0,56); sie sind keine Fundstelle.

**Regen und Reichweite.** Im Gruppenmodell steckt das Signal in Richtung kommend in der Gruppe „Rauschen“ (11 km/h, 33 %), die bei leichtem Regen
absolut auf ×0,70 sinkt. Genauer: Je Regenklasse wird das Signal als Phantome ohne Tagesform plus Querverkehr mit der trockenen
Tagesform angepasst (μ = p + q · Form je Stunde, ohne Ferien, Spanne 5–95 % aus 200 Bootstrap-Ziehungen über Tage):

| Regen | Querverkehr 8–12 km/h | Phantome | eigener Verkehr ab 16 km/h | Querverkehr zu eigenem Verkehr |
| --- | --- | --- | --- | --- |
| 0,1–0,5 mm | ×0,95 (0,87–1,05) | 0 je Stunde | ×1,04 | ×0,92 (0,83–1,04) |
| 0,5–2 mm | ×0,78 (0,71–0,83) | 0 je Stunde | ×1,03 | ×0,76 (0,69–0,83) |
| ab 2 mm | ×0,45 (0,21–0,64) | 5,3 je Stunde | ×1,02 | ×0,44 (0,21–0,64) |

Der Querverkehr sinkt mit der Regenmenge, der eigene Verkehr nicht. Mögliche Gründe:

- *Radanteil:* Ein Anteil von 17–24 % Rad (oben), der bei starkem Regen wie an den Zählstellen auf etwa ×0,25 fällt, senkt das
  Signal nur auf etwa ×0,85. Das reicht für ×0,45 nicht.
- *Langsamer bei Nässe:* Rutschten Fahrzeuge unter die Messgrenze von 8 km/h, müsste der Anteil bei 8–10 km/h steigen. Er sinkt
  leicht (8–10 zu 10–12 km/h tags: trocken 0,93, 0,5–2 mm 0,83).
- *Kürzere Reichweite bei Nässe* (Wasserfilm auf der Abdeckung, Echos der Tropfen; die Dämpfung in der Luft ist bei 24 GHz auf
  100 m sehr klein): träfe ferne, schräg gesehene Ziele wie den Querverkehr in 50 m, nicht aber Fahrzeuge, die bis vor das Gerät fahren.
  Das passt zum Befund; ab 2 mm sähe das Gerät dann nur noch etwa die Hälfte des Querverkehrs.

Das DSD-Format speichert nur Tempo und Zeitpunkt, keine Entfernung, Länge oder Klasse ([dsd-format.md](dsd-format.md)). Der
Zusammenhang mit der Entfernung lässt sich nur über mehrere Quellen in bekanntem Abstand eingrenzen. An der Bauerbahn geht das
nicht: Phantome und Querverkehr liegen dort im selben Tempobereich (2–6 km/h), und ab 0,5 mm Regen überdecken die Phantome den
Querverkehr. Bei den übrigen Fundstellen unter 8 km/h ist es genauso. Brauchbar sind nur Bereiche ab `V(min)` mit wenig Phantomen.
Mit Ortsangaben aus den Beschlüssen der Bezirksausschüsse (`belege/standort-hinweise.json`, Stand 05.12.2026) liegen drei davon nahe
an einer Einmündung (OpenStreetMap, vom vermuteten Standort aus, ±60 m):

| Fundstelle, 8–12 km/h | Einmündung | Werte je Stunde | Regen 0,1–0,5 mm | 0,5–2 mm | ab 2 mm |
| --- | --- | --- | --- | --- | --- |
| Martinstraße 2026 (zum Vergleich, Standort ±10 m) | Vereinsstraße, 48 m | 21,0 | ×0,95 (0,87–1,05) | ×0,78 (0,71–0,83) | ×0,45 (0,21–0,64) |
| Steinhausstraße 2024 | Karl-Schorn-Straße, etwa 25 m | 1,8 | ×0,98 (0,85–1,07) | ×1,37 (0,78–1,87) | nicht trennbar |
| Rosellener Kirchstraße 2025/26 | Rosellener Schulstraße, etwa 26 m | 2,5 | ×0,80 (0,66–0,88) | ×0,84 (0,65–1,04) | nicht trennbar |
| Kaarster Straße 2025 | Brücke, etwa 29 m | 1,6 | ×0,55 (0–1,27) | nicht trennbar | nicht trennbar |

Die nahen Einmündungen sind kleine Wohnstraßen mit wenig Verkehr; die Signale sind entsprechend schwach und die Spannen weit.
Eine Abhängigkeit von der Entfernung lässt sich daraus nicht ablesen: Die Steinhausstraße sinkt nicht, die Rosellener Kirchstraße
schon bei leichtem Regen. Für Mühlenstraße und Einsteinstraße nennen die Beschlüsse nur die Straße.

### Absolutes Verhalten

Seit 05.12.2026 schätzt `verhalten.py` für jede Gruppe zusätzlich die Faktoren **ohne Dichte** (`effekte_absolut`, `se_absolut`):
Profile fest aus dem Modell, Merkmal `dichte_log` auf 0, Mengen neu geschätzt (`absolut()` in `verhalten.py`). Diese Faktoren
beschreiben die Menge der Gruppe selbst, nicht ihren Anteil am Verkehr derselben Seite. Der Abschnitt „Verhaltensgruppen“ zeigt Regen 0,5–2 mm
und Ferien in der Spalte „Absolut“; die Stadtgruppen-Daten führen alle Faktoren je A-Gruppe (`effekte_absolut` mit Faktor und z).

Stand 05.12.2026, 308 belastbare Gruppen in geprüften Abschnitten, Median (Quartile) der absoluten Faktoren:

| Seite, Art | Gruppen | Regen 0,5–2 mm | Ferien | Nacht (Licht) |
| --- | --- | --- | --- | --- |
| kommend, Hauptgruppe | 103 | ×0,96 (0,89–1,06) | ×0,94 (0,86–1,00) | ×0,94 |
| kommend, schnell | 48 | ×0,93 (0,83–1,00) | ×1,03 | ×0,93 |
| kommend, langsam und etwas langsamer | 19 | ×1,01–1,02 | ×0,78–0,83 | ×0,93–1,20 |
| gehend, Hauptgruppe | 38 | ×0,97 (0,87–1,24) | ×0,93 | ×0,91 |
| Rauschen, beide Richtungen | 78 | ×7,9–10,4 (Phantome) | ×0,78–0,93 | ×0,81 |

Die Hauptgruppen ändern ihre Menge bei Regen kaum. Das passt zu Kategorie 2A, beweist aber nicht, dass sie rein sind.

**Tempo statt Menge.** Ein absoluter Rückgang bei Regen heißt noch nicht 2B. An sieben Abschnitten sinkt die schnelle Gruppe bei Regen
auf ×0,56–0,74. Gleichzeitig wächst die Hauptgruppe daneben (bis ×1,23). Die Summe der Gruppen ohne Rauschen bleibt dann bei
×0,82–0,99: Die Fahrzeuge fahren bei Nässe langsamer und wechseln die Gruppe. Ein Hinweis auf 2B braucht deshalb einen Rückgang, den
keine Nachbargruppe auffängt, und weitere Kennzeichen (Tempo, Ferien, Licht, Wochenmuster).

**Gruppen langsamer als die Hauptgruppe, mit Mengenrückgang bei Regen und in den Ferien** (absolut, Regen höchstens ×0,8, beide
mindestens zwei Standardfehler unter 1; die Hauptgruppe der Breiten Straße 2026 gehend zum Vergleich):

| Gruppe | Modus | Regen 0,5–2 mm | Ferien | Stand |
| --- | --- | --- | --- | --- |
| Breite Straße 2026, gehend, Hauptgruppe | 17 km/h | ×0,65 | ×0,74 | Radverkehr, belegt |
| Breite Straße 2023, kommend, langsam | 17 km/h | ×0,67 | ×0,78 | – |
| Martinstraße 2026, kommend, etwas langsamer | 19 km/h | ×0,72 | ×0,71 | – |
| Thywissenstraße 2022, kommend, Abschnitt 2, langsam | 17 km/h | ×0,79 | ×0,74 | – |
| Preußenstraße 2025, gehend, etwas langsamer | 29 km/h | ×0,67 | ×0,71 | – |

Diese Liste ist eine Fundstelle, keine Deutung. Ein Eintrag im Register braucht Tatsachen außerhalb der Messung (Lage, Radweg,
Verwaltung).

### Menschlicher Kalender

Kategorie 2 folgt der Uhr der Menschen. Der schärfste Test dafür ist die **Zeitumstellung**: Der Sonnenstand springt nicht, die Uhr
schon. `tools/verhalten/zeitumstellung.py` nimmt jeden Abschnitt (beide Richtungen), der eine Umstellung mit mindestens 10 Tagen
davor und danach enthält. Je Tempobereich wird der Tagesgang in trockenen Stunden im Fenster von 28 Tagen um die Umstellung zweimal
angepasst (Poisson, Tag × Stunde, je Tagtyp Werktag, Ferienwerktag, Wochenende/Feiertag eine Form): einmal nach Ortszeit, einmal nach
UTC-Stunde. Beide Modelle haben gleich viele Parameter; der Unterschied der Log-Likelihood Δ sagt, welcher Takt besser passt.

Als **Maßstab** dient dieselbe Rechnung an einem Scheindatum vier Wochen vorher. Dort springt keine Uhr, und jede ausgedachte
Verschiebung verliert. Δ(Maßstab) zeigt, wie deutlich die Form eines Bereichs eine Stunde Versatz überhaupt verrät. Die Kennzahl
`ortszeit` = Δ / Δ(Maßstab) ist 1, wenn ein Signal ganz der Uhr folgt, −1, wenn ganz dem Sonnenstand, und 0, wenn es keine
Tagesform hat oder beides mischt.

Stand 05.12.2026 (Stundentabellen aller Einsätze vor dem Rauschabzug):

| Tempobereich | Fälle | Ortszeit besser | UTC besser | `ortszeit` Median (Quartile) |
| --- | --- | --- | --- | --- |
| ab 14 km/h | 48 | 46 | 2 | 0,86 (0,66–1,03) |
| 8 bis 14 km/h | 47 | 38 | 6 | 0,72 (0,40–1,08) |
| unter 8 km/h | 23 | 18 | 5 | 0,65 (0,37–1,23) |

Der Verkehr ab 14 km/h folgt fast überall der Uhr. Die beiden Fälle mit UTC sind beide Richtungen der Kruppstraße 2022. Dort
meldet schon die Uhrprüfung nach der Umstellung am 30.10.2022 eine Abweichung von −105 Minuten ([uhr-bewertung.md](uhr-bewertung.md)).
Der Test findet also auch Uhrfehler. Die langsamen Bereiche folgen der Uhr schwächer: Sie mischen Signale mit Tagesgang (Kategorie 2)
und ohne (Kategorie 0, Phantome sind durch die trockenen Stunden weitgehend draußen).

Grenzen: Ein Fenster von vier Wochen enthält auch den Wechsel der Jahreszeit; im Frühjahr 2026 liegen die Osterferien direkt hinter der
Umstellung, und dort liegt `ortszeit` auch für den Hauptverkehr nur bei 0,35–0,43. Gruppen haben keinen eigenen Stundenwert. Der
Test läuft deshalb je Tempobereich, nicht je Gruppe. Ferien- und Feiertagseffekte im Modell sind ein zweites Kennzeichen von
Kategorie 2. Sie hängen aber auch am Wetter der Ferienzeit und trennen schwächer.

### Auf den Seiten

**Nur im Labor-Modus sichtbar.** Die Verhaltensgruppen sind Forschungsstand und für Besucher ausgeblendet: der Abschnitt „Verhaltensgruppen“, die
Gruppen in der Auswahl der Analyse, die Übersichtsseite und der Abschnitt bei den großen Tabellen. Sichtbar werden sie, wenn man `?labor`
an eine Adresse der Seite hängt (etwa `…/tabelle.html?labor`); der Browser merkt sich das (`localStorage`), mit `?labor=0` ist es wieder aus.
Das ist ein Ausblenden, kein Schutz: Die Daten und Seiten sind öffentlich, und ohne JavaScript bleibt der Labor-Modus aus
(`site/labor.js`). Die Übersichtsseite ist außerdem auf `noindex` gesetzt.

- **Seite „Auswertung mit allen Filtern“:** Die Auswahl „Gruppe“ zeigt die Verhaltensgruppen des gewählten Abschnitts (bei mehreren Abschnitten erst nach
  Wahl eines Abschnitts). Für eine Auswahl aus Tageszeit und Tagen ist eine Gruppe die Summe der erwarteten Fahrten des Modells in den
  gewählten Stunden mal ihr Profil; grau stehen alle aufgezeichneten Fahrten (das Modell enthält auch den Rauschboden). Stunden ohne
  Wetterdaten fehlen im Modell.
- **Abschnitt „Verhaltensgruppen“:** je Abschnitt die A-Gruppen mit Art oder Deutung, Profil, Anteil, Stabilität, den deutlichsten Unterschieden zur
  Hauptgruppe und den Beziehungen; darunter die Stadtgruppen, die der Abschnitt nicht selbst hat (lokal nachgewiesen, nicht nachweisbar
  oder nur erwartet), und einmal je Seite die MS-Gruppen des Standorts.
- **Übersicht** `verhaltensgruppen.html`: alle Stadtgruppen mit Deutung, Stufe, Kriterien, Belegen, Verhalten mit Placebo und
  Fundstellen; `tabelle.html` nennt die gefundenen.

## Was daraus folgt

- **Gruppen lassen sich über Verhalten belegen.** Für die sehr langsame und die schnelle Gruppe ist das gelungen, für die langsame ein Anfang.
  Die bisherigen Verteilungsgruppen werden dadurch nicht bestätigt; sie sind eine andere Größe.
- **Rauschboden:** Zwei unabhängige Wege (Modell des Rauschbodens, Verhaltensgruppen) finden dieselbe Störung. Die Verhaltensgruppe könnte den
  Abzug später prüfen oder ersetzen, auch dort, wo das bisherige Modell keinen Regenanteil belegen kann.
- **Auswertungen ohne eine Gruppe:** Erst mit einer belegten Gruppe ist es sinnvoll, sie auszuschließen (etwa die langsame Gruppe bei der
  Einhaltungsquote) oder getrennt auszuwerten (etwa die schnelle Gruppe für die Gefährdung nachts).

## Grenzen

- Die Gruppen sind Teile des Verkehrs, keine Fahrzeuge: Kein einzelnes Fahrzeug wird zugeordnet.
- Die Hauptgruppe ist der Bezug; wo sie selbst Verhalten zeigt (etwa Pendler), stehen die Effekte der Nebengruppen relativ dazu.
- Die Sonnenhöhe misst das mögliche Licht, nicht das tatsächliche (Bewölkung, Straßenbeleuchtung fehlen).
- Die Gerätesperre (ein Fahrzeug je etwa 5 s) dünnt dichte Stunden aus; das trifft schnelle und langsame Gruppen gleich, verändert aber
  die Mengen in Spitzenstunden.
- Schwellen (14 Tage, 5.000 Fahrzeuge, 0,002 nats, Stabilität 0,9, Klassengrenzen 12/28 km/h) sind von Hand gewählt.

## Nachrechnen

```sh
NUMPY_PFAD=<Ordner mit numpy> python3 -I tools/verhalten/stunden.py --jobs 8     # braucht _vorschau/auswertung.json (lokal_bauen.py)
NUMPY_PFAD=... python3 -I tools/verhalten/modell.py --jobs 8                     # etwa 25 Minuten
NUMPY_PFAD=... VERHALTEN_PLACEBO=1 python3 -I tools/verhalten/modell.py --jobs 8
NUMPY_PFAD=... python3 -I tools/verhalten/stadtweit.py                            # Ergebnisse 1-4 (echte Daten)
NUMPY_PFAD=... python3 -I tools/verhalten/stadtweit.py modell_placebo.json        # Placebo
NUMPY_PFAD=... python3 -I tools/verhalten/entfernung.py [modell_placebo.json]     # Wiederkehr und Entfernung
NUMPY_PFAD=... python3 -I tools/verhalten/langsam.py                              # langsame Gruppen einzeln
NUMPY_PFAD=... VERHALTEN_DICHTE=1 python3 -I tools/verhalten/modell.py --jobs 8   # mit Verkehrsdichte -> modell_dichte.json
NUMPY_PFAD=... python3 -I tools/verhalten/stadtweit.py modell_dichte.json
NUMPY_PFAD=... python3 -I tools/verhalten/rauschboden.py                           # Vergleich mit rauschen.py
NUMPY_PFAD=... VERHALTEN_DICHTE=1 VERHALTEN_PLACEBO=1 python3 -I tools/verhalten/modell.py --jobs 8
NUMPY_PFAD=... python3 -I tools/verhalten/fremdsignal.py --auswertung _vorschau/auswertung.json     # Fremdsignale, Fundstellen
NUMPY_PFAD=... python3 -I tools/verhalten/ampeltakt.py --auswertung _vorschau/auswertung.json --json takt.json --nur e-119  # einzeln; sonst ampelphasen.py
NUMPY_PFAD=... python3 -I tools/verhalten/takt.py --auswertung _vorschau/auswertung.json           # Ampeltakt, Lücken (Sekunden)
NUMPY_PFAD=... python3 -I tools/verhalten/zeitumstellung.py --auswertung _vorschau/auswertung.json  # Ortszeit oder Sonnenstand
```

Zwischenergebnisse liegen in `_verhalten/` (nicht im Repository).

Die Auswertung auf den Seiten (Abschnitt [In der Auswertung](#in-der-auswertung)):

```sh
NUMPY_PFAD=... python3 -I lokal_bauen.py --jobs 8                     # dsd2csv.py (mit verhalten.py), stadtgruppen.py, seiten_bauen.py
python3 -I stadtgruppen.py --auswertung _vorschau/auswertung.json --register-schreiben   # Vorlagen und Verhalten ins Register
```

Tests: `test_verhalten.py` (Modell an künstlichen Daten, Vorlagen, Zwischenspeicher, Namen und Register), `test_filter.py`, `test_seiten.py`.
