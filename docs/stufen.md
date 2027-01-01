# Maßstab: qualifizierte Einhaltung

> Eigener Maßstab nach festen Regeln, nicht amtlich. Fehler im Verfahren und in der Auswertung können nicht ausgeschlossen werden (ohne Gewähr).

Die Seite bewertet mit einer einzigen Größe, der **qualifizierten Einhaltung**: dem Anteil der Fahrzeuge, die höchstens 3 km/h über dem Tempolimit
fahren (ab 100 km/h: 3 %). Bei Tempo 30 zählt also bis 33 km/h als eingehalten, bei Tempo 50 bis 53 km/h. Auf der Seite heißt sie kurz „Einhaltung“, und an
den großen Zahlen steht die Toleranz dabei.

## Warum 3 km/h

Die 3 km/h sind die **einzige** Toleranz der Seite.

- Die Displays sind keine geeichten Messgeräte und zeigen ganze km/h. Ob ein Fahrzeug 1, 2 oder 3 km/h zu schnell war, lässt sich mit ihnen nicht sicher sagen.
- So viel wird bei der amtlichen Überwachung üblicherweise vom Messwert abgezogen; erst was danach über dem Limit bleibt, wird geahndet.

Die Toleranz gleicht die Unsicherheit der Messung aus. Sie heißt nicht, dass 3 km/h zu viel erlaubt oder harmlos wären.

Den Anteil ohne Toleranz zeigt die Seite nicht. Er steht zur Nachprüfung in den Dateien (`einhaltungsquote_ohne_toleranz_prozent`, [DATEN.md](../DATEN.md)).
Fehlt die Einhaltung ganz, hat das Gerät erst ab dem Tempolimit aufgezeichnet ([stadtzahlen.md](stadtzahlen.md)).

## Farbskala

Karte, Listen und Tabellen färben stufenlos nach der qualifizierten Einhaltung. Zwischen den Ankern wird in OKLab gemischt, damit gleiche Unterschiede etwa
gleich groß aussehen:

| Einhaltung | Farbe |
|---|---|
| 100 % | Grün |
| 75 % | Gelb |
| 50 % | Rot |
| 0 % | Schwarz |

Die Anker sind eine Festlegung, keine amtliche Einstufung. Grau ist, was keine Quote hat oder nicht mitzählt, auch eine Messung an der
[Grenze zweier Tempolimits](limitwechsel.md). Die Quote steht als Zahl daneben, in der Zelle oder beim Antippen; die Farbe allein muss niemand lesen können.

## Farben in den Diagrammen

| Farbe | Tempo | bei Tempo 30 | bei Tempo 50 |
|---|---|---|---|
| Blau: eingehalten | bis Limit + 3 km/h | bis 33 | bis 53 |
| Orange: zu schnell | darüber, unter Aufprall 30 | 34 bis 37 | 54 bis 55 |
| Rot: Aufprall 30 | im Modell Aufprall mit mindestens 30 km/h | ab 38 | ab 56 |

Die Grenze zu Rot rechnet `dsd2csv.aufprall_marke` aus dem [Bremsmodell](gefaehrdung.md) (20 → 30, 30 → 38, 40 → 47, 50 → 56, 70 → 75 km/h). Breitere Balken werden so
gewählt, dass beide Grenzen zwischen zwei Balken liegen. Die blaue Fläche ist damit genau die angezeigte Einhaltung.

## Und die V85?

Die V85 ist das Tempo, das 85 von 100 Fahrzeugen höchstens fahren. Sie steht auf den Straßenseiten unter „Weitere Kennzahlen“ neben Durchschnitt, V95 und V99, ohne Farbe
und ohne Vergleich mit dem Limit. Beides hängt zusammen: Eine qualifizierte Einhaltung von mindestens 85 % entspricht einer V85 von höchstens Limit + 3 km/h.

Die „Richtlinien für die Anlage von Stadtstraßen“ (RASt 06, FGSV; hier nach der englischen Übersetzung von 2012) haben keine Stufen, nach denen sich eine gemessene V85
bewerten ließe. Am nächsten kommt dem Abschnitt 5.3.2 (S. 63): Kreuzungen, die nur mit Verkehrszeichen geregelt sind, sind aus Gründen der Verkehrssicherheit in der Regel
ungeeignet, wenn zu erwarten ist, dass mehr als 15 % des frei fließenden Verkehrs das Tempolimit überschreiten. Die RASt ist eine Richtlinie für den Entwurf von Straßen,
kein Maßstab für Messungen.

## Die Stufen der Verwaltung

Die Verwaltung bewertet nach der V85. Bei den Messstellen, für die sie V85, Tempolimit und Einstufung nennt, heißt es
(`belege/ris-messstellen.json`, Stand Dezember 2026):

| V85 über dem Limit | Wortlaut der Verwaltung |
|---|---|
| bis +3 km/h | „völlig unkritisch“ (einmal „unkritisch“) |
| +4 bis +7 | meist „unkritisch“, auch „völlig unkritisch“ und „noch akzeptabel“ |
| +8 | „noch akzeptabel“ |
| +9 | „noch akzeptabel“, „grenzwertig“ und „überdurchschnittlich hoch“ |
| ab +11 | „überdurchschnittlich hoch“, „überhöht“, „deutlich zu hoch“ |

Diese Wörter stehen auf der Seite nur dort, wo wir die Mitteilung wiedergeben, und sind als Einstufung der Verwaltung gekennzeichnet.

Code: `farbskala.py` (die einzige Definition der Farben; `rahmen.py` schreibt daraus `farbskala.js`), `dsd2csv.py` (`eingehalten_bis`, `aufprall_marke`),
`strassenseite.tempo_art` und `site/filter.js` (Farben der Balken). Tests: `test_farbskala.py`, `test_dsd2csv.py`, `test_seiten.py`, `test_filter.py`.
