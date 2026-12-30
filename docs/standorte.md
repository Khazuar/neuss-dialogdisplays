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
| **Begleitschreiben einer Lieferung** (E-Mail der Verwaltung zu den DSD-Dateien, nicht im Repository) | je Datei Messstelle mit Hausnummer oder Querstraße, Fahrtrichtung und Gerätenummer („Nixhütter Weg, Höhe Nr. 13, FR Gnadental (Geräte-Nr. 17350)“); die Gerätenummer stimmt mit der Konfigurationsnummer im Kopf der DSD-Datei überein | `belege/standort-hinweise.json`, Quelle `lieferung`, Stufe `benannt` |
| **Fotos der Verwaltung** (Kontrolle der Geräte, mit Ort, Datum und Uhrzeit im Bild) | Aufhängeort und Blickrichtung des Displays | verkleinerte Kopien in `site/foto/`, Kennzeichen und Personen unkenntlich; die vom August 2026 mit ausdrücklicher Zustimmung der Stadt veröffentlicht (`belege/fotos.json`), die vom 21.12.2026 von ihr zur Verfügung gestellt (`belege/ohne-daten.json`); die Angaben daraus stehen als Stufe `manuell` in `belege/standort-hinweise.json`; Urheber ist die Stadt Neuss, nicht CC0 |
| **Weitere Fotos** (Herkunft `privat`, mit Erlaubnis des Urhebers veröffentlicht, ohne Beschriftung im Bild) | Aufhängeort und Blickrichtung des Displays; mit bloßem Datum kein Zeitpunkt | im Standortordner, `belege/fotos.json` mit `urheber`, `rechte` und `beschreibung`; die Angaben daraus stehen als Stufe `manuell` in `belege/standort-hinweise.json`; nicht CC0 |
| **Manuelle Korrektur** | Angaben des Betreibers, die in den Unterlagen fehlen (Anschrift einer Schule) | `belege/standort-hinweise.json`, Stufe `manuell` |
| **Vorlagen, Niederschriften und Anträge** im Ratsinformationssystem | Standortvorschläge und -beschlüsse der Bezirksausschüsse („Lüttenglehner Straße vor der Einmündung Vockrather Straße, FR Neuss“), Anträge und Aussagen in der Sitzung, wo ein Gerät tatsächlich hing („gut 200 Meter von der Grundschule entfernt“) | `belege/standort-hinweise.json`, Quelle `ris`, mit Vorlage, Sitzung und Link |

Seit 2024 beschließt jeder Bezirksausschuss einmal im Jahr, wo die Geräte hängen sollen. Der Wortlaut steht in der **Niederschrift**
(TOP „Beschluss über den Einsatz von Dialog-Displays im Bezirk“, ab 2025 „Einsatz von Dialog Displays im Bezirk …“); die Beschlussvorlage
lässt die Plätze offen („1. …“), ihre Anlage listet die offenen Vorschläge. Ein Beschluss belegt nicht, dass dort gemessen wurde: Er ist
ein Plan (Stufe `vorschlag`).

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

**Stufen.** Jeder Hinweis hat eine Stufe:

| Stufe | Bedeutung |
|-------|-----------|
| `manuell` | vom Betreiber dieses Repositories von Hand angegeben; geht allem anderen vor |
| `benannt` | die Verwaltung nennt den Ort der Messung (Ordnername, Mitteilung, Bericht der Messsoftware) |
| `berichtet` | eine Aussage, wo das Gerät **tatsächlich** hing, etwa in einer Niederschrift oder einem Antrag, auch wenn sie von der Planung abweicht |
| `vorschlag` | Standortvorschlag oder Beschluss: der Plan, nicht die Ausführung |

**Entscheidung.** `benannt` und `berichtet` sind feste Angaben. Das Ergebnis ist die feste Angabe mit dem kleinsten Radius. Die übrigen werden gegengeprüft: Liegt das Ergebnis
innerhalb ihres Bereichs (bei einer ganzen Straße: bei einem ihrer Häuser), bestätigen sie es; sonst steht `widerspricht: true` in
`belege`. Ein Hinweis zählt nicht, wenn sich die Straße nicht finden lässt oder eine Querstraße nicht an der Straße beginnt
(`nicht_verwendet` nennt den Grund). Schließen sich zwei feste Angaben aus, umfasst der Kreis beide (`widersprüchlich`).

