from __future__ import annotations

from datetime import date, datetime
from typing import Any

import requests

from .models import PrayerTimeEntry, UserProfile


class PrayerTimesService:
    BASE_URL = "https://api.aladhan.com/v1/timingsByCity"
    COORDINATES_URL = "https://api.aladhan.com/v1/timings"

    def __init__(self, session: requests.Session | None = None) -> None:
        self.session = session or requests.Session()

    def fetch_for_today(self, profile: UserProfile) -> list[PrayerTimeEntry]:
        today = date.today().isoformat()
        cached = profile.prayer_cache.get(today)
        if cached:
            return cached

        params = {
            "method": profile.preferences.prayer_calculation_method,
        }
        if profile.location.latitude is not None and profile.location.longitude is not None:
            params.update(
                {
                    "latitude": profile.location.latitude,
                    "longitude": profile.location.longitude,
                }
            )
            response = self.session.get(self.COORDINATES_URL, params=params, timeout=10)
        else:
            params.update(
                {
                    "city": profile.location.city,
                    "country": profile.location.country,
                }
            )
            response = self.session.get(self.BASE_URL, params=params, timeout=10)
        response.raise_for_status()
        payload = response.json()
        entries = self._parse_timings(payload, today)
        profile.prayer_cache[today] = entries
        return entries

    def _parse_timings(self, payload: dict[str, Any], today: str) -> list[PrayerTimeEntry]:
        timings = payload["data"]["timings"]
        names = ["Fajr", "Dhuhr", "Asr", "Maghrib", "Isha"]
        result: list[PrayerTimeEntry] = []
        for name in names:
            raw_time = timings[name].split(" ")[0]
            result.append(PrayerTimeEntry(name=name, time=raw_time, date=today))
        return result


def prayer_due(entry: PrayerTimeEntry, now: datetime) -> bool:
    prayer_time = datetime.strptime(entry.time, "%H:%M").time()
    return (
        entry.date == now.date().isoformat()
        and not entry.notified
        and now.hour == prayer_time.hour
        and now.minute == prayer_time.minute
    )
