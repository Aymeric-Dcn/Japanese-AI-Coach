#!/usr/bin/env python3
"""
Prepares a release of the Windows app. GitHub Actions does the rest when the tag is pushed.

    python tools/new_release.py 0.4.0
        raises VERSION in coach/updater.py and creates docs/releases/v0.4.0.md (release notes to fill in:
        the first line is the title, then English, then French). Then:
        git add -A && git commit -m "Release 0.4.0" && git tag v0.4.0 && git push && git push origin v0.4.0

    python tools/new_release.py --check v0.4.0 [--title-out FILE] [--body-out FILE]
        used by .github/workflows/release.yml: fails if the tag does not match VERSION (the installed apps
        compare the two to offer the update) or if the notes are missing or still contain placeholders.

A tag with a suffix (v0.4.0-beta.1) is published as a pre-release: the installed apps ignore it, since they
only look at the latest full release.
"""

import argparse
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
UPDATER = ROOT / "coach" / "updater.py"
NOTES_DIR = ROOT / "docs" / "releases"
VERSION_LINE = re.compile(r'^VERSION = "([^"]+)"', re.M)
SEMVER = re.compile(r"^\d+\.\d+\.\d+(-[0-9A-Za-z.]+)?$")
PLACEHOLDER = "<!--"

TEMPLATE = """# Japanese Coach {version} — <short summary>

<!-- Fill in the lists, delete the empty ones and this comment. The first line is the release title. -->

**What's new**
-

**Fixes**
-

**Updating**: the installed app offers the update by itself. First install: download `JapaneseCoach.exe` below and double-click it (Windows, nothing to install).

---

**Nouveautés**
-

**Corrections**
-

**Mise à jour** : l'application installée propose la mise à jour d'elle-même. Première installation : téléchargez `JapaneseCoach.exe` ci-dessous et double-cliquez dessus (Windows, rien à installer).
"""


def current_version() -> str:
    match = VERSION_LINE.search(UPDATER.read_text(encoding="utf-8"))
    if not match:
        sys.exit(f"No VERSION line found in {UPDATER}")
    return match.group(1)


def core(version: str) -> tuple:
    return tuple(int(p) for p in version.split("-")[0].split("."))


def notes_path(version: str) -> Path:
    return NOTES_DIR / f"v{version}.md"


def prepare(version: str) -> None:
    version = version.lstrip("vV")
    if not SEMVER.match(version):
        sys.exit(f"« {version} » is not a version like 0.4.0 or 0.4.0-beta.1")
    old = current_version()
    if core(version) < core(old) or version == old:
        sys.exit(f"{version} must be newer than the current version {old}")

    text = UPDATER.read_text(encoding="utf-8")
    UPDATER.write_text(VERSION_LINE.sub(f'VERSION = "{version}"', text, count=1), encoding="utf-8", newline="\n")

    notes = notes_path(version)
    NOTES_DIR.mkdir(parents=True, exist_ok=True)
    if not notes.exists():
        notes.write_text(TEMPLATE.format(version=version), encoding="utf-8", newline="\n")

    print(f"✓ VERSION {old} → {version} in {UPDATER.relative_to(ROOT)}")
    print(f"✓ Release notes: {notes.relative_to(ROOT)} (fill them in)")
    print("\nThen:")
    print(f'  git add -A && git commit -m "Release {version}"')
    print(f"  git tag v{version} && git push && git push origin v{version}")


def check(tag: str, title_out: str, body_out: str) -> None:
    version = current_version()
    if tag != f"v{version}":
        sys.exit(f"::error::Tag {tag} does not match VERSION = \"{version}\" in coach/updater.py. "
                 f"Run: python tools/new_release.py {tag.lstrip('vV')}")
    notes = notes_path(version)
    if not notes.exists():
        sys.exit(f"::error::Missing release notes {notes.relative_to(ROOT).as_posix()}")
    text = notes.read_text(encoding="utf-8").strip()
    if PLACEHOLDER in text or "<short summary>" in text:
        sys.exit(f"::error::{notes.relative_to(ROOT).as_posix()} still contains placeholders")

    first, _, body = text.partition("\n")
    title = first.lstrip("#").strip() if first.startswith("#") else f"Japanese Coach {version}"
    if not first.startswith("#"):
        body = text
    if title_out:
        Path(title_out).write_text(title, encoding="utf-8")
    if body_out:
        Path(body_out).write_text(body.strip() + "\n", encoding="utf-8")
    print(f"✓ {tag}: « {title} »")


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("version", nargs="?", help="new version, e.g. 0.4.0")
    parser.add_argument("--check", metavar="TAG", help="verify a tag before publishing (CI)")
    parser.add_argument("--title-out", default="", help="with --check: write the release title here")
    parser.add_argument("--body-out", default="", help="with --check: write the release notes here")
    args = parser.parse_args()
    if args.check:
        check(args.check, args.title_out, args.body_out)
    elif args.version:
        prepare(args.version)
    else:
        parser.print_help()


if __name__ == "__main__":
    main()
