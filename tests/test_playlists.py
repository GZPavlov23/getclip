from getclip.core.url_utils import is_playlist_url
from getclip.services.downloader import playlist_from_info


def test_playlist_links():
    assert is_playlist_url("https://www.youtube.com/playlist?list=PL123")
    assert is_playlist_url("youtube.com/playlist?list=PL123")
    assert is_playlist_url("https://m.youtube.com/playlist/?list=PL123&si=abc")


def test_links_that_are_not_playlists():
    # A video inside a playlist still means that one video.
    assert not is_playlist_url("https://www.youtube.com/watch?v=abc&list=PL123")
    assert not is_playlist_url("https://www.youtube.com/playlist")
    assert not is_playlist_url("https://example.com/playlist?list=PL123")
    assert not is_playlist_url("https://www.tiktok.com/@someone")
    assert not is_playlist_url("")


def test_playlist_from_flat_info_skips_unavailable_videos():
    info = {
        "title": "Open movies",
        "playlist_count": 40,
        "entries": [
            {"title": "Sintel", "url": "https://www.youtube.com/watch?v=a", "duration": 888.0,
             "thumbnails": [{"url": "small.jpg", "width": 168}, {"url": "big.jpg", "width": 336}]},
            {"title": "[Private video]", "url": "https://www.youtube.com/watch?v=b"},
            {"title": "[Deleted video]", "url": "https://www.youtube.com/watch?v=c"},
            None,
            {"title": "Spring", "id": "d"},
        ],
    }
    playlist = playlist_from_info(info)

    assert playlist.title == "Open movies"
    assert [e.title for e in playlist.entries] == ["Sintel", "Spring"]
    assert playlist.entries[0].duration_seconds == 888
    assert playlist.entries[0].thumbnail_url == "big.jpg"
    assert playlist.entries[1].url == "https://www.youtube.com/watch?v=d"
    assert playlist.total_count == 40
    assert playlist.total_seconds == 888


def test_total_count_is_only_set_when_the_list_was_cut_short():
    info = {"title": "Short", "playlist_count": 1, "entries": [{"title": "A", "url": "https://youtu.be/a"}]}
    assert playlist_from_info(info).total_count is None
