# Geräteuhr: 46_Matthiasstraße

Eigene Berechnung, nicht amtlich; Fehler in der Auswertung können nicht ausgeschlossen werden, alle Angaben ohne Gewähr. Erzeugt von `uhr_belege.py` aus den DSD-Dateien und den Mitteilungen der Verwaltung. Alle Zeiten sind Gerätezeit, wie in der CSV. Urteil und Belege sind Ergebnis des Skripts, Schwellen und Regeln stehen in `uhr_belege.py` und `docs/uhr-bewertung.md`.

## _13.dsd

76.649 Fahrzeuge in 3 Abschnitt(en): 65.362 plausibel, 11.287 eingeschraenkt.

| Abschnitt (Gerätezeit) | Fahrzeuge | Urteil |
|---|---:|---|
| 2023-11-16 15:54 bis 2023-11-16 16:12 | 50 | eingeschraenkt |
| 2023-11-16 15:14 bis 2023-12-15 09:50 | 65.362 | plausibel |
| 2023-12-18 16:40 bis 2024-03-19 10:00 | 11.237 | eingeschraenkt |

### 2023-11-16 15:54 bis 2023-11-16 16:12: eingeschraenkt, unzureichend belegt (50 Fahrzeuge)

- Begründung: nur 1 von 4 unabhängigen Belegen bestätigt, mindestens 2 nötig; nichts widerspricht
- Begründung: ris: Mitteilung 69/280/2024 (Bezirksausschuss VII - Uedesheim, 2024-06-18) nennt den Ort und den Zeitraum 2023-11-16 bis 2024-03-19; Beginn des Abschnitts stimmt(en) auf den Tag überein
- Belege:
  - Datum: bestätigt. Datum liegt zwischen 2020 und 2030 und ist nicht das Standarddatum
  - Wochenrhythmus: offen. zu kurz für das Wochenmuster (0 volle Tage, nötig 21)
  - Tagesgang: offen. zu wenige Fahrzeuge oder Werktage für den Tagesgang
  - Zeitumstellung: offen. keine Zeitumstellung im Segment mit genug Daten davor und danach
  - Mitteilungen der Verwaltung: bestätigt. Mitteilung 69/280/2024 (Bezirksausschuss VII - Uedesheim, 2024-06-18) nennt den Ort und den Zeitraum 2023-11-16 bis 2024-03-19; Beginn des Abschnitts stimmt(en) auf den Tag überein Quelle: <https://ris-neuss.itk-rheinland.de/sessionnetneubi/getfile.asp?id=209026&type=do>
  - Kontinuität: bestätigt. Heartbeat lückenlos, keine Uhrsprünge

### 2023-11-16 15:14 bis 2023-12-15 09:50: plausibel (65.362 Fahrzeuge)

- Begründung: tagesgang: Tagesgang entspricht dem typischen Verlauf (-15 min, Korrelation 0.95)
- Begründung: ris: Mitteilung 69/280/2024 (Bezirksausschuss VII - Uedesheim, 2024-06-18) nennt den Ort und den Zeitraum 2023-11-16 bis 2024-03-19; Beginn des Abschnitts stimmt(en) auf den Tag überein
- Belege:
  - Datum: bestätigt. Datum liegt zwischen 2020 und 2030 und ist nicht das Standarddatum
  - Wochenrhythmus: offen. Wochenmuster nicht eindeutig (beste Korrelation 0.61, Abstand 0.11)
  - Tagesgang: bestätigt. Tagesgang entspricht dem typischen Verlauf (-15 min, Korrelation 0.95)
  - Zeitumstellung: offen. keine Zeitumstellung im Segment mit genug Daten davor und danach
  - Mitteilungen der Verwaltung: bestätigt. Mitteilung 69/280/2024 (Bezirksausschuss VII - Uedesheim, 2024-06-18) nennt den Ort und den Zeitraum 2023-11-16 bis 2024-03-19; Beginn des Abschnitts stimmt(en) auf den Tag überein Quelle: <https://ris-neuss.itk-rheinland.de/sessionnetneubi/getfile.asp?id=209026&type=do>
  - Kontinuität: offen. Uhr wurde vor diesem Segment um 57 Minuten zurückgestellt

### 2023-12-18 16:40 bis 2024-03-19 10:00: eingeschraenkt, unzureichend belegt (11.237 Fahrzeuge)

- Begründung: nur 1 von 4 unabhängigen Belegen bestätigt, mindestens 2 nötig; nichts widerspricht
- Begründung: ris: Mitteilung 69/280/2024 (Bezirksausschuss VII - Uedesheim, 2024-06-18) nennt den Ort und den Zeitraum 2023-11-16 bis 2024-03-19; Ende des Abschnitts stimmt(en) auf den Tag überein
- Belege:
  - Datum: bestätigt. Datum liegt zwischen 2020 und 2030 und ist nicht das Standarddatum
  - Wochenrhythmus: offen. Wochenmuster nicht eindeutig (beste Korrelation 0.58, Abstand 0.05)
  - Tagesgang: offen. Tagesgang weicht etwas ab (+15 min, Korrelation 0.89)
  - Zeitumstellung: offen. keine Zeitumstellung im Segment mit genug Daten davor und danach
  - Mitteilungen der Verwaltung: bestätigt. Mitteilung 69/280/2024 (Bezirksausschuss VII - Uedesheim, 2024-06-18) nennt den Ort und den Zeitraum 2023-11-16 bis 2024-03-19; Ende des Abschnitts stimmt(en) auf den Tag überein Quelle: <https://ris-neuss.itk-rheinland.de/sessionnetneubi/getfile.asp?id=209026&type=do>
  - Kontinuität: bestätigt. Heartbeat lückenlos, keine Uhrsprünge
- Schätzung, nicht angewendet: Tageszeit +15 Minuten (positiv: Uhr geht vor)

### Gang der Uhr (Ampeltakt)

Aus dem Takt fester Ampelprogramme (`tools/verhalten/ampeltakt.py`, docs/uhr-bewertung.md). Zeiten hier in Ortszeit. Nur berichtet, nicht angewendet.

- 2023-11-16 bis 2023-12-11 (Takt der eigenen Auswertung `e-47-bonner-strasse-12`, Umlauf 95 s, Richtung kommend, 22 Tage): Gang -2,04 s je Tag (Uhr geht nach), Streuung der Tagesphasen 1,7 s.
- Auslesung, danach weiter am selben Ort (Beginn dieser Datei 2023-11-16T15:14, Takt der eigenen Auswertung `e-47-bonner-strasse-12`, Umlauf 95 s, Richtung kommend): Die Phase springt um +25,2 s (nur modulo Umlauf bestimmt). Wäre die alte Uhr (gestellt 2023-07-19T09:43, 120,2 Tage) jetzt auf die richtige Zeit gestellt worden, wären es +7,2 s; Abweichung +18,0 s.
