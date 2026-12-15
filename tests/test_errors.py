import pytest

from getclip.core.errors import friendly_error


@pytest.mark.parametrize("raw, expected_start", [
    ("ERROR: [youtube] abc: Private video. Sign in if you've been granted access", "This video is private."),
    ("ERROR: [youtube] abc: Sign in to confirm your age.", "This video is age-restricted"),
    ("ERROR: [youtube] abc: Sign in to confirm you’re not a bot.", "YouTube wants to check"),
    ("ERROR: [youtube] abc: Video unavailable", "This video doesn't exist"),
    ("ERROR: [Instagram] xyz: Requested content is not available, rate-limit reached or login required",
     "This video needs you to be logged in"),
    ("ERROR: [twitch:stream] chan: somechannel is currently live", "Live streams can't be downloaded"),
    ("ERROR: Unable to download webpage: <urlopen error [Errno 8] nodename nor servname provided>",
     "Couldn't reach the site"),
    ("ERROR: Requested format is not available. Use --list-formats", "This video isn't available in the chosen"),
    ("ERROR: Postprocessing: ffprobe and ffmpeg not found.", "ffmpeg is missing"),
    ("[Errno 28] No space left on device", "There's no space left"),
    ("ERROR: Unsupported URL: https://example.com", "This link doesn't point"),
])
def test_known_errors_get_plain_messages(raw, expected_start):
    assert friendly_error(raw).startswith(expected_start)


def test_unknown_error_keeps_yt_dlps_words_without_the_prefix():
    raw = "ERROR: [youtube] dQw4w9WgXcQ: Something odd happened\nTraceback..."
    assert friendly_error(raw) == "Something odd happened"


def test_empty_error_has_a_fallback():
    assert friendly_error("") == "Something went wrong with this download."
