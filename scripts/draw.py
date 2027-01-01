"""Draws cards in the style of the portfolio: panels with corners cut in steps, signs, and pixel pictures.

Text is drawn as shapes, because an SVG in a README cannot load a font, and the letters are half of
the look.
"""
from functools import cache
from pathlib import Path
from xml.sax.saxutils import escape

from fontTools.pens.boundsPen import BoundsPen
from fontTools.pens.recordingPen import DecomposingRecordingPen
from fontTools.pens.svgPathPen import SVGPathPen
from fontTools.pens.transformPen import TransformPen
from fontTools.ttLib import TTFont

FONTS = Path(__file__).resolve().parent / "fonts"
FILES = {
    "pixel": "geist-pixel-latin-400-normal.woff2",
    "text": "geist-latin-500-normal.woff2",
    "bold": "geist-latin-700-normal.woff2",
}


@cache
def font(name: str) -> tuple:
    file = TTFont(FONTS / FILES[name])
    return file.getGlyphSet(), file.getBestCmap(), file["hmtx"]


DOT = 38  # the grid of Geist Pixel


def runs(rows: dict[int, set[int]]) -> str:
    """Squares as one path: each row in as few pieces as it can."""
    d = ""
    for y, row in sorted(rows.items()):
        for x in sorted(row):
            if x - 1 not in row:
                end = x
                while end in row:
                    end += 1
                d += f"M{x} {y}h{end - x}v1h{x - end}z"
    return d


def outline(face: str, name: str) -> str:
    """A letter as a path, upside down as SVG has it. Each dot of a pixel letter is an outline of its
    own in the font, with round corners that nobody sees: here it is a square."""
    glyphs = font(face)[0]
    if face != "pixel":
        pen = SVGPathPen(glyphs, ntos=lambda value: f"{round(value)}")
        glyphs[name].draw(TransformPen(pen, (1, 0, 0, -1, 0, 0)))
        return pen.getCommands()
    record = DecomposingRecordingPen(glyphs)
    glyphs[name].draw(record)
    rows: dict[int, set[int]] = {}
    dot = BoundsPen(glyphs)
    for command, points in record.value:
        getattr(dot, command)(*points)
        if command == "closePath":
            left, low, right, high = (round(value / DOT) for value in dot.bounds)
            for y in range(-high, max(-low, -high + 1)):
                rows.setdefault(y, set()).update(range(left, max(right, left + 1)))
            dot = BoundsPen(glyphs)
    return runs(rows)


def width(text: str, size: float, face: str = "text") -> float:
    _, letters, widths = font(face)
    return sum(widths[letters[ord(char)]][0] for char in text) * size / 1000


def cut(x: float, y: float, w: float, h: float, step: float) -> str:
    """A box whose corners are cut in two steps, as a path."""
    s, d = step, step * 2
    return (f"M{x} {y + d}h{s}v{-s}h{s}v{-s}H{x + w - d}v{s}h{s}v{s}h{s}V{y + h - d}h{-s}v{s}h{-s}v{s}"
            f"H{x + d}v{-s}h{-s}v{-s}h{-s}z")


GAP = 5  # around every card, so that they stand apart
PAD = 38  # from the edge of a full-width card to what is in it
TILE = 92


