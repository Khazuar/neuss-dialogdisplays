# Geräteuhr: 79_Rosmarinstraße

Eigene Berechnung, nicht amtlich; Fehler in der Auswertung können nicht ausgeschlossen werden, alle Angaben ohne Gewähr. Erzeugt von `uhr_belege.py` aus den DSD-Dateien und den Mitteilungen der Verwaltung. Alle Zeiten sind Gerätezeit, wie in der CSV. Urteil und Belege sind Ergebnis des Skripts, Schwellen und Regeln stehen in `uhr_belege.py` und `docs/uhr-bewertung.md`.

## _16.dsd

55.987 Fahrzeuge in 2 Abschnitt(en): 55.983 plausibel, 4 eingeschraenkt.

| Abschnitt (Gerätezeit) | Fahrzeuge | Urteil |
|---|---:|---|
| 2024-12-04 09:48 bis 2025-03-19 15:12 | 55.983 | plausibel |
| 1 weitere Abschnitte | 4 | eingeschraenkt |

### 2024-12-04 09:48 bis 2025-03-19 15:12: plausibel (55.983 Fahrzeuge)

- Begründung: wochenrhythmus: Wochenmuster passt zu den Kalendertagen (Korrelation 0.96)
- Begründung: tagesgang: Tagesgang entspricht dem typischen Verlauf (+0 min, Korrelation 0.97)
- Belege:
  - Datum: bestätigt. Datum liegt zwischen 2020 und 2030 und ist nicht das Standarddatum
  - Wochenrhythmus: bestätigt. Wochenmuster passt zu den Kalendertagen (Korrelation 0.96)
  - Tagesgang: bestätigt. Tagesgang entspricht dem typischen Verlauf (+0 min, Korrelation 0.97)
  - Zeitumstellung: offen. keine Zeitumstellung im Segment mit genug Daten davor und danach
  - Mitteilungen der Verwaltung: offen. Ort in keiner Mitteilung mit Erfassungszeitraum genannt
  - Kontinuität: offen. Uhr wurde vor diesem Segment um 57 Minuten zurückgestellt

### Gang der Uhr (Ampeltakt)

Aus dem Takt fester Ampelprogramme (`tools/verhalten/ampeltakt.py`, docs/uhr-bewertung.md). Zeiten hier in Ortszeit. Nur berichtet, nicht angewendet.

- 2024-12-04 bis 2024-12-13 (Takt der eigenen Auswertung `e-07-2024-einsteinstrasse-15`, Umlauf 85 s, Richtung kommend, 9 Tage): Gang -2,22 s je Tag (Uhr geht nach), Streuung der Tagesphasen 2,4 s.
- Auslesung, danach weiter am selben Ort (Beginn dieser Datei 2024-12-04T09:48, Takt der eigenen Auswertung `e-07-2024-einsteinstrasse-15`, Umlauf 85 s, Richtung kommend): Die Phase springt um +18,8 s (nur modulo Umlauf bestimmt). Wäre die alte Uhr (gestellt 2024-07-24T09:48, 133,0 Tage) jetzt auf die richtige Zeit gestellt worden, wären es -42,2 s; Abweichung -24,0 s.
