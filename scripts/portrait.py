"""The ASCII portrait on the profile card, drawn from assets/avatar.jpg in the avatar's own colours.

Bright pixels get dense characters, so it reads as a positive image on a dark screen; both cards
show it on one.
"""
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
SRC = ROOT / "assets" / "avatar.jpg"

RAMP = " `.:~;=+?|)]oX#%&@"
CELL_ASPECT = 0.52  # a monospace cell is about twice as tall as it is wide
GAMMA = 1.4


def portrait(cols: int) -> list[list[tuple[str, str]]]:
    """Rows of (character, colour) cells."""
    from PIL import Image, ImageEnhance, ImageOps

    rgb = Image.open(SRC).convert("RGB")
    w, h = rgb.size
    size = (cols, max(1, round(cols * h / w * CELL_ASPECT)))
    grey = ImageOps.autocontrast(rgb.convert("L"), cutoff=1).resize(size, Image.LANCZOS)
    colour = ImageEnhance.Brightness(rgb).enhance(1.3).resize(size, Image.LANCZOS)
    n = len(RAMP) - 1
    rows = []
    for y in range(size[1]):
        row = []
        for x in range(size[0]):
            v = grey.getpixel((x, y)) / 255
            level = min(n, round(v ** GAMMA * n))
            r, g, b = (c // 16 * 16 for c in colour.getpixel((x, y)))  # fewer distinct colours, smaller SVG
            row.append((RAMP[level], f"#{r:02x}{g:02x}{b:02x}"))
        rows.append(row)
    return rows