Ein **Vorschlag** macht die Lage nur genauer, wenn er im Kreis der festen Angaben liegt und auch mit seinem Mindestradius von 60 m kleiner
ist. Gibt es eine berichtete Lage, zählt kein Vorschlag: Wer berichtet, wo das Gerät hing, beschreibt die Ausführung, und die kann vom Plan
abweichen. Unter mehreren Vorschlägen gilt der **neueste** (Datum der Sitzung, `quelle.sitzung`); die älteren stehen mit `widerspricht` in
den Belegen, wenn sie woanders liegen. Widersprechen sich gleich alte Vorschläge, umfasst der Kreis beide; ist dieser Kreis nicht kleiner als der der festen Angabe, gilt die feste Angabe.

**Zeit.** Ein Hinweis gilt für eine bestimmte Zeit, der Ordner hat eine Messzeit. Sie ist, in dieser Reihenfolge: ein Hinweis der Art
`messzeit` (von Hand, aus der eigenen Auswertung, `quelle.eigen_id`), der Erfassungszeitraum der Verwaltung, sonst erster bis letzter Tag
mit Messwerten und glaubwürdiger Uhr aller Dateien des Ordners. Ein Hinweis mit `zeitraum` (`["2023-09-01", "2023-12-15"]`, zum Beispiel ein früherer Einsatz am selben Ort)
zählt nur, wenn er die Messzeit berührt; ein Vorschlag, der erst nach dem Ende der Messung beschlossen wurde, zählt nicht. Beide stehen dann
mit Grund unter `nicht_verwendet`. Weil der Anfang einer Datei oft noch zum vorigen Standort gehört ([auswertungen.md](auswertungen.md)),
ist die Messzeit aus den Dateitagen eher zu lang; ein Hinweis wird also eher behalten als verworfen. Beim Kuhweg gehören die gültigen Tage
der Datei (Juli bis September 2023) zur vorigen Messstelle, gemessen wurde am Kuhweg im Oktober und November 2023 (`e-57-kuhweg-8`). Darum
steht dort ein Hinweis `messzeit`; die Angabe „bereits auf Höhe der Hausnummer 42 eingesetzt“ aus einem Antrag vom Juli 2023 bezieht sich auf
die Zeit davor und bestimmt die Lage nicht. Die Lage kommt von Hand aus einem Foto des Displays im Betrieb, in einem Beitrag vom 18.09.2023 (Hinweis `punkt`).

**Abstand.** Eine Angabe wie „gut 200 Meter von der Grundschule entfernt“ nennt einen Bezugspunkt, aber keine Richtung. Sie steht als Hinweis
auf den Bezugspunkt mit `abstand_m: 200`; der Kreis wird um diesen Abstand größer. Er enthält dann auch den Bezugspunkt selbst, der laut
Aussage gerade nicht der Ort war; genauer lässt sich das mit einem Kreis nicht fassen.

Die Straßennamen werden ohne Rücksicht auf ß/ss, Umlaute, Leerzeichen und „Str.“ verglichen;
eine Abweichung um einen Buchstaben („Eichendorfstraße“ statt „Eichendorffstraße“) gilt bei genau einem Treffer.

**`sicherheit`:**

- `benannt` – die Verwaltung (Ordnername, Mitteilung, Bericht der Messsoftware) nennt den Ort.
- `manuell korrigiert` – der Betreiber dieses Repositories hat die Lage von Hand angegeben (Stufe `manuell` in `belege/standort-hinweise.json`); sie geht
  allen anderen Angaben vor. Bisher zwölf Ordner, alle mit Koordinaten des Masts und Blickrichtung (Hinweis `punkt`, siehe unten): acht nach Fotos der
  Verwaltung, `38_Konrad-Adenauer-Ring (Görresschule)` und `57_Kuhweg` nach verlinkten Fotos aus Beiträgen im Netz, dazu `116_Martinstraße` und die
  Villestraße (FR Norf).
- `berichtet` – eine Aussage, wo das Gerät tatsächlich hing, ist die genaueste feste Angabe.
- `vermutet` – nur ein Standortvorschlag oder Beschluss nennt den Ort (Hausnummer, Querstraße, Abschnitt), und er liegt auf der Straße des
  Ordners. Der Radius ist dann mindestens 60 m; ob der Vorschlag so umgesetzt wurde, steht nirgends.
- `widersprüchlich` – zwei gleichrangige feste Angaben schließen sich aus, etwa bei `07_Lupinen_Nierenhofstraße`: der Ordner nennt beide Straßen,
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

102 Standortordner, alle mit Standort. Der Radius liegt zwischen 10 und 1.104 m, im Median bei 97 m.

