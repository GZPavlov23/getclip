import pytest

from getclip.core.url_utils import detect_source_type, is_supported_url, SourceType, SOURCE_HINTS


def test_detects_youtube_watch_url():
    assert detect_source_type("https://www.youtube.com/watch?v=abc123") == SourceType.YOUTUBE


def test_detects_youtube_short_url():
    assert detect_source_type("https://youtu.be/abc123") == SourceType.YOUTUBE


def test_detects_twitch_clip():
    assert detect_source_type("https://clips.twitch.tv/SomeClipName") == SourceType.TWITCH_CLIP


def test_detects_twitch_vod():
    assert detect_source_type("https://www.twitch.tv/videos/123456789") == SourceType.TWITCH_VOD


def test_detects_twitch_channel_link_as_live():
    assert detect_source_type("https://www.twitch.tv/somechannel") == SourceType.TWITCH_LIVE


def test_detects_tiktok():
    assert detect_source_type("https://www.tiktok.com/@someuser/video/123456789") == SourceType.TIKTOK


def test_detects_instagram_reel():
    assert detect_source_type("https://www.instagram.com/reel/Chunk8-jurw/") == SourceType.INSTAGRAM


def test_detects_instagram_post():
    assert detect_source_type("https://www.instagram.com/p/BQ0eAlwhDrw/") == SourceType.INSTAGRAM


def test_unknown_url():
    assert detect_source_type("https://example.com/video") == SourceType.UNKNOWN


def test_empty_url():
    assert detect_source_type("") == SourceType.UNKNOWN


def test_every_source_type_has_a_hint():
    for source in SourceType:
        assert source in SOURCE_HINTS

def test_detects_twitch_clip_on_channel_page():
    assert detect_source_type("https://www.twitch.tv/somechannel/clip/FunnyClip") == SourceType.TWITCH_CLIP


def test_detects_link_without_scheme():
    assert detect_source_type("youtu.be/abc123") == SourceType.YOUTUBE


def test_detects_mobile_and_short_subdomains():
    assert detect_source_type("https://m.youtube.com/watch?v=abc") == SourceType.YOUTUBE
    assert detect_source_type("https://vm.tiktok.com/ZMabc/") == SourceType.TIKTOK



@pytest.mark.parametrize("url", [
    "https://example.com/watch?ref=youtube.com",      # supported name only in the query
    "https://example.com/youtube.com/video",           # ...or in the path
    "https://example.com/clip/123",                    # "/clip/" used to count as Twitch anywhere
    "https://youtube.com.example.com/video",           # supported name as a subdomain of another site
    "https://notyoutube.com/watch?v=abc",              # look-alike domain
    "https://www.youtube.com@example.com/video",       # user-info trick: the real host is example.com
])
def test_rejects_other_sites_that_mention_a_supported_one(url):
    assert detect_source_type(url) == SourceType.UNKNOWN
    assert not is_supported_url(url)
