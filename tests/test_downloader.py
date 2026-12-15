import pytest
import yt_dlp

from getclip.core.models import DownloadJob
from getclip.services.downloader import (
    ALLOWED_EXTRACTORS, UnsupportedSiteError, _build_ydl_options, build_outtmpl, fetch_preview,
    _pick_thumbnail_url, run_download,
)


def test_build_outtmpl_default_template():
    result = build_outtmpl("/downloads", "{title}")
    assert result == "/downloads/%(title)s.%(ext)s"


def test_build_outtmpl_with_date_and_channel():
    result = build_outtmpl("/downloads", "{date}_{channel}_{title}")
    assert result == "/downloads/%(upload_date)s_%(uploader)s_%(title)s.%(ext)s"


def test_build_outtmpl_falls_back_to_title_when_empty():
    result = build_outtmpl("/downloads", "   ")
    assert result == "/downloads/%(title)s.%(ext)s"


def test_pick_thumbnail_picks_closest_above_target():
    info = {"thumbnails": [
        {"width": 120, "url": "small"},
        {"width": 320, "url": "medium"},
        {"width": 1280, "url": "large"},
    ]}
    assert _pick_thumbnail_url(info, target_width=200) == "medium"


def test_pick_thumbnail_falls_back_to_largest_if_none_big_enough():
    info = {"thumbnails": [
        {"width": 120, "url": "small"},
        {"width": 160, "url": "medium"},
    ]}
    assert _pick_thumbnail_url(info, target_width=999) == "medium"


def test_pick_thumbnail_falls_back_to_plain_thumbnail_key():
    info = {"thumbnail": "fallback_url"}
    assert _pick_thumbnail_url(info, target_width=200) == "fallback_url"

def test_other_sites_are_refused_before_anything_is_downloaded(tmp_path):
    with pytest.raises(UnsupportedSiteError):
        fetch_preview("https://example.com/watch?ref=youtube.com")
    with pytest.raises(UnsupportedSiteError):
        run_download(DownloadJob(url="https://example.com/video", output_dir=str(tmp_path)))


def test_yt_dlp_only_loads_the_four_supported_sites():
    with yt_dlp.YoutubeDL({"allowed_extractors": ALLOWED_EXTRACTORS, "quiet": True}) as ydl:
        names = {name.lower() for name in ydl._ies}
    assert names, "no extractors loaded"
    assert all(name.startswith(("youtube", "twitch", "tiktok", "instagram")) for name in names)
    assert {"youtube", "twitchvod", "twitchclips", "tiktok", "tiktokvm", "instagram"} <= names


def test_download_options_restrict_extractors(tmp_path):
    options = _build_ydl_options(DownloadJob(url="https://youtu.be/abc", output_dir=str(tmp_path)), None)
    assert options["allowed_extractors"] == ALLOWED_EXTRACTORS
