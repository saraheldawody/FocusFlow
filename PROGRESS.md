# Progress Log

## 2026-04-21

### Completed

- Reviewed `FocusFlow_App_Specification.pdf` and extracted the functional requirements, defaults, and implementation constraints.
- Chose a `PyQt6`-first architecture with JSON persistence and AlAdhan prayer-time integration.
- Added project metadata in `pyproject.toml`.
- Added design artifacts:
  - `docs/requirements.md`
  - `docs/architecture.md`
- Implemented the initial application package under `src/focusflow/`:
  - dataclass-based domain model
  - JSON profile store
  - session and scheduling logic
  - prayer-time service
  - PyQt6 main window, tray integration, and full-screen break overlay
  - app entry point
- Added automated tests for storage, scheduling, and prayer parsing under `tests/`.
- Added support for prayer lookup by either city/country or latitude/longitude.
- Added prayer notification policy handling for normal notification, mute-during-work, and prioritize-during-work flows.
- Created a local `.venv` and installed runtime dependencies required for execution and UI smoke testing.
- Reworked reminders so hydration, custom events, and prayer prompts use full-screen top-most overlays instead of tray notifications.
- Enforced single-session behavior with explicit `Start Session` and `End Session` controls.
- Added a dedicated history page for session history and cross-feature activity history.
- Added persistent `activity_history` storage to the profile data model.
- Hardened the enforced break overlay so accidental keyboard input cannot dismiss it.
- Changed break-cycle behavior so finishing a break automatically starts the next work session.
- Added a dedicated `Settings` tab so active time, rest time, and hydration interval are changed from a clear settings area.
- Expanded per-session saved data to include aggregate counts for breaks and hydration behavior.
- Changed hydration reminders to explicit `Drank Water` and `Did Not Drink` decisions.
- Changed session tracking so one manually started session spans multiple active/break cycles and accumulates those metrics correctly.
- Replaced JSON-file persistence with SQLite and added automatic migration from the legacy JSON profile file.
- Reduced unnecessary history-tab refresh work by refreshing it only when needed.
- Added packaging assets for Debian builds and Windows executable builds from source.
- Expanded custom events to support a date plus repeat options: none, hourly, daily, weekly, monthly, and yearly.
- Replaced list-style custom-event and history displays with table views plus alternate expandable card views.
- Added a repo-native logo asset and wired it into the app runtime icon and Debian packaging icon path.
- Documented source-based update steps for Linux and Windows in the README.
- Added optional Linux media-session pause support for reminders and breaks using `playerctl`.
- Added a manual rest action that starts a break immediately and resets the active-session countdown after the rest finishes.
- Added configurable session duration with automatic end-of-session popup behavior when the configured session time finishes.
- Converted the `Dashboard` tab into a real analytics page with daily, weekly, and monthly summaries and insights.
- Refined the dashboard presentation into styled analytics cards with app-aligned colors and clearer visual hierarchy.
- Removed the media-pause feature, made the dashboard tab scrollable, and added explicit fullscreen/windowed controls for the main window.
- Changed the default planned session duration to 8 hours and added a start-session dialog with per-session duration override, session type, and session note capture.
- Added end-of-session summary capture for both manual session endings and automatic session completion, and surfaced the saved summary in session history.
- Added history-management actions to delete a selected session, delete a single selected activity log, and clear all activity history entries.
- Refined the history tab controls into compact icon actions in section headers and added inline delete icons for each session/activity row and card.
- Replaced JSON-blob SQLite persistence with a fully tabular schema and added automatic migration from the previous blob-based SQLite structure.
- Simplified the session history table to summary columns only and moved full per-session details into a dedicated popup dialog opened from each session row.
- Added a settings-controlled reminder delivery mode so reminders can use forced full-screen popups or passive notifications, with forced popup remaining the default.
- Added popup-dismiss settings for forced reminder popups so they can require buttons only, allow any key, or allow one specific keyboard key, while leaving enforced break overlays protected.
- Verified the updated behavior with unit tests, bytecode compilation, and an offscreen Qt smoke run.
- Verified:
  - `PYTHONPATH=src python3 -m unittest discover -s tests`
  - `PYTHONPATH=src python3 -m compileall src tests`
  - offscreen Qt smoke startup using the local virtual environment

### In Progress

- No open implementation work in the current scope.

### Known Environment Constraints

- `python3` is available.
- The desktop UI was smoke-tested using `.venv`.
- The offscreen Qt smoke run emits expected plugin warnings because system tray behavior is not fully available under `QT_QPA_PLATFORM=offscreen`.

### Next Steps

1. Run another manual desktop test on the target machine and validate the new full-screen reminder flow.
2. Review whether prayer reminders should always interrupt active breaks or remain queued until the break completes.
3. Decide how rich the history page should become next: filtering, export, or analytics.
- Restyled the dashboard and insight cards to more closely match the reference mockup, with compact top metrics and darker emerald card styling.
