from __future__ import annotations

import shutil
import subprocess
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]
BUILD_ROOT = ROOT / "build" / "debian"
PACKAGE_NAME = "focusflow"
VERSION = "0.1.0"
ARCH = "amd64"


def write_text(path: Path, content: str, executable: bool = False) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(content, encoding="utf-8")
    if executable:
        path.chmod(0o755)


def main() -> int:
    package_root = BUILD_ROOT / f"{PACKAGE_NAME}_{VERSION}_{ARCH}"
    if package_root.exists():
        shutil.rmtree(package_root)

    opt_root = package_root / "opt" / "focusflow"
    app_root = opt_root / "app"
    shutil.copytree(ROOT / "src", app_root / "src")
    shutil.copy2(ROOT / "README.md", app_root / "README.md")
    icon_source = ROOT / "src" / "focusflow" / "assets" / "logo.svg"
    icon_target = package_root / "usr" / "share" / "icons" / "hicolor" / "scalable" / "apps" / "focusflow.svg"
    icon_target.parent.mkdir(parents=True, exist_ok=True)
    shutil.copy2(icon_source, icon_target)

    control = f"""Package: {PACKAGE_NAME}
Version: {VERSION}
Section: utils
Priority: optional
Architecture: {ARCH}
Depends: python3, python3-pyqt6, python3-requests
Maintainer: FocusFlow Maintainers
Description: FocusFlow desktop wellness and productivity monitor
 A desktop tool for deep work sessions, enforced breaks, hydration reminders,
 custom events, and prayer notifications.
"""
    write_text(package_root / "DEBIAN" / "control", control)

    launcher = """#!/usr/bin/env bash
set -euo pipefail
export PYTHONPATH="/opt/focusflow/app/src"
exec /usr/bin/python3 -m focusflow.app "$@"
"""
    write_text(package_root / "usr" / "bin" / "focusflow", launcher, executable=True)

    desktop_file = """[Desktop Entry]
Type=Application
Name=FocusFlow
Exec=focusflow
Icon=focusflow
StartupWMClass=FocusFlow
Terminal=false
Categories=Utility;Office;
Comment=Deep work, movement, hydration, and prayer reminders
"""
    write_text(
        package_root / "usr" / "share" / "applications" / "focusflow.desktop",
        desktop_file,
    )

    dist_dir = ROOT / "dist"
    dist_dir.mkdir(exist_ok=True)
    output_path = dist_dir / f"{PACKAGE_NAME}_{VERSION}_{ARCH}.deb"
    subprocess.run(
        ["dpkg-deb", "--build", "--root-owner-group", str(package_root), str(output_path)],
        check=True,
    )
    print(output_path)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
