import hashlib
import io
from pathlib import Path

from PIL import Image, ImageDraw, ImageOps

import getclip.core.settings as settings
from getclip.core.net import urlopen

# Small copies kept for the Queue and History lists, so they don't need the internet to show.
CACHE_SIZE = (160, 90)
MAX_CACHED = 400


MAX_THUMBNAIL_BYTES = 10 * 1024 * 1024


def load_thumbnail(url: str, size: tuple[int, int]) -> Image.Image:
    """Download a thumbnail and crop it to fill `size`, so tall TikTok frames match wide YouTube ones."""
    # The link comes from the video site's data, so only fetch web addresses (not local files)
    # and don't read more than a thumbnail could reasonably be.
    if not url.lower().startswith(("https://", "http://")):
        raise ValueError("Thumbnails are only loaded from the web")
    with urlopen(url) as response:
        raw_bytes = response.read(MAX_THUMBNAIL_BYTES + 1)
    if len(raw_bytes) > MAX_THUMBNAIL_BYTES:
        raise ValueError("Thumbnail too large")

    image = Image.open(io.BytesIO(raw_bytes)).convert("RGB")
    return ImageOps.fit(image, size)


def _cache_dir() -> Path:
    return settings.SETTINGS_DIR / "thumbnails"


def cache_path(video_url: str) -> Path:
    return _cache_dir() / (hashlib.sha1(video_url.strip().encode()).hexdigest() + ".jpg")


def save_cached(video_url: str, image: Image.Image) -> None:
    """Keep a small copy of a video's thumbnail. The oldest copies are removed past MAX_CACHED."""
    folder = _cache_dir()
    folder.mkdir(parents=True, exist_ok=True)
    ImageOps.fit(image.convert("RGB"), CACHE_SIZE).save(cache_path(video_url), quality=85)
    files = sorted(folder.glob("*.jpg"), key=lambda p: p.stat().st_mtime)
    for old in files[:-MAX_CACHED]:
        old.unlink(missing_ok=True)


def load_cached(video_url: str) -> Image.Image | None:
    path = cache_path(video_url)
    try:
        return Image.open(path).convert("RGB") if path.exists() else None
    except OSError:
        return None


def rounded(image: Image.Image, size: tuple[int, int], radius: int) -> Image.Image:
    """`image` scaled to `size` with rounded corners, for showing in a list row."""
    image = ImageOps.fit(image.convert("RGB"), size).convert("RGBA")
    mask = Image.new("L", size, 0)
    ImageDraw.Draw(mask).rounded_rectangle((0, 0, size[0] - 1, size[1] - 1), radius, fill=255)
    image.putalpha(mask)
    return image


def placeholder(size: tuple[int, int], radius: int) -> Image.Image:
    """A see-through grey tile for videos without a thumbnail; works on light and dark backgrounds."""
    image = Image.new("RGBA", size, (0, 0, 0, 0))
    ImageDraw.Draw(image).rounded_rectangle((0, 0, size[0] - 1, size[1] - 1), radius, fill=(128, 128, 140, 70))
    return image
