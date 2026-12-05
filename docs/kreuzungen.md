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

**Querverkehr** fährt quer zur Sichtlinie. Das Radar sieht davon nur den Anteil auf das Gerät zu oder von ihm weg; bei einer Querstraße im
rechten Winkel ist das v · x / √(x² + d²), mit x dem seitlichen Abstand von der Achse des Feldes. Auf der Achse ist er null, daneben wenige km/h. Ein Fahrzeug, das von der Seite auf die Achse des Feldes zufährt, nähert sich dem Display
(kommend); hinter der Achse entfernt es sich (gehend). Q_LR und Q_RL können darum in **beiden** Richtungen erscheinen, langsam und nur,
wenn ihr Anteil über V(min) des Geräts liegt.

**Einbieger und Abbieger** fahren nur auf einem Teil des Feldes auf der Messstraße und biegen dort mit wenig Tempo ab oder ein. Wie viel
das Gerät von ihnen sieht, hängt von d ab: Liegt die Kreuzung nah am Display, ist das Stück zwischen beiden kurz.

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

## Werkzeug

`tools/osm_kreuzungen.py` sucht die Kreuzungen einer Messstraße um einen Standort, bestimmt Arme, Seiten und Einbahnregeln und gibt je
Richtung die möglichen Ströme mit Zufluss und Abfluss aus. Mit `--blick` (Blickrichtung des Displays in Grad) sagt es auch, ob eine Kreuzung im
Feld liegt (Fall 1) oder dahinter (Fall 2); ohne Blickrichtung nennt es beide Fälle. Die Entfernung ist nur so gut wie der Standort des
Displays ([standorte.md](standorte.md)). Übernommene Ergebnisse stehen in `belege/osm.json` (ODbL); `tools/osm_belege.py` hält fest, welche Version der
OSM-Elemente zur Messzeit galt.

Daten: © OpenStreetMap-Mitwirkende, ODbL.
