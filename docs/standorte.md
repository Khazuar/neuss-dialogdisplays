# Standort der Messstellen

> Geschätzt, nicht vermessen. Die DSD-Dateien enthalten keine Position, und die Verwaltung nennt nur Straßen,
> gelegentlich Hausnummern. Koordinaten und Unsicherheit sind eigene Rechnung (ohne Gewähr); es gibt keine Vergleichskoordinaten,
> mit denen sie sich prüfen ließen.

Zu jedem Standortordner steht in der `metadaten.yaml` ein Block `standort`: Koordinaten, ein Radius der Unsicherheit in Metern,
wie der Wert zustande kam und welche Angaben dafür herangezogen wurden. Die Geräte hängen an Laternenmasten am Straßenrand;
die Rechnung sucht deshalb den Abschnitt der Straße, nicht den Mast.

## Quellen

| Quelle | Was sie liefert | Wo |
|--------|-----------------|----|
| **Hauskoordinaten** der Stadt Neuss (Geobasis NRW, Gebäudereferenzen, [Datenlizenz Deutschland – Zero – Version 2.0](https://www.govdata.de/dl-de/zero-2-0)) | die Karte: 34.019 Adressen mit Lage in Metern (ETRS89 / UTM 32, EPSG:25832). Straßenachsen und Orte gibt es darin nicht, nur die Häuser | `belege/neuss-adressen.csv`, erzeugt von `tools/adressen_laden.py` |
| **Ordnername** | Straße, oft Hausnummer („Hauptstraße 13a“, „Cyriakusstraße 86-88“), „ggü. Nr.“, „Ecke“, „Höhe“, „zwischen A und B“ | die Ordner |
| **Mitteilungen der Verwaltung** | Bezeichnung der Messstelle („Kreitzweg (Höhe Ludgerusring)“), Fahrtrichtung („FR Hertzstraße“), „beidseitige Messung“ | `metadaten.yaml`, `verwaltung[].bezeichnung` |
| **Berichte der Messsoftware** (DataCollect-PDF der Verwaltung, nicht im Repository) | Name der Messstelle mit Hausnummer („Bataverstr. 103“) und die Querstraßen an den Enden der Messstrecke | `belege/standort-hinweise.json`, Quelle `datacollect` |
| **Manuelle Korrektur** | Angaben des Betreibers, die in den Unterlagen fehlen (Anschrift einer Schule) | elege/standort-hinweise.json, Stufe manuell |
| **Vorlagen und Anträge** im Ratsinformationssystem | Standortvorschläge der Bezirksausschüsse („Kaarster Straße, Höhe Nr. 71, FR Kaarst“) und ein Antrag mit der Fahrtrichtung zur Daimlerstraße 140 | `belege/standort-hinweise.json`, Quelle `ris`, mit Vorlage, Sitzung und Link |

In den Beschlussvorlagen der Bezirksausschüsse, die festlegen sollen, welche der Vorschläge umgesetzt werden, sind die Plätze für die
gewählten Standorte nicht ausgefüllt („1. …“). Ein Vorschlag belegt also nicht, dass dort gemessen wurde.

## Verfahren

Jeder Hinweis wird zu einem **Kreis** (Mittelpunkt, Radius). Der Radius ist die angenommene Unsicherheit; gemeint ist ungefähr der 90-%-Bereich.

| Hinweis (`methode`) | Mittelpunkt | Radius |
|---------------------|-------------|--------|
| `punkt` – Koordinaten des Masts, von Hand (nur Stufe `manuell`) | der angegebene Punkt | 10 m (Ablesen auf einer Karte), siehe [unten](#von-hand-angegebene-koordinaten-punkt) |
| `adresse` – Hausnummer („Höhe Nr. 4“, „Nr. 86-88“) | die Hauskoordinate (bei mehreren Nummern ihr Mittel) | 30 m, bei „ggü.“ 45 m, plus die halbe Spanne mehrerer Nummern. Fehlt die Nummer im Verzeichnis: Mitte der beiden Nachbarnummern, der Radius wächst um den Abstand der Nachbarn |
| `zwischen_nr` – „zwischen Nr. 116 und 126“ | Mittel der Häuser dazwischen | 25 m plus halbe Spanne |
| `kreuzung` – „Ecke“, „Höhe“ einer Querstraße | Mitte des nächsten Häuserpaars der beiden Straßen | 40 m plus halber Abstand dieses Paars |
| `zwischen_strassen` – Abschnitt zwischen zwei Querstraßen | das Haus der Straße, das der Mitte der beiden Kreuzungen am nächsten liegt | größerer Abstand zu den beiden Kreuzungen plus 25 m |
| `strasse` – nur der Straßenname | das Haus mit der kleinsten Abstandssumme zu den übrigen (liegt an der Straße, anders als ein Schwerpunkt in einer Kurve) | der Abstand, der 90 % der Häuser der Straße enthält, mindestens 40 m (bei weniger als vier Häusern 60 m) |

Die Zahlen 30, 40 und 25 m sind angenommen. Sie stützen sich darauf, wie die Häuser liegen: An 218 nahezu geraden Straßen
(mindestens 12 Adressen) liegen die Hauskoordinaten im Median 12 m (90 %: 46 m) neben der Geraden, die durch die Häuser der Straße
verläuft, und aufeinanderfolgende Adressen entlang der Straße
sind im Median 6 m (90 %: 19 m) voneinander entfernt. Ein Mast „in Höhe“ eines Hauses steht also meist innerhalb von 20 bis 30 m
neben dessen Koordinate; die Gegenseite kommt mit 15 m dazu. Wer andere Werte für richtig hält, ändert `ANNAHMEN` in `standorte.py`.

**Entscheidung.** Das Ergebnis ist der Hinweis mit dem kleinsten Radius. Die übrigen werden gegengeprüft: Liegt das Ergebnis
innerhalb ihres Bereichs (bei einer ganzen Straße: bei einem ihrer Häuser), bestätigen sie es; sonst steht `widerspricht: true` in
`belege`. Ein Hinweis zählt nicht, wenn sich die Straße nicht finden lässt oder eine Querstraße nicht an der Straße beginnt
(`nicht_verwendet` nennt den Grund). Die Straßennamen werden ohne Rücksicht auf ß/ss, Umlaute, Leerzeichen und „Str.“ verglichen;
eine Abweichung um einen Buchstaben („Eichendorfstraße“ statt „Eichendorffstraße“) gilt bei genau einem Treffer.

**`sicherheit`:**

- `benannt` – die Verwaltung (Ordnername, Mitteilung, Bericht der Messsoftware) nennt den Ort.
- `manuell korrigiert` – der Betreiber dieses Repositories hat die Lage von Hand angegeben (Stufe `manuell` in `belege/standort-hinweise.json`); sie geht
  allen anderen Angaben vor. Bisher zwei Ordner: `38_Konrad-Adenauer-Ring (Görresschule)`, Konrad-Adenauer-Ring 67 (die Anschrift der Schule; die
  Unterlagen der Verwaltung nennen sie nicht), und `116_Martinstraße`, Koordinaten der Laterne mit Blickrichtung (Hinweis `punkt`, siehe unten).
- `vermutet` – nur ein Standortvorschlag oder Antrag nennt die Hausnummer, und sie liegt auf der Straße des Ordners. Der Radius ist dann
  mindestens 60 m. Das trifft sieben Ordner; ob der Vorschlag umgesetzt wurde, steht nirgends.
- `widersprüchlich` – zwei gleichrangige Angaben schließen sich aus. Das ist nur `07_Lupinen_Nierenhofstraße`: der Ordner nennt beide Straßen,
  sie liegen 600 m auseinander. Der Kreis umfasst beide.

**`mehrdeutig`** steht, wenn die Straße aus getrennten Abschnitten besteht (mehr als 400 m ohne Haus) und die Angabe nicht klärt,
in welchem gemessen wurde (sechs Ordner, darunter beide Bonner Straßen und die Villestraße).

**Fahrtrichtung.** Nennt die Mitteilung „FR X“ und beginnt die Straße X an der Straße des Ordners (Häuser höchstens 120 m auseinander),
steht `fahrtrichtung` mit der Kompassrichtung des Verkehrs (`peilung_grad`, 0 = Nord, 90 = Ost) und ihrer Unsicherheit. Die Richtung der
Straße kommt aus den zwölf nächsten Häusern (Hauptachse), das Vorzeichen aus der Lage der Querstraße. Das gibt es nur bei Standorten mit
höchstens 300 m Radius und nicht bei „beidseitiger Messung“ (`beidseitige_messung: true`). Ziele, die Orte sind („FR Kaarst“, „FR Norf“) oder
nicht an der Straße beginnen, ergeben keine Richtung. Das sind drei Ordner (Salzstraße, Gohrer Straße, Mühlenstraße 87).

Die Querstraßen in den Berichten der Messsoftware („Rtg. kommend/gehend“) benennen oft nur das Ziel in der Ferne, nicht die
Kreuzung am Ende der Messstrecke: Bei der Nordkanalallee (Berghäuschensweg 309 m entfernt), der Neuenberger Straße (Horremer Straße 1.034 m)
und dem Konrad-Adenauer-Ring (Jülicher Straße 1.021 m) beginnt die Straße nicht an der Messstelle; die Hinweise werden dann nicht verwendet.
Gerechnet werden sie nur, wenn beide Straßen die Straße des Ordners berühren (Feldstraße, Holunderweg, Thywissenstraße); den Ausschlag geben sie
nur bei der Feldstraße, bei den anderen beiden ist die ganze Straße genauer.

## Ergebnis

94 Standortordner, alle mit Standort. Der Radius liegt zwischen 30 und 1.387 m, im Median bei 234 m.

| Hinweis | Ordner | `sicherheit` |
|---------|--------|--------------|
| `punkt` | 1 | manuell korrigiert |
| `adresse` | 13 | 6 benannt (Hausnummer im Ordnernamen oder Bericht), 1 manuell korrigiert, 6 vermutet (Vorschlag) |
| `zwischen_nr` | 1 | vermutet |
| `kreuzung` | 3 | benannt |
| `zwischen_strassen` | 2 | benannt |
| `strasse` | 75 | 74 benannt, 1 widersprüchlich |

| Radius bis | Ordner |
|------------|--------|
| 50 m | 9 |
| 100 m | 27 |
| 200 m | 43 |
| 300 m | 60 |
| 500 m | 75 |
| 1.000 m | 89 |

Bei 75 von 94 Ordnern steht nur die Straße fest. Das ist der Kern der Unsicherheit: Der Radius ist dann die Ausdehnung der Straße,
nicht ein Messfehler. Eine Hausnummer, „Ecke“, „Höhe“ oder „zwischen“ im Namen verkleinert ihn auf 30 bis 110 m.

## Format

```yaml
standort:
  breite: 51.160833          # Grad, WGS84 (ETRS89 weicht um weniger als einen Meter ab)
  laenge: 6.666808
  utm32_ost: 336857          # Meter, ETRS89 / UTM 32 (EPSG:25832), wie die Hauskoordinaten
  utm32_nord: 5670298
  unsicherheit_m: 30         # Radius um den Punkt, ungefähr 90 %
  methode: "adresse"         # adresse | zwischen_nr | kreuzung | zwischen_strassen | strasse
  sicherheit: "benannt"      # benannt | manuell korrigiert | vermutet | widersprüchlich
  strasse: "Hauptstraße"
  beschreibung: "Hausnummer 13a im Verzeichnis"
  mehrdeutig: "…"            # nur wenn die Straße aus getrennten Abschnitten besteht
  beidseitige_messung: true  # nur wenn so berichtet
  fahrtrichtung: {ziel: "Neumarkt", peilung_grad: 159, unsicherheit_grad: 29}
  ausrichtung: {blick_zu: "Vereinsstraße", blick_grad: 43, verkehr_grad: 223, unsicherheit_grad: 11}  # nur bei Hinweis punkt mit blick_zu
  verkehr:                   # nur mit Hinweis der Art verkehr: Verkehrsführung an der Messstelle
    - text: "Einbahnstraße für Kraftfahrzeuge; der Radverkehr aus der Gegenrichtung wird mitgemessen"
      zitat: "…"             # nur wenn der Hinweis eine Stelle wörtlich wiedergibt
      quelle: {typ: "mitteilung", vorlage: "69/0484/2026", ...}
    - osm: "osm-115-breite-strasse-verkehr"   # Angabe aus OpenStreetMap: nur der Verweis auf belege/osm.json (ODbL)
      quelle: {typ: "osm", datei: "belege/osm.json"}
  belege:                    # alle Hinweise, auch die nicht verwendeten, mit Quelle
    - art: "adresse"
      text: "Hauptstraße 13a"
      stufe: "benannt"       # manuell | benannt | vorschlag
      quelle: {typ: "ordnername", name: "03_2024_Hauptstraße 13a"}
      ort: "Hausnummer 13a im Verzeichnis"
      radius_m: 30
      abstand_zum_ergebnis_m: 0
      verwendet: true
      widerspricht: false
  nicht_verwendet: […]       # Hinweise, die sich nicht auswerten ließen, mit Grund
  nicht_auswertbar: […]      # Teile des Namens ohne Ort im Verzeichnis („Eingang“, „Görresschule“)
```

Dieselben Angaben stehen in `belege/metadaten.json`; `belege/standorte.json` enthält nur Lage und Unsicherheit (davon hängt die Wahl der
Wetterstation ab). Die Detailseiten zeigen die Lage mit einer Skizze der Häuser der Umgebung, dem Unsicherheitskreis und den Hinweisen; sie
laden keine Kartenkacheln und verweisen nur auf OpenStreetMap.

## Grenzen

- **Straßenseite und Mast** sind nicht bekannt. Hauskoordinaten liegen im Gebäude, nicht an der Straße; eine Straßenachse gibt es in den Daten nicht.
- **Ein Ordner kann mehrere Positionen enthalten.** Die Verwaltung nennt für jeden Standort 4 bis 6 Wochen bis rund 3 Monate; das Gerät kann in
  dieser Zeit versetzt worden sein, und ein Ordner enthält mitunter mehrere Dateien aus verschiedenen Zeiträumen. Der Standort gilt für den Ordner
  als Ganzes. Ein Beispiel für Abweichungen vom Plan ist der Lanzerather Buschweg: Laut Antrag der Fraktionen (März 2024) wurde das Gerät im September 2023
  am Straßenende statt in Höhe der Nr. 101 aufgehängt. Die Messung im Ordner stammt von April bis Juli 2024; ob sie an der geplanten Stelle stand, ist
  offen (Vorschlag, `vermutet`).
- **Gleichnamige Straßen** in anderen Stadtteilen sind nur dort getrennt, wo die Häuser mehr als 400 m auseinander liegen. Eine Hausnummer, die in zwei
  Abschnitten vorkommt, wird als `mehrdeutig` mit einem entsprechend großen Kreis geführt.
- **Orte** („Pomona“, „Görresschule“, „Stiftskeller“, „Stadion“) stehen nicht im Verzeichnis und ergeben keine Koordinate.
- Die **Fahrtrichtung** aus den Mitteilungen bezeichnet das Ziel („FR Kaarst“); bei „beidseitig“ ist sie nur ein Name.

## Erzeugen

```sh
python3 -I tools/adressen_laden.py belege/neuss-adressen.csv      # Netz, rund 100 MB; oder: ... belege/neuss-adressen.csv gebref.zip
python3 -I metadaten.py .                                         # schreibt Standort und alles übrige in die metadaten.yaml
python3 -I standorte.py                                           # nur die Tabelle, ohne die DSD-Dateien zu lesen
```

Die Wetterstation richtet sich seit Oktober 2026 nach dieser Lage ([wetter.md](wetter.md)).

Die Hinweise aus Anträgen und Berichten stehen mit Zitat und Quelle in `belege/standort-hinweise.json`; neue Hinweise dort ergänzen und
`metadaten.py` neu starten. `test_standorte.py` prüft die Rechnung an einem kleinen Verzeichnis und die Hinweise gegen das echte.

## Lizenz und Quelle

Die Hauskoordinaten stehen unter der Datenlizenz Deutschland – Zero – Version 2.0 (keine Einschränkung, keine Bedingung). Quelle:
Geobasis NRW, Gebäudereferenzen, <https://www.opengeodata.nrw.de/produkte/geobasis/lk/akt/gebref_txt/>. `belege/neuss-adressen.csv`
enthält davon nur Straße, Hausnummer, Zusatz, Lage und Qualitätsstufe der Adressen der Stadt Neuss.

## Was noch ginge

- **Straßenachsen** aus einem Open-Data-Bestand (zum Beispiel das Basis-DLM von Geobasis NRW; vorher die Lizenz prüfen) statt der Häuserpunkte: Dann ließe
  sich „zwischen zwei Querstraßen“ und „Ende der Straße“ genau rechnen, und der Mast läge auf der Straße. Daten aus OpenStreetMap (Straßenlaternen,
  Orte) stehen unter der ODbL und passen nicht zu CC0.
- Wer einzelne Standorte kennt (oder prüft), kann die Radien an echten Positionen eichen; ohne solche Vergleichswerte bleibt `ANNAHMEN` eine Annahme.

## Von Hand angegebene Koordinaten (`punkt`)

Ist bekannt, an welchem Mast das Display hing, steht in `belege/standort-hinweise.json` ein Hinweis der Art `punkt` mit Stufe `manuell`:
`breite` und `laenge` (WGS 84), `strasse` (der Punkt muss höchstens 60 m vom nächsten Haus dieser Straße liegen, sonst wird er verworfen), optional
`radius_m` (Standard 10 m: Ablesen auf einer Karte), `ort` (kurze Beschreibung) und `blick_zu`: die Querstraße, in deren Richtung das Display blickt.
Daraus wird wie bei der Fahrtrichtung die Kompassrichtung der Straße an dieser Stelle bestimmt (`ausrichtung.blick_grad`); erfasst wird der Verkehr,
der aus dieser Richtung kommt (`ausrichtung.verkehr_grad`, Gegenrichtung). Die Angabe gilt für den ganzen Ordner; hing das Gerät während der Messung
an mehreren Orten (Brüche, [auswertungen.md](auswertungen.md)), sagt der Hinweis in `quelle.angabe`, wofür sie belegt ist.

## Verkehrsführung (`verkehr`)

Ein Hinweis der Art `verkehr` in `belege/standort-hinweise.json` beschreibt, welcher Verkehr an der Messstelle in welcher Richtung fahren darf:
Einbahnstraße, Freigabe der Gegenrichtung für Räder, getrennte Richtungsfahrbahnen, Radweg neben der Fahrbahn. Er bestimmt nicht die Lage, sondern
wird als `standort.verkehr` (Text und Quelle) durchgereicht. Die Detailseiten zeigen ihn bei der Lage und bei der Richtung gehend, denn die Richtung gehend
zählt den Verkehr in Gegenrichtung ([auswertungen.md](auswertungen.md)). Quellen sind Mitteilungen der Verwaltung (`typ: mitteilung`, mit `zitat`) und
OpenStreetMap.

**Angaben aus OpenStreetMap** stehen nicht in den Standorthinweisen, sondern getrennt in `belege/osm.json`. Diese Datei ist aus OpenStreetMap
abgeleitet und steht als Ganzes unter der Open Database License (ODbL, © OpenStreetMap-Mitwirkende); die übrigen Belege bleiben CC0. Ein
Hinweis verweist nur auf einen Eintrag (`{"art": "verkehr", "osm": "osm-55-alte-uferstrasse-verkehr"}`), ebenso `standort.verkehr` in den
`metadaten.yaml`. Die Detailseiten holen den Text aus `belege/osm.json` und nennen OpenStreetMap als Quelle.

Jeder Eintrag beschreibt den Stand **zur Messzeit** (`messzeit`) und nennt die OSM-Elemente, aus denen er stammt. `tools/osm_belege.py` holt
deren Versionsgeschichte und trägt ein, welche Version am Ende der Messzeit galt und welche heute gilt, wie eine Paketsperre. Ändert sich
später die Verkehrsführung (etwa eine neue Einbahnregel oder ein anderes Tempolimit), meldet das Skript es unter `geaendert`; der Text wird
dann nicht angepasst, sondern geprüft, ob er den Stand zur Messzeit noch richtig wiedergibt. Änderungen während der Messung stehen unter
`waehrend_messung`. Ist die Lage
unsicher und ändert sich die Verkehrsführung entlang der Straße, nennt der Text die Abschnitte; welcher davon gilt, bleibt dann offen.
