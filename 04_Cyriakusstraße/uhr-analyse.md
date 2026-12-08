# Geräteuhr: 04_Cyriakusstraße

Eigene Berechnung, nicht amtlich; Fehler in der Auswertung können nicht ausgeschlossen werden, alle Angaben ohne Gewähr. Erzeugt von `uhr_belege.py` aus den DSD-Dateien und den Mitteilungen der Verwaltung. Alle Zeiten sind Gerätezeit, wie in der CSV. Urteil und Belege sind Ergebnis des Skripts, Schwellen und Regeln stehen in `uhr_belege.py` und `docs/uhr-bewertung.md`.

## 23_05_04_Cyriakusstraße.dsd

35.016 Fahrzeuge in 2 Abschnitt(en): 35.016 eingeschraenkt.

| Abschnitt (Gerätezeit) | Fahrzeuge | Urteil |
|---|---:|---|
| 2023-03-15 10:39 bis 2023-03-21 09:57 | 7.355 | eingeschraenkt |
| 2020-01-01 12:00 bis 2020-02-14 16:03 | 27.661 | eingeschraenkt |

### 2023-03-15 10:39 bis 2023-03-21 09:57: eingeschraenkt, unzureichend belegt (7.355 Fahrzeuge)

- Begründung: nur 1 von 4 unabhängigen Belegen bestätigt, mindestens 2 nötig; nichts widerspricht
- Begründung: tagesgang: Tagesgang entspricht dem typischen Verlauf (+30 min, Korrelation 0.98)
- Belege:
  - Datum: bestätigt. Datum liegt zwischen 2020 und 2030 und ist nicht das Standarddatum
  - Wochenrhythmus: offen. zu kurz für das Wochenmuster (5 volle Tage, nötig 21)
  - Tagesgang: bestätigt. Tagesgang entspricht dem typischen Verlauf (+30 min, Korrelation 0.98)
  - Zeitumstellung: offen. keine Zeitumstellung im Segment mit genug Daten davor und danach
  - Mitteilungen der Verwaltung: offen. Ort in 1 Mitteilung(en) genannt, aber kein Zeitraum passt zum Segment
  - Kontinuität: bestätigt. Heartbeat lückenlos, keine Uhrsprünge

### 2020-01-01 12:00 bis 2020-02-14 16:03: eingeschraenkt, zurueckgesetzt (27.661 Fahrzeuge)

- Begründung: Uhr nach einem Reset auf das Standarddatum 2020-01-01 12:00 nicht neu gestellt
- Begründung: Die Uhr lief nach dem Reset gleichmäßig weiter: relative Zeiten sind nutzbar, Datum, Wochentag und Uhrzeit müssen rekonstruiert werden
- Belege:
  - Datum: widerspricht. Uhr nach einem Reset auf das Standarddatum 2020-01-01 12:00 nicht neu gestellt
  - Wochenrhythmus: offen. Wochenmuster nicht eindeutig (beste Korrelation 0.48, Abstand 0.09)
  - Tagesgang: offen. Tagesgang weicht etwas ab (+75 min, Korrelation 0.97)
  - Zeitumstellung: offen. keine Zeitumstellung im Segment mit genug Daten davor und danach
  - Mitteilungen der Verwaltung: offen. Datum der Uhr nicht verwertbar
  - Kontinuität: bestätigt. Heartbeat lückenlos, keine Uhrsprünge
- Schätzung, nicht angewendet: Tageszeit +75 Minuten (positiv: Uhr geht vor)

### Gang der Uhr (Ampeltakt)

Aus dem Takt fester Ampelprogramme (`tools/verhalten/ampeltakt.py`, docs/uhr-bewertung.md). Zeiten hier in Ortszeit. Nur berichtet, nicht angewendet.

- Auslesung, danach weiter am selben Ort (Beginn dieser Datei 2023-03-15T10:39, Takt der eigenen Auswertung `e-22-meertal-6`, Umlauf 85 s, Richtung kommend): Die Phase springt um -26,1 s (nur modulo Umlauf bestimmt). Wäre die alte Uhr (gestellt 2023-01-31T12:09, 42,9 Tage) jetzt auf die richtige Zeit gestellt worden, wären es -29,2 s; Abweichung +3,1 s.
