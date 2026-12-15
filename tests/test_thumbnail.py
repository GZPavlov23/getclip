from PIL import Image

import getclip.core.settings as settings
from getclip.ui import thumbnail


def test_cached_thumbnail_round_trip(tmp_path, monkeypatch):
    monkeypatch.setattr(settings, "SETTINGS_DIR", tmp_path)
    assert thumbnail.load_cached("https://youtu.be/a") is None
    thumbnail.save_cached("https://youtu.be/a", Image.new("RGB", (640, 360), (200, 10, 10)))
    cached = thumbnail.load_cached(" https://youtu.be/a ")   # same video, stray spaces
    assert cached.size == thumbnail.CACHE_SIZE


def test_cache_keeps_only_the_newest(tmp_path, monkeypatch):
    monkeypatch.setattr(settings, "SETTINGS_DIR", tmp_path)
    monkeypatch.setattr(thumbnail, "MAX_CACHED", 3)
    for n in range(5):
        thumbnail.save_cached(f"https://youtu.be/{n}", Image.new("RGB", (16, 9)))
    assert len(list((tmp_path / "thumbnails").glob("*.jpg"))) == 3


def test_rounded_and_placeholder_have_the_requested_size():
    assert thumbnail.rounded(Image.new("RGB", (300, 500)), (80, 45), 6).size == (80, 45)
    assert thumbnail.placeholder((80, 45), 6).size == (80, 45)


def test_thumbnails_are_only_loaded_from_the_web(tmp_path):
    import pytest
    from getclip.ui.thumbnail import load_thumbnail
    local = tmp_path / "secret.png"
    local.write_bytes(b"not for the app")
    for url in (local.as_uri(), "ftp://example.com/a.jpg", "data:image/png;base64,AAAA"):
        with pytest.raises(ValueError):
            load_thumbnail(url, (80, 45))
