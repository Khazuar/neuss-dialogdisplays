# Geräteuhr: 23-2023_Im_Tal

Eigene Berechnung, nicht amtlich; Fehler in der Auswertung können nicht ausgeschlossen werden, alle Angaben ohne Gewähr. Erzeugt von `uhr_belege.py` aus den DSD-Dateien und den Mitteilungen der Verwaltung. Alle Zeiten sind Gerätezeit, wie in der CSV. Urteil und Belege sind Ergebnis des Skripts, Schwellen und Regeln stehen in `uhr_belege.py` und `docs/uhr-bewertung.md`.

## DSD16734 Tempo30_3.dsd

19.674 Fahrzeuge in 1 Abschnitt(en): 19.674 plausibel.

| Abschnitt (Gerätezeit) | Fahrzeuge | Urteil |
|---|---:|---|
| 2024-05-06 07:08 bis 2024-07-24 09:24 | 19.674 | plausibel |

### 2024-05-06 07:08 bis 2024-07-24 09:24: plausibel (19.674 Fahrzeuge)

- Begründung: wochenrhythmus: Wochenmuster passt zu den Kalendertagen (Korrelation 0.82)
- Begründung: ris: Mitteilung 69/313/2024 (Bezirksausschuss I - Innenstadt, 2024-12-04) nennt den Ort und den Zeitraum 2024-04-23 bis 2024-07-23; Ende des Abschnitts stimmt(en) auf den Tag überein
- Belege:
  - Datum: bestätigt. Datum liegt zwischen 2020 und 2030 und ist nicht das Standarddatum
  - Wochenrhythmus: bestätigt. Wochenmuster passt zu den Kalendertagen (Korrelation 0.82)
  - Tagesgang: offen. Gerät lief nur zu 50% der Zeit (Heartbeat), der Tagesgang ist abgeschnitten und nicht beurteilbar
  - Zeitumstellung: offen. keine Zeitumstellung im Segment mit genug Daten davor und danach
  - Mitteilungen der Verwaltung: bestätigt. Mitteilung 69/313/2024 (Bezirksausschuss I - Innenstadt, 2024-12-04) nennt den Ort und den Zeitraum 2024-04-23 bis 2024-07-23; Ende des Abschnitts stimmt(en) auf den Tag überein Quelle: <https://ris-neuss.itk-rheinland.de/sessionnetneubi/getfile.asp?id=217893&type=do>
  - Kontinuität: offen. Gerät lief nur zu 50% der Zeit (Heartbeat), Aufzeichnungslücken

### Gang der Uhr (Ampeltakt)

Aus dem Takt fester Ampelprogramme (`tools/verhalten/ampeltakt.py`, docs/uhr-bewertung.md). Zeiten hier in Ortszeit. Nur berichtet, nicht angewendet.

- 2024-05-07 bis 2024-07-24 (Takt der eigenen Auswertung `e-23-2023-im-tal-dsd16734-tempo30-3`, Umlauf 95 s, Richtung gehend, 62 Tage): Gang -1,36 s je Tag (Uhr geht nach), Streuung der Tagesphasen 8,9 s.
