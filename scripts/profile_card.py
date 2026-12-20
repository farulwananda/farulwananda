"""Render the neofetch-style profile card: profile_dark.svg + profile_light.svg.

The ASCII portrait of the avatar sits on the left, the details on the right. The details end in
live telemetry: the repository last pushed, GitHub stats, and a language-mix bar where neofetch
would show its colour row.

Usage:
    python scripts/profile_card.py [--offline]
"""
import argparse
import json
import os
import time
import urllib.error
import urllib.request
from datetime import date, datetime, timedelta, timezone
from pathlib import Path
from xml.sax.saxutils import escape

from common import FONT, PAD, THEMES, TZ, USER, WIDTH, fetch_public_calendar, frame
from portrait import portrait

ROOT = Path(__file__).resolve().parent.parent
JOINED = date(2020, 9, 21)  # the GitHub account's creation date
COLS = 62  # characters per details line

PROFILE = [
    ("OS", "macOS, Linux (VPS)"),
    ("Uptime", "{uptime}"),
    ("Location", "Bali, Indonesia"),
    ("Role", "Software Engineer, Backend & DevOps"),
    ("Company", "KodeKarsa (Founder)"),
    ("Languages", "PHP, Go, TypeScript, Python, SQL"),
    ("Frameworks", "Laravel, TanStack, Gin, FastAPI"),
    ("Data", "MySQL, PostgreSQL, Redis"),
    ("Infra", "Linux, Google Cloud, Bun, aaPanel"),
    ("AI.Agents", "Claude Code, Codex, Gemini"),
    ("- Contact", None),
    ("Website", "farulwananda.my.id"),
    ("LinkedIn", "in/farulwananda"),
    ("Studio", "kodekarsa.com"),
    ("- Telemetry", None),
    "{stats}",
]

# Markup and notebooks outweigh code in bytes but say little about what I build.
NOT_CODE = {"CSS", "SCSS", "HTML", "Jupyter Notebook", "Blade", "Dockerfile", "Makefile"}
TOP_LANGUAGES = 4

ASCII_COLS = 58
ASCII_FONT, ASCII_CHAR_W = 9, 5.4
SCREEN, SCREEN_PAD = "#08090a", 10  # the portrait always sits on a dark screen
INFO_FONT, INFO_CHAR_W, INFO_LINE, INFO_CAP = 14, 8.4, 18.5, 10.5  # cap height puts the first line's top on PAD
BAR_GAP, BAR_H = 12, 8  # the language bar, under the last details line
LEGEND_FONT, LEGEND_CHAR_W, LEGEND_GAP = 11, 6.6, 16

