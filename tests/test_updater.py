import os
import subprocess
import sys
import time
import zipfile
from pathlib import Path

import pytest

from getclip.services import updater
from getclip.services.updater import InstallKind, _is_newer, asset_name


def test_newer_version_detected():
    assert _is_newer("0.2.0", "0.1.0") is True


def test_same_version_is_not_newer():
    assert _is_newer("0.1.0", "0.1.0") is False


def test_older_version_is_not_newer():
    assert _is_newer("0.1.0", "0.2.0") is False


def test_handles_different_version_lengths():
    assert _is_newer("0.1.1", "0.1") is True


def test_each_kind_of_install_gets_its_own_file():
    assert asset_name(InstallKind.WINDOWS_SETUP) == "GetClip-Setup.exe"
    assert asset_name(InstallKind.WINDOWS_PORTABLE) == "GetClip.exe"
    assert asset_name(InstallKind.MAC_APP, apple_silicon=True) == "GetClip-mac-apple-silicon.zip"
    assert asset_name(InstallKind.MAC_APP, apple_silicon=False) == "GetClip-mac-intel.zip"
    assert asset_name(InstallKind.SOURCE) is None


def test_running_from_source_is_not_an_installed_app():
    assert updater.install_kind() == InstallKind.SOURCE


def test_windows_install_kind_depends_on_the_uninstaller(tmp_path, monkeypatch):
    exe = tmp_path / "GetClip.exe"
    exe.write_bytes(b"")
    monkeypatch.setattr(sys, "frozen", True, raising=False)
    monkeypatch.setattr(sys, "executable", str(exe))
    monkeypatch.setattr(sys, "platform", "win32")
    assert updater.install_kind() == InstallKind.WINDOWS_PORTABLE
    (tmp_path / "unins000.exe").write_bytes(b"")
    assert updater.install_kind() == InstallKind.WINDOWS_SETUP


def test_new_copy_does_not_inherit_the_old_copys_bundle_paths(monkeypatch):
    monkeypatch.setattr(sys, "_MEIPASS", "/tmp/_MEI12345", raising=False)
    monkeypatch.setenv("TCL_LIBRARY", "/tmp/_MEI12345/tcl")
    monkeypatch.setenv("_PYI_APPLICATION_HOME_DIR", "/tmp/_MEI12345")
    monkeypatch.setenv("HOME_STAYS", "yes")
    env = updater._clean_env()
    assert "TCL_LIBRARY" not in env and "_PYI_APPLICATION_HOME_DIR" not in env
    assert env["HOME_STAYS"] == "yes"
    assert env["PYINSTALLER_RESET_ENVIRONMENT"] == "1"


@pytest.mark.skipif(sys.platform != "darwin", reason="uses ditto, which is macOS only")
def test_mac_swap_replaces_the_app_after_it_quits(tmp_path):
    # The app being updated, and the zip of its replacement.
    app = tmp_path / "Applications" / "GetClip.app"
    (app / "Contents" / "MacOS").mkdir(parents=True)
    (app / "Contents" / "version").write_text("old")
    staging = tmp_path / "staging" / "GetClip.app"
    (staging / "Contents" / "MacOS").mkdir(parents=True)
    (staging / "Contents" / "version").write_text("new")
    work = tmp_path / "work"
    work.mkdir()
    zip_path = work / "GetClip-mac-apple-silicon.zip"
    subprocess.run(["ditto", "-c", "-k", "--keepParent", str(staging), str(zip_path)], check=True)

    # Stand in for GetClip: a process that quits a moment later. The script waits for it.
    stand_in = subprocess.Popen([sys.executable, "-c", "import time; time.sleep(1)"])
    done_marker = tmp_path / "opened"
    original_getpid = os.getpid
    os.getpid = lambda: stand_in.pid
    try:
        updater._swap_mac_app(zip_path, app=app, then=["touch", str(done_marker)])
    finally:
        os.getpid = original_getpid

    assert (app / "Contents" / "version").read_text() == "old"  # still running: not swapped yet
    stand_in.wait()
    for _ in range(50):
        if done_marker.exists():
            break
        time.sleep(0.1)
    assert done_marker.exists()
    assert (app / "Contents" / "version").read_text() == "new"
    for _ in range(20):
        if not work.exists():
            break
        time.sleep(0.1)
    assert not work.exists()  # the download is cleaned up


def test_download_reports_progress_and_can_be_cancelled(tmp_path):
    source = tmp_path / "big.bin"
    source.write_bytes(os.urandom(600 * 1024))
    seen = []
    dest = updater.download(source.as_uri(), tmp_path / "copy.bin", on_progress=lambda d, t: seen.append(d))
    assert dest.read_bytes() == source.read_bytes()
    assert seen[-1] == 600 * 1024

    import threading
    cancel = threading.Event()
    cancel.set()
    with pytest.raises(updater.UpdateCancelled):
        updater.download(source.as_uri(), tmp_path / "cancelled.bin", cancel_event=cancel)
    assert not (tmp_path / "cancelled.bin").exists()
    assert not (tmp_path / "cancelled.bin.part").exists()


def test_only_this_repositorys_checksummed_files_are_used():
    data = {
        "tag_name": "v1.2.0",
        "html_url": "https://evil.example/page",
        "assets": [
            {"name": "GetClip.exe", "digest": "sha256:ABC",
             "browser_download_url": "https://github.com/GZPavlov23/getclip/releases/download/v1.2.0/GetClip.exe"},
            {"name": "GetClip-Setup.exe", "digest": "sha256:def",
             "browser_download_url": "https://evil.example/GetClip-Setup.exe"},
            {"name": "GetClip-mac-intel.zip",
             "browser_download_url": "https://github.com/GZPavlov23/getclip/releases/download/v1.2.0/GetClip-mac-intel.zip"},
            {"name": "GetClip-mac-apple-silicon.zip", "digest": "sha256:123",
             "browser_download_url": "https://github.com/someone-else/getclip/releases/download/v1.2.0/x.zip"},
        ],
    }
    release = updater.release_from_api(data, "GZPavlov23/getclip")
    assert release.version == "1.2.0"
    assert list(release.assets) == ["GetClip.exe"]
    assert release.digests == {"GetClip.exe": "abc"}
    assert release.page_url == "https://github.com/GZPavlov23/getclip/releases/latest"


def test_a_download_that_does_not_match_its_checksum_is_thrown_away(tmp_path):
    import hashlib
    source = tmp_path / "update.bin"
    source.write_bytes(b"the real update")
    good = hashlib.sha256(b"the real update").hexdigest()

    assert updater.download(source.as_uri(), tmp_path / "ok.bin", sha256=good).read_bytes() == b"the real update"
    with pytest.raises(updater.UpdateError):
        updater.download(source.as_uri(), tmp_path / "bad.bin", sha256="0" * 64)
    assert not (tmp_path / "bad.bin").exists()
