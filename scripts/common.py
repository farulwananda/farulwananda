"""What the cards share: the account, the season, its colours, and the public contribution calendar."""
import re
import urllib.request
from datetime import date, datetime
from zoneinfo import ZoneInfo

USER = "farulwananda"
TZ = ZoneInfo("Asia/Makassar")

# Full-width cards are WIDTH wide and link cards half that, so at the README's width="100%" and
# "50%" they share one scale and their edges line up.
WIDTH = 954

# From `src/editions/2027/seasons.ts` of the portfolio: the colours of its page in each season.
SEASONS = {
    "spring": dict(night="#0b3a30", jade="#17805f", mint="#ffcfdd", flame="#fff6f2", fire="#ffd24a", warm="#ee4f8b"),
    "summer": dict(night="#062f27", jade="#0b7a5e", mint="#8cf2b0", flame="#f6ffe0", fire="#ffc83d", warm="#ff8a2b"),
    "autumn": dict(night="#3d1c0c", jade="#a13d17", mint="#ffd592", flame="#fff6dc", fire="#ffc83d", warm="#d9581c"),
    "winter": dict(night="#08333b", jade="#1a6a74", mint="#c3ebec", flame="#f7fffd", fire="#ffc83d", warm="#e8641f"),
}


def today() -> date:
    return datetime.now(TZ).date()


def season(day: date) -> str:
    """As the portfolio has it: by the month, north of the equator."""
    return list(SEASONS)[(day.month + 9) % 12 // 3]


def mix(a: str, b: str, share: float) -> str:
    """CSS color-mix(in srgb, a share, b)."""
    pa, pb = (int(a[i:i + 2], 16) for i in (1, 3, 5)), (int(b[i:i + 2], 16) for i in (1, 3, 5))
    return "#" + "".join(f"{round(x * share + y * (1 - share)):02x}" for x, y in zip(pa, pb))


def themes(day: date) -> dict[str, dict]:
    """A light panel by day, and the dark one of the portfolio's last part for the evening."""
    page = SEASONS[season(day)]
    night, jade, mint, flame, fire, warm = (page[name] for name in ("night", "jade", "mint", "flame", "fire", "warm"))
    return {
        "light": dict(page, ground=flame, ink=night, soft=mix(night, flame, 0.72), tile=mint, on_tile=night, accent=warm,
                      faint=mix(mint, flame, 0.75), ramp=[mix(mint, jade, 0.8), mix(mint, jade, 0.45), jade, mix(jade, night, 0.45)]),
        "dark": dict(page, ground=jade, ink=flame, soft=mix(flame, jade, 0.75), tile=mix(night, jade, 0.72), on_tile=flame, accent=fire,
                     faint=mix(night, jade, 0.35), ramp=[mix(mint, jade, 0.3), mix(mint, jade, 0.55), mint, flame]),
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
