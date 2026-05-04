from __future__ import annotations

import sqlite3
import tempfile
import unittest
from datetime import datetime
from pathlib import Path
from unittest.mock import patch

from focusflow.logic import SessionEngine, event_due
from focusflow.models import ActivityLog, CustomEvent, UserProfile
from focusflow.storage import ProfileStore


class ProfileStoreTests(unittest.TestCase):
    def test_round_trip_profile(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "profile.db"
            store = ProfileStore(path)
            profile = UserProfile()
            profile.identity.username = "Sarah"
            profile.preferences.reminder_delivery = "notification"
            profile.preferences.popup_dismiss_mode = "specific_key"
            profile.preferences.popup_dismiss_key = "Esc"
            profile.custom_events.append(CustomEvent(title="Standup", time="09:30"))
            profile.activity_history.append(ActivityLog(timestamp="2026-04-21T09:00:00", category="session", title="Started"))
            store.save(profile)
            reloaded = store.load()
            self.assertEqual(reloaded.identity.username, "Sarah")
            self.assertEqual(reloaded.preferences.reminder_delivery, "notification")
            self.assertEqual(reloaded.preferences.popup_dismiss_mode, "specific_key")
            self.assertEqual(reloaded.preferences.popup_dismiss_key, "Esc")
            self.assertEqual(reloaded.custom_events[0].title, "Standup")
            self.assertEqual(reloaded.activity_history[0].category, "session")

    def test_sqlite_schema_uses_explicit_columns_not_payload_json(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "profile.db"
            store = ProfileStore(path)
            store.save(UserProfile())
            with sqlite3.connect(path) as connection:
                app_profile_columns = {
                    row[1] for row in connection.execute("PRAGMA table_info(app_profile)")
                }
                custom_event_columns = {
                    row[1] for row in connection.execute("PRAGMA table_info(custom_events)")
                }
            self.assertIn("username", app_profile_columns)
            self.assertIn("reminder_delivery", app_profile_columns)
            self.assertIn("popup_dismiss_mode", app_profile_columns)
            self.assertIn("popup_dismiss_key", app_profile_columns)
            self.assertIn("session_duration_minutes", app_profile_columns)
            self.assertNotIn("identity_json", app_profile_columns)
            self.assertIn("title", custom_event_columns)
            self.assertIn("event_date", custom_event_columns)
            self.assertNotIn("payload_json", custom_event_columns)

    def test_migrates_legacy_json_into_sqlite(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            db_path = Path(tmp) / "focusflow.db"
            legacy_path = Path(tmp) / "user_profile.json"
            legacy_path.write_text(
                '{"identity":{"username":"Legacy"},"location":{},"preferences":{},"custom_events":[],"session_history":[],"skipped_breaks":[],"hydration_history":[],"activity_history":[],"prayer_cache":{}}',
                encoding="utf-8",
            )
            store = ProfileStore(db_path)
            store.legacy_json_path = legacy_path
            profile = store.load()
            self.assertEqual(profile.identity.username, "Legacy")
            self.assertTrue(db_path.exists())

    def test_migrates_legacy_blob_sqlite_schema(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "profile.db"
            with sqlite3.connect(path) as connection:
                connection.executescript(
                    """
                    CREATE TABLE app_profile (
                        id INTEGER PRIMARY KEY CHECK (id = 1),
                        identity_json TEXT NOT NULL,
                        location_json TEXT NOT NULL,
                        preferences_json TEXT NOT NULL,
                        prayer_cache_json TEXT NOT NULL
                    );
                    CREATE TABLE custom_events (
                        position INTEGER PRIMARY KEY,
                        payload_json TEXT NOT NULL
                    );
                    CREATE TABLE session_history (
                        position INTEGER PRIMARY KEY,
                        payload_json TEXT NOT NULL
                    );
                    CREATE TABLE skipped_breaks (
                        position INTEGER PRIMARY KEY,
                        payload_json TEXT NOT NULL
                    );
                    CREATE TABLE hydration_history (
                        position INTEGER PRIMARY KEY,
                        payload_json TEXT NOT NULL
                    );
                    CREATE TABLE activity_history (
                        position INTEGER PRIMARY KEY,
                        payload_json TEXT NOT NULL
                    );
                    """
                )
                connection.execute(
                    """
                    INSERT INTO app_profile (id, identity_json, location_json, preferences_json, prayer_cache_json)
                    VALUES (1, ?, ?, ?, ?)
                    """,
                    (
                        '{"username":"BlobUser","avatar_path":"","bio":""}',
                        '{"city":"Cairo","country":"Egypt","latitude":null,"longitude":null}',
                        '{"theme":"Dark","session_duration_minutes":480,"work_duration_minutes":52,"break_duration_minutes":10,"hydration_interval_minutes":45,"hydration_volume_ml":250,"prayer_priority":"notify","custom_event_sound":true,"prayer_calculation_method":"5","stretch_suggestions":["One","Two"]}',
                        '{"2026-04-23":[{"name":"Fajr","time":"04:00","date":"2026-04-23","notified":false}]}',
                    ),
                )
                connection.execute(
                    "INSERT INTO custom_events (position, payload_json) VALUES (?, ?)",
                    (0, '{"title":"Standup","time":"09:30","event_date":"2026-04-23","repeat":"none","description":"Daily sync","sound_enabled":true,"active":true,"last_triggered_at":""}'),
                )
                connection.execute(
                    "INSERT INTO activity_history (position, payload_json) VALUES (?, ?)",
                    (0, '{"timestamp":"2026-04-23T09:00:00","category":"session","title":"Started","details":"Legacy row"}'),
                )
                connection.commit()
            store = ProfileStore(path)
            profile = store.load()
            self.assertEqual(profile.identity.username, "BlobUser")
            self.assertEqual(profile.custom_events[0].title, "Standup")
            self.assertEqual(profile.activity_history[0].details, "Legacy row")
            self.assertEqual(profile.preferences.stretch_suggestions, ["One", "Two"])
            with sqlite3.connect(path) as connection:
                custom_event_columns = {
                    row[1] for row in connection.execute("PRAGMA table_info(custom_events)")
                }
            self.assertIn("title", custom_event_columns)
            self.assertNotIn("payload_json", custom_event_columns)


class SessionEngineTests(unittest.TestCase):
    def test_default_session_duration_is_full_workday(self) -> None:
        profile = UserProfile()
        self.assertEqual(profile.preferences.session_duration_minutes, 480)

    @patch("focusflow.logic.time.monotonic")
    def test_start_session_arms_work_deadline(self, monotonic_mock) -> None:
        monotonic_mock.return_value = 100.0
        profile = UserProfile()
        profile.preferences.work_duration_minutes = 1
        profile.preferences.session_duration_minutes = 3
        engine = SessionEngine(profile)
        engine.start_session()
        self.assertEqual(engine.mode, "working")
        self.assertEqual(engine.work_deadline, 160.0)
        self.assertEqual(engine.session_deadline, 280.0)
        self.assertEqual(profile.session_history[-1].number_of_active_periods, 1)

    @patch("focusflow.logic.time.monotonic")
    def test_start_session_accepts_custom_duration_type_and_note(self, monotonic_mock) -> None:
        monotonic_mock.return_value = 100.0
        profile = UserProfile()
        profile.preferences.work_duration_minutes = 1
        engine = SessionEngine(profile)
        engine.start_session(
            duration_minutes=90,
            session_type="Study",
            session_note="Finish chapter three",
        )
        session = profile.session_history[-1]
        self.assertEqual(engine.session_deadline, 5500.0)
        self.assertEqual(session.planned_duration_minutes, 90)
        self.assertEqual(session.session_type, "Study")
        self.assertEqual(session.session_note, "Finish chapter three")

    @patch("focusflow.logic.time.monotonic")
    def test_tick_requests_break_after_deadline(self, monotonic_mock) -> None:
        profile = UserProfile()
        engine = SessionEngine(profile)
        engine.mode = "working"
        engine.work_deadline = 100.0
        monotonic_mock.return_value = 101.0
        self.assertEqual(engine.tick(), "start_break")

    @patch("focusflow.logic.time.monotonic")
    def test_second_start_is_rejected(self, monotonic_mock) -> None:
        monotonic_mock.return_value = 100.0
        engine = SessionEngine(UserProfile())
        engine.start_session()
        with self.assertRaises(RuntimeError):
            engine.start_session()

    @patch("focusflow.logic.time.monotonic")
    def test_end_session_marks_history(self, monotonic_mock) -> None:
        monotonic_mock.return_value = 100.0
        profile = UserProfile()
        engine = SessionEngine(profile)
        engine.start_session()
        engine.end_session()
        self.assertEqual(engine.mode, "idle")
        self.assertEqual(profile.session_history[-1].status, "ended_by_user")

    @patch("focusflow.logic.time.monotonic")
    def test_end_session_stores_summary(self, monotonic_mock) -> None:
        monotonic_mock.return_value = 100.0
        profile = UserProfile()
        engine = SessionEngine(profile)
        engine.start_session()
        engine.end_session(summary="Wrapped up the draft and sent review notes.")
        self.assertEqual(
            profile.session_history[-1].session_end_summary,
            "Wrapped up the draft and sent review notes.",
        )

    @patch("focusflow.logic.time.monotonic")
    def test_break_completion_allows_next_cycle_start(self, monotonic_mock) -> None:
        monotonic_mock.return_value = 100.0
        profile = UserProfile()
        engine = SessionEngine(profile)
        engine.start_session()
        engine.start_break()
        engine.complete_break()
        self.assertEqual(engine.mode, "working")
        self.assertEqual(len(profile.session_history), 1)
        self.assertEqual(profile.session_history[0].number_of_active_periods, 2)
        self.assertEqual(profile.session_history[0].status, "in_progress")

    def test_manual_break_requires_working_mode(self) -> None:
        engine = SessionEngine(UserProfile())
        with self.assertRaises(RuntimeError):
            engine.start_break()

    @patch("focusflow.logic.time.monotonic")
    def test_break_metrics_and_hydration_metrics_are_recorded(self, monotonic_mock) -> None:
        monotonic_mock.return_value = 100.0
        profile = UserProfile()
        engine = SessionEngine(profile)
        engine.start_session()
        monotonic_mock.return_value = 120.0
        engine.register_hydration_reminder()
        engine.mark_hydration()
        monotonic_mock.return_value = 150.0
        engine.start_break()
        monotonic_mock.return_value = 175.0
        engine.complete_break()
        session = profile.session_history[-1]
        self.assertEqual(session.number_of_hydration_reminders, 1)
        self.assertEqual(session.number_of_water_doses_taken, 1)
        self.assertEqual(session.number_of_breaks, 1)
        self.assertEqual(session.total_break_period_seconds, 25)
        self.assertEqual(session.number_of_active_periods, 2)

    @patch("focusflow.logic.time.monotonic")
    def test_session_deadline_triggers_completion(self, monotonic_mock) -> None:
        monotonic_mock.return_value = 100.0
        profile = UserProfile()
        profile.preferences.session_duration_minutes = 1
        engine = SessionEngine(profile)
        engine.start_session()
        monotonic_mock.return_value = 161.0
        self.assertEqual(engine.tick(), "session_complete")

    def test_event_due_only_once_per_day(self) -> None:
        event = CustomEvent(title="Tea", time="14:05", event_date="2026-04-21")
        now = datetime(2026, 4, 21, 14, 5)
        self.assertTrue(event_due(event, now))
        event.last_triggered_at = now.replace(second=0, microsecond=0).isoformat(timespec="minutes")
        self.assertFalse(event_due(event, now))

    def test_hourly_event_repeats_after_start_time(self) -> None:
        event = CustomEvent(title="Stretch", time="09:15", event_date="2026-04-21", repeat="hourly")
        self.assertFalse(event_due(event, datetime(2026, 4, 21, 9, 14)))
        self.assertTrue(event_due(event, datetime(2026, 4, 21, 10, 15)))

    def test_weekly_event_matches_same_weekday(self) -> None:
        event = CustomEvent(title="Review", time="11:00", event_date="2026-04-21", repeat="weekly")
        self.assertTrue(event_due(event, datetime(2026, 4, 28, 11, 0)))
        self.assertFalse(event_due(event, datetime(2026, 4, 29, 11, 0)))


if __name__ == "__main__":
    unittest.main()
