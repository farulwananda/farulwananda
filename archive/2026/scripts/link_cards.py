"""Render the link cards under the profile: assets/card-<name>-<theme>.svg.

Each is half the profile card's width, on the same grid (see common.py), so two side by side at
width="50%" line up with the full-width cards above.

Usage:
    python scripts/link_cards.py
"""
from pathlib import Path
from xml.sax.saxutils import escape

from common import FONT, PAD, SANS, THEMES, WIDTH, frame

ROOT = Path(__file__).resolve().parent.parent
CARD_W = WIDTH // 2
ICON = 36  # the icon box
HEIGHT = PAD * 2 + ICON

# Icons drawn around (0, 0) inside the icon box, in the text colour ("ink") and the muted colour ("dim").
ICONS = {
    "cv": '<path d="M-5.5 -8h6l4.5 4.5v11a1 1 0 0 1-1 1h-9.5a1 1 0 0 1-1-1V-7a1 1 0 0 1 1-1z" fill="none" '
          'stroke="{ink}" stroke-width="1.3" stroke-linejoin="round"/>'
          '<path d="M0.5 -8v4.5h4.5M-3.5 1h6M-3.5 4.5h4" fill="none" stroke="{dim}" stroke-width="1.2" '
          'stroke-linecap="round"/>',
    "linkedin": '<text x="0" y="5" text-anchor="middle" font-family="{sans}" font-size="14.5" font-weight="700" '
                'fill="{ink}">in</text>',
    "kodekarsa": '<polygon points="0,-9 8,-4.5 0,0 -8,-4.5" fill="none" stroke="{ink}" stroke-width="1.3" '
                 'stroke-linejoin="round"/>'
                 '<polyline points="-8,0 0,4.5 8,0" fill="none" stroke="{dim}" stroke-width="1.3" '
                 'stroke-linecap="round" stroke-linejoin="round"/>'
                 '<polyline points="-8,4 0,8.5 8,4" fill="none" stroke="{dim}" stroke-width="1.2" '
                 'stroke-linecap="round" stroke-linejoin="round"/>',
    "kodekarsa-ui": '<rect x="-7.5" y="-7.5" width="6.5" height="6.5" fill="none" stroke="{ink}" stroke-width="1.3"/>'
                    '<rect x="1" y="-7.5" width="6.5" height="6.5" fill="none" stroke="{dim}" stroke-width="1.3"/>'
                    '<rect x="-7.5" y="1" width="6.5" height="6.5" fill="none" stroke="{dim}" stroke-width="1.3"/>'
                    '<rect x="1" y="1" width="6.5" height="6.5" fill="{ink}" stroke="{ink}" stroke-width="1.3"/>',
}

CARDS = [
    ("cv", "CV", "full profile"),
    ("linkedin", "LinkedIn", "connect"),
    ("kodekarsa", "KodeKarsa", "engineering studio"),
    ("kodekarsa-ui", "KodeKarsa UI", "component library"),
]


def render(theme: dict, index: int, name: str, title: str, subtitle: str) -> str:
    mid = PAD + ICON / 2
    text_x = PAD + ICON + 16
    right = CARD_W - PAD
    icon = ICONS[name].format(ink=theme["text"], dim=theme["muted"], sans=SANS)
    return "\n".join([
        f'<svg xmlns="http://www.w3.org/2000/svg" width="{CARD_W}" height="{HEIGHT}" viewBox="0 0 {CARD_W} {HEIGHT}" '
        f'role="img" aria-label="{escape(title)}">',
        frame(CARD_W, HEIGHT, theme),
        f'<rect x="{PAD + 0.5}" y="{PAD + 0.5}" width="{ICON - 1}" height="{ICON - 1}" fill="{theme["surface"]}" '
        f'stroke="{theme["border"]}"/>',
        f'<g transform="translate({PAD + ICON / 2},{mid})">{icon}</g>',
        f'<text x="{text_x}" y="{PAD + 11}" font-family="{SANS}" font-size="15" font-weight="600" '
        f'fill="{theme["text"]}">{escape(title)}</text>',
        f'<text x="{text_x}" y="{PAD + ICON}" font-family="{FONT}" font-size="11" '
        f'fill="{theme["muted"]}">{escape(subtitle)}</text>',
        f'<text x="{right - 26}" y="{mid + 3.5}" text-anchor="end" font-family="{FONT}" font-size="10" '
        f'fill="{theme["muted"]}">{index:02d}</text>',
        f'<path d="M{right - 12} {mid + 6}l12-12m0 0h-8m8 0v8" fill="none" stroke="{theme["text"]}" '
        f'stroke-width="1.5" stroke-linecap="square"/>',
        "</svg>",
    ]) + "\n"


def main() -> None:
    for i, (name, title, subtitle) in enumerate(CARDS, start=1):
        for theme_name, theme in THEMES.items():
            path = ROOT / "assets" / f"card-{name}-{theme_name}.svg"
            path.write_text(render(theme, i, name, title, subtitle), encoding="utf-8")
            print("wrote", path.relative_to(ROOT))


if __name__ == "__main__":
    main()
