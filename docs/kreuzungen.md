# Kreuzungen: Ströme je Richtung

Eine Kreuzung in der Nähe des Displays mischt Fahrzeuge in die Messung, die nicht einfach auf der Messstraße durchfahren. Diese Seite legt fest,
wie diese Ströme heißen und welche davon das Gerät in welcher Richtung sehen kann. Grundlage ist die Messgeometrie ([dsd-format.md](dsd-format.md)):
Ein Radar misst nach vorn, im Feld vor dem Display (typisch bis 100 m). **Kommend** sind Fahrzeuge, die sich dem Display nähern, **gehend**
solche, die sich von ihm entfernen. Das Radar misst nur den Anteil der Bewegung auf das Gerät zu oder von ihm weg.

## Arme und Seiten

Jede Kreuzung hat Arme. Zwei davon gehören zur Messstraße:

- **N** (nah): der Arm der Messstraße, an dem das Display steht.
- **F** (fern): der Arm der Messstraße auf der anderen Seite der Kreuzung.
- **L**, **R**: die Querarme. Links und rechts gelten immer **in Blickrichtung des Displays**, für beide Richtungen und auch dann, wenn die
  Kreuzung hinter dem Display liegt. Ein Querarm hat also immer denselben Buchstaben.

Eine Einmündung (T) hat nur einen Querarm. Fehlt F, endet die Messstraße an der Kreuzung.

## Ströme

Ein Strom ist ein Paar (Zufluss, Abfluss): der Arm, über den ein Fahrzeug in die Kreuzung fährt, und der, über den es sie verlässt.

| Name | Bedeutung |
| --- | --- |
| G | geradeaus auf der Messstraße (N und F) |
| L+, R+ | **Einbieger**: vom Querarm L bzw. R in die Messstraße |
| L−, R− | **Abbieger**: aus der Messstraße in den Querarm L bzw. R |
| Q_LR, Q_RL | Querverkehr: von L nach R bzw. von R nach L, ohne die Messstraße zu benutzen |

Zusammenfassungen: **A+** = L+ + R+ (alle Einbieger), **A−** = L− + R− (alle Abbieger), **A** = A+ + A−, **L** = L+ + L−, **R** = R+ + R−.
Einbieger und Abbieger sind zwei unabhängige Größen: An einer Kreuzung kann viel ein- und wenig abgebogen werden. Jeder Strom gehört zu einer
Richtung (kommend oder gehend); L+ in Richtung kommend und L+ in Richtung gehend sind verschiedene Paare. Eine Schätzung hat darum je Richtung
und je Strom ihre eigene Unsicherheit.

## Fall 1: Das Display blickt auf die Kreuzung

Die Kreuzung liegt im Feld, in der Entfernung d vor dem Display. Das Bild zeigt das Display unten, Blickrichtung nach oben. Kommende
Fahrzeuge fahren nach unten, gehende nach oben.

```
                              F
                              ║    jenseits der Kreuzung (d bis Reichweite):
                              ║      kommend  G, L−, R−   (L−, R− bremsen und biegen ab)
                              ║      gehend   G, L+, R+   (L+, R+ biegen ein und fahren weg)
                              ║
      L  ═════════════════════╬═════════════════════  R       Q_LR  ──────▶
                              ║                               Q_RL  ◀──────
                              ║    zwischen Display und Kreuzung (0 bis d):
                              ║      kommend  G, L+, R+   (L+, R+ biegen ein und fahren aufs Display zu)
                              ║      gehend   G, L−, R−   (L−, R− fahren weg, bremsen und biegen ab)
                              ║
                              N
                            ┌───┐
                            │ D │   Display, Blick nach oben
                            └───┘
                   kommend ↓     ↑ gehend
```

| Strom | kommend (Zufluss → Abfluss) | gehend (Zufluss → Abfluss) | wo im Feld |
| --- | --- | --- | --- |
| G | F → N | N → F | ganzes Feld |
| L+ | L → N | L → F | kommend zwischen Display und Kreuzung, gehend jenseits |
| R+ | R → N | R → F | wie L+ |
| L− | F → L | N → L | kommend jenseits der Kreuzung, gehend zwischen Display und Kreuzung |
| R− | F → R | N → R | wie L− |
| Q_LR, Q_RL | L → R, R → L | L → R, R → L | nur an der Kreuzung, mit kleiner Geschwindigkeit |