| Hinweis | Ordner | `sicherheit` |
|---------|--------|--------------|
| `punkt` | 12 | manuell korrigiert (8 davon aus den Fotos der Verwaltung) |
| `adresse` | 20 | 6 benannt (Hausnummer im Ordnernamen oder Bericht), 14 vermutet (Vorschlag) |
| `zwischen_nr` | 4 | vermutet |
| `kreuzung` | 12 | 3 benannt, 1 berichtet, 8 vermutet |
| `zwischen_strassen` | 4 | 2 benannt, 2 vermutet |
| `strasse` | 50 | 49 benannt, 1 widersprüchlich |

| Radius bis | Ordner |
|------------|--------|
| 50 m | 20 |
| 100 m | 52 |
| 200 m | 71 |
| 300 m | 86 |
| 500 m | 95 |
| 1.000 m | 101 |

Bei 50 von 102 Ordnern steht nur die Straße fest. Das ist der Kern der Unsicherheit: Der Radius ist dann die Ausdehnung der Straße,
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
  sicherheit: "benannt"      # benannt | berichtet | manuell korrigiert | vermutet | widersprüchlich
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
      stufe: "benannt"       # manuell | benannt | berichtet | vorschlag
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
Wetterstation ab). Die Detailseiten zeigen die Lage auf einer Karte zum Vergrößern (Straßen aus OpenStreetMap, Häuser der Umgebung, Unsicherheitskreis,
Fahrtrichtung) und mit den Hinweisen. Der Kartengrund liegt auf der eigenen Seite (`site/karte/`, `tools/kartengrund.py`); von fremden Servern wird nichts geladen.

## Grenzen

- **Straßenseite und Mast** sind nicht bekannt. Hauskoordinaten liegen im Gebäude, nicht an der Straße; eine Straßenachse gibt es in den Daten nicht.
- **Ein Ordner kann mehrere Positionen enthalten.** Die Verwaltung nennt für jeden Standort 4 bis 6 Wochen bis rund 3 Monate; das Gerät kann in
  dieser Zeit versetzt worden sein, und ein Ordner enthält mitunter mehrere Dateien aus verschiedenen Zeiträumen. Der Standort gilt für den Ordner
  als Ganzes. Ein Beispiel für Abweichungen vom Plan ist der Lanzerather Buschweg: Laut Antrag der Fraktionen (März 2024) hing das Gerät von September
  bis Dezember 2023 „entgegen des geplanten Standortes in Höhe der Hausnummer 101 kurz vor Ende der Straße“ (Nr. 101 ist das vorletzte Haus) und
  war dort nicht im Einsatz. Die Messung im Ordner stammt von April bis Juli 2024; der Hinweis gilt für den früheren Einsatz (`zeitraum`) und
  bestimmt die Lage nicht. Wo das Gerät 2024 hing, steht nirgends.
- **Gleichnamige Straßen** in anderen Stadtteilen sind nur dort getrennt, wo die Häuser mehr als 400 m auseinander liegen. Eine Hausnummer, die in zwei
  Abschnitten vorkommt, wird als `mehrdeutig` mit einem entsprechend großen Kreis geführt.
