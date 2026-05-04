# FocusFlow Architecture

## Overview

The application is organized around a small set of cohesive services:

- `ProfileStore`: reads and writes the persisted user profile and history.
- `FocusFlowController`: owns runtime state, timers, and high-level decisions.
- `PrayerTimesService`: fetches and caches prayer times from the AlAdhan API.
- `MainWindow`: configuration and monitoring UI.
- `BreakOverlay`: full-screen active-break experience.
- `TrayIntegration`: exposes quick actions and background notifications.

## Runtime Model

1. The user updates their profile and preferences.
2. Starting a session arms the work timer.
3. When the work timer expires, the controller shows `BreakOverlay`.
4. Completing or skipping the break writes a history entry and rearms the next session.
5. Hydration reminders, prayer alerts, and custom events are checked once per second by the controller using wall-clock time, while session countdowns use monotonic timestamps.

## Persistence

The app stores one JSON document with:

- identity fields
- preferences
- custom events
- session/break history
- hydration log
- cached prayer times

This keeps the initial implementation simple while leaving room for a future SQLite migration.