Damit sind alle zwölf Paare einer Kreuzung mit vier Armen verteilt (Wenden nicht gezählt): fünf in Richtung kommend, fünf in Richtung gehend,
zwei als Querverkehr in beiden.

**Querverkehr** fährt quer zur Sichtlinie und erscheint langsam, oft nur zum Teil über V(min) des Geräts. In welcher Richtung er
erscheint, hängt von den Winkeln der Arme ab (Abschnitt „Vorzeichen und Winkel“ unten). Q_LR und Q_RL sind zwei Ströme, die sich in
Menge, Tagesgang und Verkehrsmitteln unterscheiden dürfen.

**Einbieger und Abbieger** fahren nur auf einem Teil des Feldes auf der Messstraße und biegen dort mit wenig Tempo ab oder ein. Wie viel
das Gerät von ihnen sieht, hängt von d ab: Liegt die Kreuzung nah am Display, ist das Stück zwischen beiden kurz.

## Vorzeichen und Winkel

Das Radar misst nur den Anteil der Bewegung entlang der Sichtlinie: v · cos β, mit β dem Winkel zwischen Fahrtrichtung und Sichtlinie.
Auf jedem Arm gibt es einen Punkt **P**, an dem der Arm dem Display am nächsten kommt. Wer auf P zufährt, nähert sich dem Display
(kommend), wer sich von P entfernt, entfernt sich (gehend). In P selbst ist der Anteil null, daneben klein.

Jeder Arm hat seinen eigenen Winkel **α** zu N (0–180°; die Querarme L und R müssen nicht in einer Linie liegen, auch F nicht):

- **α ≥ 90°** (der Arm neigt sich von der Kreuzung aus vom Display weg): P ist die Kreuzung. Wer über diesen Arm zur Kreuzung fährt, ist
  kommend; wer die Kreuzung über ihn verlässt, gehend.
- **α < 90°** (der Arm neigt sich zum Display hin): P liegt auf dem Arm, d · cos α von der Kreuzung. Zwischen Kreuzung und P ist es
  umgekehrt (zur Kreuzung hin gehend, von ihr weg kommend), jenseits von P wieder wie oben.

Damit gilt für den Querverkehr Q_LR (für Q_RL entsprechend):

| Lage der Querarme | Q_LR auf L (zur Kreuzung) | Q_LR auf R (von der Kreuzung weg) | gemessen |
| --- | --- | --- | --- |
| „V“: L und R neigen sich beide vom Display weg | kommend | gehend | je einmal in beiden Richtungen |
| gerade Querstraße, schräg: L weg vom Display, R zum Display hin | kommend | kommend bis P, danach gehend | meist einmal (kommend) |
| gerade Querstraße, rechtwinklig | kommend | gehend | bis zu zweimal, beide Male sehr langsam |
| „Λ“: L und R neigen sich beide zum Display hin | kommend bis P, dann gehend | kommend bis P, dann gehend | je nach Lage von P |

Die Sperrzeit von etwa 5 Sekunden gilt je Richtung ([dsd-format.md](dsd-format.md)). Wechselt ein Fahrzeug von kommend zu gehend, kann
es in beiden Richtungen gezählt werden. Bleibt es in derselben Richtung, wird es meist nur einmal gezählt, auch wenn der Anteil zwischendurch
klein wird.

Auf einer geraden Strecke wechselt das Vorzeichen genau in P. Einen kleinen Anteil **ohne** Wechsel des Vorzeichens gibt es nur auf
gekrümmten Wegen, also beim Abbiegen. Ein Einbieger von L in N (Fall 1, Richtung kommend) mit α ≥ 90° ist auf L kommend und auf N
kommend: Beim Abbiegen wird er langsam, bleibt aber in derselben Richtung und wird darum meist nur einmal gezählt. Mit α < 90° fährt er
auf L zunächst vom Display weg (gehend) und nach dem Abbiegen darauf zu (kommend).

Je näher der Winkel zwischen Fahrtrichtung und Sichtlinie an 90° liegt, desto kleiner die gemessene Geschwindigkeit. Was das Gerät von
einem Arm überhaupt sieht, begrenzen der Öffnungswinkel der Radarkeule (vom Hersteller nicht angegeben) und die Reichweite. Q_LR und Q_RL
bestehen aus verschiedenen Verkehrsmitteln mit verschiedenen Tempi; zerlegen lässt sich das in der Regel nicht. Ein Rest an Streuung
bleibt darum, und manche Anteile lassen sich nur der Größe nach abschätzen.