class Card:
    def __init__(self, w: int, h: int, label: str):
        self.w, self.h, self.label = w, h, label
        self.glyphs: dict[tuple[str, str], str] = {}
        self.parts: list[str] = []

    def add(self, svg: str) -> None:
        self.parts.append(svg)

    def rect(self, x: float, y: float, w: float, h: float, fill: str, tip: str = "") -> None:
        end = f"><title>{escape(tip)}</title></rect>" if tip else "/>"
        self.add(f'<rect x="{x:g}" y="{y:g}" width="{w:g}" height="{h:g}" fill="{fill}"{end}')

    def box(self, x: float, y: float, w: float, h: float, fill: str, step: float = 6) -> None:
        self.add(f'<path d="{cut(x, y, w, h, step)}" fill="{fill}"/>')

    def panel(self, theme: dict) -> None:
        """The whole card, with a dark edge."""
        self.box(GAP, GAP, self.w - 2 * GAP, self.h - 2 * GAP, theme["night"])
        self.box(GAP + 6, GAP + 6, self.w - 2 * GAP - 12, self.h - 2 * GAP - 12, theme["ground"])

    def glyph(self, char: str, face: str) -> str:
        """Makes sure that a letter can be used, and tells its shape."""
        name = font(face)[1][ord(char)]
        if (face, name) not in self.glyphs:
            self.glyphs[face, name] = outline(face, name)
        return self.glyphs[face, name]

    def letters(self, x: float, y: float, w: float, h: float, rows: list[list[tuple[str, str]]]) -> None:
        """A picture of coloured letters, each in the middle of a cell of its own."""
        _, letters, widths = font("bold")
        across, down = w / len(rows[0]), h / len(rows)
        size = down * 1.12 / 1000
        by_colour: dict[str, list[str]] = {}
        for r, row in enumerate(rows):
            for c, (char, colour) in enumerate(row):
                if self.glyph(char, "bold"):
                    left = (c + 0.5) * across / size - widths[letters[ord(char)]][0] / 2
                    by_colour.setdefault(colour, []).append(f'<use href="#b{ord(char):x}" x="{left:.0f}" y="{(r + 0.82) * down / size:.0f}"/>')
        self.add(f'<g transform="translate({x:g} {y:g}) scale({size:.5f})" shape-rendering="auto">'
                 + "".join(f'<g fill="{colour}">{"".join(uses)}</g>' for colour, uses in by_colour.items()) + "</g>")

    def text(self, x: float, y: float, text: str, size: float, fill: str, face: str = "text", anchor: str = "start") -> float:
        """`y` is the baseline. Returns where the text ends."""
        _, letters, widths = font(face)
        unit = DOT if face == "pixel" else 1
        wide = width(text, size, face)
        x -= {"start": 0, "middle": wide / 2, "end": wide}[anchor]
        uses, at = [], 0
        for char in text:
            if self.glyph(char, face):
                uses.append(f'<use href="#{face[0]}{ord(char):x}" x="{at / unit:g}"/>')
            at += widths[letters[ord(char)]][0]
        self.add(f'<g transform="translate({x:.1f} {y:.1f}) scale({size * unit / 1000:g})" fill="{fill}"'
                 + ('' if face == "pixel" else ' shape-rendering="auto"') + f'>{"".join(uses)}</g>')
        return x + wide

    def sign(self, x: float, y: float, label: str, title: str, theme: dict) -> float:
        """The name of a card, on a dark sign. Returns where it ends."""
        w = max(width(title, 30, "bold"), width(label, 16, "pixel")) + 52
        self.box(x, y, w, 84, theme["night"])
        self.text(x + 26, y + 31, label, 16, theme["fire"], "pixel")
        self.text(x + 26, y + 63, title, 30, theme["flame"], "bold")
        return x + w

    def tiles(self, y: float, facts: list[tuple[str, str, str]], theme: dict) -> None:
        """A row of numbers over the whole width: an icon, the number, and what it counts."""
        gap = 14
        wide = (self.w - 2 * PAD - gap * (len(facts) - 1)) / len(facts)
        for i, (icon, value, label) in enumerate(facts):
            x = round(PAD + i * (wide + gap))
            if width(label, 14) > wide - 62 - 12:
                raise ValueError(f"too long for its tile: {label}")
            self.box(x, y, round(wide), TILE, theme["tile"])
            self.picture(x + 13, y + 26, ICONS[icon], {"#": theme["on_tile"], "o": theme["accent"]}, 4)
            self.text(x + 64, y + 47, value, 32, theme["on_tile"], "pixel")
            self.text(x + 64, y + 70, label, 14, theme["on_tile"])

    def picture(self, x: float, y: float, rows: list[str], colours: dict[str, str], px: float) -> None:
        """A drawing of characters, one square each. A dot is nothing."""
        for mark, colour in colours.items():
            d = runs({y: {x for x, one in enumerate(row) if one == mark} for y, row in enumerate(rows)})
            if d:
                self.add(f'<path transform="translate({x:g} {y:g}) scale({px:g})" fill="{colour}" d="{d}"/>')

    def svg(self) -> str:
        defs = "".join(f'<path id="{face[0]}{ord(char):x}" d="{self.glyphs[face, name]}"/>'
                       for face in FILES for char, name in ((chr(code), name) for code, name in font(face)[1].items())
                       if self.glyphs.get((face, name)))
        return (f'<svg xmlns="http://www.w3.org/2000/svg" width="{self.w}" height="{self.h}" viewBox="0 0 {self.w} {self.h}" '
                f'shape-rendering="crispEdges" role="img" aria-label="{escape(self.label)}">\n'
                f'<defs>{defs}</defs>\n' + "\n".join(self.parts) + "\n</svg>\n")


