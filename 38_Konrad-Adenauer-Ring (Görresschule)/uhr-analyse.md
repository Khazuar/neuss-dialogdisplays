# Geräteuhr: 38_Konrad-Adenauer-Ring (Görresschule)

Eigene Berechnung, nicht amtlich; Fehler in der Auswertung können nicht ausgeschlossen werden, alle Angaben ohne Gewähr. Erzeugt von `uhr_belege.py` aus den DSD-Dateien und den Mitteilungen der Verwaltung. Alle Zeiten sind Gerätezeit, wie in der CSV. Urteil und Belege sind Ergebnis des Skripts, Schwellen und Regeln stehen in `uhr_belege.py` und `docs/uhr-bewertung.md`.

## _10.dsd

187.732 Fahrzeuge in 1 Abschnitt(en): 187.732 plausibel.

| Abschnitt (Gerätezeit) | Fahrzeuge | Urteil |
|---|---:|---|
| 2023-05-04 13:39 bis 2023-07-19 09:42 | 187.732 | plausibel |

### 2023-05-04 13:39 bis 2023-07-19 09:42: plausibel (187.732 Fahrzeuge)

- Begründung: wochenrhythmus: Wochenmuster passt zu den Kalendertagen (Korrelation 0.93)
- Begründung: tagesgang: Tagesgang entspricht dem typischen Verlauf (+0 min, Korrelation 0.97)
- Belege:
  - Datum: bestätigt. Datum liegt zwischen 2020 und 2030 und ist nicht das Standarddatum
  - Wochenrhythmus: bestätigt. Wochenmuster passt zu den Kalendertagen (Korrelation 0.93)
  - Tagesgang: bestätigt. Tagesgang entspricht dem typischen Verlauf (+0 min, Korrelation 0.97)
  - Zeitumstellung: offen. keine Zeitumstellung im Segment mit genug Daten davor und danach
  - Mitteilungen der Verwaltung: offen. Ort in keiner Mitteilung mit Erfassungszeitraum genannt
  - Kontinuität: bestätigt. Heartbeat lückenlos, keine Uhrsprünge

### Gang der Uhr (Ampeltakt)

Aus dem Takt fester Ampelprogramme (`tools/verhalten/ampeltakt.py`, docs/uhr-bewertung.md). Zeiten hier in Ortszeit. Nur berichtet, nicht angewendet.

- Auslesung, danach weiter am selben Ort (Beginn dieser Datei 2023-05-04T13:39, Takt der eigenen Auswertung `e-19-bataverstrasse-23-05-04-bataverstrasse`, Umlauf 85 s, Richtung gehend): Die Phase springt um +0,3 s (nur modulo Umlauf bestimmt). Wäre die alte Uhr (gestellt 2023-03-15T10:27, 50,1 Tage) jetzt auf die richtige Zeit gestellt worden, wären es -0,8 s; Abweichung +1,0 s.
- 2023-05-11 bis 2023-07-19 (Takt der eigenen Auswertung `e-38-konrad-adenauer-ring-goerresschule-10`, Umlauf 85 s, Richtung kommend, 60 Tage): Gang -1,70 s je Tag (Uhr geht nach), Streuung der Tagesphasen 1,4 s.
