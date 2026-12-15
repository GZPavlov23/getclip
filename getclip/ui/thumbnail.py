import io
import urllib.request

from PIL import Image, ImageOps


def load_thumbnail(url: str, size: tuple[int, int]) -> Image.Image:
    """Download a thumbnail and crop it to fill `size`, so tall TikTok frames match wide YouTube ones."""
    with urllib.request.urlopen(url, timeout=10) as response:
        raw_bytes = response.read()

    image = Image.open(io.BytesIO(raw_bytes)).convert("RGB")
    return ImageOps.fit(image, size)
