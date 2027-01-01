"""Renders the profile card: profile_light.svg and profile_dark.svg.

A panel as on the portfolio: the avatar in letters, who I am, what is in the bag, and live
numbers from GitHub.

Usage: python scripts/profile_card.py [--offline]
"""
import argparse
import json
import os
import time
import urllib.error
import urllib.request
from datetime import date, datetime, timedelta, timezone
from pathlib import Path

from common import TZ, USER, WIDTH, fetch_public_calendar, themes, today
from draw import PAD, TILE, Card, width
from portrait import portrait

ROOT = Path(__file__).resolve().parent.parent
JOINED = date(2020, 9, 21)  # the GitHub account's creation date

ABOUT = [
    ("Role", "Software Engineer, Backend & DevOps"),
    ("Studio", "KodeKarsa, founder"),
    ("Home", "Bali, Indonesia"),
    ("On GitHub", "{uptime}"),
    ("Last shipped", "{shipping}"),
]
BAG = [
    ("Languages", "PHP, Go, TypeScript, Python, SQL"),
    ("Frameworks", "Laravel, TanStack, Gin, FastAPI"),
    ("Data", "MySQL, PostgreSQL, Redis"),
    ("Servers", "Linux, Docker, Dokploy, CI/CD"),
    ("Cloud", "Cloudflare, Google Cloud"),
    ("AI agents", "Claude Code, Codex, Gemini"),
]

# Markup and notebooks outweigh code in bytes but say little about what I build.
NOT_CODE = {"CSS", "SCSS", "HTML", "Jupyter Notebook", "Blade", "Dockerfile", "Makefile"}
TOP_LANGUAGES = 4

STATS_QUERY = """
query($login: String!) {
  user(login: $login) {
    repositories(ownerAffiliations: OWNER, privacy: PUBLIC, first: 100,
                 orderBy: {field: PUSHED_AT, direction: DESC}) {
      totalCount
      nodes {
        name
        isFork
        pushedAt
        languages(first: 10, orderBy: {field: SIZE, direction: DESC}) { edges { size node { name } } }
      }
    }
  }
}
"""

COMMITS_QUERY = """
query($login: String!, $from: DateTime!, $to: DateTime!) {
  user(login: $login) {
    contributionsCollection(from: $from, to: $to) {
      totalCommitContributions
      restrictedContributionsCount
    }
  }
}
"""


def graphql(token: str, query: str, variables: dict) -> dict:
    req = urllib.request.Request(
        "https://api.github.com/graphql",
        data=json.dumps({"query": query, "variables": variables}).encode(),
        headers={"Authorization": f"bearer {token}", "Content-Type": "application/json"},
    )
    for attempt in range(3):  # the contribution queries are slow and time out now and then
        try:
            with urllib.request.urlopen(req, timeout=60) as resp:
                body = json.load(resp)
            break
        except (TimeoutError, urllib.error.URLError):
            if attempt == 2:
                raise
            time.sleep(5 * (attempt + 1))
    if "errors" in body:
        raise RuntimeError(body["errors"])
    return body["data"]


def fetch_stats(token: str) -> dict:
    user = graphql(token, STATS_QUERY, {"login": USER})["user"]
    commits = 0
    now = datetime.now(timezone.utc)
    for year in range(JOINED.year, now.year + 1):  # the API counts at most one year per query
        start = datetime(year, 1, 1, tzinfo=timezone.utc)
        end = min(datetime(year + 1, 1, 1, tzinfo=timezone.utc), now)
        counts = graphql(token, COMMITS_QUERY, {"login": USER, "from": start.isoformat(), "to": end.isoformat()})
        collection = counts["user"]["contributionsCollection"]
        commits += collection["totalCommitContributions"] + collection["restrictedContributionsCount"]
    repos = user["repositories"]["nodes"]
    own = [r for r in repos if not r["isFork"]]
    shipping = next(r for r in own if r["name"] != USER)  # this repo is pushed daily by the workflow

    sizes: dict[str, int] = {}
    for repo in own:
        for edge in repo["languages"]["edges"]:
            name = edge["node"]["name"]
            if name not in NOT_CODE:
                sizes[name] = sizes.get(name, 0) + edge["size"]
    total = sum(sizes.values())
    ranked = sorted(sizes, key=sizes.get, reverse=True)
    languages = [(name, sizes[name] / total) for name in ranked[:TOP_LANGUAGES]]
    rest = sum(sizes[name] for name in ranked[TOP_LANGUAGES:]) / total
    if rest:
        languages.append(("Other", rest))

    calendar_days = fetch_public_calendar()
    longest = run = 0
    for day in sorted(calendar_days):
        run = run + 1 if calendar_days[day] else 0
        longest = max(longest, run)

    return {
        "repos": user["repositories"]["totalCount"],
        "commits": commits,
        "shipping": (shipping["name"], datetime.fromisoformat(shipping["pushedAt"])),
        "languages": languages,
        "year": sum(calendar_days.values()),
        "longest": longest,
    }