## Fall 2: Das Display blickt von der Kreuzung weg

Die Kreuzung liegt in der Entfernung d hinter dem Display, außerhalb des Feldes. Das Radar sieht dort nichts: kein Abbiegen, kein
Querverkehr. Die Kreuzung bestimmt aber, woher die Fahrzeuge im Feld kommen und wohin sie fahren.

```
                    kommend ↓     ↑ gehend
                                  Feld des Radars
                            ┌───┐
                            │ D │   Display, Blick nach oben
                            └───┘
                              N
                              ║    kommend  G, L−, R−   (fahren nach dem Display zur Kreuzung; L−, R− biegen dort ab)
                              ║    gehend   G, L+, R+   (kommen von der Kreuzung; L+, R+ sind dort eingebogen)
                              ║
      L  ═════════════════════╬═════════════════════  R       Q_LR, Q_RL: nicht im Feld
                              ║
                              F
```

| Strom | kommend (Zufluss → Abfluss) | gehend (Zufluss → Abfluss) |
| --- | --- | --- |
| G | N → F | F → N |
| L+ | – | L → N |
| R+ | – | R → N |
| L− | N → L | – |
| R− | N → R | – |
| Q_LR, Q_RL | – | – |

In Richtung kommend sind Abbieger vor dem Display gemessen, bevor sie die Kreuzung erreichen. In Richtung gehend sind Einbieger nach dem
Display gemessen, nachdem sie eingebogen sind. Liegt die Kreuzung nah hinter dem Display, sind diese Fahrzeuge noch langsamer als der
Verkehr auf der Strecke. Die Paare F → L, F → R, L → F, R → F und der Querverkehr berühren das Feld nicht.

## Verkehrsführung

Die Paare stammen aus der Verkehrsführung der Kreuzung (OpenStreetMap, `tools/osm_kreuzungen.py`). Was dort nicht erlaubt ist, fällt weg:

- **Einbahnstraße:** Ein Arm ohne Zufluss (nur aus der Kreuzung heraus befahrbar) streicht alle Paare, die dort beginnen; ein Arm ohne
  Abfluss alle, die dort enden. Führt zum Beispiel N als Einbahnstraße vom Display zur Kreuzung, hat N keinen Abfluss: In Fall 1 gibt es
  dann für Kraftfahrzeuge in Richtung kommend weder G noch L+ oder R+, in Richtung gehend alle drei Paare N → F, N → L, N → R.
- **Einmündung (T):** Der fehlende Querarm streicht seine Ströme und jeden Querverkehr.
- **Ende der Messstraße:** Ohne F gibt es kein G über die Kreuzung, in Fall 1 kein L− oder R− in Richtung kommend und kein L+ oder R+ in
  Richtung gehend.
- **Ampel:** Eine Ampel verändert keine Paare, aber sie lässt die Ströme in festem Takt nacheinander fahren.

Freigaben für Räder (etwa gegen eine Einbahnstraße) sind eigene Paare für den Radverkehr und stehen getrennt in der Verkehrsführung.

## Fakten, Möglichkeiten, Deutungen

Drei Ebenen bleiben getrennt:

1. **Fakten:** die Kreuzung in `belege/osm.json` (Art `kreuzung`: Arme mit Winkel α, Einbahnregeln, Entfernung, Fall), dazu die
   Blickrichtung des Displays als Standortangabe ([standorte.md](standorte.md)).
2. **Möglichkeiten:** Welche Ströme das Gerät in welcher Richtung sehen kann, folgt daraus nach den Regeln oben. Die Detailseite zeigt
   das unter „Datenqualität, Lage und Downloads“, „Kreuzungen im Feld“: je Fall eine Zeile mit den Strömen in Richtung kommend und gehend. Ist die
   Blickrichtung offen, stehen beide Fälle da.
3. **Deutungen:** Erst die Zuordnung eines gemessenen Signals (Gruppe oder Tempobereich) zu bestimmten Strömen ist eine Deutung. Sie steht
   im Register (`belege/verhaltensgruppen-register.json`, [verhalten.md](verhalten.md)) mit Stufe und Belegen und nennt ihre Quelle als
   `"quelle": {"osm": "<Kreuzung>", "stroeme": ["R+", "R-"]}`, bei offener Blickrichtung je Fall
   (`{"auf_die_kreuzung": [...], "von_der_kreuzung_weg": [...]}`). Die Seite nennt die vermuteten Ströme bei der Deutung.

