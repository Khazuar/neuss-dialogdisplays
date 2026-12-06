# Geräteuhr: 19_Bataverstraße

Eigene Berechnung, nicht amtlich; Fehler in der Auswertung können nicht ausgeschlossen werden, alle Angaben ohne Gewähr. Erzeugt von `uhr_belege.py` aus den DSD-Dateien und den Mitteilungen der Verwaltung. Alle Zeiten sind Gerätezeit, wie in der CSV. Urteil und Belege sind Ergebnis des Skripts, Schwellen und Regeln stehen in `uhr_belege.py` und `docs/uhr-bewertung.md`.

## 23_05_04_Bataverstraße.dsd

105.698 Fahrzeuge in 1 Abschnitt(en): 105.698 plausibel.

| Abschnitt (Gerätezeit) | Fahrzeuge | Urteil |
|---|---:|---|
| 2023-03-15 10:28 bis 2023-05-04 13:39 | 105.698 | plausibel |

### 2023-03-15 10:28 bis 2023-05-04 13:39: plausibel (105.698 Fahrzeuge)

- Begründung: wochenrhythmus: Wochenmuster passt zu den Kalendertagen (Korrelation 0.86)
- Begründung: tagesgang: Tagesgang entspricht dem typischen Verlauf (+0 min, Korrelation 0.99)
- Belege:
  - Datum: bestätigt. Datum liegt zwischen 2020 und 2030 und ist nicht das Standarddatum
  - Wochenrhythmus: bestätigt. Wochenmuster passt zu den Kalendertagen (Korrelation 0.86)
  - Tagesgang: bestätigt. Tagesgang entspricht dem typischen Verlauf (+0 min, Korrelation 0.99)
  - Zeitumstellung: offen. keine Zeitumstellung im Segment mit genug Daten davor und danach
  - Mitteilungen der Verwaltung: offen. Ort in keiner Mitteilung mit Erfassungszeitraum genannt
  - Kontinuität: bestätigt. Heartbeat lückenlos, keine Uhrsprünge

### Gang der Uhr (Ampeltakt)

Aus dem Takt fester Ampelprogramme (`tools/verhalten/ampeltakt.py`, docs/uhr-bewertung.md). Zeiten hier in Ortszeit. Nur berichtet, nicht angewendet.

- 2023-03-21 bis 2023-05-04 (Takt der eigenen Auswertung `e-19-bataverstrasse-23-05-04-bataverstrasse`, Umlauf 85 s, Richtung gehend, 39 Tage): Gang -1,68 s je Tag (Uhr geht nach), Streuung der Tagesphasen 3,7 s.
