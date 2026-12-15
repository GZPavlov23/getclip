"""Finding a newer GetClip on GitHub, and installing it.

How an update is installed depends on how GetClip is running:

- Windows, installed with GetClip-Setup.exe: download the new setup and run it silently. It
  closes GetClip, replaces the files and opens the new version (see installer/GetClip.iss).
- Windows, the single GetClip.exe: Windows lets a running .exe be renamed but not overwritten,
  so rename it to GetClip.old.exe, put the new one where it was and start it. The old file is
  removed the next time GetClip starts.
- Mac: download the zip for this Mac's processor and unzip it. A small script waits for
  GetClip to quit, swaps in the new GetClip.app and opens it.
- Running from source: there's nothing to install, so the release page is shown instead.
"""
import hashlib
import json
import os
import platform
import shutil
import subprocess
import sys
import tempfile
import threading
from dataclasses import dataclass, field
from enum import Enum
from pathlib import Path
from typing import Callable, Optional

from getclip.core.net import urlopen

REPO = "GZPavlov23/getclip"
GITHUB_API_URL = "https://api.github.com/repos/{repo}/releases/latest"


class UpdateError(Exception):
    """An update that can't be installed automatically; the message says why, in plain words."""


class UpdateCancelled(Exception):
    pass


class InstallKind(Enum):
    WINDOWS_SETUP = "windows-setup"
    WINDOWS_PORTABLE = "windows-portable"
    MAC_APP = "mac-app"
    SOURCE = "source"


@dataclass
class Release:
    version: str
    page_url: str
    assets: dict[str, str] = field(default_factory=dict)   # file name -> download link
    digests: dict[str, str] = field(default_factory=dict)  # file name -> SHA-256, from GitHub


def latest_release(repo: str = REPO) -> Release:
    url = GITHUB_API_URL.format(repo=repo)
    with urlopen(url, headers={"Accept": "application/vnd.github+json"}) as response:
        data = json.load(response)
    return release_from_api(data, repo)


def release_from_api(data: dict, repo: str = REPO) -> Release:
    """Keep only files that are this repository's own release files and that GitHub gives a
    SHA-256 checksum for, so an update can't come from anywhere else or arrive altered."""
    own_downloads = f"https://github.com/{repo}/releases/download/"
    assets, digests = {}, {}
    for asset in data.get("assets", []):
        name, link, digest = asset.get("name"), asset.get("browser_download_url", ""), asset.get("digest") or ""
        if name and link.startswith(own_downloads) and digest.startswith("sha256:"):
            assets[name] = link
            digests[name] = digest.removeprefix("sha256:").lower()

    page_url = data.get("html_url", "")
    if not page_url.startswith(f"https://github.com/{repo}/"):
        page_url = f"https://github.com/{repo}/releases/latest"
    return Release(version=data.get("tag_name", "").lstrip("v"), page_url=page_url, assets=assets, digests=digests)


def _is_newer(latest: str, current: str) -> bool:
    def parts(version: str):
        return tuple(int(p) for p in version.split(".") if p.isdigit())
    return parts(latest) > parts(current)


is_newer = _is_newer


# ---------- which file this copy of GetClip needs ----------

def install_kind() -> InstallKind:
    if not getattr(sys, "frozen", False):
        return InstallKind.SOURCE
    exe = Path(sys.executable)
    if sys.platform == "win32":
        # The installer leaves its uninstaller (unins000.exe) next to GetClip.exe.
        return InstallKind.WINDOWS_SETUP if any(exe.parent.glob("unins*.exe")) else InstallKind.WINDOWS_PORTABLE
    if sys.platform == "darwin" and mac_app_bundle() is not None:
        return InstallKind.MAC_APP
    return InstallKind.SOURCE


def mac_app_bundle() -> Optional[Path]:
    """The GetClip.app folder this copy runs from (its program is GetClip.app/Contents/MacOS/GetClip)."""
    exe = Path(sys.executable).resolve()
    if len(exe.parents) > 2 and exe.parents[2].suffix == ".app":
        return exe.parents[2]
    return None


def is_apple_silicon() -> bool:
    if platform.machine() == "arm64":
        return True
    # The Intel build running through Rosetta still reports x86_64; ask macOS instead.
    try:
        result = subprocess.run(
            ["sysctl", "-n", "sysctl.proc_translated"], capture_output=True, text=True, timeout=5,
        )
        return result.stdout.strip() == "1"
    except (OSError, subprocess.SubprocessError):
        return False


def asset_name(kind: InstallKind, apple_silicon: Optional[bool] = None) -> Optional[str]:
    if kind == InstallKind.WINDOWS_SETUP:
        return "GetClip-Setup.exe"
    if kind == InstallKind.WINDOWS_PORTABLE:
        return "GetClip.exe"
    if kind == InstallKind.MAC_APP:
        if apple_silicon is None:
            apple_silicon = is_apple_silicon()
        return "GetClip-mac-apple-silicon.zip" if apple_silicon else "GetClip-mac-intel.zip"
    return None


def check_can_install(kind: InstallKind) -> None:
    """Raise UpdateError, before anything is downloaded, if GetClip can't replace itself."""
    if kind == InstallKind.MAC_APP:
        app = mac_app_bundle()
        if "AppTranslocation" in str(app):
            raise UpdateError("Move GetClip to your Applications folder first, then open it from there.")
        if not os.access(app.parent, os.W_OK):
            raise UpdateError(f"GetClip isn't allowed to change the folder it's in ({app.parent}).")
    elif kind == InstallKind.WINDOWS_PORTABLE:
        folder = Path(sys.executable).parent
        if not os.access(folder, os.W_OK):
            raise UpdateError(f"GetClip isn't allowed to change the folder it's in ({folder}).")


