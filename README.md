# FocusFlow

FocusFlow is a desktop application for freelancers and remote workers that combines focused work sessions with enforced movement breaks, hydration reminders, custom event alerts, and Islamic prayer notifications.

## Design Summary

- `PyQt6` is the primary GUI framework because it supports a system tray, top-most full-screen windows, and timers cleanly.
- User data is stored in a local SQLite database under the app data directory.
- Session, hydration, event, and prayer features are coordinated by a central controller so the app can continue operating while minimized to tray.
- Prayer times are fetched from the AlAdhan API when the user provides a city or coordinates.

## Project Layout

- `docs/requirements.md`: extracted requirements and implementation assumptions.
- `docs/architecture.md`: application structure and module responsibilities.
- `packaging/`: packaging specs and build configuration.
- `scripts/`: local build helpers for `.deb` and Windows executable packaging.
- `src/focusflow/`: application package.
- `tests/`: unit tests for non-UI logic.

## Run

```bash
python3 -m venv .venv
. .venv/bin/activate
python3 -m pip install --upgrade pip setuptools wheel
python3 -m pip install -e .
python3 -m focusflow.app
```

## Persistence

FocusFlow now stores application data in SQLite at `~/.focusflow/focusflow.db`.
If an older `~/.focusflow/user_profile.json` file exists, it is migrated automatically on first launch.

## Logo And Icon

The app logo/icon is stored at `src/focusflow/assets/logo.svg` and is used as the runtime application icon and the Linux desktop package icon.

## Test

```bash
PYTHONPATH=src python3 -m unittest discover -s tests
```

## Install From Source

### Linux

Run directly from source:

```bash
python3 -m venv .venv
. .venv/bin/activate
python3 -m pip install --upgrade pip setuptools wheel
python3 -m pip install -e .
python3 -m focusflow.app
```

System packages commonly required on Debian/Ubuntu:

```bash
sudo apt-get update
sudo apt-get install -y python3 python3-venv libxcb-cursor0 libxkbcommon-x11-0 libxcb-icccm4 libxcb-keysyms1 libxcb-randr0 libxcb-render-util0 libxcb-xfixes0 libxcb-shape0 libxcb-xkb1 libxcb-image0 libxcb-util1
```

### Windows

Run directly from source in PowerShell:

```powershell
py -3 -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install --upgrade pip setuptools wheel
python -m pip install -e .
python -m focusflow.app
```

## Package Builds

### Linux `.deb`

Build the Debian package from source:

```bash
python3 scripts/build_deb.py
```

This produces:

```text
dist/focusflow_0.1.0_amd64.deb
```

Install it on Debian/Ubuntu:

```bash
sudo dpkg -i dist/focusflow_0.1.0_amd64.deb
sudo apt-get install -f
```

To update to a newer release built from source:

```bash
git pull
. .venv/bin/activate
python3 -m pip install -e .
sudo dpkg -i dist/focusflow_0.1.0_amd64.deb
```

### Windows `.exe`

Build the Windows executable on a Windows machine:

```powershell
.\scripts\build_windows_exe.ps1
```

This uses PyInstaller and writes the packaged app to `dist\FocusFlow\` or `dist\FocusFlow.exe` depending on the local PyInstaller version/configuration.

To update to a newer release from source on Windows:

```powershell
git pull
.\.venv\Scripts\Activate.ps1
python -m pip install -e .
```

If you distribute rebuilt executables, run the packaging script again and replace the older installed build with the new one.

## GitHub Push Notes

The repository should include source code, docs, tests, packaging scripts, and the PDF specification.
It should not include generated artifacts such as:

- `.venv/`
- `build/`
- `dist/`
- `*.egg-info/`
- `__pycache__/`

## Linux Qt Notes

If startup fails with:

```text
Could not load the Qt platform plugin "xcb"
```

check the plugin linkage:

```bash
ldd .venv/lib/python3.12/site-packages/PyQt6/Qt6/plugins/platforms/libqxcb.so
```

On this workstation, the missing library was:

```text
libxcb-cursor.so.0 => not found
```

Install the required system package:

```bash
sudo apt-get update
sudo apt-get install -y libxcb-cursor0
```

If you still get Qt/X11 plugin issues on Debian/Ubuntu, also install:

```bash
sudo apt-get install -y libxkbcommon-x11-0 libxcb-icccm4 libxcb-keysyms1 libxcb-randr0 libxcb-render-util0 libxcb-xfixes0 libxcb-shape0 libxcb-xkb1 libxcb-image0 libxcb-util1
```
