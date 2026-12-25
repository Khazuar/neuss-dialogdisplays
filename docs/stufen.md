# Einstufung: V85 gegen das Tempolimit

> Eigene Einstufung nach festen Regeln, nicht amtlich. Fehler im Verfahren und in der Auswertung können nicht ausgeschlossen werden (ohne Gewähr).

Tabellen und Karten färben die V85 nach ihrem Abstand zum Tempolimit. Diese Stufen sind unsere, nicht die der Verwaltung.

| V85 über dem Limit | Farbe | Lesart |
|---|---|---|
| bis 0 km/h | Grün | mindestens 85 % der Fahrzeuge halten das Limit ein |
| +1 bis +3 | Gelb | darüber, aber im Bereich der Messtoleranz |
| +4 bis +6 | Orange | auch nach Abzug der Messtoleranz über dem Limit |
| +7 bis +9 | Rot | |
| ab +10 | Dunkelrot | |

Die **Einhaltung** folgt derselben Grenze: V85 höchstens am Limit heißt, dass mindestens 85 % das Limit einhalten. Ab 85 % ist sie grün, darunter
gelb, unter 50 % (mehr als die Hälfte fährt zu schnell) rot. Die qualifizierte Einhaltung (Limit plus Messtoleranz) hat dieselben
Schwellen und ist darum nie strenger gefärbt als die Einhaltung.

## Warum ohne Zuschlag

Die V85 ist die Geschwindigkeit, die 85 % der Fahrzeuge nicht überschreiten. Sie lässt die schnellsten 15 % schon außer Acht. Ein weiterer Zuschlag
würde ein zweites Mal Nachsicht üben: V85 = Limit + 8 heißt, dass mindestens 15 % der Fahrzeuge 8 km/h oder mehr zu schnell sind.

Die „Richtlinien für die Anlage von Stadtstraßen“ (RASt 06, FGSV; hier nach der englischen Übersetzung von 2012) kennen ebenfalls keinen solchen
Zuschlag. Sie nennen die V85 nur an wenigen Stellen, etwa bei der Führung des Radverkehrs, bei Querungsstellen und bei baulicher
Verkehrsberuhigung, und haben keine Stufen, nach denen sich eine gemessene V85 bewerten ließe. Am nächsten kommt dem Abschnitt 5.3.2 (S. 63):
Kreuzungen, die nur mit Verkehrszeichen geregelt sind, sind aus Gründen der Verkehrssicherheit in der Regel ungeeignet, wenn zu erwarten ist, dass
mehr als 15 % des frei fließenden Verkehrs das Tempolimit überschreiten. Das ist dieselbe Grenze wie V85 = Limit, ohne Toleranz.

Grenzen dieses Vergleichs:

- Die RASt ist eine Richtlinie für den Entwurf von Straßen, kein Maßstab für Messungen. Die Stelle betrifft die Wahl der Kreuzungsart.
- Sie spricht vom frei fließenden Verkehr. Unsere V85 zählt alle Fahrzeuge, auch solche, die im Pulk oder beim Abbiegen langsamer fahren. Sie liegt
  dadurch eher niedriger.

## Messtoleranz und qualifizierte Überschreitung

Die V85 enthält eine Nachsicht gegenüber den Fahrenden, aber **keine Messtoleranz**: Misst ein Gerät 2 km/h zu viel, verschiebt sich die V85 um
2 km/h. Die Displays sind keine geeichten Messgeräte, und die V85 steht in ganzen km/h. Ein Abstand von 1 bis 3 km/h lässt sich deshalb nicht
sicher von 0 unterscheiden. Darum hat dieser Bereich eine eigene Stufe.

Für das einzelne Fahrzeug zählt die **qualifizierte Überschreitung**: Tempo nach Abzug von 3 km/h (ab 100 km/h: 3 %) über dem Limit. So viel
wird bei der amtlichen Überwachung üblicherweise vom Messwert abgezogen; erst was danach bleibt, wird geahndet. Erlaubt ist auch die kleinere
Überschreitung nicht. Eine qualifizierte Überschreitung nennen wir ein mögliches Problem, mehr sagt die Zahl allein nicht.

## Die Stufen der Verwaltung

Die Verwaltung stuft in ihren Mitteilungen großzügiger ein. Bei den Messstellen, für die sie V85, Tempolimit und Einstufung nennt, heißt es
(`belege/ris-messstellen.json`, Stand Dezember 2026):

| V85 über dem Limit | Wortlaut der Verwaltung |
|---|---|
| bis +3 km/h | „völlig unkritisch“ (einmal „unkritisch“) |
| +4 bis +7 | meist „unkritisch“, auch „völlig unkritisch“ und „noch akzeptabel“ |
| +8 | „noch akzeptabel“ |
| +9 | „noch akzeptabel“, „grenzwertig“ und „überdurchschnittlich hoch“ |
| ab +11 | „überdurchschnittlich hoch“, „überhöht“, „deutlich zu hoch“ |

Diese Wörter stehen auf der Seite nur dort, wo wir die Mitteilung wiedergeben, und sind als Einstufung der Verwaltung gekennzeichnet.

Code: `stufen.py` (`klasse_v85`, `klasse_quote`), dieselben Grenzen in `site/filter.js` und `site/tabelle.html`. Tests: `test_stadtzahlen.py`, `test_seiten.py`, `test_filter.py`.
