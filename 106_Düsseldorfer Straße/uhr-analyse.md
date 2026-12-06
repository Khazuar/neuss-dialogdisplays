# Geräteuhr: 106_Düsseldorfer Straße

Eigene Berechnung, nicht amtlich; Fehler in der Auswertung können nicht ausgeschlossen werden, alle Angaben ohne Gewähr. Erzeugt von `uhr_belege.py` aus den DSD-Dateien und den Mitteilungen der Verwaltung. Alle Zeiten sind Gerätezeit, wie in der CSV. Urteil und Belege sind Ergebnis des Skripts, Schwellen und Regeln stehen in `uhr_belege.py` und `docs/uhr-bewertung.md`.

## DSD17400 Tempo50_2.dsd

283.810 Fahrzeuge in 2 Abschnitt(en): 283.810 eingeschraenkt.

| Abschnitt (Gerätezeit) | Fahrzeuge | Urteil |
|---|---:|---|
| 2025-10-26 08:38 bis 2026-03-29 07:31 | 283.804 | eingeschraenkt |
| 1 weitere Abschnitte | 6 | eingeschraenkt |

### 2025-10-26 08:38 bis 2026-03-29 07:31: eingeschraenkt, unzureichend belegt (283.804 Fahrzeuge)

- Begründung: nur 1 von 4 unabhängigen Belegen bestätigt, mindestens 2 nötig; nichts widerspricht
- Begründung: ris: Mitteilung 69/0460/2026 (Bezirksausschuss II - Nordstadt, 2026-06-24) nennt den Ort und den Zeitraum 2025-10-26 bis 2026-03-29; Beginn und Ende des Abschnitts stimmt(en) auf den Tag überein
- Belege:
  - Datum: bestätigt. Datum liegt zwischen 2020 und 2030 und ist nicht das Standarddatum
  - Wochenrhythmus: offen. Wochenmuster nicht eindeutig (beste Korrelation 0.61, Abstand 0.33)
  - Tagesgang: offen. Tagesgang weicht etwas ab (+30 min, Korrelation 0.83)
  - Zeitumstellung: offen. keine Zeitumstellung im Segment mit genug Daten davor und danach
  - Mitteilungen der Verwaltung: bestätigt. Mitteilung 69/0460/2026 (Bezirksausschuss II - Nordstadt, 2026-06-24) nennt den Ort und den Zeitraum 2025-10-26 bis 2026-03-29; Beginn und Ende des Abschnitts stimmt(en) auf den Tag überein Quelle: <https://ris-neuss.itk-rheinland.de/sessionnetneubi/getfile.asp?id=245759&type=do>
  - Kontinuität: offen. Uhr wurde vor diesem Segment um 51 Minuten zurückgestellt
- Schätzung, nicht angewendet: Tageszeit +30 Minuten (positiv: Uhr geht vor)

### Gang der Uhr (Ampeltakt)

Aus dem Takt fester Ampelprogramme (`tools/verhalten/ampeltakt.py`, docs/uhr-bewertung.md). Zeiten hier in Ortszeit. Nur berichtet, nicht angewendet.

- 2025-10-27 bis 2025-11-28 (Takt der eigenen Auswertung `e-98-erprather-strasse-dsd17400-tempo50`, Umlauf 85 s, Richtung kommend, 29 Tage): Gang -1,86 s je Tag (Uhr geht nach), Streuung der Tagesphasen 1,8 s.
- Auslesung, danach weiter am selben Ort (Beginn dieser Datei 2025-10-26T08:38, Takt der eigenen Auswertung `e-98-erprather-strasse-dsd17400-tempo50`, Umlauf 85 s, Richtung kommend): Die Phase springt um -36,4 s (nur modulo Umlauf bestimmt). Wäre die alte Uhr (gestellt 2025-07-18T10:00, 99,9 Tage) jetzt auf die richtige Zeit gestellt worden, wären es -6,1 s; Abweichung -30,3 s.
