# Geräteuhr: 105_An der Obererft

Eigene Berechnung, nicht amtlich; Fehler in der Auswertung können nicht ausgeschlossen werden, alle Angaben ohne Gewähr. Erzeugt von `uhr_belege.py` aus den DSD-Dateien und den Mitteilungen der Verwaltung. Alle Zeiten sind Gerätezeit, wie in der CSV. Urteil und Belege sind Ergebnis des Skripts, Schwellen und Regeln stehen in `uhr_belege.py` und `docs/uhr-bewertung.md`.

## _19.dsd

259.989 Fahrzeuge in 2 Abschnitt(en): 259.982 plausibel, 7 eingeschraenkt.

| Abschnitt (Gerätezeit) | Fahrzeuge | Urteil |
|---|---:|---|
| 2025-10-26 08:19 bis 2026-03-29 07:53 | 259.982 | plausibel |
| 1 weitere Abschnitte | 7 | eingeschraenkt |

### 2025-10-26 08:19 bis 2026-03-29 07:53: plausibel (259.982 Fahrzeuge)

- Begründung: wochenrhythmus: Wochenmuster passt zu den Kalendertagen (Korrelation 0.98)
- Begründung: tagesgang: Tagesgang entspricht dem typischen Verlauf (-15 min, Korrelation 0.99)
- Begründung: ris: Mitteilung 69/0459/2026 (Bezirksausschuss I - Innenstadt, 2026-06-17) nennt den Ort und den Zeitraum 2025-10-26 bis 2026-03-29; Beginn und Ende des Abschnitts stimmt(en) auf den Tag überein
- Belege:
  - Datum: bestätigt. Datum liegt zwischen 2020 und 2030 und ist nicht das Standarddatum
  - Wochenrhythmus: bestätigt. Wochenmuster passt zu den Kalendertagen (Korrelation 0.98)
  - Tagesgang: bestätigt. Tagesgang entspricht dem typischen Verlauf (-15 min, Korrelation 0.99)
  - Zeitumstellung: offen. keine Zeitumstellung im Segment mit genug Daten davor und danach
  - Mitteilungen der Verwaltung: bestätigt. Mitteilung 69/0459/2026 (Bezirksausschuss I - Innenstadt, 2026-06-17) nennt den Ort und den Zeitraum 2025-10-26 bis 2026-03-29; Beginn und Ende des Abschnitts stimmt(en) auf den Tag überein Quelle: <https://ris-neuss.itk-rheinland.de/sessionnetneubi/getfile.asp?id=245735&type=do>
  - Kontinuität: offen. Uhr wurde vor diesem Segment um 53 Minuten zurückgestellt

### Gang der Uhr (Ampeltakt)

Aus dem Takt fester Ampelprogramme (`tools/verhalten/ampeltakt.py`, docs/uhr-bewertung.md). Zeiten hier in Ortszeit. Nur berichtet, nicht angewendet.

- 2025-10-27 bis 2025-11-28 (Takt der eigenen Auswertung `e-97-preussenstrasse-18`, Umlauf 85 s, Richtung gehend, 25 Tage): Gang -1,48 s je Tag (Uhr geht nach), Streuung der Tagesphasen 3,6 s.
- Auslesung, danach weiter am selben Ort (Beginn dieser Datei 2025-10-26T08:18, Takt der eigenen Auswertung `e-97-preussenstrasse-18`, Umlauf 85 s, Richtung gehend): Die Phase springt um +0,8 s (nur modulo Umlauf bestimmt). Wäre die alte Uhr (gestellt 2025-07-06T07:56, 112,0 Tage) jetzt auf die richtige Zeit gestellt worden, wären es -19,9 s; Abweichung +20,7 s.
