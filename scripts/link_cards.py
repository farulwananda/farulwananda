"""Renders the buttons under the profile: assets/card-<name>.svg. The same by day and by night.

Usage: python scripts/link_cards.py
"""
from pathlib import Path

from common import WIDTH, mix, themes, today
from draw import GAP, ICONS, Card, cut

ROOT = Path(__file__).resolve().parent.parent
W, H = WIDTH // 2, 112

CARDS = [
    ("portfolio", "portal", "Walk over the islands", "Portfolio"),
    ("linkedin", "letter", "Say hello", "LinkedIn"),
    ("kodekarsa", "house", "My studio", "KodeKarsa"),
    ("components", "blocks", "What we build with", "Components"),
]


def render(theme: dict, icon: str, label: str, title: str) -> str:
    card = Card(W, H, title)
    face, night = theme["fire"], theme["night"]
    x, y, w, h = GAP, GAP, W - 2 * GAP, H - 2 * GAP
    card.box(x, y, w, h, night)
    card.add(f'<clipPath id="in"><path d="{cut(x + 6, y + 6, w - 12, h - 12, 6)}"/></clipPath><g clip-path="url(#in)">')
    card.rect(x, y, w, h, face)
    card.rect(x, y, w, 12, mix("#ffffff", face, 0.55))
    card.rect(x, y + h - 18, w, 18, mix(face, night, 0.62))
    card.add("</g>")
    card.picture(x + 30, y + 26, ICONS[icon], {"#": night, "o": "#d9581c"}, 5)
    card.text(x + 102, y + 42, label, 17, night, "pixel")
    card.text(x + 102, y + 71, title, 27, night, "bold")
    arrow = ["....#....", ".....#...", "......#..", "#########", "......#..", ".....#...", "....#...."]
    card.picture(x + w - 62, y + 38, arrow, {"#": night}, 4)
    return card.svg()


def main() -> None:
    theme = themes(today())["light"]
    for name, icon, label, title in CARDS:
        (ROOT / "assets" / f"card-{name}.svg").write_text(render(theme, icon, label, title), encoding="utf-8")
        print(f"wrote card-{name}.svg")


if __name__ == "__main__":
    main()