`test_osm_belege.py` prüft, dass die genannten Ströme an der Kreuzung in der Richtung der Deutung möglich sind und die Kategorie dazu
passt: G ist 2A oder 2B, Einbieger und Abbieger sind 2C, Querverkehr ist 2D.

## Zeitliche Muster

Die Stundentabellen zeigen, wie viele Werte in welchem Tempo anfallen, aber nicht, wie sie zueinander liegen. Die DSD-Dateien speichern jedes
Fahrzeug mit der Sekunde. `tools/verhalten/takt.py` nutzt das, werktags von 7 bis 19 Uhr, je Abschnitt einer eigenen Auswertung und Richtung.

**Takt.** Eine Ampel lässt den Verkehr bei Grün im Pulk losfahren. Wer die Kreuzung verlässt, kommt deshalb gebündelt am Display an: Die
*Zahl* der Fahrzeuge je Zeit hat den Umlauf der Ampel. Wer auf die Kreuzung zufährt, kommt so an, wie er von weiter her kommt, und
passiert das Display vor der Haltelinie; getaktet ist dann nicht die Zahl, sondern die *Geschwindigkeit* (bei Rot bremsen, bei Grün
durchfahren). Liegt die Ampel im Feld, ist darum die Richtung mit getakteter Zahl diejenige, die aus der Kreuzung kommt. Eine weitere
Ampel weiter entfernt kann einen Takt hinzufügen, aber keinen wegnehmen; ein Rückstau bis zum Display taktet auch die Zahl der
zufahrenden Richtung. Das Werkzeug gibt die Autokorrelation des schnellen Verkehrs aus, mit Umlauf (Spitze zwischen 60 und 150 s) und
Kontrast (Spitze zur Senke beim halben Umlauf).

**Langsam vor der Ampel.** Eine Ampel macht auch die Geradeausfahrer G langsam: Wer bei Rot an die Haltelinie heranrollt, erscheint mit
kleinem Tempo. Liegt die Kreuzung im Feld (Fall 1), sind das in Richtung kommend die Fahrzeuge jenseits der Kreuzung, in Richtung gehend die
zwischen Display und Kreuzung. Sie fahren in der Rotphase der Messstraße, also zur selben Zeit wie Querverkehr und Einbieger aus den
Querstraßen.

**Lücken und Phasen.** Je 5-km/h-Band misst das Werkzeug, wie dicht die Werte nahe an schnellen Fahrzeugen liegen (10–25 s Abstand) im
Vergleich zu weiter weg (35–55 s), gegen den schnellen Verkehr derselben und der anderen Richtung. Unter 1 meidet das Band den schnellen
Verkehr: Es sucht Lücken (Einbieger und Querverkehr an einer Einmündung mit Wartepflicht, querende Fußgänger und Räder) oder fährt in der
Gegenphase einer Ampel. Über 1 fährt es mit ihm. Ohne Kreuzung liegt der Wert meist leicht unter 1 (Median der Abschnitte um 0,94), weil
ein Fahrzeug einige Sekunden im Feld ist und langsame Ziele verdeckt. Welcher Strom ein Band füllt, sagt das Maß nicht; das bleibt eine
Deutung mit Geometrie und Tempo der beteiligten Straßen.

## Kreuzungen in der Nähe

Die „Lage“ im Abschnitt „Datenqualität, Lage und Downloads“ nennt die Kreuzungen und Einmündungen der Messstraße bis 150 m vom geschätzten Standort, mit
Entfernung, Ampel und Wartepflicht (`tools/osm_umfeld.py`, `belege/osm-umfeld.json`, ODbL). Grundlage ist OpenStreetMap, keine Beobachtung
vor Ort: Fehlt dort eine Ampel oder ein Schild, fehlt es auch hier. Der Stand steht je Standort dabei; für einen Teil der Standorte ist es der
letzte Tag der Messzeit (Overpass-Abfrage mit Datum), sonst der Tag der Abfrage, weil Kreuzungen und Ampeln sich selten ändern.
Einmündungen, deren Querarme nur unbenannte Zufahrten sind (Parkplatz, Hof), fehlen; sie bekommen auch keine Ampel und kein Schild
zugeordnet. Signalanlagen auf der Messstraße weiter als 60 m von jeder Kreuzung stehen als „Ampel ohne Kreuzung“ dabei (meist Fußgängerampeln,
oft auf Anforderung; einen festen Takt erzeugen sie selten). Sind alle Signale einer Kreuzung in OpenStreetMap als Fußgängerampel
eingetragen (`traffic_signals=pedestrian_crossing`), steht das dabei. Ist die Lage eines Standorts ungenauer als
±100 m, steht dort keine Liste, weil Entfernungen dann nichts aussagen.

