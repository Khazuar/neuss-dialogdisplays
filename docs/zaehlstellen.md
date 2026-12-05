# Radzählstellen

> Eigene Auswertung; Fehler können nicht ausgeschlossen werden (ohne Gewähr). Das ist keine Rechtsberatung.

Die Dialogdisplays messen Geschwindigkeiten, sagen aber nicht, welches Verkehrsmittel gemessen wurde. Radzählstellen zählen dagegen nur
Räder, ohne Geschwindigkeit. Ihre stündlichen Zählungen dienen im Modell der Verhaltensgruppen als **Reihen** mit belegtem Radverkehr:
Bezug für das Verhalten (Wetter, Kalender, Tagesgang), nicht für ein Geschwindigkeitsprofil ([verhalten.md](verhalten.md#reihen)).
`zaehlstellen.py` erzeugt daraus `belege/zaehlstellen.json`.

## Quellen und Lizenz

Beide Reihen stammen aus dem Open-Data-Portal des Rhein-Kreises Neuss (<https://opendata.rhein-kreis-neuss.de>):

| ID | Zählstelle | Datensatz | Herausgeber, Lizenz | Zeitraum |
| --- | --- | --- | --- | --- |
| Z-RS5 | Radschnellweg RS5, Hammer Landstraße (Neuss) | [stadt-neuss-radzaehlstelle-radschnellweg-hammer-landstrasse](https://opendata.rhein-kreis-neuss.de/explore/assets/stadt-neuss-radzaehlstelle-radschnellweg-hammer-landstrasse/) | Stadt Neuss, CC BY-SA 4.0 | ab 03.07.2026 |
| Z-MEE | Rheindeich Meerbusch | [eco-counter-data](https://opendata.rhein-kreis-neuss.de/explore/assets/eco-counter-data/), Kanäle 101019715 und 104019715 | Rhein-Kreis Neuss, CC0 | hier ab 01.03.2022, Datensatz bis 05.07.2026 |

**Lizenz der Datei: CC BY-SA 4.0.** Die Reihe der Stadt Neuss verlangt Namensnennung und Weitergabe unter gleichen Bedingungen; die
CC0-Reihe aus Meerbusch darf in derselben Datei unter dieser Lizenz stehen. Quellenvermerk: „Quelle: Stadt Neuss (Z-RS5, CC BY-SA 4.0)
und Rhein-Kreis Neuss (Z-MEE, CC0), Open-Data-Portal Rhein-Kreis Neuss; ausgewählt und auf Ortszeit-Stunden umgerechnet“. Er steht auch im
Kopf der Datei.

Der Datensatz `eco-counter-data` enthält fünf Zählstationen. Die übrigen (Dormagen, Grevenbroich, Jüchen, Neuss am Rhein) sind nicht
aufgenommen: Sie liegen außerhalb der Stadt oder melden seit 2025 keine Werte mehr; die Station „Neuss“ am Rhein endet im Mai 2025 und
hat von Mai bis Juli 2023 keine Zählungen. Welche Kanäle in Meerbusch Räder zählen, steht nicht im Datensatz: Genommen sind die beiden mit
den meisten Zählungen (zusammen etwa 85 %), die anderen beiden gelten als Fußverkehr. Das ist eine Annahme.

## Aufbereitung

- **Zeitangabe:** Die Quelle gibt UTC und den Beginn der Stunde an. Gespeichert wird je Ortszeit-Tag eine Liste von 24 Zählungen. An der
  Umstellung auf Sommerzeit fehlt eine Stunde (null), an der Rückstellung wird die doppelte Stunde addiert.
- **Ausfälle:** Ein Tag, an dem eine Zählstelle insgesamt 0 zählt, gilt als Ausfall (null). Bis zum Stand 05.12.2026 gibt es keinen.
- **Lage:** Meerbusch mit den Koordinaten des Datensatzes. Der Datensatz der RS5-Zählstelle hat keine Koordinaten; die ungefähre Lage
  (51,20143 / 6,70419) hat der Betreiber dieses Repositorys angegeben.

## Verwendung

`tools/verhalten/reihen.py` rechnet das Verhalten einer Reihe im Modell der Verhaltensgruppen (72 Zellen Stunde × Tagtyp, Wetter, Licht,
Ferien, Feiertag, langsamer Trend), aber ohne Verkehrsdichte: Die Faktoren sind absolut („so viel weniger Räder bei Regen“). Ohne
weitere Angabe je Kalenderjahr, mit `--einsaetze` im Zeitfenster jeder eigenen Auswertung.

| Reihe, Zeitraum | Regen 0,5–2 mm | Nacht | Werktag zu Sonntag (je Stunde) |
| --- | --- | --- | --- |
| Z-MEE 2022 | ×0,31 | ×0,41 | 0,60 |
| Z-MEE 2023 | ×0,40 | ×0,48 | 0,67 |
| Z-MEE 2024 | ×0,37 | ×0,48 | 0,60 |
| Z-MEE 2025 | ×0,37 | ×0,37 | 0,73 |
| Z-MEE 2026 (bis 05.07.) | ×0,28 | ×0,30 | 0,78 |
| Z-RS5 2026 (ab 03.07.) | ×0,54 | ×0,84 | 0,92 |

Die Bereiche der Faktoren (in `--json`) sind zu eng: Wie bei den Verhaltensgruppen berücksichtigt der Standardfehler nicht, dass
aufeinanderfolgende Stunden zusammenhängen.

## Nachrechnen

```
python3 -I zaehlstellen.py --von 2022-03-01 -o belege/zaehlstellen.json
NUMPY_PFAD=... python3 -I tools/verhalten/reihen.py [--einsaetze _vorschau/einsaetze.json] [--json reihen.json]
```
