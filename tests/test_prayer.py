from __future__ import annotations

import unittest
from datetime import datetime

from focusflow.models import PrayerTimeEntry
from focusflow.prayer import PrayerTimesService, prayer_due


class PrayerTests(unittest.TestCase):
    def test_parse_timings_ignores_suffixes(self) -> None:
        service = PrayerTimesService()
        payload = {
            "data": {
                "timings": {
                    "Fajr": "04:11 (+03)",
                    "Dhuhr": "12:03 (+03)",
                    "Asr": "15:27 (+03)",
                    "Maghrib": "18:15 (+03)",
                    "Isha": "19:39 (+03)",
                }
            }
        }
        entries = service._parse_timings(payload, "2026-04-21")
        self.assertEqual(entries[0].time, "04:11")
        self.assertEqual(entries[-1].name, "Isha")

    def test_prayer_due_matches_exact_minute(self) -> None:
        entry = PrayerTimeEntry(name="Maghrib", time="18:15", date="2026-04-21")
        now = datetime(2026, 4, 21, 18, 15)
        self.assertTrue(prayer_due(entry, now))
        entry.notified = True
        self.assertFalse(prayer_due(entry, now))


if __name__ == "__main__":
    unittest.main()
