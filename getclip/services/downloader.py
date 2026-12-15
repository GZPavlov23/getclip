import locale
import os
import platform
import shutil
import subprocess
import threading
import time
from typing import Callable, Optional

import yt_dlp
from yt_dlp.postprocessor.ffmpeg import FFmpegPostProcessor

from getclip.core.models import DownloadJob, MediaFormat, Playlist, PlaylistEntry, VideoPreview
from getclip.core.url_utils import SUPPORTED_SITES_MESSAGE, is_supported_url

# yt-dlp handles over a thousand sites, adult ones included. Load only the handlers for the
# four sites GetClip supports, so nothing else can be downloaded even if a link gets past
# is_supported_url. Each pattern must match a handler's whole name (case-insensitive).
ALLOWED_EXTRACTORS = ["youtube.*", "youtubeytbe", "twitch.*", "tiktok.*", "vm\\.tiktok", "instagram.*"]


class UnsupportedSiteError(ValueError):
    pass


class DownloadCancelledError(Exception):
    """The user pressed Cancel."""


def _require_supported(url: str) -> None:
    if not is_supported_url(url):
        raise UnsupportedSiteError(SUPPORTED_SITES_MESSAGE)

PLACEHOLDER_MAP = {
    "{title}": "%(title)s",
    "{channel}": "%(uploader)s",
    "{date}": "%(upload_date)s",
}

# The notification scripts never contain the title or message themselves: those can include
# a video's title, which its uploader chooses. Pasting it into script text would let a crafted
# title end the quoted string and run commands (PowerShell even treats curly quotes as quotes).
# Instead the text goes in as data: arguments for AppleScript, environment variables for PowerShell.
MAC_NOTIFICATION_SCRIPT = [
    "on run argv",
    "display notification (item 2 of argv) with title (item 1 of argv)",
    "end run",
]
WINDOWS_NOTIFICATION_SCRIPT = (
    "Add-Type -AssemblyName System.Windows.Forms; "
    "$n = New-Object System.Windows.Forms.NotifyIcon; "
    "$n.Icon = [System.Drawing.SystemIcons]::Information; "
    "$n.Visible = $true; "
    "$n.ShowBalloonTip(5000, $env:GETCLIP_NOTIFY_TITLE, $env:GETCLIP_NOTIFY_MESSAGE, "
    "[System.Windows.Forms.ToolTipIcon]::Info); "
    "Start-Sleep -Seconds 6; $n.Dispose()"
)


def notification_command(system: str, title: str, message: str) -> tuple[list[str], dict | None]:
    """The command that shows a notification, and any extra environment it needs."""
    if system == "Darwin":
        command = ["osascript"]
        for line in MAC_NOTIFICATION_SCRIPT:
            command += ["-e", line]
        return command + ["--", title, message], None
    if system == "Windows":
        command = ["powershell", "-NoProfile", "-NonInteractive", "-Command", WINDOWS_NOTIFICATION_SCRIPT]
        return command, {"GETCLIP_NOTIFY_TITLE": title, "GETCLIP_NOTIFY_MESSAGE": message}
    return ["notify-send", "--", title, message], None


def send_notification(title: str, message: str) -> None:
    command, extra_env = notification_command(platform.system(), title, message)
    options = {"stdin": subprocess.DEVNULL, "stdout": subprocess.DEVNULL, "stderr": subprocess.DEVNULL}
    if extra_env:
        options["env"] = {**os.environ, **extra_env}
    if platform.system() == "Windows":
        options["creationflags"] = subprocess.CREATE_NO_WINDOW  # no console window flashing up
    try:
        subprocess.Popen(command, **options)  # don't make the window wait for the notification
    except OSError:
        pass  # a missing notification tool shouldn't stop anything else


def build_outtmpl(output_dir: str, template: str) -> str:
    pattern = template.strip() or "{title}"
    for placeholder, ydl_field in PLACEHOLDER_MAP.items():
        pattern = pattern.replace(placeholder, ydl_field)
    return os.path.join(output_dir, f"{pattern}.%(ext)s")

ProgressCallback = Callable[[dict], None]

def fetch_preview(url: str) -> VideoPreview:
    _require_supported(url)
    options = {
        "allowed_extractors": ALLOWED_EXTRACTORS,
        "quiet": True,
        "no_warnings": True,
        "skip_download": True,
        "noplaylist": True,
    }

    with yt_dlp.YoutubeDL(options) as ydl:
        info = ydl.extract_info(url, download=False)

    return VideoPreview(
        title=info.get("title", "Unknown title"),
        thumbnail_url=_pick_thumbnail_url(info, target_width=200),
        duration_seconds=info.get("duration"),
    )


PLAYLIST_LIMIT = 500  # enough for real playlists; endless "mixes" stop here