Wo OpenStreetMap kein Schild nennt, die Regelung aber aus Ortskenntnis bekannt ist, steht sie in `belege/vorfahrt.json`: je Standortordner
die Querstraße (Name wie in `belege/osm-umfeld.json`), die Regel (`stopp`, `vorfahrt_gewaehren` mit der wartenden Straße, oder
`rechts_vor_links`) und die Quelle mit dem Tag der Angabe. Die Spalte „Wartepflicht“ zeigt diese Angaben mit dem Vermerk „Ortskenntnis“. Ihr
Stand ist der Tag der Angabe, nicht die Messzeit. Bei rechts vor links muss auch der Verkehr der Messstraße warten; G ist dort kein
ungehinderter Strom. `test_seiten.py` prüft, dass jeder Eintrag eine Kreuzung aus `belege/osm-umfeld.json` nennt.

## Verkehrstaktung

Viele Ampeln in Neuss fahren feste Signalprogramme mit ganzzahligem Umlauf (oft 85 s oder 95 s), ausgerichtet nach der Tageszeit:
Gerechnet in Sekunden ab Mitternacht modulo Umlauf, kommt der Pulk jeden Tag zur selben Phase. `tools/verhalten/ampeltakt.py` sucht je
Abschnitt einer eigenen Auswertung, Tagestyp und Stunde diesen Umlauf (Programmplan), bestimmt je Tag die Phase aus diesem und den
benachbarten Tagen (die Geräteuhr hat einen Gang von einigen Sekunden je Tag, [uhr-bewertung.md](uhr-bewertung.md)) und zählt die Fahrzeuge
je Richtung nach Lage im Umlauf und Tempo (Phasenbild, Abschnitt „Verkehrstaktung“). Ein Takt sagt nicht, woher er kommt: Er kann von einer
Ampel in der Nähe stammen oder von einer weiter entfernten, deren Pulks bis zum Display zusammenbleiben. Der Takt wird bei jedem Bau der
Seite für alle eigenen Auswertungen gesucht (`ampelphasen.py`, Ergebnis in `ampeltakt.json` der Seite); neu gerechnet wird ein Abschnitt,
wenn sich seine Fahrzeuge, seine Dateien, sein Tempolimit oder `tools/verhalten/ampeltakt.py` geändert haben.

**Je Richtung.** Der Programmplan nimmt je Stunde den Umlauf der Richtung mit dem stärksten Takt; die Phase je Tag kommt aus dieser
Bezugsrichtung. Ob die andere Richtung den Takt selbst zeigt, sagt das Taktmaß Z je Richtung (Median über die Tage in den Programmstunden;
ohne Takt um 1): Erst ab Z = 2 gilt eine Richtung als getaktet. Liegt ein Abschnitt zwischen zwei Ampeln, müssen die beiden Richtungen nicht
denselben Takt zeigen. Zeigen beide ihn, steht der Versatz ihrer Pulks dabei (Median über die Tage, mit der Spanne der mittleren Hälfte).

**Geschätzte Grünphase.** Ein Takt ist zunächst nur ein zyklisches Muster des Verkehrs. Eine Grünphase gibt es nur, wo laut
`belege/osm-umfeld.json` eine Ampel an einer Kreuzung der Messstraße in der Nähe liegt und die Richtung selbst getaktet ist. Geschätzt wird
sie aus den Ankünften des schnellen Verkehrs dieser Richtung (ab 60 % des Tempolimits, mindestens 20 km/h) mit einem Stufenmodell: Gesucht
ist der zusammenhängende Block des Umlaufs (15 bis 85 % lang), für den die Annahme „innen eine konstante hohe, außen eine konstante niedrige
Ankunftsrate“ die Ankünfte am besten erklärt (größte Poisson-Likelihood, sekundengenau). Eine Schwelle wie „halbe Höhe“ braucht das nicht.
Die Rate innen muss mindestens das 1,5-Fache der Rate außen sein. Wie genau Beginn und Länge bestimmt sind, zeigt der Vergleich über die
Tage: 100 Ziehungen der Tage mit Zurücklegen, Standardabweichung von Beginn und Länge. Bei einer Ampel davor entspricht der Block ihrer
Grün- und Gelbzeit, versetzt um die Fahrzeit bis zum Display; die Signalzeiten selbst sind nicht bekannt. Eigene Beobachtungen der
Grünzeiten (Stoppuhr) oder Angaben der Stadt könnten die Schätzung prüfen; dafür genügen Dauern, die Geräteuhr spielt keine Rolle.

