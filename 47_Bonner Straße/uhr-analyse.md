# Geräteuhr: 47_Bonner Straße

Eigene Berechnung, nicht amtlich; Fehler in der Auswertung können nicht ausgeschlossen werden, alle Angaben ohne Gewähr. Erzeugt von `uhr_belege.py` aus den DSD-Dateien und den Mitteilungen der Verwaltung. Alle Zeiten sind Gerätezeit, wie in der CSV. Urteil und Belege sind Ergebnis des Skripts, Schwellen und Regeln stehen in `uhr_belege.py` und `docs/uhr-bewertung.md`.

## _12.dsd

292.774 Fahrzeuge in 2 Abschnitt(en): 166.169 plausibel, 126.605 eingeschraenkt.

| Abschnitt (Gerätezeit) | Fahrzeuge | Urteil |
|---|---:|---|
| 2023-07-19 09:43 bis 2023-09-09 01:50 | 126.605 | eingeschraenkt |
| 2023-09-13 20:03 bis 2023-11-16 15:54 | 166.169 | plausibel |

### 2023-07-19 09:43 bis 2023-09-09 01:50: eingeschraenkt, unzureichend belegt (126.605 Fahrzeuge)

- Begründung: nur 1 von 4 unabhängigen Belegen bestätigt, mindestens 2 nötig; nichts widerspricht
- Begründung: tagesgang: Tagesgang entspricht dem typischen Verlauf (+0 min, Korrelation 0.97)
- Belege:
  - Datum: bestätigt. Datum liegt zwischen 2020 und 2030 und ist nicht das Standarddatum
  - Wochenrhythmus: offen. Wochenmuster nicht eindeutig (beste Korrelation 0.63, Abstand 0.47)
  - Tagesgang: bestätigt. Tagesgang entspricht dem typischen Verlauf (+0 min, Korrelation 0.97)
  - Zeitumstellung: offen. keine Zeitumstellung im Segment mit genug Daten davor und danach
  - Mitteilungen der Verwaltung: offen. Ort in keiner Mitteilung mit Erfassungszeitraum genannt
  - Kontinuität: bestätigt. Heartbeat lückenlos, keine Uhrsprünge

### 2023-09-13 20:03 bis 2023-11-16 15:54: plausibel (166.169 Fahrzeuge)

- Begründung: wochenrhythmus: Wochenmuster passt zu den Kalendertagen (Korrelation 0.98)
- Begründung: tagesgang: Tagesgang entspricht dem typischen Verlauf (-15 min, Korrelation 0.94)
- Begründung: zeitumstellung: Tagesgang passt über 1 Zeitumstellung(en) nach der Korrektur
- Belege:
  - Datum: bestätigt. Datum liegt zwischen 2020 und 2030 und ist nicht das Standarddatum
  - Wochenrhythmus: bestätigt. Wochenmuster passt zu den Kalendertagen (Korrelation 0.98)
  - Tagesgang: bestätigt. Tagesgang entspricht dem typischen Verlauf (-15 min, Korrelation 0.94)
  - Zeitumstellung: bestätigt. Tagesgang passt über 1 Zeitumstellung(en) nach der Korrektur
  - Mitteilungen der Verwaltung: offen. Ort in keiner Mitteilung mit Erfassungszeitraum genannt
  - Kontinuität: bestätigt. Heartbeat lückenlos, keine Uhrsprünge

### Gang der Uhr (Ampeltakt)

Aus dem Takt fester Ampelprogramme (`tools/verhalten/ampeltakt.py`, docs/uhr-bewertung.md). Zeiten hier in Ortszeit. Nur berichtet, nicht angewendet.

- 2023-07-19 bis 2023-09-05 (Takt der eigenen Auswertung `e-38-konrad-adenauer-ring-goerresschule-10`, Umlauf 85 s, Richtung kommend, 42 Tage): Gang -1,70 s je Tag (Uhr geht nach), Streuung der Tagesphasen 1,6 s.
- Auslesung, danach weiter am selben Ort (Beginn dieser Datei 2023-07-19T09:43, Takt der eigenen Auswertung `e-38-konrad-adenauer-ring-goerresschule-10`, Umlauf 85 s, Richtung kommend): Die Phase springt um -34,5 s (nur modulo Umlauf bestimmt). Wäre die alte Uhr (gestellt 2023-05-04T13:39, 75,8 Tage) jetzt auf die richtige Zeit gestellt worden, wären es -41,1 s; Abweichung +6,6 s.
- 2023-09-14 bis 2023-11-16 (Takt der eigenen Auswertung `e-47-bonner-strasse-12`, Umlauf 95 s, Richtung kommend, 55 Tage): Gang -1,64 s je Tag (Uhr geht nach), Streuung der Tagesphasen 1,9 s.
