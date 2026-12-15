import re

# (pattern found in yt-dlp's error text, message shown to the user). First match wins, so
# more specific patterns come before general ones.
_FRIENDLY_ERRORS = [
    (r"confirm (you.re|you are) not a bot",
     "YouTube wants to check you're not a bot. Wait a while and try again."),
    (r"confirm your age|age.restricted|inappropriate for some users",
     "This video is age-restricted, so it can't be downloaded without logging in."),
    (r"private video|this account is private|private account",
     "This video is private."),
    (r"login required|log in|sign in|requested content is not available|rate.limit",
     "This video needs you to be logged in, or the site is limiting downloads. Try again later."),
    (r"members.only|join this channel",
     "This video is only for the channel's members."),
    (r"not available in your country|geo.?restrict|blocked it in your country",
     "This video isn't available in your country."),
    (r"live event will begin|premieres in|is_upcoming",
     "This video hasn't started yet."),
    (r"is currently live|is live|live stream",
     "Live streams can't be downloaded. Wait until the broadcast ends and download the recording."),
    (r"requested format is not available|no video formats found",
     "This video isn't available in the chosen quality. Try \"Best\"."),
    (r"video unavailable|has been removed|no longer available|does not exist|http error 404",
     "This video doesn't exist any more, or the link is wrong."),
    (r"no suitable extractor|unsupported url",
     "This link doesn't point to a video GetClip can download."),
    (r"ffmpeg.*not found|ffprobe.*not found|ffmpeg is not installed",
     "ffmpeg is missing, so the video and audio couldn't be combined."),
    (r"no space left on device|disk full",
     "There's no space left on the drive you're saving to."),
    (r"permission denied|errno 13|read-only file system",
     "GetClip isn't allowed to save in that folder. Choose another one."),
    (r"unable to download webpage|getaddrinfo|name or service not known|nodename nor servname|"
     r"network is unreachable|timed out|connection (reset|refused|aborted)|urlopen error",
     "Couldn't reach the site. Check your internet connection and try again."),
    (r"http error 403|forbidden",
     "The site refused the download. Try again in a few minutes."),
    (r"http error 429|too many requests",
     "The site is limiting downloads. Wait a few minutes and try again."),
]


def friendly_error(message: str) -> str:
    """Turn a yt-dlp error into a sentence a person can act on."""
    text = (message or "").strip()
    lowered = text.lower()
    for pattern, friendly in _FRIENDLY_ERRORS:
        if re.search(pattern, lowered):
            return friendly

    # Unknown error: show yt-dlp's own words, minus "ERROR: [youtube] abc123: " and ANSI colours.
    first_line = re.sub(r"\x1b\[[0-9;]*m", "", text).splitlines()[0] if text else ""
    first_line = re.sub(r"^ERROR:\s*", "", first_line)
    first_line = re.sub(r"^\[[^\]]+\]\s*[^:\s]+:\s*", "", first_line)
    return first_line or "Something went wrong with this download."
