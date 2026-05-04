# FocusFlow Requirements

## Source

Derived from `FocusFlow_App_Specification.pdf`.

## Functional Requirements

1. Manual start of a work session.
2. A forced active break after a configurable work duration.
3. A full-screen lock overlay for the break with:
   - darkened background
   - countdown timer
   - physical stretch suggestions
   - emergency skip path requiring a textual reason
4. Hydration reminders with configurable frequency and per-drink volume.
5. Custom event reminders with title, time, description, and optional sound.
6. Islamic prayer notifications for Fajr, Dhuhr, Asr, Maghrib, and Isha using city/country or latitude/longitude.
7. User preference for whether prayer notifications notify normally, mute during deep work, or interrupt deep work.
8. Persistence for user identity, preferences, session history, skipped breaks, and water intake.
9. System tray support so the app can stay resident without occupying desktop space.

## Default Settings

- Work block: 52 minutes
- Movement break: 10 minutes
- Hydration interval: 45 minutes

## Iteration Notes

- Based on manual user feedback, reminder delivery should prefer full-screen top-most overlays rather than tray notifications so alerts are harder to miss.
- Only one session may be active at a time; the UI must expose an explicit end-session action while that session is running.
- The application must retain enough history for a dedicated review page covering sessions and all reminder/activity categories.

## Implementation Assumptions

- Local JSON storage is acceptable for v1 and aligns with the spec.
- Prayer times are fetched on demand and cached for the selected date.
- The enforced break can strongly discourage input by capturing the full screen and keeping itself on top, but OS-level kiosk guarantees are outside normal desktop app permissions.
- Sound alerts are optional and use Qt multimedia only when available; the primary reminder path is visual.
