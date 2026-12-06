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
   das im Reiter „Allgemein“ unter „Kreuzungen im Feld“: je Fall eine Zeile mit den Strömen in Richtung kommend und gehend. Ist die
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

## Werkzeug

`tools/osm_kreuzungen.py` sucht die Kreuzungen einer Messstraße um einen Standort, bestimmt Arme, Seiten und Einbahnregeln und gibt je
Richtung die möglichen Ströme mit Zufluss und Abfluss aus. Getrennte Richtungsfahrbahnen (zwei Knoten bis 40 m auseinander, durch die
Querstraße verbunden) ergeben eine Kreuzung; die beiden Einbahn-Fahrbahnen einer Straße sind dann ein Arm. Dazu nennt es Ampeln (Signalanlage
bis 60 m auf einem Arm der Messstraße; eine Signalanlage nur an der Querstraße steht getrennt als `ampel_quer`; jede Anlage und jedes
Schild zählt nur zur nächsten Kreuzung), Wartepflicht (Stopp- oder Vorfahrt-gewähren-Schild bis 40 m) und eine abknickende Messstraße (geradeaus geht es in
eine andere Straße; ob sie Vorfahrt hat, steht in OpenStreetMap oft nicht). Mit `--blick` (Blickrichtung des Displays in Grad) sagt es auch, ob eine Kreuzung im
Feld liegt (Fall 1) oder dahinter (Fall 2); ohne Blickrichtung nennt es beide Fälle. Die Entfernung ist nur so gut wie der Standort des
Displays ([standorte.md](standorte.md)). Übernommene Ergebnisse stehen in `belege/osm.json` (ODbL); `tools/osm_belege.py` hält fest, welche Version der
OSM-Elemente zur Messzeit galt.

Daten: © OpenStreetMap-Mitwirkende, ODbL.
