# Ortsverzeichnis für die Suche

> Eigene Auswertung, nicht amtlich. Fehler können nicht ausgeschlossen werden (ohne Gewähr).

Die Suche auf der Startseite und auf der Karte kennt nicht nur die gemessenen Straßen, sondern alle Neusser Straßen, Stadtteile und kleineren Ortslagen.
Wo noch kein Display gemessen hat, nennt sie die nächsten Messstellen und den Bezirksausschuss. `ortsverzeichnis.py` schreibt das Verzeichnis dafür
nach `suche.json`; der Browser lädt es erst, wenn jemand sucht.

## Quellen

| Angabe | Datei | Quelle |
|---|---|---|
| Straßen und Hauskoordinaten | `belege/neuss-adressen.csv` | Geobasis NRW, dl-de/zero-2-0 |
| 28 Stadtteile (Flächen) | `belege/neuss-stadtteile.json` | Rhein-Kreis Neuss, dl-de/zero-2-0 |
| 8 Stadtbezirke (Flächen) | `belege/neuss-stadtbezirke.json` | nachgezeichnet nach der Gebietskarte in Anlage 1 der Hauptsatzung der Stadt Neuss |
| kleine Ortslagen (Punkte) | `belege/osm-orte.json` | © OpenStreetMap-Mitwirkende, ODbL |

`tools/ortsteile_holen.py` lädt Stadtteile und Ortslagen neu.

## Zuordnung

- **Straße:** nach ihren Hauskoordinaten. Eine Straße gehört auch zu einem zweiten Stadtteil oder Bezirk, wenn dort mindestens 10 % ihrer Adressen liegen.
- **Messung:** wie ihre Straße, wenn diese nur in einem Gebiet liegt, sonst nach dem geschätzten Punkt der Messstelle ([standorte.md](standorte.md)).
- **Ortslage:** ein Punkt mit Umkreis (600 m bei Vierteln, sonst 1000 m), denn Flächen gibt es dafür nicht. Eine Messstelle am Rand kann fehlen oder zu viel sein.
- **Nächste Messstellen:** die drei mit der kürzesten Luftlinie ab der nächstgelegenen Adresse der Straße, bei Stadtteilen und Ortslagen ohne Messung
  ebenso. Die Lage der Messstellen ist oft geschätzt, der Abstand deshalb nur ungefähr.

- **Laufende Messung** ([standorte.md](standorte.md#laufende-messungen)): Ihre Straße gilt als gemessen und steht mit „Messung läuft“ da. Die Zahl der Messstellen je Ort zählt sie
  nicht mit; gibt es in einem Ort nur laufende, steht dort „Messung läuft“ statt „keine Messung“. Unter den nächsten Messstellen kommt sie zu den dreien mit Daten dazu, wenn
  sie näher liegt als die dritte.

## Suche

Groß- und Kleinschreibung, Umlaute (auch ae, oe, ue), ß, „Str.“ und „Sankt“ spielen keine Rolle. Passt nichts genau, lässt die Suche je nach Länge ein bis zwei
Tippfehler zu und sagt das dazu (`site/start.js`: `sucheAlles`). Bei Straßen mit mehreren Messungen stehen diese einzeln darunter, die neueste zuerst; passen zu viele
Straßen zur Eingabe, nennt die Liste bei den unteren nur die Zahl der Messungen.

## Grenzen

- Die Bezirksgrenzen sind von Hand nachgezeichnet, auf etwa 50 m genau. Einzelne Häuser an der Grenze können im falschen Bezirk landen.
- Zum Vergleich: Für 61 Messstellen steht in den Mitteilungen der Verwaltung, an welchen Bezirksausschuss sie gingen. Bei 60 stimmt der Bezirk überein. Die Ausnahme ist
  „Im Tal“ (Mitteilung an den Bezirksausschuss I, nach der Karte im Bezirk II).
- Plätze und Wege ohne Hausnummer fehlen, weil das Verzeichnis aus Adressen entsteht.

Code: `ortsverzeichnis.py`, `site/start.js`, Tests: `test_ortsverzeichnis.py`, `test_startseite.py`.
