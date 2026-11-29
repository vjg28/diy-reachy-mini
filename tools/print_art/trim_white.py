"""Crop the white margin off rendered pictures, keeping a small border: python tools/print_art/trim_white.py media/assembly/*.jpg

Run it after render_steps.mjs. Needs Pillow (uv run --no-project --with pillow python ...)."""
import sys

from PIL import Image, ImageChops

PAD = 24
for path in sys.argv[1:]:
    im = Image.open(path).convert("RGB")
    box = ImageChops.difference(im, Image.new("RGB", im.size, "white")).point(lambda v: 255 if v > 12 else 0).getbbox()
    if not box:
        continue
    x0, y0, x1, y1 = box
    im.crop((max(0, x0 - PAD), max(0, y0 - PAD), min(im.width, x1 + PAD), min(im.height, y1 + PAD))).save(path, quality=85)
    print(path, im.size, "->", (x1 - x0 + 2 * PAD, y1 - y0 + 2 * PAD))
