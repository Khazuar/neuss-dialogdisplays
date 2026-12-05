# SPDX-License-Identifier: MIT
# Copyright (c) 2026 Fabian Grewing
import datetime as dt
import unittest

import zaehlstellen


class Aufbereitung(unittest.TestCase):
    def test_ortszeit_und_ausfall(self):
        zeilen = [
            {"date": "2026-07-01T05:00:00+00:00", "counts": "4", "channel_id": "a"},   # Sommerzeit: 07 Uhr Ortszeit
            {"date": "2026-07-01T05:00:00+00:00", "counts": "3", "channel_id": "b"},   # zweiter Radkanal, addiert
            {"date": "2026-07-01T05:00:00+00:00", "counts": "50", "channel_id": "x"},  # anderer Kanal, nicht genommen
            {"date": "2026-01-10T22:00:00+00:00", "counts": "2", "channel_id": "a"},   # Winterzeit: 23 Uhr Ortszeit
            {"date": "2026-07-02T10:00:00+00:00", "counts": "0", "channel_id": "a"},   # Tag mit 0 insgesamt: Ausfall
            {"date": "2021-07-02T10:00:00+00:00", "counts": "9", "channel_id": "a"},   # vor dem ersten Tag
        ]
        tage = zaehlstellen.reihe_bauen(zeilen, {"a", "b"}, dt.date(2022, 3, 1))
        self.assertEqual(tage["2026-07-01"][7], 7)
        self.assertIsNone(tage["2026-07-01"][6])
        self.assertEqual(tage["2026-01-10"][23], 2)
        self.assertIsNone(tage["2026-07-02"])
        self.assertNotIn("2021-07-02", tage)

    def test_ohne_kanaele_alle_zeilen(self):
        zeilen = [{"date": "2026-07-03T08:00:00+00:00", "counts": "12"}]
        self.assertEqual(zaehlstellen.reihe_bauen(zeilen, set(), dt.date(2022, 3, 1))["2026-07-03"][10], 12)


if __name__ == "__main__":
    unittest.main()
