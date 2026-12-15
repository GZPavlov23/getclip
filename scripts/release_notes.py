"""Print the release notes for a version, taken from the README's changelog.

Usage: python scripts/release_notes.py v0.4.0

Fails if the version isn't in the changelog, or doesn't match APP_VERSION in
getclip/core/config.py, so a release can't go out with the wrong number or no notes.
"""
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent

INSTALL_NOTES = """
## Download
- **Windows:** `GetClip-Setup.exe` installs GetClip with a Start menu shortcut and an uninstaller. Prefer no install? `GetClip.exe` runs on its own from anywhere. The first time you open either, SmartScreen may warn you: click **More info → Run anyway**.
- **Mac with Apple Silicon (M1 and newer):** `GetClip-mac-apple-silicon.zip`
- **Mac with an Intel processor:** `GetClip-mac-intel.zip`

On a Mac, unzip it and drag `GetClip.app` into Applications. The first time you open it, macOS won't open it because it isn't signed by Apple: click **Done**, then go to **System Settings → Privacy & Security**, scroll down and click **Open Anyway**. (On macOS 14 or older, right-click the app and choose **Open → Open** instead.)

ffmpeg is built into every download, so there's nothing else to install.
"""


def changelog_section(readme: str, version: str) -> str:
    """The bullet points under **vX.Y.Z** in the README's Changelog, up to the next version or heading."""
    changelog = readme.split("## Changelog", 1)
    if len(changelog) < 2:
        raise ValueError("The README has no '## Changelog' section.")
    match = re.search(
        rf"^\*\*{re.escape(version)}\*\*\s*\n(.*?)(?=^\*\*v|^## |\Z)", changelog[1], re.S | re.M,
    )
    if not match or not match.group(1).strip():
        raise ValueError(f"The README's changelog has no entry for {version}.")
    return match.group(1).strip()


def app_version() -> str:
    config = (ROOT / "getclip" / "core" / "config.py").read_text()
    return re.search(r'APP_VERSION = "([^"]+)"', config).group(1)


def main() -> None:
    if len(sys.argv) != 2:
        sys.exit(__doc__)
    tag = sys.argv[1]
    if tag != f"v{app_version()}":
        sys.exit(f"Tag {tag} doesn't match APP_VERSION {app_version()} in getclip/core/config.py.")
    try:
        notes = changelog_section((ROOT / "README.md").read_text(), tag)
    except ValueError as e:
        sys.exit(str(e))
    print(f"## What's new\n{notes}\n{INSTALL_NOTES}")


if __name__ == "__main__":
    main()
