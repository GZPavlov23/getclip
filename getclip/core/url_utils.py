from enum import Enum
from urllib.parse import parse_qs, urlparse


class SourceType(Enum):
    YOUTUBE = "youtube"
    TWITCH_CLIP = "twitch_clip"
    TWITCH_VOD = "twitch_vod"
    TWITCH_LIVE = "twitch_live"
    TIKTOK = "tiktok"
    INSTAGRAM = "instagram"
    UNKNOWN = "unknown"


# The only sites GetClip downloads from. Matching is on the link's host name, so a link to
# another site can't get through by mentioning "youtube.com" somewhere in its path or query.
YOUTUBE_HOSTS = ("youtube.com", "youtu.be", "youtube-nocookie.com")
TWITCH_HOSTS = ("twitch.tv",)
TIKTOK_HOSTS = ("tiktok.com",)
INSTAGRAM_HOSTS = ("instagram.com",)

SUPPORTED_SITES_MESSAGE = "GetClip only works with YouTube, TikTok, Instagram and Twitch links."


def _host_of(url: str) -> str:
    if "://" not in url:
        url = "https://" + url  # people often paste "youtu.be/abc" without the scheme
    try:
        return (urlparse(url).hostname or "").lower()
    except ValueError:
        return ""


def _host_matches(host: str, domains: tuple[str, ...]) -> bool:
    return any(host == d or host.endswith("." + d) for d in domains)


def detect_source_type(url: str) -> SourceType:
    url = url.strip()
    if not url:
        return SourceType.UNKNOWN

    host = _host_of(url)
    path = urlparse(url if "://" in url else "https://" + url).path.lower()

    if _host_matches(host, YOUTUBE_HOSTS):
        return SourceType.YOUTUBE

    if _host_matches(host, TWITCH_HOSTS):
        if host == "clips.twitch.tv" or "/clip/" in path:
            return SourceType.TWITCH_CLIP
        if "/videos/" in path:
            return SourceType.TWITCH_VOD
        return SourceType.TWITCH_LIVE

    if _host_matches(host, TIKTOK_HOSTS):
        return SourceType.TIKTOK

    if _host_matches(host, INSTAGRAM_HOSTS):
        return SourceType.INSTAGRAM

    return SourceType.UNKNOWN


def is_supported_url(url: str) -> bool:
    return detect_source_type(url) != SourceType.UNKNOWN


def is_playlist_url(url: str) -> bool:
    """A YouTube playlist page (youtube.com/playlist?list=...). A video link that also has a
    list= in it still means that one video, which is what people expect when they copy it."""
    url = url.strip()
    if not _host_matches(_host_of(url), YOUTUBE_HOSTS):
        return False
    parsed = urlparse(url if "://" in url else "https://" + url)
    return parsed.path.rstrip("/").lower() == "/playlist" and bool(parse_qs(parsed.query).get("list"))


SOURCE_HINTS = {
    SourceType.YOUTUBE: "YouTube video detected.",
    SourceType.TWITCH_CLIP: "Twitch clip detected — usually short, trimming optional.",
    SourceType.TWITCH_VOD: "Twitch VOD detected — trimming recommended for long streams.",
    SourceType.TWITCH_LIVE: "Twitch channel link detected — make sure this points to a specific VOD or clip, not a live channel.",
    SourceType.TIKTOK: "TikTok video detected.",
    SourceType.INSTAGRAM: "Instagram post detected — private accounts and some Reels may not be downloadable.",
    SourceType.UNKNOWN: "",
}