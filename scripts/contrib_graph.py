"""Render this month's contribution graph as a monitoring panel: graph_dark.svg + graph_light.svg.

A status line and stat tiles (with the change against the same days last month), then one bar
per day of the month, dithered in the portfolio's contribution greens by how busy the day was,
with a 7-day moving average and the month's average drawn over them. Beside the chart, the load
per weekday over the last 52 weeks. A pixel arrow marks today; days still to come are faint
placeholders. It rolls over to the new month on the 1st.

Usage:
    python scripts/contrib_graph.py
"""
import calendar
import sys
from datetime import date, datetime, timedelta
from pathlib import Path
from xml.sax.saxutils import escape

from common import FONT, PAD, THEMES, TZ, WIDTH, fetch_public_calendar, frame, patterns, pixel_art

ROOT = Path(__file__).resolve().parent.parent
TILE_H = 52
CHART_H = 170
AXIS_W = 30
BAR_GAP = 6
CHAR_W = 6.02  # a 10px monospace character
SIDE_W, SIDE_GAP = 196, 36  # the weekday panel right of the chart
ARROW = ["..###..", "..###..", "..###..", "#######", ".#####.", "..###..", "...#..."]
WEEKDAYS = ["Mon", "Tue", "Wed", "Thu", "Fri", "Sat", "Sun"]


def month_days(calendar_days: dict[date, int], today: date) -> list[tuple[date, int | None]]:
    """Every day of today's month with its count, or None if it hasn't come yet."""
    last = calendar.monthrange(today.year, today.month)[1]
    days = [today.replace(day=n) for n in range(1, last + 1)]
    return [(d, calendar_days.get(d, 0) if d <= today else None) for d in days]


def moving_average(calendar_days: dict[date, int], day: date, span: int = 7) -> float:
    return sum(calendar_days.get(day - timedelta(days=i), 0) for i in range(span)) / span


def weekday_load(calendar_days: dict[date, int], today: date) -> list[float]:
    """Average contributions per weekday, Monday first, over the 52 weeks up to today."""
    totals = [0] * 7
    for i in range(52 * 7):
        day = today - timedelta(days=i)
        totals[day.weekday()] += calendar_days.get(day, 0)
    return [t / 52 for t in totals]


def current_streak(past: list[tuple[date, int]], today: date) -> int:
    streak = 0
    for d, n in reversed(past):  # today counts once it has a contribution; until then, count from yesterday
        if n:
            streak += 1
        elif d != today:
            break
    return streak


def stats(calendar_days: dict[date, int], days: list[tuple[date, int | None]], today: date) -> dict:
    past = [(d, n) for d, n in days if n is not None]
    total = sum(n for _, n in past)
    best_day, best = max(past, key=lambda day: day[1])
    month_ago = (today.replace(day=1) - timedelta(days=1)).replace(day=1)
    before = sum(calendar_days.get(month_ago + timedelta(days=i), 0)
                 for i in range(min(len(past), calendar.monthrange(month_ago.year, month_ago.month)[1])))
    return {
        "total": total,
        "change": (total - before) / before if before else None,
        "previous": month_ago,
        "best": (best_day, best),
        "average": total / len(past),
        "active": sum(1 for _, n in past if n) / len(past),
        "streak": current_streak(past, today),
    }


