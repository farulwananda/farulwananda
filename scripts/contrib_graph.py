"""Renders the contributions of the last 30 days: graph_light.svg and graph_dark.svg.

Every day is a stack of squares, and the traveler stands on today, with the cat beside it.
Beside it, how much each weekday carries over the last 52 weeks.

Usage: python scripts/contrib_graph.py
"""
import sys
from datetime import date, timedelta
from pathlib import Path

from common import WIDTH, fetch_public_calendar, themes, today
from draw import CAT, PAD, TILE, TRAVELER, Card

ROOT = Path(__file__).resolve().parent.parent
DAYS = 30
WEEKDAYS = ["Mon", "Tue", "Wed", "Thu", "Fri", "Sat", "Sun"]
ROWS = 12  # squares in the tallest stack
CELL = 14
PITCH = 20
DOT = 3  # of the traveler and the cat


def weekday_load(calendar: dict[date, int], day: date) -> list[float]:
    """Average contributions per weekday, Monday first, over the 52 weeks up to `day`."""
    totals = [0] * 7
    for i in range(52 * 7):
        one = day - timedelta(days=i)
        totals[one.weekday()] += calendar.get(one, 0)
    return [total / 52 for total in totals]


def streak(calendar: dict[date, int], day: date) -> int:
    """Days in a row. Today counts once it has something; until then the count ends yesterday."""
    if not calendar.get(day):
        day -= timedelta(days=1)
    count = 0
    while calendar.get(day):
        count += 1
        day -= timedelta(days=1)
    return count


def render(theme: dict, calendar: dict[date, int], day: date) -> str:
    days = [day - timedelta(days=i) for i in range(DAYS - 1, -1, -1)]
    counts = [calendar.get(one, 0) for one in days]
    before = sum(calendar.get(one - timedelta(days=DAYS), 0) for one in days)
    total, peak = sum(counts), max(max(counts), 1)
    best = days[counts.index(max(counts))]
    right = WIDTH - PAD

    tiles_y = 142
    top = tiles_y + TILE + 78  # room for the traveler on a tall stack
    ground = top + ROWS * CELL
    card = Card(WIDTH, ground + 40 + PAD, f"{total} contributions on GitHub in the last {DAYS} days")
    card.panel(theme)
    card.sign(PAD, 32, f"The last {DAYS} days", "Contributions", theme)

    change = f"{'up' if total >= before else 'down'} {abs(total - before) / before:.0%}" if before else "from nothing"
    card.tiles(tiles_y, [
        ("flame", f"{total:,}", f"{change} on before"),
        ("crown", f"{max(counts)}", f"best day, {best:%b} {best.day}"),
        ("sun", f"{sum(1 for n in counts if n)}", f"active days of {DAYS}"),
        ("chain", f"{streak(calendar, day)}", "days in a row now"),
    ], theme)

    def height(count: int) -> int:
        return max(1, round(ROWS * count / peak)) if count else 0

    for i, (one, count) in enumerate(zip(days, counts)):
        x = PAD + i * PITCH
        tall = height(count)
        # An empty day is a stone on the ground.
        if not count:
            card.rect(x + 4, ground - 5, CELL - 6, 5, theme["tile"])
        for row in range(tall):
            shade = theme["accent"] if one == day else theme["ramp"][min(3, row * 4 // ROWS)]
            card.rect(x, ground - (row + 1) * CELL + 2, CELL + 2, CELL - 2, shade)
        card.add(f'<rect x="{x}" y="{top}" width="{PITCH}" height="{ground - top}" fill="transparent">'
                 f'<title>{one:%b} {one.day}: {count} contribution{"" if count == 1 else "s"}</title></rect>')
        if one.day == 1 or i % 7 == 1:
            card.text(x + 8, ground + 32, f"{one:%b} {one.day}" if one.day == 1 or i == 1 else str(one.day), 15, theme["soft"], "pixel", "middle")
    card.rect(PAD - 4, ground + 2, DAYS * PITCH + 46, 6, theme["night"])

    def stand(rows: list[str], middle: float, feet: float, colours: dict[str, str], beat: str) -> None:
        """Somebody who breathes."""
        x, y = middle - len(rows[0]) * DOT / 2, feet - len(rows) * DOT
        card.add(f'<g><animateTransform attributeName="transform" type="translate" values="0 0;0 {DOT}" '
                 f'calcMode="discrete" dur="{beat}" repeatCount="indefinite"/>')
        card.picture(round(x), round(y) - DOT, rows, colours, DOT)
        card.add("</g>")

    end = PAD + DAYS * PITCH
    stand(CAT, end + 18, ground + 2, {"o": "#ff8a2b", "#": "#08333b", "c": theme["soft"]}, "1.7s")
    stand(TRAVELER, end - PITCH + 11, ground - height(counts[-1]) * CELL + 2, {"#": "#08333b", "c": "#f7fffd", "o": "#ff8a2b", "y": "#ffc83d"}, "1.3s")

    # The weekdays, the busiest in the warm colour.
    load = weekday_load(calendar, day)
    side = end + 66
    card.text(side, top - 26, "A usual week", 17, theme["soft"], "pixel")
    step = (ground - top + 12) / 7
    squares = (right - side - 50 - 30) // 12
    for i, (name, value) in enumerate(zip(WEEKDAYS, load)):
        y = top + i * step
        full = round(squares * value / max(load)) if max(load) else 0
        card.text(side, y + 13, name, 16, theme["ink"], "pixel")
        for cell in range(squares):
            hot = theme["accent"] if value == max(load) else theme["ramp"][2]
            card.rect(side + 50 + cell * 12, y, 10, 14, hot if cell < full else theme["faint"])
        card.text(right, y + 13, f"{value:.0f}", 16, theme["ink"], "pixel", "end")
    return card.svg()


def main() -> None:
    try:
        calendar = fetch_public_calendar()
    except Exception as err:  # keep yesterday's graph rather than fail the workflow
        print("calendar fetch failed, leaving the graph as it is:", err)
        sys.exit(0)
    day = today()
    for name, theme in themes(day).items():
        (ROOT / f"graph_{name}.svg").write_text(render(theme, calendar, day), encoding="utf-8")
        print(f"wrote graph_{name}.svg")


if __name__ == "__main__":
    main()
