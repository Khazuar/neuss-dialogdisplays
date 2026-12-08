# Geräteuhr: 07_Lupinen_Nierenhofstraße

Eigene Berechnung, nicht amtlich; Fehler in der Auswertung können nicht ausgeschlossen werden, alle Angaben ohne Gewähr. Erzeugt von `uhr_belege.py` aus den DSD-Dateien und den Mitteilungen der Verwaltung. Alle Zeiten sind Gerätezeit, wie in der CSV. Urteil und Belege sind Ergebnis des Skripts, Schwellen und Regeln stehen in `uhr_belege.py` und `docs/uhr-bewertung.md`.

## _4.dsd

175.016 Fahrzeuge in 1 Abschnitt(en): 175.016 eingeschraenkt.

| Abschnitt (Gerätezeit) | Fahrzeuge | Urteil |
|---|---:|---|
| 2023-11-16 16:06 bis 2024-03-19 08:37 | 175.016 | eingeschraenkt |

### 2023-11-16 16:06 bis 2024-03-19 08:37: eingeschraenkt, unzureichend belegt (175.016 Fahrzeuge)

- Begründung: nur 1 von 4 unabhängigen Belegen bestätigt, mindestens 2 nötig; nichts widerspricht
- Begründung: tagesgang: Tagesgang entspricht dem typischen Verlauf (+15 min, Korrelation 0.99)
- Belege:
  - Datum: bestätigt. Datum liegt zwischen 2020 und 2030 und ist nicht das Standarddatum
  - Wochenrhythmus: offen. Wochenmuster nicht eindeutig (beste Korrelation 0.74, Abstand 0.25)
  - Tagesgang: bestätigt. Tagesgang entspricht dem typischen Verlauf (+15 min, Korrelation 0.99)
  - Zeitumstellung: offen. keine Zeitumstellung im Segment mit genug Daten davor und danach
  - Mitteilungen der Verwaltung: offen. Ort in 1 Mitteilung(en) genannt, aber kein Zeitraum passt zum Segment
  - Kontinuität: offen. Uhr wurde vor diesem Segment um 54 Minuten zurückgestellt

### Gang der Uhr (Ampeltakt)

Aus dem Takt fester Ampelprogramme (`tools/verhalten/ampeltakt.py`, docs/uhr-bewertung.md). Zeiten hier in Ortszeit. Nur berichtet, nicht angewendet.

- 2023-12-02 bis 2024-03-18 (Takt der eigenen Auswertung `e-07-lupinen-nierenhofstrasse-4`, Umlauf 85 s, Richtung kommend, 85 Tage): Gang -2,44 s je Tag (Uhr geht nach), Streuung der Tagesphasen 9,2 s.
