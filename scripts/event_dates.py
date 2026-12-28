"""What the events calendar needs looked up (user's call, 2026-12-28: dates
must be filled in once they are announced). The Monday morning check runs this,
looks each listed event up, and updates its page or data/chess-calendar.json.

    python3 scripts/event_dates.py [YYYY-MM-DD]
"""

from __future__ import annotations

import json
import re
import sys
from html import unescape
from datetime import date, timedelta
from pathlib import Path

import requests
import yaml

FIDE_CALENDAR = "https://calendar.fide.com/calendar_server.php"
ROOT = Path(__file__).resolve().parent.parent
SOON = timedelta(days=60)  # dates and venue confirmed once more
RESULTS = timedelta(days=14)  # results page needed for event_watch.py
FRESH = timedelta(days=30)


def _day(value) -> date | None:
    return value if isinstance(value, date) else date.fromisoformat(value) if value else None


def to_check(today: date, events_dir: Path, calendar: dict) -> list[tuple[str, str]]:
    """(event, what to look up), in the order worth doing."""
    out: list[tuple[str, str]] = []
    dated = {r["event"] for r in calendar["events"] if r.get("event")}
    pages = {}
    for path in sorted(events_dir.glob("*.md")):
        page = yaml.safe_load(path.read_text(encoding="utf-8").split("\n---", 1)[0].lstrip("-"))
        if page.get("reviewStatus") == "published":
            pages[path.stem] = page

    for row in calendar["undated"]:
        out.append((row["name"], f"no dates yet ({row['when']}, {row['place']})"))
    for row in calendar["events"]:
        if _day(row["end"]) >= today:
            if "tentative" in row["place"].lower():
                out.append((row["name"], f"tentative dates, {row['start']} to {row['end']}: confirmed or moved?"))
            elif "announced" in row["place"].lower():
                out.append((row["name"], f"{row['start']}: host still to come"))
    undated = {r.get("event") for r in calendar["undated"]}
    for slug, page in pages.items():
        edition = page.get("nextEdition") or {}
        start, end = _day(edition.get("start")), _day(edition.get("end"))
        if end and end < today and slug not in undated:
            out.append((page["name"], "last edition is over: next dates?"))
        elif start and today <= start <= today + SOON and today - _day(edition["checked"]) > FRESH:
            out.append((page["name"], f"starts {start}: confirm dates and venue (last checked {edition['checked']})"))
        elif not start and slug not in undated | dated:
            out.append((page["name"], "no dates on its page"))
        if start and today <= start <= today + RESULTS and not edition.get("resultsUrl"):
            out.append((page["name"], f"starts {start}: add resultsUrl (Chess-Results or Lichess)"))
    if today >= date(calendar["year"], 11, 15):
        out.append((f"Calendar {calendar['year'] + 1}", "collect next year's dates; the page moves on at New Year"))
    return out


def fide_calendar(year: int) -> list[str]:
    """FIDE's main events for the year as text lines. The page loads its list
    with this request, so reading the page itself gives nothing (2026-12-28).
    Official, but not always current: an organiser's newer notice wins."""
    reply = requests.post(
        FIDE_CALENDAR,
        data={"country": "all", "name_filter": "", "event_type": "all", "time_control": "all",
              "page": year, "cat_cont[]": 0, "id": "", "show": "showYear"},
        headers={"User-Agent": "Mozilla/5.0", "X-Requested-With": "XMLHttpRequest"},
        timeout=40,
    )
    reply.raise_for_status()
    text = unescape(re.sub(r"<[^>]+>", "\n", re.sub(r"(?s)<(script|style).*?</\1>", "", reply.text)))
    lines = [" ".join(line.split()) for line in text.splitlines()]
    return [line for line in lines if line]


def main() -> None:
    today = date.fromisoformat(sys.argv[1]) if len(sys.argv) > 1 else date.today()
    calendar = json.loads((ROOT / "data" / "chess-calendar.json").read_text(encoding="utf-8"))
    items = to_check(today, ROOT / "src" / "content" / "events", calendar)
    print(f"{len(items)} calendar item(s) to look up on {today}:")
    for name, what in items:
        print(f"  {name}: {what}")
    try:
        lines = fide_calendar(calendar["year"])
    except requests.RequestException as exc:
        print(f"FIDE's calendar couldn't be read ({exc}); open it in a browser.")
        return
    print(f"\nFIDE's main events calendar {calendar['year']}, to compare with ours:")
    print("\n".join(lines))


if __name__ == "__main__":
    main()
