# Geräteuhr: 115_Breite Straße

Eigene Berechnung, nicht amtlich; Fehler in der Auswertung können nicht ausgeschlossen werden, alle Angaben ohne Gewähr. Erzeugt von `uhr_belege.py` aus den DSD-Dateien und den Mitteilungen der Verwaltung. Alle Zeiten sind Gerätezeit, wie in der CSV. Urteil und Belege sind Ergebnis des Skripts, Schwellen und Regeln stehen in `uhr_belege.py` und `docs/uhr-bewertung.md`.

## _20.dsd

237.231 Fahrzeuge in 1 Abschnitt(en): 237.231 plausibel.

| Abschnitt (Gerätezeit) | Fahrzeuge | Urteil |
|---|---:|---|
| 2026-03-29 07:57 bis 2026-08-02 09:15 | 237.231 | plausibel |

### 2026-03-29 07:57 bis 2026-08-02 09:15: plausibel (237.231 Fahrzeuge)

- Begründung: wochenrhythmus: Wochenmuster passt zu den Kalendertagen (Korrelation 0.99)
- Begründung: tagesgang: Tagesgang entspricht dem typischen Verlauf (+0 min, Korrelation 0.99)
- Begründung: ris: Mitteilung 69/0484/2026 (Bezirksausschuss I - Innenstadt, 2026-12-03) nennt den Ort und den Zeitraum 2026-03-29 bis 2026-08-02; Beginn und Ende des Abschnitts stimmt(en) auf den Tag überein
- Belege:
  - Datum: bestätigt. Datum liegt zwischen 2020 und 2030 und ist nicht das Standarddatum
  - Wochenrhythmus: bestätigt. Wochenmuster passt zu den Kalendertagen (Korrelation 0.99)
  - Tagesgang: bestätigt. Tagesgang entspricht dem typischen Verlauf (+0 min, Korrelation 0.99)
  - Zeitumstellung: offen. keine Zeitumstellung im Segment mit genug Daten davor und danach
  - Mitteilungen der Verwaltung: bestätigt. Mitteilung 69/0484/2026 (Bezirksausschuss I - Innenstadt, 2026-12-03) nennt den Ort und den Zeitraum 2026-03-29 bis 2026-08-02; Beginn und Ende des Abschnitts stimmt(en) auf den Tag überein Quelle: <https://ris-neuss.itk-rheinland.de/sessionnetneubi/getfile.asp?id=255434&type=do>
  - Kontinuität: bestätigt. Heartbeat lückenlos, keine Uhrsprünge

### Gang der Uhr (Ampeltakt)

Aus dem Takt fester Ampelprogramme (`tools/verhalten/ampeltakt.py`, docs/uhr-bewertung.md). Zeiten hier in Ortszeit. Nur berichtet, nicht angewendet.

- 2026-04-15 bis 2026-08-01 (Takt der eigenen Auswertung `e-115-breite-strasse-20`, Umlauf 85 s, Richtung kommend, 94 Tage): Gang -1,56 s je Tag (Uhr geht nach), Streuung der Tagesphasen 2,6 s.