- **Orte** („Pomona“, „Görresschule“, „Stiftskeller“, „Stadion“) stehen nicht im Verzeichnis und ergeben von selbst keine Koordinate; siehe
  [Orte ohne Hausnummer](#orte-ohne-hausnummer).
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
`radius_m` (Standard 10 m: Ablesen auf einer Karte), `anschluss_m` (größerer erlaubter Abstand, wo an der Straße keine Häuser stehen), `ort` (kurze Beschreibung) und `blick_zu`: die Querstraße, in deren Richtung das Display blickt.
Daraus wird wie bei der Fahrtrichtung die Kompassrichtung der Straße an dieser Stelle bestimmt (`ausrichtung.blick_grad`); erfasst wird der Verkehr,
der aus dieser Richtung kommt (`ausrichtung.verkehr_grad`, Gegenrichtung). Statt einer Querstraße geht auch `blick_himmelsrichtung` („N“, „SW“,
„NNW“; 16 Striche): Liegt eine Richtung der Straße am Punkt (aus den Hauskoordinaten) innerhalb der Unschärfe der Angabe (±22,5° bei „N“ oder
„SW“, ±11,25° bei „NNW“), gilt die Straßenrichtung (`ausrichtung.grundlage` = `Straßenachse`), sonst die Himmelsrichtung selbst. `seite`
(`rechts`, `links`) ist die Fahrbahnseite des Masts aus Sicht des erfassten Verkehrs (`ausrichtung.seite`). An einer Ecke darf der Punkt statt an
`strasse` auch an der Querstraße `quer` liegen. `quelle.foto` verweist auf das Foto, aus dem die Angaben stammen. Die Angabe gilt für den ganzen Ordner; hing das Gerät während der Messung
an mehreren Orten (Brüche, [auswertungen.md](auswertungen.md)), sagt der Hinweis in `quelle.angabe`, wofür sie belegt ist.

## Laufende Messungen

Meldet die Verwaltung, wo Displays hängen, bevor Daten vorliegen, stehen diese Standorte in `belege/ohne-daten.json`. `ohne_daten.py` berechnet ihre Lage wie bei
jeder Messung (`adresse` mit Hausnummer, sonst `strasse`; `punkt` geht vor) und ordnet sie einer Straßenseite zu: Überlappt der Lagekreis mit dem einer vorhandenen
Seite derselben Straße, gehört der Eintrag dorthin, sonst zur nächstgelegenen Seite der Straße, und gibt es keine, bekommt die Straße eine neue. Vorhandene Adressen
ändern sich dadurch nicht. Suche, Karte, Liste und Straßenseiten zeigen die Einträge als „Messung läuft“; in `start.json`, unter `/daten/` und in allen Zahlen fehlen sie.
Ein Startdatum steht nicht da, nur das Datum des Fotos: Den genauen Beginn liefern erst die Daten.

1. **Das Display hängt, es gibt noch keine Daten:** Eintrag in `ohne-daten.json` mit `id` (`o-<strasse>-<datum>`), `strasse`, `hausnummer`, `aufnahme`, `beschriftung`
   (wörtlich wie im Bild), `kopie` (Dateiname in `site/foto/`), `geraet`, `fahrtrichtung`, `tempolimit` und `abgehaengt`; was nicht bekannt ist, bleibt `null`. Steht im
   Bild ein falscher Name, bleibt `beschriftung` unverändert, und `korrektur` nennt den richtigen mit Quelle; der Hinweis steht dann am Foto.
2. **Das Display ist weg, die Daten fehlen noch:** `abgehaengt` auf den Tag setzen, an dem das bekannt wurde. Der Eintrag bleibt sichtbar, überall steht dann „Daten stehen
   aus“, und er zählt nicht mehr als laufende Messung.
3. **Die Daten treffen ein:** Ordner mit der DSD-Datei anlegen, das Foto nach `belege/fotos.json` übernehmen (Gerät aus der DSD-Datei, `korrektur` mitnehmen, `kopie` mit dem
   bisherigen Dateinamen, damit die Bildadresse gleich bleibt, `rechte` mit dem Text aus `ohne-daten.json`), einen `punkt` nach `belege/standort-hinweise.json` übernehmen und
   den Eintrag in `ohne-daten.json` löschen. Die Straßenseite behält ihre Adresse.
4. **Die Verwaltung meldet, dass es keine Daten geben wird:** Eintrag und Foto löschen.

## Orte ohne Hausnummer

Viele Beschlüsse nennen statt einer Hausnummer einen Ort: „Höhe Kita Kückennest“, „Ortseinfahrt Grimlinghausen“, „Höhe Sportanlage“.
`tools/ort_hausnummer.py` sucht den Ort in OpenStreetMap im Umkreis der Straße und nennt das nächste Haus der Straße, bei einer Fläche
(Schulgelände) vom Rand aus gemessen:

```sh
python3 -I tools/ort_hausnummer.py --strasse Konradstraße --tag amenity=school
python3 -I tools/ort_hausnummer.py --strasse Rheinfährstraße --name "Kückennest"
python3 -I tools/ort_hausnummer.py --strasse "Bonner Straße" --tag traffic_sign=city_limit
```

Daraus wird ein gewöhnlicher Hinweis der Art `adresse` mit Hausnummer; `ort` nennt den Ort, OpenStreetMap als Quelle der Zuordnung und den
Abstand („Sankt-Konrad-Schule (OpenStreetMap): nächstes Haus der Konradstraße bei Nr. 22–30, 77 m“). Koordinaten aus OpenStreetMap werden
nicht übernommen; die Lage rechnet `standorte.py` wie immer aus den Hauskoordinaten der Stadt. Welcher Treffer gemeint ist, entscheidet der
Mensch: Ein Name kann mehrfach vorkommen, eine Schule an zwei Straßen liegen.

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
