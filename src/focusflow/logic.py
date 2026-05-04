from __future__ import annotations

from dataclasses import dataclass
from datetime import date, datetime
import time

from .models import BreakSkipLog, CustomEvent, HydrationLog, SessionLog, UserProfile, iso_now


@dataclass
class CountdownState:
    label: str
    remaining_seconds: int
    active: bool


class SessionEngine:
    def __init__(self, profile: UserProfile) -> None:
        self.profile = profile
        self.mode = "idle"
        self.session_deadline: float | None = None
        self.work_deadline: float | None = None
        self.break_deadline: float | None = None
        self.break_started_at: float | None = None
        self.last_hydration_prompt: float = time.monotonic()

    def start_session(
        self,
        duration_minutes: int | None = None,
        session_type: str = "",
        session_note: str = "",
    ) -> None:
        if self.mode != "idle":
            raise RuntimeError("A session is already active.")
        planned_duration = duration_minutes or self.profile.preferences.session_duration_minutes
        self.session_deadline = time.monotonic() + planned_duration * 60
        self._arm_work_period()
        self.profile.session_history.append(
            SessionLog(
                started_at=iso_now(),
                planned_duration_minutes=planned_duration,
                session_type=session_type.strip() or "General",
                session_note=session_note.strip(),
            )
        )

    def start_break(self) -> None:
        if self.mode != "working":
            raise RuntimeError("A rest can only start during an active work period.")
        self.mode = "break"
        self.break_started_at = time.monotonic()
        self.break_deadline = time.monotonic() + self.profile.preferences.break_duration_minutes * 60
        self.work_deadline = None
        session = self.current_session()
        if session is not None:
            session.number_of_breaks += 1

    def complete_break(self) -> None:
        self._finalize_break_period()
        session = self.current_session()
        if session is not None:
            session.completed_break = True
        self.start_next_session_cycle()

    def skip_break(self, reason: str) -> None:
        self._finalize_break_period()
        self.profile.skipped_breaks.append(BreakSkipLog(timestamp=iso_now(), reason=reason))
        session = self.current_session()
        if session is not None:
            session.completed_break = False
        self.start_next_session_cycle()

    def end_session(self, status: str = "ended_by_user", summary: str = "") -> None:
        if self.mode == "idle":
            raise RuntimeError("No active session to end.")
        self._finalize_break_period()
        self.mode = "idle"
        self.session_deadline = None
        self.work_deadline = None
        self.break_deadline = None
        if self.profile.session_history:
            self.profile.session_history[-1].ended_at = iso_now()
            self.profile.session_history[-1].status = status
            self.profile.session_history[-1].session_end_summary = summary.strip()

    def start_next_session_cycle(self) -> None:
        session = self.current_session()
        if session is None:
            raise RuntimeError("No active session to continue.")
        session.number_of_active_periods += 1
        self._arm_work_period()

    def hydration_due(self) -> bool:
        interval = self.profile.preferences.hydration_interval_minutes * 60
        return time.monotonic() - self.last_hydration_prompt >= interval

    def mark_hydration(self, volume_ml: int | None = None) -> None:
        volume = volume_ml or self.profile.preferences.hydration_volume_ml
        self.last_hydration_prompt = time.monotonic()
        self.profile.hydration_history.append(HydrationLog(timestamp=iso_now(), volume_ml=volume))
        session = self.current_session()
        if session is not None:
            session.number_of_water_doses_taken += 1

    def tick(self) -> str | None:
        now = time.monotonic()
        if self.session_deadline and now >= self.session_deadline:
            return "session_complete"
        if self.mode == "working" and self.work_deadline and now >= self.work_deadline:
            return "start_break"
        if self.mode == "break" and self.break_deadline and now >= self.break_deadline:
            return "break_complete"
        return None

    def countdown(self) -> CountdownState:
        if self.mode == "working" and self.work_deadline:
            remaining = max(0, int(self.work_deadline - time.monotonic()))
            return CountdownState("Work session", remaining, True)
        if self.mode == "break" and self.break_deadline:
            remaining = max(0, int(self.break_deadline - time.monotonic()))
            return CountdownState("Active break", remaining, True)
        return CountdownState("Idle", 0, False)

    def session_active(self) -> bool:
        return self.mode in {"working", "break"}

    def session_time_remaining(self) -> int:
        if not self.session_deadline:
            return 0
        return max(0, int(self.session_deadline - time.monotonic()))

    def current_session(self) -> SessionLog | None:
        if not self.profile.session_history:
            return None
        session = self.profile.session_history[-1]
        if session.status != "in_progress":
            return None
        return session

    def register_hydration_reminder(self) -> None:
        session = self.current_session()
        if session is not None:
            session.number_of_hydration_reminders += 1

    def reset_hydration_timer(self) -> None:
        self.last_hydration_prompt = time.monotonic()

    def _finalize_break_period(self) -> None:
        if self.break_started_at is None:
            return
        elapsed = max(0, int(time.monotonic() - self.break_started_at))
        session = self.current_session()
        if session is not None:
            session.total_break_period_seconds += elapsed
        self.break_started_at = None

    def _arm_work_period(self) -> None:
        self.mode = "working"
        self.work_deadline = time.monotonic() + self.profile.preferences.work_duration_minutes * 60
        self.break_deadline = None


def event_due(event: CustomEvent, now: datetime) -> bool:
    if not event.active:
        return False
    if not event.event_date:
        return False

    trigger_time = datetime.strptime(event.time, "%H:%M").time()
    start_date = date.fromisoformat(event.event_date)
    start_datetime = datetime.combine(start_date, trigger_time)
    current_marker = now.replace(second=0, microsecond=0).isoformat(timespec="minutes")

    if event.last_triggered_at == current_marker:
        return False

    if event.repeat == "hourly":
        return now >= start_datetime and now.minute == trigger_time.minute
    if event.repeat == "daily":
        return now.date() >= start_date and now.hour == trigger_time.hour and now.minute == trigger_time.minute
    if event.repeat == "weekly":
        return (
            now.date() >= start_date
            and now.weekday() == start_date.weekday()
            and now.hour == trigger_time.hour
            and now.minute == trigger_time.minute
        )
    if event.repeat == "monthly":
        return (
            now.date() >= start_date
            and now.day == start_date.day
            and now.hour == trigger_time.hour
            and now.minute == trigger_time.minute
        )
    if event.repeat == "yearly":
        return (
            now.date() >= start_date
            and now.month == start_date.month
            and now.day == start_date.day
            and now.hour == trigger_time.hour
            and now.minute == trigger_time.minute
        )
    return (
        now.date().isoformat() == event.event_date
        and
        now.hour == trigger_time.hour
        and now.minute == trigger_time.minute
    )