# From `PixelIcon.tsx` of the portfolio: `#` is the ink and `o` the warm colour.
ICONS = {
    "chest": ["..........", ".########.", "#oooooooo#", "#oooooooo#", "##########", "#...##...#", "#...##...#", "#........#", "##########", ".........."],
    "blocks": ["....oooo..", "....oooo..", "....oooo..", "....oooo..", ".####.####", ".####.####", ".####.####", ".####.####", "..........", ".........."],
    "flame": ["....o.....", "...oo.....", "...ooo....", "..ooooo...", ".ooo.ooo..", ".oo...oo..", ".oo.#.oo..", "..oo#oo...", "...ooo....", ".########."],
    "chain": ["..........", ".####.....", "##..##....", "##.oooo...", "##.o##o...", ".###o.o##.", "...oooo##.", "....##..##", ".....####.", ".........."],
    "crown": ["..........", "o...oo...o", "oo..oo..oo", "ooo.oo.ooo", "oooooooooo", "oo#oo#oo#o", "oooooooooo", "##########", "oooooooooo", ".........."],
    "flag": ["##........", "##ooooo...", "##ooooooo.", "##oooooooo", "##ooooooo.", "##ooooo...", "##........", "##........", "##........", "##........"],
    "sun": ["....oo....", ".o..oo..o.", "..o....o..", "...####...", "oo.####.oo", "oo.####.oo", "...####...", "..o....o..", ".o..oo..o.", "....oo...."],
    "hourglass": ["##########", ".#......#.", ".#oooooo#.", "..#oooo#..", "...#oo#...", "...#oo#...", "..#.oo.#..", ".#.oooo.#.", ".#oooooo#.", "##########"],
    "pin": ["...oooo...", "..oooooo..", "..oooooo..", "..oooooo..", "...oooo...", "....##....", "....##....", "....##....", "....#.....", ".........."],
    "scroll": [".########.", "##......##", "##.oooo.##", ".#......#.", ".#.oooo.#.", ".#......#.", ".#.ooo..#.", "##......##", "##......##", ".########."],
    "portal": [".########.", "##########", "##oooooo##", "##oooooo##", "##oooooo##", "##oooooo##", "##oooooo##", "##oooooo##", "###oooo###", ".........."],
    "letter": ["..........", "##########", "#o......o#", "#.o....o.#", "#..o..o..#", "#...oo...#", "#........#", "#........#", "##########", ".........."],
    "house": ["....oo....", "...oooo...", "..oooooo..", ".oooooooo.", "oooooooooo", ".########.", ".##....##.", ".##....##.", ".##....##.", ".........."],
}

TRAVELER = ["..####......", ".######..yy.", ".#cccc#.yyyy", ".#cccc#..yy.", ".oooooo..#..", "..oooo#..#..", ".######..#..",
            ".######..#..", "########.#..", "########.#..", ".######..#..", "..#..#......"]
CAT = ["o...o.....", "ooooo....o", "o#o#o....o", "ooooo....o", ".oooooooo.", ".oooooooo.", ".c.c..c.c."]