def nice_max(v: int) -> int:
    """The chart's top, rounded up to a friendly number."""
    for step in (5, 10, 20, 25, 50, 100, 200, 250, 500, 1000):
        if v <= step * 4:
            return max(step, -(-v // step) * step)
    return v


def render(theme: dict, calendar_days: dict[date, int], days: list[tuple[date, int | None]], st: dict,
           load: list[float], today: date) -> str:
    ink, muted, green = theme["text"], theme["muted"], theme["greens"][4]
    right = WIDTH - PAD
    out: list[str] = []
    y = PAD

    # Status line: what the panel shows on the left, whether the streak is alive on the right.
    online = st["streak"] > 0
    status = f"{'online' if online else 'idle'} · {today:%b %Y} · WITA"
    out.append(f'<text x="{PAD}" y="{y + 11}" font-size="15" font-weight="bold" fill="{ink}">Commit Throughput</text>'
               f'<text x="{PAD + 172}" y="{y + 11}" font-size="10" fill="{muted}">'
               f'<tspan fill="{green}">&#9646;</tspan> daily   <tspan fill="{ink}">&#8213;</tspan> 7d avg   '
               f'&#8943; month avg</text>'
               f'<circle cx="{right - len(status) * CHAR_W - 9:.1f}" cy="{y + 7.5}" r="3.5" fill="{green if online else muted}">'
               + ('<animate attributeName="opacity" values="1;0.25;1" dur="2s" repeatCount="indefinite"/>' if online else "")
               + f'</circle><text x="{right}" y="{y + 11}" text-anchor="end" font-size="10" fill="{muted}">'
               f'{escape(status)}</text>')
    y += 26

    change = st["change"]
    delta = "" if change is None else f"{'&#9650;' if change >= 0 else '&#9660;'}{abs(change):.0%}"
    best_day, best = st["best"]
    tiles = [
        (f"{st['total']:,}", delta, f"This Month vs {st['previous']:%b}"),
        (str(best), "", f"Peak ({best_day:%b %d})" if best else "Peak"),
        (f"{st['average']:.1f}", "", "Avg / Day"),
        (f"{st['active']:.0%}", "", "Uptime (active days)"),
        (f"{st['streak']}d", "", "Current Streak"),
    ]
    tile_w = (right - PAD) / len(tiles)
    for i, (value, badge, label) in enumerate(tiles):
        x = PAD + i * tile_w
        out.append(f'<rect x="{x:.0f}" y="{y + 4}" width="8" height="{TILE_H - 16}" fill="url(#g1)"/>'
                   f'<text x="{x + 16:.0f}" y="{y + 26}" font-size="24" fill="{ink}">{escape(value)}'
                   + (f'<tspan dx="6" font-size="11" fill="{green if change >= 0 else theme["danger"]}">{badge}</tspan>'
                      if badge else "")
                   + f'</text><text x="{x + 16:.0f}" y="{y + 40}" font-size="11" fill="{muted}">{escape(label)}</text>')
    y += TILE_H + 44  # headroom for the "Today" marker over a tall bar

    counts = [n for _, n in days if n is not None]
    peak = max(counts) or 1
    top = nice_max(peak)
    cx0, cx1 = PAD + AXIS_W, right - SIDE_W - SIDE_GAP
    cy0, cy1 = y, y + CHART_H
    for frac in (0, 0.5, 1):
        gy = round(cy1 - CHART_H * frac)
        out.append(f'<rect x="{cx0}" y="{gy}" width="{cx1 - cx0}" height="1" fill="url(#m0)"/>'
                   f'<text x="{cx0 - 8}" y="{gy + 4}" text-anchor="end" font-size="10" fill="{muted}">'
                   f'{round(top * frac)}</text>')

    # Bar x and width sit on a 4px grid so the dither patterns line up.
    avg_y = cy1 - CHART_H * st["average"] / top
    pitch = (cx1 - cx0) / len(days)
    bar_w = max(4, int((pitch - BAR_GAP) // 4 * 4))
    trend = []
    for i, (d, n) in enumerate(days):
        x = round((cx0 + i * pitch + (pitch - bar_w) / 2) / 4) * 4
        if n is None:
            out.append(f'<rect x="{x}" y="{cy1 - 2}" width="{bar_w}" height="2" fill="url(#m0)"/>')
            continue
        h = max(round(CHART_H * n / top), 2)
        share = n / peak
        fill = green if share >= 0.75 else "url(#g3)" if share >= 0.5 else "url(#g2)" if share >= 0.25 else "url(#g1)"
        tip = f'{d:%b %d}: {n} contribution{"s" * (n != 1)}'
        out.append(f'<rect x="{x}" y="{cy0}" width="{bar_w}" height="{CHART_H}" fill="transparent"><title>{tip}</title></rect>'
                   f'<rect x="{x}" y="{cy1 - h}" width="{bar_w}" height="{h}" fill="{fill if n else "url(#g0)"}"/>')
        trend.append((x + bar_w / 2, cy1 - CHART_H * min(moving_average(calendar_days, d), top) / top))
        if d == today:  # above the bar and both average lines, so the label never sits on a line
            ax, ay = x + bar_w / 2, min(cy1 - h, trend[-1][1], avg_y) - 14
            bob = ('<animateTransform attributeName="transform" type="translate" '
                   'values="0,0;0,2;0,4;0,2" calcMode="discrete" dur="0.8s" repeatCount="indefinite"/>')
            out.append(f'<g transform="translate({ax},{ay})"><g>{bob}{pixel_art(ARROW, ink)}</g></g>'
                       f'<text x="{ax}" y="{ay - 11}" text-anchor="middle" font-size="11" font-weight="bold" '
                       f'fill="{ink}">Today</text>')

    out.append(f'<line x1="{cx0}" y1="{avg_y:.1f}" x2="{cx1}" y2="{avg_y:.1f}" stroke="{muted}" stroke-width="1" '
               f'stroke-dasharray="2 3"/>'
               f'<polyline points="{" ".join(f"{px:.1f},{py:.1f}" for px, py in trend)}" fill="none" stroke="{ink}" '
               f'stroke-width="1.5" stroke-linejoin="round" shape-rendering="geometricPrecision"/>')
    for px, py in trend[-1:]:
        out.append(f'<rect x="{px - 2.5:.1f}" y="{py - 2.5:.1f}" width="5" height="5" fill="{ink}"/>')

    out.append(f'<rect x="{cx0}" y="{cy1}" width="{cx1 - cx0}" height="2" fill="{theme["border"]}"/>')
    for i, (d, _) in enumerate(days):
        if d.day == 1 or d.day % 5 == 0 or d.day == len(days):
            out.append(f'<text x="{round(cx0 + (i + 0.5) * pitch)}" y="{cy1 + 16}" text-anchor="middle" '
                       f'font-size="10" fill="{ink if d == today else muted}">{d.day}</text>')

    # The weekday panel: one row per weekday over the chart's height, the busiest in solid green.
    sx0 = right - SIDE_W
    out.append(f'<rect x="{sx0 - SIDE_GAP / 2:.0f}" y="{cy0 - 34}" width="1" height="{CHART_H + 50}" fill="url(#m0)"/>'
               f'<text x="{sx0}" y="{cy0 - 22}" font-size="10" fill="{muted}">weekday load &#183; 52w avg</text>')
    busiest = max(range(7), key=lambda i: load[i])
    row_h = (CHART_H + 12) / 6  # first row on the y axis' top label, last on the day numbers
    label_w, value_w = 30, 40
    track = SIDE_W - label_w - value_w
    for i, (name, value) in enumerate(zip(WEEKDAYS, load)):
        base = cy0 + 4 + row_h * i
        w = max(round(track * value / max(load) / 4) * 4, 4) if max(load) else 4
        hot = i == busiest
        out.append(f'<text x="{sx0}" y="{base:.1f}" font-size="10" fill="{ink if hot else muted}">{name}</text>'
                   f'<rect x="{sx0 + label_w}" y="{base - 8:.1f}" width="{track}" height="8" fill="url(#m0)"/>'
                   f'<rect x="{sx0 + label_w}" y="{base - 8:.1f}" width="{w}" height="8" '
                   f'fill="{green if hot else "url(#g2)"}"/>'
                   f'<text x="{right}" y="{base:.1f}" text-anchor="end" font-size="10" fill="{ink if hot else muted}">'
                   f'{value:.1f}</text>')

    height = cy1 + 16 + PAD  # the day numbers' baseline sits on the content edge
    svg = [f'<svg xmlns="http://www.w3.org/2000/svg" width="{WIDTH}" height="{height}" viewBox="0 0 {WIDTH} {height}" '
           f'shape-rendering="crispEdges" font-family="{FONT}" role="img" aria-label="Daily GitHub contributions this month">',
           f'<defs>{patterns(muted, "m")}{patterns(green, "g")}</defs>',
           frame(WIDTH, height, theme), *out, "</svg>"]
    return "\n".join(svg) + "\n"


def main() -> None:
    try:
        calendar_days = fetch_public_calendar()
    except Exception as err:  # keep yesterday's graph rather than fail the workflow
        print("calendar fetch failed, leaving the graph as it is:", err)
        sys.exit(0)
    today = datetime.now(TZ).date()
    days = month_days(calendar_days, today)
    st = stats(calendar_days, days, today)
    load = weekday_load(calendar_days, today)
    print(f"{today:%B %Y}: {st}")
    for name, theme in THEMES.items():
        path = ROOT / f"graph_{name}.svg"
        path.write_text(render(theme, calendar_days, days, st, load, today), encoding="utf-8")
        print("wrote", path.name)


if __name__ == "__main__":
    main()
