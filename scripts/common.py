"""What the profile cards share: the account, the portfolio's colours, the public contribution
calendar and the 1-bit dither patterns.

The card layout follows github.com/marrrkkk/marrrkkk.
"""
import re
import urllib.request
from datetime import date
from zoneinfo import ZoneInfo

USER = "farulwananda"
TZ = ZoneInfo("Asia/Makassar")
FONT = "'Geist Mono', ui-monospace, SFMono-Regular, Menlo, Consolas, monospace"
SANS = "Geist, -apple-system, BlinkMacSystemFont, 'Segoe UI', Helvetica, Arial, sans-serif"

# One grid for every card: full-width cards are WIDTH wide and link cards half that, so at the
# README's width="100%" / "50%" they all share one scale and their edges line up. Content starts
# PAD from the SVG's edge on every card.
WIDTH = 954
MARGIN = 4
PAD = 32



def mix(a: str, b: str, share: float) -> str:
    """CSS color-mix(in srgb, a share, b)."""
    pa, pb = (int(a[i:i + 2], 16) for i in (1, 3, 5)), (int(b[i:i + 2], 16) for i in (1, 3, 5))
    return "#" + "".join(f"{round(x * share + y * (1 - share)):02x}" for x, y in zip(pa, pb))


def theme(bg: str, surface: str, border: str, text: str, muted: str, greens: list[str], danger: str) -> dict:
    """The portfolio's greys: text for emphasis, muted for labels, its guide line (muted 45% into the
    border) for dots and rules. Green is kept for contribution data, as on the portfolio."""
    guide = mix(muted, border, 0.45)
    return dict(bg=bg, surface=surface, border=border, text=text, muted=muted, guide=guide, greens=greens,
                danger=danger, shades=[text, mix(text, muted, 0.5), muted, mix(muted, guide, 0.5), guide])


# The colours of farulwananda.my.id, dark and light.
THEMES = {
    "dark": theme("#08090a", "#101214", "#24272b", "#f2f3f5", "#92979f",
                  ["#171d1b", "#113e2a", "#176b3b", "#239d51", "#42d879"], danger="#ff6b6b"),
    "light": theme("#fafbfc", "#f0f2f5", "#dfe3e8", "#111318", "#636973",
                   ["#e1e8e2", "#a5d6af", "#68b77e", "#348d50", "#176e35"], danger="#c93c3c"),
}


def fetch_public_calendar() -> dict[date, int]:
    """Contributions per day as github.com/<user> shows them to visitors; no token needed."""
    req = urllib.request.Request(f"https://github.com/users/{USER}/contributions",
                                 headers={"User-Agent": "profile-readme"})
    with urllib.request.urlopen(req, timeout=30) as resp:
        html = resp.read().decode("utf-8")
    cells = re.findall(r'data-date="([\d-]+)" id="(contribution-day-component-[\d-]+)"', html)
    tips = dict(re.findall(r'for="(contribution-day-component-[\d-]+)"[^>]*>([^<]*)</tool-tip>', html))
    if len(cells) < 300:
        raise RuntimeError(f"contributions page changed: parsed {len(cells)} days")
    days = {}
    for iso, cell in cells:
        m = re.match(r"(\d+) contribution", tips.get(cell, ""))
        days[date.fromisoformat(iso)] = int(m.group(1)) if m else 0
    return days


def frame(width: float, height: float, theme: dict) -> str:
    """The card background: a flat panel with a hairline border and corner ticks, like the portfolio.

    It sits MARGIN inside the SVG, so cards placed side by side or stacked are always 2 * MARGIN apart.
    """
    x0, y0, x1, y1, t = MARGIN, MARGIN, width - MARGIN, height - MARGIN, 10
    ticks = "".join(
        f'<path d="M{x} {y + dy * t}V{y}H{x + dx * t}" fill="none" stroke="{theme["muted"]}" stroke-width="2"/>'
        for x, y, dx, dy in ((x0 + 1, y0 + 1, 1, 1), (x1 - 1, y0 + 1, -1, 1),
                             (x0 + 1, y1 - 1, 1, -1), (x1 - 1, y1 - 1, -1, -1))
    )
    return (f'<rect x="{x0 + 0.5}" y="{y0 + 0.5}" width="{x1 - x0 - 1}" height="{y1 - y0 - 1}" fill="{theme["bg"]}" '
            f'stroke="{theme["border"]}"/>{ticks}')


def patterns(ink: str, prefix: str) -> str:
    """Dither fills <prefix>0-<prefix>3 on a 4x4 tile of 2px pixels, from a faint dot to a checkerboard and more."""
    def pat(pid, rects, opacity=1):
        body = "".join(f'<rect x="{x}" y="{y}" width="{w}" height="{w}"/>' for x, y, w in rects)
        return (f'<pattern id="{pid}" width="4" height="4" patternUnits="userSpaceOnUse">'
                f'<g fill="{ink}" opacity="{opacity}">{body}</g></pattern>')
    return "".join([
        pat(f"{prefix}0", [(0, 0, 1)], 0.45),
        pat(f"{prefix}1", [(0, 0, 2)]),
        pat(f"{prefix}2", [(0, 0, 2), (2, 2, 2)]),
        pat(f"{prefix}3", [(0, 0, 2), (2, 2, 2), (2, 0, 2)]),
    ])


def pixel_art(rows: list[str], fill: str, px: int = 2) -> str:
    """A '#' bitmap centred on (0, 0) as crisp squares."""
    off = len(rows) * px / 2
    rects = "".join(f'<rect x="{x * px - off}" y="{y * px - off}" width="{px}" height="{px}"/>'
                    for y, row in enumerate(rows) for x, ch in enumerate(row) if ch == "#")
    return f'<g fill="{fill}">{rects}</g>'
