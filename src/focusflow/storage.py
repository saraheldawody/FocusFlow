from __future__ import annotations

import json
import sqlite3
from pathlib import Path

from .models import (
    ActivityLog,
    BreakSkipLog,
    CustomEvent,
    HydrationLog,
    Preferences,
    PrayerTimeEntry,
    SessionLog,
    UserProfile,
    ensure_parent,
)


DEFAULT_DB_PATH = Path.home() / ".focusflow" / "focusflow.db"
LEGACY_PROFILE_PATH = Path.home() / ".focusflow" / "user_profile.json"


class ProfileStore:
    def __init__(self, path: Path | None = None) -> None:
        self.path = path or DEFAULT_DB_PATH
        self.legacy_json_path = LEGACY_PROFILE_PATH

    def load(self) -> UserProfile:
        if not self.path.exists():
            migrated = self._maybe_migrate_legacy_json()
            if migrated is not None:
                return migrated
            profile = UserProfile()
            self.save(profile)
            return profile

        with self._connect() as connection:
            self._ensure_schema(connection)
            return self._load_from_db(connection)

    def save(self, profile: UserProfile) -> None:
        ensure_parent(self.path)
        with self._connect() as connection:
            self._ensure_schema(connection)
            self._save_to_db(connection, profile)
            connection.commit()

    def _connect(self) -> sqlite3.Connection:
        ensure_parent(self.path)
        connection = sqlite3.connect(self.path)
        connection.row_factory = sqlite3.Row
        connection.execute("PRAGMA journal_mode=WAL")
        connection.execute("PRAGMA foreign_keys=ON")
        return connection

    def _ensure_schema(self, connection: sqlite3.Connection) -> None:
        if self._has_legacy_blob_schema(connection):
            profile = self._load_from_legacy_blob_db(connection)
            self._drop_known_tables(connection)
            self._create_schema(connection)
            self._save_to_db(connection, profile)
            return
        self._create_schema(connection)
        self._ensure_current_columns(connection)

    def _create_schema(self, connection: sqlite3.Connection) -> None:
        connection.executescript(
            """
            CREATE TABLE IF NOT EXISTS app_profile (
                id INTEGER PRIMARY KEY CHECK (id = 1),
                username TEXT NOT NULL,
                avatar_path TEXT NOT NULL,
                bio TEXT NOT NULL,
                city TEXT NOT NULL,
                country TEXT NOT NULL,
                latitude REAL,
                longitude REAL,
                theme TEXT NOT NULL,
                prayer_calculation_method TEXT NOT NULL,
                reminder_delivery TEXT NOT NULL DEFAULT 'forced_popup',
                popup_dismiss_mode TEXT NOT NULL DEFAULT 'buttons_only',
                popup_dismiss_key TEXT NOT NULL DEFAULT '',
                session_duration_minutes INTEGER NOT NULL,
                work_duration_minutes INTEGER NOT NULL,
                break_duration_minutes INTEGER NOT NULL,
                hydration_interval_minutes INTEGER NOT NULL,
                hydration_volume_ml INTEGER NOT NULL,
                prayer_priority TEXT NOT NULL,
                custom_event_sound INTEGER NOT NULL
            );

            CREATE TABLE IF NOT EXISTS stretch_suggestions (
                position INTEGER PRIMARY KEY,
                suggestion TEXT NOT NULL
            );

            CREATE TABLE IF NOT EXISTS custom_events (
                position INTEGER PRIMARY KEY,
                title TEXT NOT NULL,
                time TEXT NOT NULL,
                event_date TEXT NOT NULL,
                repeat TEXT NOT NULL,
                description TEXT NOT NULL,
                sound_enabled INTEGER NOT NULL,
                active INTEGER NOT NULL,
                last_triggered_at TEXT NOT NULL
            );

            CREATE TABLE IF NOT EXISTS session_history (
                position INTEGER PRIMARY KEY,
                started_at TEXT NOT NULL,
                ended_at TEXT,
                planned_duration_minutes INTEGER NOT NULL,
                session_type TEXT NOT NULL,
                session_note TEXT NOT NULL,
                session_end_summary TEXT NOT NULL,
                completed_break INTEGER NOT NULL,
                status TEXT NOT NULL,
                number_of_active_periods INTEGER NOT NULL,
                number_of_breaks INTEGER NOT NULL,
                total_break_period_seconds INTEGER NOT NULL,
                number_of_hydration_reminders INTEGER NOT NULL,
                number_of_water_doses_taken INTEGER NOT NULL
            );

            CREATE TABLE IF NOT EXISTS skipped_breaks (
                position INTEGER PRIMARY KEY,
                timestamp TEXT NOT NULL,
                reason TEXT NOT NULL
            );

            CREATE TABLE IF NOT EXISTS hydration_history (
                position INTEGER PRIMARY KEY,
                timestamp TEXT NOT NULL,
                volume_ml INTEGER NOT NULL
            );

            CREATE TABLE IF NOT EXISTS activity_history (
                position INTEGER PRIMARY KEY,
                timestamp TEXT NOT NULL,
                category TEXT NOT NULL,
                title TEXT NOT NULL,
                details TEXT NOT NULL
            );

            CREATE TABLE IF NOT EXISTS prayer_cache (
                prayer_date TEXT NOT NULL,
                position INTEGER NOT NULL,
                name TEXT NOT NULL,
                time TEXT NOT NULL,
                notified INTEGER NOT NULL,
                PRIMARY KEY (prayer_date, position)
            );
            """
        )

    def _load_from_db(self, connection: sqlite3.Connection) -> UserProfile:
        row = connection.execute("SELECT * FROM app_profile WHERE id = 1").fetchone()
        if row is None:
            return UserProfile()

        profile = UserProfile()
        profile.identity.username = row["username"]
        profile.identity.avatar_path = row["avatar_path"]
        profile.identity.bio = row["bio"]
        profile.location.city = row["city"]
        profile.location.country = row["country"]
        profile.location.latitude = row["latitude"]
        profile.location.longitude = row["longitude"]
        profile.preferences = Preferences(
            theme=row["theme"],
            prayer_calculation_method=row["prayer_calculation_method"],
            reminder_delivery=row["reminder_delivery"],
            popup_dismiss_mode=row["popup_dismiss_mode"],
            popup_dismiss_key=row["popup_dismiss_key"],
            session_duration_minutes=row["session_duration_minutes"],
            work_duration_minutes=row["work_duration_minutes"],
            break_duration_minutes=row["break_duration_minutes"],
            hydration_interval_minutes=row["hydration_interval_minutes"],
            hydration_volume_ml=row["hydration_volume_ml"],
            prayer_priority=row["prayer_priority"],
            custom_event_sound=bool(row["custom_event_sound"]),
            stretch_suggestions=self._load_stretch_suggestions(connection),
        )
        profile.custom_events = self._load_custom_events(connection)
        profile.session_history = self._load_session_history(connection)
        profile.skipped_breaks = self._load_skipped_breaks(connection)
        profile.hydration_history = self._load_hydration_history(connection)
        profile.activity_history = self._load_activity_history(connection)
        profile.prayer_cache = self._load_prayer_cache(connection)
        return profile

    def _save_to_db(self, connection: sqlite3.Connection, profile: UserProfile) -> None:
        connection.execute(
            """
            INSERT INTO app_profile (
                id, username, avatar_path, bio, city, country, latitude, longitude,
                theme, prayer_calculation_method, reminder_delivery, popup_dismiss_mode, popup_dismiss_key, session_duration_minutes,
                work_duration_minutes, break_duration_minutes,
                hydration_interval_minutes, hydration_volume_ml,
                prayer_priority, custom_event_sound
            )
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            ON CONFLICT(id) DO UPDATE SET
                username = excluded.username,
                avatar_path = excluded.avatar_path,
                bio = excluded.bio,
                city = excluded.city,
                country = excluded.country,
                latitude = excluded.latitude,
                longitude = excluded.longitude,
                theme = excluded.theme,
                prayer_calculation_method = excluded.prayer_calculation_method,
                reminder_delivery = excluded.reminder_delivery,
                popup_dismiss_mode = excluded.popup_dismiss_mode,
                popup_dismiss_key = excluded.popup_dismiss_key,
                session_duration_minutes = excluded.session_duration_minutes,
                work_duration_minutes = excluded.work_duration_minutes,
                break_duration_minutes = excluded.break_duration_minutes,
                hydration_interval_minutes = excluded.hydration_interval_minutes,
                hydration_volume_ml = excluded.hydration_volume_ml,
                prayer_priority = excluded.prayer_priority,
                custom_event_sound = excluded.custom_event_sound
            """,
            (
                1,
                profile.identity.username,
                profile.identity.avatar_path,
                profile.identity.bio,
                profile.location.city,
                profile.location.country,
                profile.location.latitude,
                profile.location.longitude,
                profile.preferences.theme,
                profile.preferences.prayer_calculation_method,
                profile.preferences.reminder_delivery,
                profile.preferences.popup_dismiss_mode,
                profile.preferences.popup_dismiss_key,
                profile.preferences.session_duration_minutes,
                profile.preferences.work_duration_minutes,
                profile.preferences.break_duration_minutes,
                profile.preferences.hydration_interval_minutes,
                profile.preferences.hydration_volume_ml,
                profile.preferences.prayer_priority,
                int(profile.preferences.custom_event_sound),
            ),
        )
        self._replace_stretch_suggestions(connection, profile.preferences.stretch_suggestions)
        self._replace_custom_events(connection, profile.custom_events)
        self._replace_session_history(connection, profile.session_history)
        self._replace_skipped_breaks(connection, profile.skipped_breaks)
        self._replace_hydration_history(connection, profile.hydration_history)
        self._replace_activity_history(connection, profile.activity_history)
        self._replace_prayer_cache(connection, profile.prayer_cache)

    def _replace_stretch_suggestions(self, connection: sqlite3.Connection, suggestions: list[str]) -> None:
        connection.execute("DELETE FROM stretch_suggestions")
        connection.executemany(
            "INSERT INTO stretch_suggestions (position, suggestion) VALUES (?, ?)",
            list(enumerate(suggestions)),
        )

    def _replace_custom_events(self, connection: sqlite3.Connection, events: list[CustomEvent]) -> None:
        connection.execute("DELETE FROM custom_events")
        connection.executemany(
            """
            INSERT INTO custom_events (
                position, title, time, event_date, repeat, description,
                sound_enabled, active, last_triggered_at
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            [
                (
                    index,
                    event.title,
                    event.time,
                    event.event_date,
                    event.repeat,
                    event.description,
                    int(event.sound_enabled),
                    int(event.active),
                    event.last_triggered_at,
                )
                for index, event in enumerate(events)
            ],
        )

    def _replace_session_history(self, connection: sqlite3.Connection, sessions: list[SessionLog]) -> None:
        connection.execute("DELETE FROM session_history")
        connection.executemany(
            """
            INSERT INTO session_history (
                position, started_at, ended_at, planned_duration_minutes, session_type,
                session_note, session_end_summary, completed_break, status,
                number_of_active_periods, number_of_breaks, total_break_period_seconds,
                number_of_hydration_reminders, number_of_water_doses_taken
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            [
                (
                    index,
                    session.started_at,
                    session.ended_at,
                    session.planned_duration_minutes,
                    session.session_type,
                    session.session_note,
                    session.session_end_summary,
                    int(session.completed_break),
                    session.status,
                    session.number_of_active_periods,
                    session.number_of_breaks,
                    session.total_break_period_seconds,
                    session.number_of_hydration_reminders,
                    session.number_of_water_doses_taken,
                )
                for index, session in enumerate(sessions)
            ],
        )

    def _replace_skipped_breaks(self, connection: sqlite3.Connection, skipped_breaks: list[BreakSkipLog]) -> None:
        connection.execute("DELETE FROM skipped_breaks")
        connection.executemany(
            "INSERT INTO skipped_breaks (position, timestamp, reason) VALUES (?, ?, ?)",
            [
                (index, entry.timestamp, entry.reason)
                for index, entry in enumerate(skipped_breaks)
            ],
        )

    def _replace_hydration_history(self, connection: sqlite3.Connection, hydration_history: list[HydrationLog]) -> None:
        connection.execute("DELETE FROM hydration_history")
        connection.executemany(
            "INSERT INTO hydration_history (position, timestamp, volume_ml) VALUES (?, ?, ?)",
            [
                (index, entry.timestamp, entry.volume_ml)
                for index, entry in enumerate(hydration_history)
            ],
        )

    def _replace_activity_history(self, connection: sqlite3.Connection, activity_history: list[ActivityLog]) -> None:
        connection.execute("DELETE FROM activity_history")
        connection.executemany(
            "INSERT INTO activity_history (position, timestamp, category, title, details) VALUES (?, ?, ?, ?, ?)",
            [
                (index, entry.timestamp, entry.category, entry.title, entry.details)
                for index, entry in enumerate(activity_history)
            ],
        )

    def _replace_prayer_cache(
        self,
        connection: sqlite3.Connection,
        prayer_cache: dict[str, list[PrayerTimeEntry]],
    ) -> None:
        connection.execute("DELETE FROM prayer_cache")
        rows: list[tuple[str, int, str, str, int]] = []
        for prayer_date, entries in prayer_cache.items():
            for index, entry in enumerate(entries):
                rows.append((prayer_date, index, entry.name, entry.time, int(entry.notified)))
        connection.executemany(
            """
            INSERT INTO prayer_cache (prayer_date, position, name, time, notified)
            VALUES (?, ?, ?, ?, ?)
            """,
            rows,
        )

    def _load_stretch_suggestions(self, connection: sqlite3.Connection) -> list[str]:
        rows = connection.execute(
            "SELECT suggestion FROM stretch_suggestions ORDER BY position"
        ).fetchall()
        return [row["suggestion"] for row in rows]

    def _load_custom_events(self, connection: sqlite3.Connection) -> list[CustomEvent]:
        rows = connection.execute(
            """
            SELECT title, time, event_date, repeat, description, sound_enabled, active, last_triggered_at
            FROM custom_events
            ORDER BY position
            """
        ).fetchall()
        return [
            CustomEvent(
                title=row["title"],
                time=row["time"],
                event_date=row["event_date"],
                repeat=row["repeat"],
                description=row["description"],
                sound_enabled=bool(row["sound_enabled"]),
                active=bool(row["active"]),
                last_triggered_at=row["last_triggered_at"],
            )
            for row in rows
        ]

    def _load_session_history(self, connection: sqlite3.Connection) -> list[SessionLog]:
        rows = connection.execute(
            """
            SELECT started_at, ended_at, planned_duration_minutes, session_type,
                   session_note, session_end_summary, completed_break, status,
                   number_of_active_periods, number_of_breaks,
                   total_break_period_seconds, number_of_hydration_reminders,
                   number_of_water_doses_taken
            FROM session_history
            ORDER BY position
            """
        ).fetchall()
        return [
            SessionLog(
                started_at=row["started_at"],
                ended_at=row["ended_at"],
                planned_duration_minutes=row["planned_duration_minutes"],
                session_type=row["session_type"],
                session_note=row["session_note"],
                session_end_summary=row["session_end_summary"],
                completed_break=bool(row["completed_break"]),
                status=row["status"],
                number_of_active_periods=row["number_of_active_periods"],
                number_of_breaks=row["number_of_breaks"],
                total_break_period_seconds=row["total_break_period_seconds"],
                number_of_hydration_reminders=row["number_of_hydration_reminders"],
                number_of_water_doses_taken=row["number_of_water_doses_taken"],
            )
            for row in rows
        ]

    def _load_skipped_breaks(self, connection: sqlite3.Connection) -> list[BreakSkipLog]:
        rows = connection.execute(
            "SELECT timestamp, reason FROM skipped_breaks ORDER BY position"
        ).fetchall()
        return [BreakSkipLog(timestamp=row["timestamp"], reason=row["reason"]) for row in rows]

    def _load_hydration_history(self, connection: sqlite3.Connection) -> list[HydrationLog]:
        rows = connection.execute(
            "SELECT timestamp, volume_ml FROM hydration_history ORDER BY position"
        ).fetchall()
        return [HydrationLog(timestamp=row["timestamp"], volume_ml=row["volume_ml"]) for row in rows]

    def _load_activity_history(self, connection: sqlite3.Connection) -> list[ActivityLog]:
        rows = connection.execute(
            "SELECT timestamp, category, title, details FROM activity_history ORDER BY position"
        ).fetchall()
        return [
            ActivityLog(
                timestamp=row["timestamp"],
                category=row["category"],
                title=row["title"],
                details=row["details"],
            )
            for row in rows
        ]

    def _load_prayer_cache(self, connection: sqlite3.Connection) -> dict[str, list[PrayerTimeEntry]]:
        rows = connection.execute(
            """
            SELECT prayer_date, name, time, notified
            FROM prayer_cache
            ORDER BY prayer_date, position
            """
        ).fetchall()
        cache: dict[str, list[PrayerTimeEntry]] = {}
        for row in rows:
            cache.setdefault(row["prayer_date"], []).append(
                PrayerTimeEntry(
                    name=row["name"],
                    time=row["time"],
                    date=row["prayer_date"],
                    notified=bool(row["notified"]),
                )
            )
        return cache

    def _maybe_migrate_legacy_json(self) -> UserProfile | None:
        if not self.legacy_json_path.exists():
            return None
        payload = json.loads(self.legacy_json_path.read_text(encoding="utf-8"))
        profile = UserProfile.from_dict(payload)
        self.save(profile)
        return profile

    def _has_legacy_blob_schema(self, connection: sqlite3.Connection) -> bool:
        return any(
            [
                self._table_has_column(connection, "app_profile", "identity_json"),
                self._table_has_column(connection, "custom_events", "payload_json"),
                self._table_has_column(connection, "session_history", "payload_json"),
                self._table_has_column(connection, "skipped_breaks", "payload_json"),
                self._table_has_column(connection, "hydration_history", "payload_json"),
                self._table_has_column(connection, "activity_history", "payload_json"),
            ]
        )

    def _table_has_column(self, connection: sqlite3.Connection, table_name: str, column_name: str) -> bool:
        rows = connection.execute(f"PRAGMA table_info({table_name})").fetchall()
        return any(row["name"] == column_name for row in rows)

    def _ensure_current_columns(self, connection: sqlite3.Connection) -> None:
        if not self._table_has_column(connection, "app_profile", "reminder_delivery"):
            connection.execute(
                "ALTER TABLE app_profile ADD COLUMN reminder_delivery TEXT NOT NULL DEFAULT 'forced_popup'"
            )
        if not self._table_has_column(connection, "app_profile", "popup_dismiss_mode"):
            connection.execute(
                "ALTER TABLE app_profile ADD COLUMN popup_dismiss_mode TEXT NOT NULL DEFAULT 'buttons_only'"
            )
        if not self._table_has_column(connection, "app_profile", "popup_dismiss_key"):
            connection.execute(
                "ALTER TABLE app_profile ADD COLUMN popup_dismiss_key TEXT NOT NULL DEFAULT ''"
            )

    def _load_from_legacy_blob_db(self, connection: sqlite3.Connection) -> UserProfile:
        profile = UserProfile()
        profile_row = connection.execute(
            """
            SELECT identity_json, location_json, preferences_json, prayer_cache_json
            FROM app_profile
            WHERE id = 1
            """
        ).fetchone()
        if profile_row is not None:
            identity = json.loads(profile_row["identity_json"])
            location = json.loads(profile_row["location_json"])
            preferences = json.loads(profile_row["preferences_json"])
            prayer_cache = json.loads(profile_row["prayer_cache_json"])
            profile.identity.username = identity.get("username", profile.identity.username)
            profile.identity.avatar_path = identity.get("avatar_path", "")
            profile.identity.bio = identity.get("bio", "")
            profile.location.city = location.get("city", profile.location.city)
            profile.location.country = location.get("country", profile.location.country)
            profile.location.latitude = location.get("latitude")
            profile.location.longitude = location.get("longitude")
            profile.preferences = Preferences(
                **{
                    key: value
                    for key, value in preferences.items()
                    if key in Preferences.__dataclass_fields__
                }
            )
            profile.prayer_cache = {
                key: [PrayerTimeEntry(**entry) for entry in entries]
                for key, entries in prayer_cache.items()
            }
        profile.custom_events = self._load_legacy_collection(connection, "custom_events", CustomEvent)
        profile.session_history = self._load_legacy_collection(connection, "session_history", SessionLog)
        profile.skipped_breaks = self._load_legacy_collection(connection, "skipped_breaks", BreakSkipLog)
        profile.hydration_history = self._load_legacy_collection(connection, "hydration_history", HydrationLog)
        profile.activity_history = self._load_legacy_collection(connection, "activity_history", ActivityLog)
        return profile

    def _load_legacy_collection(self, connection: sqlite3.Connection, table_name: str, cls: type) -> list:
        if not self._table_has_column(connection, table_name, "payload_json"):
            return []
        rows = connection.execute(
            f"SELECT payload_json FROM {table_name} ORDER BY position"
        ).fetchall()
        values = []
        for row in rows:
            payload = json.loads(row["payload_json"])
            if hasattr(cls, "from_dict"):
                values.append(cls.from_dict(payload))
            else:
                filtered = {
                    key: value
                    for key, value in payload.items()
                    if key in getattr(cls, "__dataclass_fields__", {})
                }
                values.append(cls(**filtered))
        return values

    def _drop_known_tables(self, connection: sqlite3.Connection) -> None:
        connection.executescript(
            """
            DROP TABLE IF EXISTS prayer_cache;
            DROP TABLE IF EXISTS activity_history;
            DROP TABLE IF EXISTS hydration_history;
            DROP TABLE IF EXISTS skipped_breaks;
            DROP TABLE IF EXISTS session_history;
            DROP TABLE IF EXISTS custom_events;
            DROP TABLE IF EXISTS stretch_suggestions;
            DROP TABLE IF EXISTS app_profile;
            """
        )
