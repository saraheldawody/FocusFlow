from __future__ import annotations

from dataclasses import asdict, dataclass, field
from datetime import date, datetime
from pathlib import Path
from typing import Any


DEFAULT_STRETCH_SUGGESTIONS = [
    "Stand up and roll your shoulders for 30 seconds.",
    "Look 20 feet away and relax your eyes.",
    "Stretch your neck gently side to side.",
    "Walk around the room and reset your posture.",
]


@dataclass
class UserIdentity:
    username: str = "Freelancer"
    avatar_path: str = ""
    bio: str = ""


@dataclass
class LocationSettings:
    city: str = "Cairo"
    country: str = "Egypt"
    latitude: float | None = None
    longitude: float | None = None


@dataclass
class Preferences:
    theme: str = "Dark"
    prayer_calculation_method: str = "5"
    reminder_delivery: str = "forced_popup"
    popup_dismiss_mode: str = "buttons_only"
    popup_dismiss_key: str = ""
    session_duration_minutes: int = 480
    work_duration_minutes: int = 52
    break_duration_minutes: int = 10
    hydration_interval_minutes: int = 45
    hydration_volume_ml: int = 250
    prayer_priority: str = "notify"
    custom_event_sound: bool = True
    stretch_suggestions: list[str] = field(default_factory=lambda: list(DEFAULT_STRETCH_SUGGESTIONS))


@dataclass
class SessionLog:
    started_at: str
    ended_at: str | None = None
    planned_duration_minutes: int = 480
    session_type: str = "General"
    session_note: str = ""
    session_end_summary: str = ""
    completed_break: bool = False
    status: str = "in_progress"
    number_of_active_periods: int = 1
    number_of_breaks: int = 0
    total_break_period_seconds: int = 0
    number_of_hydration_reminders: int = 0
    number_of_water_doses_taken: int = 0


@dataclass
class BreakSkipLog:
    timestamp: str
    reason: str


@dataclass
class HydrationLog:
    timestamp: str
    volume_ml: int


@dataclass
class CustomEvent:
    title: str
    time: str
    event_date: str = ""
    repeat: str = "none"
    description: str = ""
    sound_enabled: bool = True
    active: bool = True
    last_triggered_at: str = ""

    @classmethod
    def from_dict(cls, payload: dict[str, Any]) -> "CustomEvent":
        normalized = dict(payload)
        normalized.setdefault("event_date", date.today().isoformat())
        normalized.setdefault("repeat", "none")
        if "last_triggered_on" in normalized and "last_triggered_at" not in normalized:
            normalized["last_triggered_at"] = normalized.pop("last_triggered_on")
        normalized.setdefault("last_triggered_at", "")
        return cls(**normalized)


@dataclass
class PrayerTimeEntry:
    name: str
    time: str
    date: str
    notified: bool = False


@dataclass
class ActivityLog:
    timestamp: str
    category: str
    title: str
    details: str = ""


@dataclass
class UserProfile:
    identity: UserIdentity = field(default_factory=UserIdentity)
    location: LocationSettings = field(default_factory=LocationSettings)
    preferences: Preferences = field(default_factory=Preferences)
    custom_events: list[CustomEvent] = field(default_factory=list)
    session_history: list[SessionLog] = field(default_factory=list)
    skipped_breaks: list[BreakSkipLog] = field(default_factory=list)
    hydration_history: list[HydrationLog] = field(default_factory=list)
    activity_history: list[ActivityLog] = field(default_factory=list)
    prayer_cache: dict[str, list[PrayerTimeEntry]] = field(default_factory=dict)

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)

    @classmethod
    def from_dict(cls, payload: dict[str, Any]) -> "UserProfile":
        return cls(
            identity=UserIdentity(**payload.get("identity", {})),
            location=LocationSettings(**payload.get("location", {})),
            preferences=Preferences(**payload.get("preferences", {})),
            custom_events=[CustomEvent.from_dict(item) for item in payload.get("custom_events", [])],
            session_history=[SessionLog(**item) for item in payload.get("session_history", [])],
            skipped_breaks=[BreakSkipLog(**item) for item in payload.get("skipped_breaks", [])],
            hydration_history=[HydrationLog(**item) for item in payload.get("hydration_history", [])],
            activity_history=[ActivityLog(**item) for item in payload.get("activity_history", [])],
            prayer_cache={
                key: [PrayerTimeEntry(**entry) for entry in entries]
                for key, entries in payload.get("prayer_cache", {}).items()
            },
        )


def iso_now() -> str:
    return datetime.now().isoformat(timespec="seconds")


def today_key() -> str:
    return date.today().isoformat()


def ensure_parent(path: Path) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