def fetch_playlist(url: str, limit: int = PLAYLIST_LIMIT) -> Playlist:
    """List a playlist's videos without downloading anything.

    "Flat" extraction reads only the playlist page, so even a long playlist lists in seconds;
    each video's formats are looked up later, when it downloads.
    """
    _require_supported(url)
    options = {
        "allowed_extractors": ALLOWED_EXTRACTORS,
        "quiet": True,
        "no_warnings": True,
        "skip_download": True,
        "extract_flat": "in_playlist",
        "playlistend": limit,
    }

    with yt_dlp.YoutubeDL(options) as ydl:
        info = ydl.extract_info(url, download=False)

    return playlist_from_info(info)


# Titles YouTube gives videos that are listed but can't be watched.
_UNAVAILABLE_TITLES = {"[private video]", "[deleted video]", "[unavailable video]"}


def playlist_from_info(info: dict) -> Playlist:
    entries = []
    for entry in info.get("entries") or []:
        if not entry:
            continue
        title = entry.get("title") or ""
        url = entry.get("url") or entry.get("webpage_url")
        if not url and entry.get("id"):
            url = f"https://www.youtube.com/watch?v={entry['id']}"
        if not url or title.strip().lower() in _UNAVAILABLE_TITLES:
            continue
        duration = entry.get("duration")
        entries.append(PlaylistEntry(
            title=title or url,
            url=url,
            duration_seconds=int(duration) if duration else None,
            thumbnail_url=_pick_thumbnail_url(entry, target_width=320),
        ))

    total = info.get("playlist_count")
    return Playlist(
        title=info.get("title") or "Playlist",
        entries=entries,
        total_count=total if isinstance(total, int) and total > len(entries) else None,
    )


def _pick_thumbnail_url(info: dict, target_width: int) -> str | None:
    thumbnails = info.get("thumbnails") or []
    sized = [t for t in thumbnails if t.get("width")]

    if not sized:
        return info.get("thumbnail")

    sized.sort(key=lambda t: t["width"])

    for thumb in sized:
        if thumb["width"] >= target_width:
            return thumb["url"]

    return sized[-1]["url"]

def run_download(
    job: DownloadJob,
    on_progress: Optional[ProgressCallback] = None,
    cancel_event: Optional[threading.Event] = None,
) -> str:
    """Download `job` and return the saved file's path.

    Setting `cancel_event` stops the download at its next progress update and raises
    DownloadCancelledError; the half-downloaded files are deleted.
    """
    _require_supported(job.url)
    partial_files: set[str] = set()
    started_at = time.time()

    def check_cancel(progress: dict) -> None:
        for key in ("tmpfilename", "filename"):
            if progress.get(key):
                partial_files.add(progress[key])
        if cancel_event is not None and cancel_event.is_set():
            raise yt_dlp.utils.DownloadCancelled("Cancelled")

    def progress_hook(progress: dict) -> None:
        check_cancel(progress)
        if on_progress is not None:
            on_progress(progress)

    ydl_opts = _build_ydl_options(job, progress_hook)
    ydl_opts["postprocessor_hooks"] = [check_cancel]
    if ydl_opts.get("ffmpeg_location"):
        # Some of yt-dlp's checks (e.g. for trimming) ignore the ffmpeg_location option and read
        # this instead, as its command-line tool sets both. It only applies to the current thread.
        FFmpegPostProcessor._ffmpeg_location.set(ydl_opts["ffmpeg_location"])

    try:
        with yt_dlp.YoutubeDL(ydl_opts) as ydl:
            info = ydl.extract_info(job.url, download=True)
            filename = ydl.prepare_filename(info)
    except Exception:
        if cancel_event is not None and cancel_event.is_set():
            _delete_partial_files(partial_files, started_at)
            raise DownloadCancelledError() from None
        raise

    if job.media_format == MediaFormat.MP3:
        filename = os.path.splitext(filename)[0] + ".mp3"

    return filename


def _delete_partial_files(paths: set[str], started_at: float) -> None:
    """Delete what a cancelled download left behind. Only files written since it started are
    touched, so a file that was already there under the same name is never removed."""
    for path in paths:
        for candidate in (path, path + ".part", path + ".ytdl"):
            try:
                if os.path.getmtime(candidate) >= started_at:
                    os.remove(candidate)
            except OSError:
                pass


def describe_progress(progress: dict) -> str:
    """"12.4 MB/s · 0:42 left" from a yt-dlp progress update, leaving out what isn't known."""
    parts = []
    speed = progress.get("speed")
    if speed:
        parts.append(f"{_human_size(speed)}/s")
    eta = progress.get("eta")
    if eta is not None:
        eta = int(eta)
        h, remainder = divmod(eta, 3600)
        m, s = divmod(remainder, 60)
        parts.append(f"{h}:{m:02d}:{s:02d} left" if h else f"{m}:{s:02d} left")
    return " · ".join(parts)


