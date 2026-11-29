"""Draw the app icon: the robot's white rounded head with two black eyes, a sage-green body and
two antennas with terracotta tips, on a soft cream tile. Every size is drawn at 4x and scaled
down, so small sizes stay crisp.

    uv run --no-project --with pillow python packaging/common/make_icon.py OUT_DIR

OUT_DIR/ gets Reachy.iconset/ (for `iconutil`), Reachy.icns, Reachy.ico and icon_1024.png.
"""

from __future__ import annotations

import sys
from pathlib import Path

from PIL import Image, ImageChops, ImageDraw, ImageFilter

CREAM = (246, 241, 232, 255)
CREAM_EDGE = (231, 222, 207, 255)
SAGE = (143, 168, 136, 255)
SAGE_DARK = (116, 142, 110, 255)
WHITE = (255, 255, 255, 255)
HEAD_SHADE = (226, 228, 230, 255)
BLACK = (24, 24, 26, 255)
GLINT = (255, 255, 255, 220)
TERRACOTTA = (204, 106, 76, 255)
STALK = (70, 70, 74, 255)


def draw(size: int) -> Image.Image:
    S = size * 4  # supersampled canvas
    u = S / 1024  # design units: 1024 per side
    im = Image.new("RGBA", (S, S), (0, 0, 0, 0))

    def box(x0, y0, x1, y1):
        return [x0 * u, y0 * u, x1 * u, y1 * u]

    # tile: macOS-style rounded square with ~10% margin, a soft shadow under it
    shadow = Image.new("RGBA", (S, S), (0, 0, 0, 0))
    ImageDraw.Draw(shadow).rounded_rectangle(box(100, 116, 924, 940), radius=185 * u, fill=(0, 0, 0, 70))
    im = Image.alpha_composite(im, shadow.filter(ImageFilter.GaussianBlur(14 * u)))
    d = ImageDraw.Draw(im)
    d.rounded_rectangle(box(100, 100, 924, 924), radius=185 * u, fill=CREAM_EDGE)
    d.rounded_rectangle(box(108, 106, 916, 914), radius=178 * u, fill=CREAM)

    # body: a sage dome sitting on the tile's bottom, clipped to the tile
    body = Image.new("RGBA", (S, S), (0, 0, 0, 0))
    bd = ImageDraw.Draw(body)
    bd.ellipse(box(232, 600, 792, 1060), fill=SAGE)
    bd.ellipse(box(232, 600, 792, 1060), outline=SAGE_DARK, width=int(10 * u))
    mask = Image.new("L", (S, S), 0)
    ImageDraw.Draw(mask).rounded_rectangle(box(108, 106, 916, 914), radius=178 * u, fill=255)
    im.paste(body, (0, 0), ImageChops.multiply(body.getchannel("A"), mask))
    d = ImageDraw.Draw(im)

    # antennas: thin stalks leaning out, terracotta balls on top
    for x0, x1 in ((392, 330), (632, 694)):
        d.line([x0 * u, 330 * u, x1 * u, 196 * u], fill=STALK, width=int(16 * u))
        r = 40
        d.ellipse(box(x1 - r, 196 - r, x1 + r, 196 + r), fill=TERRACOTTA)

    # head: wide white rounded shape with a light shade at the bottom edge
    d.rounded_rectangle(box(232, 316, 792, 664), radius=150 * u, fill=HEAD_SHADE)
    d.rounded_rectangle(box(232, 306, 792, 646), radius=150 * u, fill=WHITE)

    # eyes: two big black lenses with a glint
    for cx in (392, 632):
        cy, r = 478, 84
        d.ellipse(box(cx - r, cy - r, cx + r, cy + r), fill=BLACK)
        g = 24
        d.ellipse(box(cx - 30 - g, cy - 32 - g, cx - 30 + g, cy - 32 + g), fill=GLINT)
    return im.resize((size, size), Image.LANCZOS)


def main(out: Path) -> None:
    out.mkdir(parents=True, exist_ok=True)
    iconset = out / "Reachy.iconset"
    iconset.mkdir(exist_ok=True)
    cache: dict[int, Image.Image] = {}

    def get(n: int) -> Image.Image:
        if n not in cache:
            cache[n] = draw(n)
        return cache[n]

    for base in (16, 32, 128, 256, 512):
        get(base).save(iconset / f"icon_{base}x{base}.png")
        get(base * 2).save(iconset / f"icon_{base}x{base}@2x.png")
    get(1024).save(out / "icon_1024.png")
    get(1024).save(out / "Reachy.icns")  # Pillow writes every ICNS size from the largest
    ico_sizes = [16, 20, 24, 32, 40, 48, 64, 128, 256]
    get(256).save(out / "Reachy.ico", sizes=[(n, n) for n in ico_sizes],
                  append_images=[get(n) for n in ico_sizes if n != 256])


if __name__ == "__main__":
    if len(sys.argv) != 2:
        raise SystemExit(__doc__)
    main(Path(sys.argv[1]))
