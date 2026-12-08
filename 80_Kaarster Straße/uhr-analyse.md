# Geräteuhr: 80_Kaarster Straße

Eigene Berechnung, nicht amtlich; Fehler in der Auswertung können nicht ausgeschlossen werden, alle Angaben ohne Gewähr. Erzeugt von `uhr_belege.py` aus den DSD-Dateien und den Mitteilungen der Verwaltung. Alle Zeiten sind Gerätezeit, wie in der CSV. Urteil und Belege sind Ergebnis des Skripts, Schwellen und Regeln stehen in `uhr_belege.py` und `docs/uhr-bewertung.md`.

## DSD17386 Tempo50_2.dsd

182.353 Fahrzeuge in 3 Abschnitt(en): 150.681 plausibel, 31.339 eingeschraenkt, 333 unbrauchbar.

| Abschnitt (Gerätezeit) | Fahrzeuge | Urteil |
|---|---:|---|
| 2025-01-03 09:12 bis 2025-03-02 13:28 | 150.681 | plausibel |
| 2000-11-30 00:00 bis 2000-11-30 04:30 | 333 | unbrauchbar |
| 2025-03-02 16:23 bis 2025-03-19 14:19 | 31.339 | eingeschraenkt |

### 2025-01-03 09:12 bis 2025-03-02 13:28: plausibel (150.681 Fahrzeuge)

- Begründung: wochenrhythmus: Wochenmuster passt zu den Kalendertagen (Korrelation 0.96)
- Begründung: tagesgang: Tagesgang entspricht dem typischen Verlauf (+30 min, Korrelation 0.99)
- Belege:
  - Datum: bestätigt. Datum liegt zwischen 2020 und 2030 und ist nicht das Standarddatum
  - Wochenrhythmus: bestätigt. Wochenmuster passt zu den Kalendertagen (Korrelation 0.96)
  - Tagesgang: bestätigt. Tagesgang entspricht dem typischen Verlauf (+30 min, Korrelation 0.99)
  - Zeitumstellung: offen. keine Zeitumstellung im Segment mit genug Daten davor und danach
  - Mitteilungen der Verwaltung: offen. Ort in keiner Mitteilung mit Erfassungszeitraum genannt
  - Kontinuität: bestätigt. Heartbeat lückenlos, keine Uhrsprünge

### 2000-11-30 00:00 bis 2000-11-30 04:30: unbrauchbar (333 Fahrzeuge)

- Begründung: Zeitstempel im Jahr 2000
- Belege:
  - Datum: widerspricht. Zeitstempel im Jahr 2000
  - Wochenrhythmus: offen. zu kurz für das Wochenmuster (0 volle Tage, nötig 21)
  - Tagesgang: offen. zu wenige Fahrzeuge oder Werktage für den Tagesgang
  - Zeitumstellung: offen. keine Zeitumstellung im Segment mit genug Daten davor und danach
  - Mitteilungen der Verwaltung: offen. Datum der Uhr nicht verwertbar
  - Kontinuität: offen. Gerät lief nur zu 63% der Zeit (Heartbeat), Aufzeichnungslücken

### 2025-03-02 16:23 bis 2025-03-19 14:19: eingeschraenkt, unzureichend belegt (31.339 Fahrzeuge)

- Begründung: nur 1 von 4 unabhängigen Belegen bestätigt, mindestens 2 nötig; nichts widerspricht
- Begründung: tagesgang: Tagesgang entspricht dem typischen Verlauf (+15 min, Korrelation 0.93)
- Belege:
  - Datum: bestätigt. Datum liegt zwischen 2020 und 2030 und ist nicht das Standarddatum
  - Wochenrhythmus: offen. zu kurz für das Wochenmuster (16 volle Tage, nötig 21)
  - Tagesgang: bestätigt. Tagesgang entspricht dem typischen Verlauf (+15 min, Korrelation 0.93)
  - Zeitumstellung: offen. keine Zeitumstellung im Segment mit genug Daten davor und danach
  - Mitteilungen der Verwaltung: offen. Ort in keiner Mitteilung mit Erfassungszeitraum genannt
  - Kontinuität: bestätigt. Heartbeat lückenlos, keine Uhrsprünge

### Gang der Uhr (Ampeltakt)

Aus dem Takt fester Ampelprogramme (`tools/verhalten/ampeltakt.py`, docs/uhr-bewertung.md). Zeiten hier in Ortszeit. Nur berichtet, nicht angewendet.

- 2025-01-03 bis 2025-02-26 (Takt der eigenen Auswertung `e-80-kaarster-strasse-dsd17386-tempo50-2`, Umlauf 85 s, Richtung kommend, 47 Tage): Gang -3,50 s je Tag (Uhr geht nach), Streuung der Tagesphasen 4,1 s.
- 2025-02-26 bis 2025-03-19 (Takt der eigenen Auswertung `e-89-viersener-strasse-am-jroene-meerke-dsd17386-tempo50-3`, Umlauf 85 s, Richtung kommend, 19 Tage): Gang -3,36 s je Tag (Uhr geht nach), Streuung der Tagesphasen 5,0 s.
