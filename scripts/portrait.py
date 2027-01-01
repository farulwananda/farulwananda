"""The avatar in letters, from assets/avatar.jpg: the brighter a spot, the denser its letter."""
from pathlib import Path

SRC = Path(__file__).resolve().parent.parent / "assets" / "avatar.jpg"
RAMP = " :-=+*?oX#%&@"
ASPECT = 0.52  # a letter is about twice as tall as it is wide
GAMMA = 0.8


def portrait(cols: int) -> list[list[tuple[str, str]]]:
    """Rows of letters with their colours."""
    from PIL import Image, ImageEnhance, ImageFilter, ImageOps

    picture = Image.open(SRC).convert("RGB")
    size = (cols, round(cols * ASPECT))
    # The lines of the drawing are thin: without more contrast around them they are lost in the letters.
    lines = ImageOps.autocontrast(picture.convert("L"), cutoff=1).filter(ImageFilter.UnsharpMask(6, 160, 2))
    grey = lines.resize(size, Image.LANCZOS)
    colour = ImageEnhance.Brightness(ImageEnhance.Color(picture).enhance(1.35)).enhance(1.12).resize(size, Image.LANCZOS)
    top = len(RAMP) - 1
    # Fewer colours make a smaller file.
    return [[(RAMP[round((grey.getpixel((x, y)) / 255) ** GAMMA * top)], "#%02x%02x%02x" % tuple(c // 16 * 16 for c in colour.getpixel((x, y))))
             for x in range(size[0])] for y in range(size[1])]
