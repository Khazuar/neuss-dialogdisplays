# Geräteuhr: 111_Weckhovener Straße

Eigene Berechnung, nicht amtlich; Fehler in der Auswertung können nicht ausgeschlossen werden, alle Angaben ohne Gewähr. Erzeugt von `uhr_belege.py` aus den DSD-Dateien und den Mitteilungen der Verwaltung. Alle Zeiten sind Gerätezeit, wie in der CSV. Urteil und Belege sind Ergebnis des Skripts, Schwellen und Regeln stehen in `uhr_belege.py` und `docs/uhr-bewertung.md`.

## DSD17385 Tempo30_8.dsd

204.014 Fahrzeuge in 2 Abschnitt(en): 204.010 plausibel, 4 eingeschraenkt.

| Abschnitt (Gerätezeit) | Fahrzeuge | Urteil |
|---|---:|---|
| 2025-10-26 09:40 bis 2026-03-29 08:24 | 204.010 | plausibel |
| 1 weitere Abschnitte | 4 | eingeschraenkt |

### 2025-10-26 09:40 bis 2026-03-29 08:24: plausibel (204.010 Fahrzeuge)

- Begründung: wochenrhythmus: Wochenmuster passt zu den Kalendertagen (Korrelation 0.97)
- Begründung: tagesgang: Tagesgang entspricht dem typischen Verlauf (+30 min, Korrelation 0.98)
- Begründung: ris: Mitteilung 69/0486/2026 (Bezirksausschuss III - Selikum, Reuschenberg, Weckhoven, Hoisten, 2026-11-04) nennt den Ort und den Zeitraum 2025-10-26 bis 2026-03-29; Beginn und Ende des Abschnitts stimmt(en) auf den Tag überein
- Belege:
  - Datum: bestätigt. Datum liegt zwischen 2020 und 2030 und ist nicht das Standarddatum
  - Wochenrhythmus: bestätigt. Wochenmuster passt zu den Kalendertagen (Korrelation 0.97)
  - Tagesgang: bestätigt. Tagesgang entspricht dem typischen Verlauf (+30 min, Korrelation 0.98)
  - Zeitumstellung: offen. keine Zeitumstellung im Segment mit genug Daten davor und danach
  - Mitteilungen der Verwaltung: bestätigt. Mitteilung 69/0486/2026 (Bezirksausschuss III - Selikum, Reuschenberg, Weckhoven, Hoisten, 2026-11-04) nennt den Ort und den Zeitraum 2025-10-26 bis 2026-03-29; Beginn und Ende des Abschnitts stimmt(en) auf den Tag überein Quelle: <https://ris-neuss.itk-rheinland.de/sessionnetneubi/getfile.asp?id=253414&type=do>
  - Kontinuität: offen. Uhr wurde vor diesem Segment um 52 Minuten zurückgestellt

### Gang der Uhr (Ampeltakt)

Aus dem Takt fester Ampelprogramme (`tools/verhalten/ampeltakt.py`, docs/uhr-bewertung.md). Zeiten hier in Ortszeit. Nur berichtet, nicht angewendet.

- 2025-12-02 bis 2026-03-28 (Takt der eigenen Auswertung `e-111-weckhovener-strasse-dsd17385-tempo30-8`, Umlauf 65 s, Richtung kommend, 101 Tage): Gang -3,00 s je Tag (Uhr geht nach), Streuung der Tagesphasen 3,5 s.
