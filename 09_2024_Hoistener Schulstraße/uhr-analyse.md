# Geräteuhr: 09_2024_Hoistener Schulstraße

Eigene Berechnung, nicht amtlich; Fehler in der Auswertung können nicht ausgeschlossen werden, alle Angaben ohne Gewähr. Erzeugt von `uhr_belege.py` aus den DSD-Dateien und den Mitteilungen der Verwaltung. Alle Zeiten sind Gerätezeit, wie in der CSV. Urteil und Belege sind Ergebnis des Skripts, Schwellen und Regeln stehen in `uhr_belege.py` und `docs/uhr-bewertung.md`.

## DSD17400 Tempo30_4.dsd

142.984 Fahrzeuge in 1 Abschnitt(en): 142.984 plausibel.

| Abschnitt (Gerätezeit) | Fahrzeuge | Urteil |
|---|---:|---|
| 2024-07-23 08:53 bis 2024-12-04 11:10 | 142.984 | plausibel |

### 2024-07-23 08:53 bis 2024-12-04 11:10: plausibel (142.984 Fahrzeuge)

- Begründung: wochenrhythmus: Wochenmuster passt zu den Kalendertagen (Korrelation 0.90)
- Begründung: tagesgang: Tagesgang entspricht dem typischen Verlauf (-15 min, Korrelation 0.98)
- Begründung: zeitumstellung: Tagesgang passt über 1 Zeitumstellung(en) nach der Korrektur
- Belege:
  - Datum: bestätigt. Datum liegt zwischen 2020 und 2030 und ist nicht das Standarddatum
  - Wochenrhythmus: bestätigt. Wochenmuster passt zu den Kalendertagen (Korrelation 0.90)
  - Tagesgang: bestätigt. Tagesgang entspricht dem typischen Verlauf (-15 min, Korrelation 0.98)
  - Zeitumstellung: bestätigt. Tagesgang passt über 1 Zeitumstellung(en) nach der Korrektur
  - Mitteilungen der Verwaltung: offen. Ort in keiner Mitteilung mit Erfassungszeitraum genannt
  - Kontinuität: bestätigt. Heartbeat lückenlos, keine Uhrsprünge

### Gang der Uhr (Ampeltakt)

Aus dem Takt fester Ampelprogramme (`tools/verhalten/ampeltakt.py`, docs/uhr-bewertung.md). Zeiten hier in Ortszeit. Nur berichtet, nicht angewendet.

- 2024-07-23 bis 2024-09-12 (Takt der eigenen Auswertung `e-17-nordkanalallee-dsd17400-tempo30-3`, Umlauf 95 s, Richtung kommend, 45 Tage): Gang -1,90 s je Tag (Uhr geht nach), Streuung der Tagesphasen 3,7 s.
- Auslesung, danach weiter am selben Ort (Beginn dieser Datei 2024-07-23T08:53, Takt der eigenen Auswertung `e-17-nordkanalallee-dsd17400-tempo30-3`, Umlauf 95 s, Richtung kommend): Die Phase springt um -19,4 s (nur modulo Umlauf bestimmt). Wäre die alte Uhr (gestellt 2024-04-23T10:57, 90,9 Tage) jetzt auf die richtige Zeit gestellt worden, wären es -31,8 s; Abweichung +12,4 s.
