"""Draw GetClip's icon and write every file the app and its builds use.

    python scripts/make_icon.py

Writes assets/icon.png (window icon and macOS source), assets/icon.icns (macOS; needs macOS's
iconutil, skipped elsewhere) and assets/icon.ico (Windows). The icon is a clapperboard with a
download arrow on a blue tile. It's drawn in code so it can be changed and regenerated.
"""
import shutil
import subprocess
import tempfile
from pathlib import Path

from PIL import Image, ImageDraw, ImageFilter

ASSETS = Path(__file__).resolve().parent.parent / "assets"
S = 2048                      # drawn at 2048px, then scaled down for smooth edges
WHITE = (255, 255, 255, 255)
STRIPE = (30, 58, 160, 255)
ARROW = (37, 99, 235, 255)
TILE_TOP, TILE_BOTTOM = (96, 150, 255), (29, 60, 170)


def _gradient(size, top, bottom):
    w, h = size
    column = Image.new("RGB", (1, h))
    for y in range(h):
        t = y / (h - 1)
        column.putpixel((0, y), tuple(round(a + (b - a) * t) for a, b in zip(top, bottom)))
    return column.resize((w, h))


def _striped_bar(w, h, radius, offset=0):
    """A white rounded bar with dark diagonal stripes, like the top of a clapperboard."""
    mask = Image.new("L", (w, h), 0)
    ImageDraw.Draw(mask).rounded_rectangle((0, 0, w - 1, h - 1), radius, fill=255)
    stripes = Image.new("RGBA", (w, h), WHITE)
    draw = ImageDraw.Draw(stripes)
    step, width, slant = 230, 110, 90
    for x in range(-step + offset, w + step, step):
        draw.polygon([(x + slant, 0), (x + slant + width, 0), (x + width, h), (x, h)], fill=STRIPE)
    bar = Image.new("RGBA", (w, h), (0, 0, 0, 0))
    bar.paste(stripes, (0, 0), mask)
    return bar


def draw_icon(margin: int, radius: int, shadow: bool) -> Image.Image:
    """The icon at 2048px. `margin` is the empty border around the tile, in 2048px units."""
    img = Image.new("RGBA", (S, S), (0, 0, 0, 0))
    tile = (margin, margin, S - margin, S - margin)

    if shadow:
        layer = Image.new("RGBA", (S, S), (0, 0, 0, 0))
        ImageDraw.Draw(layer).rounded_rectangle(
            (margin, margin + 24, S - margin, S - margin + 24), radius, fill=(0, 0, 0, 100),
        )
        img.alpha_composite(layer.filter(ImageFilter.GaussianBlur(28)))

    tile_mask = Image.new("L", (S, S), 0)
    ImageDraw.Draw(tile_mask).rounded_rectangle(tile, radius, fill=255)
    img.paste(_gradient((S, S), TILE_TOP, TILE_BOTTOM).convert("RGBA"), (0, 0), tile_mask)

    # Everything below is laid out for the macOS margin (200) and scaled to fit other margins.
    art = Image.new("RGBA", (S, S), (0, 0, 0, 0))
    draw = ImageDraw.Draw(art)

    # board: striped band on top, white panel with the arrow below
    bx0, bx1 = 540, 1508
    band_top, band_bottom, by1 = 960, 1110, 1600
    board_mask = Image.new("L", (S, S), 0)
    ImageDraw.Draw(board_mask).rounded_rectangle((bx0, band_top, bx1, by1), 80, fill=255)
    board = Image.new("RGBA", (S, S), WHITE)
    board.alpha_composite(_striped_bar(bx1 - bx0, band_bottom - band_top, 0, offset=60), (bx0, band_top))
    ImageDraw.Draw(board).rectangle((bx0, band_bottom, bx1, band_bottom + 22), fill=WHITE)
    art.paste(board, (0, 0), board_mask)

    # clapper arm, hinged at the board's top-left corner and tilted open
    arm_w, arm_h, pad, gap = bx1 - bx0, 150, 400, 34
    holder = Image.new("RGBA", (arm_w + 2 * pad, arm_h + 2 * pad), (0, 0, 0, 0))
    holder.alpha_composite(_striped_bar(arm_w, arm_h, 40, offset=150), (pad, pad))
    holder = holder.rotate(13, resample=Image.BICUBIC, center=(pad, pad + arm_h))
    art.alpha_composite(holder, (bx0 - pad, band_top - gap - arm_h - pad))

    # download arrow
    cx = (bx0 + bx1) // 2
    stem_top, head_top, tip, bar_y = 1160, 1300, 1475, 1505
    draw.rounded_rectangle((cx - 55, stem_top, cx + 55, head_top + 40), 55, fill=ARROW)
    draw.polygon([(cx - 185, head_top), (cx + 185, head_top), (cx, tip)], fill=ARROW)
    draw.rounded_rectangle((cx - 200, bar_y, cx + 200, bar_y + 48), 24, fill=ARROW)

    if margin != 200:
        scale = (S - 2 * margin) / (S - 400)
        size = round(S * scale)
        art = art.resize((size, size), Image.LANCZOS)
        offset = (S - size) // 2
        placed = Image.new("RGBA", (S, S), (0, 0, 0, 0))
        placed.alpha_composite(art, (offset, offset))
        art = placed
    img.alpha_composite(art)
    return img


def main() -> None:
    # macOS: Apple's grid puts the tile at 824/1024 of the canvas with a soft shadow.
    mac = draw_icon(margin=200, radius=370, shadow=True)
    mac.resize((1024, 1024), Image.LANCZOS).save(ASSETS / "icon.png")

    # Windows draws icons edge to edge, so the tile fills the canvas there.
    windows = draw_icon(margin=40, radius=330, shadow=False)
    windows.resize((256, 256), Image.LANCZOS).save(
        ASSETS / "icon.ico", sizes=[(16, 16), (24, 24), (32, 32), (48, 48), (64, 64), (128, 128), (256, 256)],
    )

    if shutil.which("iconutil"):
        with tempfile.TemporaryDirectory() as tmp:
            iconset = Path(tmp) / "icon.iconset"
            iconset.mkdir()
            for size in (16, 32, 128, 256, 512):
                for factor, suffix in ((1, ""), (2, "@2x")):
                    px = size * factor
                    mac.resize((px, px), Image.LANCZOS).save(iconset / f"icon_{size}x{size}{suffix}.png")
            subprocess.run(["iconutil", "-c", "icns", str(iconset), "-o", str(ASSETS / "icon.icns")], check=True)
    else:
        print("iconutil not found (it's macOS-only), so assets/icon.icns was not updated.")

    print("Wrote", ", ".join(p.name for p in (ASSETS / "icon.png", ASSETS / "icon.ico", ASSETS / "icon.icns")))


if __name__ == "__main__":
    main()