def _human_size(num_bytes: float) -> str:
    for unit in ("B", "KB", "MB", "GB"):
        if num_bytes < 1000 or unit == "GB":
            return f"{num_bytes:.0f} {unit}" if unit in ("B", "KB") else f"{num_bytes:.1f} {unit}"
        num_bytes /= 1000
    return f"{num_bytes:.1f} GB"


def _build_ydl_options(job: DownloadJob, on_progress: Optional[ProgressCallback]) -> dict:
    options = {
        "allowed_extractors": ALLOWED_EXTRACTORS,
        "outtmpl": build_outtmpl(job.output_dir, job.filename_template),
        "noplaylist": True,
        "quiet": True,
        "no_warnings": True,
        "noprogress": True,
    }

    if on_progress is not None:
        options["progress_hooks"] = [on_progress]

    if job.media_format == MediaFormat.MP3:
        options["format"] = "bestaudio/best"
        options["postprocessors"] = [{
            "key": "FFmpegExtractAudio",
            "preferredcodec": "mp3",
            "preferredquality": "192",
        }]
    else:
        options["format"] = _video_format_string(job)
        options["merge_output_format"] = "mp4"

    if job.is_trimmed:
        options["download_ranges"] = yt_dlp.utils.download_range_func(
            None, [(job.start_seconds, job.end_seconds)]
        )
        options["force_keyframes_at_cuts"] = True

    if job.subtitles:
        options.update(_subtitle_options())
        # Sites that only offer .vtt get converted, so every subtitle file is an .srt.
        options.setdefault("postprocessors", []).append(
            {"key": "FFmpegSubtitlesConvertor", "format": "srt", "when": "before_dl"}
        )

    ffmpeg_path = _ffmpeg_path()
    if ffmpeg_path is not None:
        options["ffmpeg_location"] = ffmpeg_path

    return options


def subtitle_languages() -> list[str]:
    """English plus the computer's own language, as yt-dlp patterns. "en" covers "en-US" and "en-GB"."""
    languages = ["en"]
    system_language = (locale.getlocale()[0] or "").split("_")[0].lower()
    if len(system_language) in (2, 3) and system_language.isalpha() and system_language not in languages:
        languages.append(system_language)
    return [f"{lang}(-[A-Z]{{2}})?" for lang in languages]


def _subtitle_options() -> dict:
    """Save subtitles as .srt files next to the video. Uploaded subtitles are preferred; YouTube's
    automatic captions fill in for languages without them."""
    return {
        "writesubtitles": True,
        "writeautomaticsub": True,
        "subtitleslangs": subtitle_languages(),
        "subtitlesformat": "srt/vtt/best",
    }


def _ffmpeg_path() -> Optional[str]:
    """The ffmpeg for yt-dlp to use.

    The imageio-ffmpeg package ships a ready-made ffmpeg for Windows and both kinds of Mac, and the
    app builds bundle it, so people don't have to install ffmpeg themselves. Without it, fall back
    to an installed ffmpeg. On macOS an app opened from Finder gets a bare PATH without Homebrew's
    folders, so look there too.
    """
    try:
        import imageio_ffmpeg
        bundled = imageio_ffmpeg.get_ffmpeg_exe()
        if bundled and os.path.isfile(bundled):
            return bundled
    except Exception:
        pass

    if platform.system() == "Darwin" and not shutil.which("ffmpeg"):
        for candidate in ("/opt/homebrew/bin/ffmpeg", "/usr/local/bin/ffmpeg"):
            if os.path.isfile(candidate):
                return candidate
    return None


def _video_format_string(job: DownloadJob) -> str:
    height_map = {"1080p": 1080, "720p": 720, "480p": 480}
    height = height_map.get(job.quality.value)
    height_filter = f"[height<={height}]" if height is not None else ""

    # Different sites label H.264/AAC differently (YouTube: avc1/mp4a, TikTok/Instagram: h264/aac),
    # so match both rather than assuming YouTube's naming everywhere.
    vcodec_filter = "[vcodec~='^(avc1|h264)']"
    acodec_filter = "[acodec~='^(mp4a|aac)']"

    return (
        f"bestvideo{vcodec_filter}{height_filter}+bestaudio{acodec_filter}"
        f"/best{vcodec_filter}{height_filter}"
        f"/bestvideo{height_filter}+bestaudio"
        f"/best{height_filter}"
    )

def open_file(path: str) -> None:
    """Open a file in its usual app (a text editor for .txt)."""
    system = platform.system()
    if system == "Darwin":
        subprocess.run(["open", "--", path])
    elif system == "Windows":
        os.startfile(path)
    else:
        subprocess.run(["xdg-open", path])


def reveal_in_file_manager(path: str) -> None:
    system = platform.system()

    if system == "Darwin":
        subprocess.run(["open", "-R", path])
    elif system == "Windows":
        subprocess.run(["explorer", "/select,", path])
    elif system == "Linux":
        subprocess.run(["xdg-open", os.path.dirname(path)])