def ago(when: datetime) -> str:
    days = (today() - when.astimezone(TZ).date()).days
    return "today" if days == 0 else "yesterday" if days == 1 else f"{days} days ago"


def uptime(day: date) -> str:
    months = (day.year - JOINED.year) * 12 + day.month - JOINED.month - (day.day < JOINED.day)
    parts = [(months // 12, "year"), (months % 12, "month")]
    return ", ".join(f"{n} {word}{'' if n == 1 else 's'}" for n, word in parts if n)


PORTRAIT = 280
COLS = 90  # letters across it
SCREEN = "#06161a"  # dark by day too, because the letters shine
ROW = 31


def render(theme: dict, stats: dict, day: date) -> str:
    side = PORTRAIT
    x = PAD + side + 12 + 34
    right = WIDTH - PAD
    top = 142
    rows = len(ABOUT) + len(BAG)
    tiles_y = top + rows * ROW + 46
    bar_y = tiles_y + TILE + 50
    card = Card(WIDTH, bar_y + 20 + 26 + PAD, "Farul Ahmad Wananda, Software Engineer (Backend & DevOps)")
    card.panel(theme)
    card.sign(PAD, 32, "The traveler", "About me", theme)

    # The avatar in a slot, over the height of the lines beside it.
    card.box(PAD, top, side + 12, side + 12, theme["night"])
    card.box(PAD + 6, top + 6, side, side, SCREEN)
    card.letters(PAD + 12, top + 12, side - 12, side - 12, portrait(COLS))
    card.text(PAD + (side + 12) / 2, top + side + 12 + 34, f"@{USER}", 19, theme["ink"], "pixel", "middle")

    values = dict(uptime=uptime(day), shipping=f"{stats['shipping'][0]}, {ago(stats['shipping'][1])}")
    y = top + 17
    for group in (ABOUT, BAG):
        for key, value in group:
            card.text(x, y, key, 17, theme["soft"], "pixel")
            card.text(x + 150, y, value.format(**values), 19, theme["ink"])
            y += ROW
        if group is ABOUT:
            # A row of squares between who and what.
            for dot in range(round(x), right - 4, 12):
                card.rect(dot, y - 15, 4, 4, theme["tile"])
            y += 12

    card.tiles(tiles_y, [
        ("flame", f"{stats['year']:,}", "contributions a year"),
        ("blocks", f"{stats['commits']:,}", "commits so far"),
        ("chest", f"{stats['repos']}", "public repositories"),
        ("chain", f"{stats['longest']}", "days in a row, best"),
    ], theme)

    # The language mix, a square for about every hundredth.
    card.text(PAD, bar_y - 14, "Code in public repositories", 17, theme["soft"], "pixel")
    cells = (right - PAD + 2) // 12
    colours = [theme["accent"], *theme["ramp"]]
    at, sum_ = 0, 0.0
    spots = []
    for (name, share), colour in zip(stats["languages"], colours):
        sum_ += share
        end = round(cells * sum_)
        for cell in range(at, end):
            card.rect(PAD + cell * 12, bar_y, 10, 20, colour)
        spots.append((f"{name} {share:.0%}", colour))
        at = end
    used = sum(18 + width(label, 15) for label, _ in spots)
    space = (right - PAD - used) / max(len(spots) - 1, 1)
    left = PAD
    for label, colour in spots:
        card.rect(left, bar_y + 33, 11, 11, colour)
        left = card.text(left + 18, bar_y + 44, label, 15, theme["ink"]) + space
    return card.svg()


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--offline", action="store_true", help="use placeholder stats")
    args = ap.parse_args()

    if args.offline:
        stats = dict(repos=42, commits=1234, year=900, longest=30,
                     shipping=("example-repo", datetime.now(timezone.utc) - timedelta(days=2)),
                     languages=[("PHP", 0.4), ("Go", 0.3), ("Other", 0.3)])
    else:
        stats = fetch_stats(os.environ.get("ACCESS_TOKEN") or os.environ["GITHUB_TOKEN"])
    print("stats:", stats)

    day = today()
    for name, theme in themes(day).items():
        (ROOT / f"profile_{name}.svg").write_text(render(theme, stats, day), encoding="utf-8")
        print(f"wrote profile_{name}.svg")


if __name__ == "__main__":
    main()
