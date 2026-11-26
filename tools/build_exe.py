#!/usr/bin/env python3
"""
Builds the Windows app: dist/JapaneseCoach.exe — one file, no console, nothing else to install.

    pip install pyinstaller
    python tools/build_exe.py

Releases are built by GitHub Actions (.github/workflows/release.yml): run
python tools/new_release.py 0.4.0, fill in docs/releases/v0.4.0.md, commit, then push the tag v0.4.0.
Every installed app sees the new release and updates itself. This script is for local test builds.

The .exe contains the server and the interface (standard library only). It opens in its own window
(Edge or Chrome in app mode, the browser if neither is found) and stops when that window is closed. On first
start it shows the welcome screen, keeps its data in %LOCALAPPDATA%\\JapaneseCoach, and downloads the
reviewed exercises of the shared bank. The chat and new exercises need Ollama (optional).
Not included: the sentence bank and SudachiPy (only needed to generate exercises, i.e. with Ollama and
the full project).
"""

import sys as _sys
from pathlib import Path as _Path
_sys.path.insert(0, str(_Path(__file__).resolve().parents[1]))   # the project folder (coach/)

import os
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def main() -> None:
    try:
        import PyInstaller  # noqa: F401
    except ImportError:
        sys.exit("PyInstaller is missing: pip install pyinstaller")
    old = ROOT / "dist" / ("JapaneseCoach.exe" if os.name == "nt" else "JapaneseCoach")
    try:
        if old.exists():
            old.unlink()
    except PermissionError:
        sys.exit("dist/JapaneseCoach.exe is still running: close the app (⏻, or: taskkill /IM JapaneseCoach.exe /F) "
                 "and build again.")
    icon = ROOT / "docs" / "icon.ico"
    cmd = [sys.executable, "-m", "PyInstaller", "--noconfirm", "--clean", "--onefile", "--noconsole",
           "--name", "JapaneseCoach", "--add-data", f"{ROOT / 'web'}{os.pathsep}web",
           "--add-data", f"{ROOT / 'resources'}{os.pathsep}resources",
           "--exclude-module", "sudachipy", "--exclude-module", "sudachidict_core",
           "--exclude-module", "tkinter", "--exclude-module", "unittest"]
    if icon.exists():
        cmd += ["--icon", str(icon)]
    cmd.append(str(ROOT / "server.py"))
    subprocess.run(cmd, check=True, cwd=ROOT)
    exe = ROOT / "dist" / ("JapaneseCoach.exe" if os.name == "nt" else "JapaneseCoach")
    from coach import updater
    print(f"\n✓ {exe} ({exe.stat().st_size / 1e6:.1f} MB), version {updater.VERSION}.")
    print(f"  Release it on GitHub with the tag v{updater.VERSION} and this file attached as {updater.ASSET}"
          f" (not as a pre-release): the apps already installed will offer the update.")


if __name__ == "__main__":
    main()