STATS_QUERY = """
query($login: String!) {
  user(login: $login) {
    followers { totalCount }
    repositories(ownerAffiliations: OWNER, privacy: PUBLIC, first: 100,
                 orderBy: {field: PUSHED_AT, direction: DESC}) {
      totalCount
      nodes {
        name
        isFork
        pushedAt
        stargazerCount
        languages(first: 10, orderBy: {field: SIZE, direction: DESC}) { edges { size node { name color } } }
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
    colours: dict[str, str] = {}
    for repo in own:
        for edge in repo["languages"]["edges"]:
            name = edge["node"]["name"]
            if name not in NOT_CODE:
                sizes[name] = sizes.get(name, 0) + edge["size"]
                colours[name] = edge["node"]["color"] or "#92979f"
    total = sum(sizes.values())
    ranked = sorted(sizes, key=sizes.get, reverse=True)
    languages = [(name, sizes[name] / total, colours[name]) for name in ranked[:TOP_LANGUAGES]]
    rest = sum(sizes[name] for name in ranked[TOP_LANGUAGES:]) / total
    if rest:
        languages.append(("Other", rest, None))

    calendar_days = fetch_public_calendar()
    longest = run = 0
    for day in sorted(calendar_days):
        run = run + 1 if calendar_days[day] else 0
        longest = max(longest, run)

    return {
        "repos": user["repositories"]["totalCount"],
        "stars": sum(r["stargazerCount"] for r in repos),
        "commits": commits,
        "followers": user["followers"]["totalCount"],
        "shipping": (shipping["name"], datetime.fromisoformat(shipping["pushedAt"])),
        "languages": languages,
        "year": sum(calendar_days.values()),
        "longest": longest,
    }


def ago(when: datetime, now: datetime) -> str:
    days = (now.date() - when.astimezone(TZ).date()).days
    return "today" if days == 0 else "yesterday" if days == 1 else f"{days}d ago"


def uptime(today: date) -> str:
    months = (today.year - JOINED.year) * 12 + today.month - JOINED.month - (today.day < JOINED.day)
    anchor_month = JOINED.month - 1 + months
    anchor = date(JOINED.year + anchor_month // 12, anchor_month % 12 + 1, JOINED.day)
    years, months = divmod(months, 12)

    def unit(n, word):
        return f"{n} {word}{'' if n == 1 else 's'}"

    return f"{unit(years, 'year')}, {unit(months, 'month')}, {unit((today - anchor).days, 'day')}"


Spans = list[tuple[str, str]]


def kv(key: str, value: str, width: int) -> Spans:
    """'. Key: ...... value', padded with dots to `width` characters."""
    head, tail = f"{key}:", f" {value}"
    dots = width - 2 - len(head) - len(tail) - 1
    if dots < 2:
        raise ValueError(f"line too long for {width} columns: {key}: {value}")
    return [("dim", ". "), ("key", key), ("text", ":"), ("dim", " " + "." * dots), ("value", tail)]


def rule(title: str, width: int) -> Spans:
    return [("text", title + " "), ("line", "—" * (width - len(title) - 1))]


def pair(left: tuple[str, str], right: tuple[str, str], width: int) -> Spans:
    """Two key/values on one line, split by ' | '."""
    split = width // 2 + 5
    return kv(*left, split) + [("dim", " | ")] + kv(*right, width - split - 1)[1:]


def info_lines(stats: dict, today: date) -> list[Spans]:
    lines = [rule(f"farul@{USER}", COLS)]
    for row in PROFILE:
        if row == "{stats}":
            name, pushed = stats["shipping"]
            lines.append(kv("Shipping", f"{name} ({ago(pushed, datetime.now(TZ))})", COLS))
            lines.append(pair(("Repos", str(stats["repos"])), ("Stars", f"{stats['stars']:,}"), COLS))
            lines.append(pair(("Commits", f"{stats['commits']:,}"), ("Followers", f"{stats['followers']:,}"), COLS))
            lines.append(pair(("Contrib.1y", f"{stats['year']:,}"), ("Streak.Max", f"{stats['longest']}d"), COLS))
        elif row[1] is None:
            lines.append(rule(row[0], COLS))
        else:
            lines.append(kv(row[0], row[1].format(uptime=uptime(today)), COLS))
    return lines


def render(theme: dict, info: list[Spans], languages: list[tuple[str, float, str | None]]) -> str:
    """The details fill the right of the card; the portrait's screen spans the same height on the left."""
    info_w = COLS * INFO_CHAR_W
    first = PAD + INFO_CAP
    bar_y = first + (len(info) - 1) * INFO_LINE + BAR_GAP
    legend_y = bar_y + BAR_H + LEGEND_GAP
    content_h = legend_y + 1 - PAD  # the legend's baseline (plus its hairline descent) is the content edge
    height = round(PAD * 2 + content_h)
    x = WIDTH - PAD - info_w
    colours = {"text": theme["text"], "key": theme["muted"], "value": theme["text"], "dim": theme["guide"],
               "line": theme["border"]}

    out = [
        f'<svg xmlns="http://www.w3.org/2000/svg" width="{WIDTH}" height="{height}" viewBox="0 0 {WIDTH} {height}" '
        f'font-family="{FONT}" role="img" aria-label="Farul Ahmad Wananda, Software Engineer (Backend &amp; DevOps)">',
        "<style>text { white-space: pre; }</style>",
        frame(WIDTH, height, theme),
    ]

    cells = portrait(ASCII_COLS)
    ascii_w = ASCII_COLS * ASCII_CHAR_W
    line = (content_h - 2 * SCREEN_PAD) / len(cells)
    out.append(f'<rect x="{PAD + 0.5}" y="{PAD + 0.5}" width="{ascii_w + 2 * SCREEN_PAD - 1:.1f}" '
               f'height="{content_h - 1:.1f}" fill="{SCREEN}" stroke="{theme["border"]}"/>')
    out.append(f'<g font-size="{ASCII_FONT}">')
    for i, row in enumerate(cells):
        runs: list[list[str]] = []  # neighbouring cells of one colour share a tspan
        for ch, fill in row:
            if runs and runs[-1][0] == fill:
                runs[-1][1] += ch
            else:
                runs.append([fill, ch])
        tspans = "".join(f'<tspan fill="{fill}">{escape(text)}</tspan>' for fill, text in runs)
        baseline = PAD + SCREEN_PAD + i * line + (line + ASCII_FONT * 0.7) / 2
        out.append(f'<text x="{PAD + SCREEN_PAD}" y="{baseline:.1f}" textLength="{ascii_w:.1f}" '
                   f'lengthAdjust="spacing">{tspans}</text>')
    out.append("</g>")

    out.append(f'<g font-size="{INFO_FONT}">')
    for i, spans in enumerate(info):
        n = sum(len(t) for _, t in spans)
        tspans = "".join(f'<tspan fill="{colours[s]}">{escape(t)}</tspan>' for s, t in spans)
        out.append(f'<text x="{x:.1f}" y="{first + i * INFO_LINE:.1f}" textLength="{n * INFO_CHAR_W:.1f}" '
                   f'lengthAdjust="spacing">{tspans}</text>')
    out.append("</g>")

    # The language mix: one bar split by share, and a legend spread across the same width.
    bar_x, bar_w = x + 2 * INFO_CHAR_W, info_w - 2 * INFO_CHAR_W
    out.append('<g shape-rendering="crispEdges">')
    left = bar_x
    for (name, share, _), colour in zip(languages, theme["shades"]):
        w = bar_w * share
        out.append(f'<rect x="{left:.1f}" y="{bar_y:.1f}" width="{max(w - 2, 1):.1f}" height="{BAR_H}" '
                   f'fill="{colour}"><title>{escape(name)} {share:.0%}</title></rect>')
        left += w
    labels = [f"{name} {share:.0%}" for name, share, _ in languages]
    swatch = 14  # a square and a space before each label
    used = sum(swatch + len(label) * LEGEND_CHAR_W for label in labels)
    spacing = (bar_w - used) / max(len(labels) - 1, 1)
    left = bar_x
    for (name, share, _), label, colour in zip(languages, labels, theme["shades"]):
        out.append(f'<rect x="{left:.1f}" y="{legend_y - 8:.1f}" width="8" height="8" fill="{colour}"/>'
                   f'<text x="{left + swatch:.1f}" y="{legend_y:.1f}" font-size="{LEGEND_FONT}" '
                   f'textLength="{len(label) * LEGEND_CHAR_W:.1f}" fill="{theme["muted"]}">{escape(label)}</text>')
        left += swatch + len(label) * LEGEND_CHAR_W + spacing
    out.append("</g></svg>")
    return "\n".join(out) + "\n"


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--offline", action="store_true", help="use placeholder stats")
    args = ap.parse_args()

    if args.offline:
        stats = dict(repos=42, stars=12, commits=1234, followers=21, year=900, longest=30,
                     shipping=("example-repo", datetime.now(timezone.utc) - timedelta(days=2)),
                     languages=[("PHP", 0.4, "#4F5D95"), ("Go", 0.3, "#00ADD8"), ("Other", 0.3, None)])
    else:
        stats = fetch_stats(os.environ.get("ACCESS_TOKEN") or os.environ["GITHUB_TOKEN"])
    print("stats:", stats)

    info = info_lines(stats, datetime.now(TZ).date())
    for name, theme in THEMES.items():
        path = ROOT / f"profile_{name}.svg"
        path.write_text(render(theme, info, stats["languages"]), encoding="utf-8")
        print("wrote", path.name)


if __name__ == "__main__":
    main()