# ---------- downloading ----------

def download(
    url: str,
    dest: Path,
    on_progress: Optional[Callable[[int, int], None]] = None,
    cancel_event: Optional[threading.Event] = None,
    sha256: Optional[str] = None,
) -> Path:
    """Download url to dest, calling on_progress(done_bytes, total_bytes) as it goes. With
    sha256, the file is only kept if its checksum matches."""
    partial = dest.with_name(dest.name + ".part")
    checksum = hashlib.sha256()
    try:
        with urlopen(url, timeout=30) as response, open(partial, "wb") as out:
            total = int(response.headers.get("Content-Length") or 0)
            done = 0
            while chunk := response.read(256 * 1024):
                if cancel_event is not None and cancel_event.is_set():
                    raise UpdateCancelled()
                out.write(chunk)
                checksum.update(chunk)
                done += len(chunk)
                if on_progress:
                    on_progress(done, total)
        if total and done != total:
            raise UpdateError("The download stopped before it finished. Try again.")
        if sha256 is not None and checksum.hexdigest() != sha256.lower():
            raise UpdateError("The downloaded update didn't match the release, so nothing was changed.")
        partial.replace(dest)
        return dest
    finally:
        partial.unlink(missing_ok=True)


# ---------- installing ----------

def install(kind: InstallKind, downloaded: Path) -> None:
    """Start installing the downloaded update. GetClip must quit straight after this returns."""
    if kind == InstallKind.WINDOWS_SETUP:
        _start_detached([str(downloaded), "/VERYSILENT", "/SUPPRESSMSGBOXES", "/NORESTART", "/relaunch=1"])
    elif kind == InstallKind.WINDOWS_PORTABLE:
        _swap_windows_exe(downloaded)
    elif kind == InstallKind.MAC_APP:
        _swap_mac_app(downloaded)
    else:
        raise UpdateError("This copy of GetClip can't update itself.")


def _swap_windows_exe(new_exe: Path) -> None:
    current = Path(sys.executable)
    old = current.with_name(current.stem + ".old.exe")
    old.unlink(missing_ok=True)
    current.rename(old)  # allowed while it runs; overwriting isn't
    try:
        shutil.move(str(new_exe), str(current))
    except OSError:
        old.rename(current)
        raise
    _start_detached([str(current)])


MAC_SWAP_SCRIPT = """#!/bin/sh
# Wait for GetClip to quit, put the new GetClip.app where the old one was, then open it.
# If the swap fails, the old app is put back, so there's always a working GetClip.
pid="$1"; app="$2"; new="$3"; backup="$4"
shift 4
while kill -0 "$pid" 2>/dev/null; do sleep 0.3; done
rm -rf "$backup"
if mv "$app" "$backup"; then
    if mv "$new" "$app"; then
        rm -rf "$backup"
    else
        mv "$backup" "$app"
    fi
fi
if [ "$#" -gt 0 ]; then "$@"; else open "$app"; fi
rm -rf "$(dirname "$0")"  # the download and this script
"""


def _swap_mac_app(zip_path: Path, app: Optional[Path] = None, then: Optional[list[str]] = None) -> None:
    """Unzip the new app and hand over to the swap script. `then` replaces the final `open`
    (used by the tests)."""
    app = app or mac_app_bundle()
    work = zip_path.parent
    unpacked = work / "unpacked"
    shutil.rmtree(unpacked, ignore_errors=True)
    subprocess.run(["ditto", "-x", "-k", str(zip_path), str(unpacked)], check=True, capture_output=True)
    new_app = unpacked / "GetClip.app"
    if not (new_app / "Contents" / "MacOS").is_dir():
        raise UpdateError("The downloaded update doesn't look right, so nothing was changed.")

    script = work / "swap.sh"
    script.write_text(MAC_SWAP_SCRIPT)
    subprocess.Popen(
        ["/bin/sh", str(script), str(os.getpid()), str(app), str(new_app), str(work / "GetClip-old.app"),
         *(then or [])],
        start_new_session=True, stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
    )


def _clean_env() -> dict:
    """The environment for the new GetClip, without the paths this copy set up for itself
    (they point into a folder that's deleted when this copy quits)."""
    bundle_dir = getattr(sys, "_MEIPASS", None)
    env = {
        key: value for key, value in os.environ.items()
        if not key.startswith("_PYI") and key != "_MEIPASS2" and not (bundle_dir and bundle_dir in value)
    }
    env["PYINSTALLER_RESET_ENVIRONMENT"] = "1"  # tells a packaged app it's a fresh start
    return env


def _start_detached(command: list[str]) -> None:
    flags = 0
    if sys.platform == "win32":
        flags = subprocess.DETACHED_PROCESS | subprocess.CREATE_NEW_PROCESS_GROUP
    subprocess.Popen(command, env=_clean_env(), creationflags=flags, close_fds=True)


def cleanup_after_update() -> None:
    """Remove what the last update left behind (the renamed old GetClip.exe)."""
    if getattr(sys, "frozen", False) and sys.platform == "win32":
        current = Path(sys.executable)
        try:
            current.with_name(current.stem + ".old.exe").unlink(missing_ok=True)
        except OSError:
            pass  # the old copy is still closing; it's removed next time


def new_work_folder() -> Path:
    return Path(tempfile.mkdtemp(prefix="GetClip-update-"))