**Phasenbild.** Fahrzeuge je Programmstunde nach Sekunde im Umlauf (5-s-Klassen) und Tempo. Die Klassen beginnen bei der geschätzten
Grünphase der Richtung, sonst bei der der Bezugsrichtung: 0 ist ihr Beginn, die gestrichelte Linie ihr Ende. Die Felder zählen Fahrzeuge je
100 Umläufe. Ohne Ampel ist 0 nur der Beginn der Häufung des
schnellen Verkehrs. Die Helligkeit folgt der Wurzel der Anzahl (umschaltbar), damit eine einzelne Spitze die übrigen Felder nicht verdeckt.

**Ampelphase.** Hat eine Richtung eine geschätzte Grünphase, teilt `ampelphasen.py` ihre Fahrzeuge ein: Grünphase, dieselbe ohne die
ersten 10 und die letzten 5 Sekunden (Anfahren aus dem Stand, Bremsen am Ende, Abbieger, die dann keinen Gegenverkehr mehr haben) und
Rotphase (außerhalb der geschätzten Grünphase). Die Auswahl „Ampelphase“ (Straßenseite unter „Mehr Filter“ und Auswertung mit allen Filtern) gibt es nur für Richtungen mit geschätzter Grünphase und zeigt Kennzahlen und Verteilung je Scheibe,
kombinierbar mit Tageszeit, Tagen, Wetter und Abschnitt. Es zählen nur vollständig aufgezeichnete Stunden der Programmzeiten, deren Tag eine
Phase hat; „Alle Phasen“ zeigt dieselben Stunden ohne Teilung und ist die Vergleichsgröße, nicht „Alle Fahrzeuge“. Jede Scheibe zählt von
einer Stunde nur ihren Anteil am Umlauf (eine Grünphase von 40 s bei 85 s Umlauf: 40/85 Stunde); Raten je Stunde gelten darum je Stunde
dieser Phase und sind zwischen den Scheiben vergleichbar. Die Scheiben teilen einzelne Fahrzeuge zu, der Rauschboden ist aber eine
Schätzung je Stunde und km/h ([rauschen.md](rauschen.md)). Phantome folgen keiner Ampel; darum verliert jede Scheibe von ihm ihren Anteil am
Umlauf, höchstens so viel, wie sie in der Zelle hat. Das ist eine Annahme: Regen- oder Störungsphantome, die mit dem Verkehr kommen, würden
so falsch verteilt.

## Werkzeug

`tools/osm_kreuzungen.py` sucht die Kreuzungen einer Messstraße um einen Standort, bestimmt Arme, Seiten und Einbahnregeln und gibt je
Richtung die möglichen Ströme mit Zufluss und Abfluss aus. Getrennte Richtungsfahrbahnen (zwei Knoten bis 40 m auseinander, durch die
Querstraße verbunden) ergeben eine Kreuzung; die beiden Einbahn-Fahrbahnen einer Straße sind dann ein Arm. Dazu nennt es Ampeln (Signalanlage
bis 60 m auf einem Arm der Messstraße; eine Signalanlage nur an der Querstraße steht getrennt als `ampel_quer`; jede Anlage und jedes
Schild zählt nur zur nächsten Kreuzung, die eine Querstraße hat, nicht zu einer reinen Grundstückszufahrt), Wartepflicht (Stopp- oder Vorfahrt-gewähren-Schild bis 40 m) und eine abknickende Messstraße (geradeaus geht es in
eine andere Straße; ob sie Vorfahrt hat, steht in OpenStreetMap oft nicht). Mit `--blick` (Blickrichtung des Displays in Grad) sagt es auch, ob eine Kreuzung im
Feld liegt (Fall 1) oder dahinter (Fall 2); ohne Blickrichtung nennt es beide Fälle. Die Entfernung ist nur so gut wie der Standort des
Displays ([standorte.md](standorte.md)). Übernommene Ergebnisse stehen in `belege/osm.json` (ODbL); `tools/osm_belege.py` hält fest, welche Version der
OSM-Elemente zur Messzeit galt.

Daten: © OpenStreetMap-Mitwirkende, ODbL.
