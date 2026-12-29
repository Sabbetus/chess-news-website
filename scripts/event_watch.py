"""What was played in the events that have a page here, and whether we have
covered it (user's call, 2026-12-27: we follow every event with a page, and
write the report ourselves when no source has one -- the Rilton Cup's first
round was in none of our feeds).

Prints, for each event page whose current edition is on (or ended in the
last two days): the latest results and standings, from Chess-Results when
the page names the tournament there, else from the Lichess broadcast, and our
own articles of the last three days naming the event. The morning review
runs it after the pipeline and writes what is missing.

    python3 scripts/event_watch.py [YYYY-MM-DD]

Best effort: an event whose results can't be read is listed as such, never
left out.
"""

from __future__ import annotations

import html
import re
import sys
from datetime import date, datetime, timedelta, timezone
from pathlib import Path

import requests
import yaml

ROOT = Path(__file__).resolve().parent.parent
EVENTS = ROOT / "src" / "content" / "events"
ARTICLES = ROOT / "src" / "content" / "articles"
HEADERS = {"User-Agent": "Mozilla/5.0 (compatible; ChessHerald/1.0; +https://chessherald.com/contact/)"}
AFTER_DAYS = 2
BOARDS = 30
PLACES = 20


def _day(value) -> date | None:
    if value is None:
        return None
    return value if isinstance(value, date) else date.fromisoformat(str(value)[:10])


def live_events(today: date, events: Path = EVENTS) -> list[dict]:
    out = []
    for path in sorted(events.glob("*.md")):
        page = yaml.safe_load(path.read_text(encoding="utf-8").split("\n---", 1)[0].lstrip("-\n"))
        edition = page.get("nextEdition") or {}
        start = _day(edition.get("start"))
        end = _day(edition.get("end")) or start
        if start and start <= today <= end + timedelta(days=AFTER_DAYS):
            out.append({
                "slug": path.stem, "name": page["name"], "start": start, "end": end,
                "names": [page["name"], *(page.get("aliases") or [])],
                "tnr": chess_results_id(edition), "tour": lichess_tour_id(edition),
                "listed": bool(edition.get("standings")),
            })
    return out


def chess_results_id(edition: dict) -> str | None:
    """The Chess-Results number: from resultsUrl, else from our tournament
    calendar's address, which ends in it."""
    for url in (edition.get("resultsUrl"), edition.get("sourceUrl")):
        m = re.search(r"chess-results\.com/tnr(\d+)|chesstournamentcalendar\.com/tournament/[^/]*?-(\d+)/?$", url or "")
        if m:
            return m.group(1) or m.group(2)
    return None


def lichess_tour_id(edition: dict) -> str | None:
    m = re.search(r"lichess\.org/broadcast/[^/]+/(\w{8})/?$", edition.get("resultsUrl") or "")
    return m.group(1) if m else None


def table_rows(page: str) -> list[list[str]]:
    """The rows of a Chess-Results result table, from its header row on."""
    rows, started = [], False
    for row in re.findall(r"(?s)<tr[^>]*>((?:(?!<tr).)*?)</tr>", page):
        cells = [html.unescape(re.sub(r"<[^>]+>", "", c)).strip() for c in re.findall(r"(?s)<t[dh][^>]*>(.*?)</t[dh]>", row)]
        if cells and cells[0] in ("Bo.", "Rk.", "Rk", "No."):
            started = True
        if started and len(cells) > 4:
            rows.append(cells)
    return rows


def _table(tnr: str, art: int, rd: int, limit: int) -> list[str]:
    r = requests.get(f"https://chess-results.com/tnr{tnr}.aspx?lan=1&art={art}&rd={rd}&zeilen=99999", headers=HEADERS, timeout=30)
    r.raise_for_status()
    return [" | ".join(c for c in cells if c) for cells in table_rows(r.text)[: limit + 1]]


def chess_results(tnr: str) -> str | None:
    r = requests.get(f"https://chess-results.com/tnr{tnr}.aspx?lan=1", headers=HEADERS, timeout=30)
    r.raise_for_status()
    ranked = [int(n) for n in re.findall(r"art=1&(?:amp;)?rd=(\d+)", r.text)]
    paired = [int(n) for n in re.findall(r"art=2&(?:amp;)?rd=(\d+)", r.text)]
    if not ranked:
        return None
    last = max(ranked)
    out = [f"Chess-Results: https://chess-results.com/tnr{tnr}.aspx?lan=1&art=2&rd={last}", f"Round {last}, top boards:"]
    out += _table(tnr, 2, last, BOARDS)
    out += [f"Standings after round {last}:"] + _table(tnr, 1, last, PLACES)
    if paired and max(paired) > last:
        out += [f"Round {last + 1}, pairings or results so far:"] + _table(tnr, 2, last + 1, 10)
    return "\n".join(out)


def lichess(event: dict, today: date) -> str | None:
    """Rounds of the last two days from the event's Lichess broadcast. The
    name search can hit a namesake (the Austrian Bundesliga for the German),
    so the broadcast's own name is printed, and resultsUrl settles it."""
    from broadcast_facts import _games, _get, _tour_ids

    around = datetime(today.year, today.month, today.day, 12, tzinfo=timezone.utc)
    ids = [event["tour"]] if event["tour"] else _tour_ids(f"{event['name']} {event['start'].year}", around)
    since = (around - timedelta(days=2, hours=12)).timestamp() * 1000
    out = []
    for tour_id in ids:
        r = _get(f"https://lichess.org/api/broadcast/{tour_id}", accept="application/json")
        if r is None:
            continue
        data = r.json()
        label = f"Lichess broadcast: {data['tour']['name']} ({data['tour'].get('url', tour_id)})"
        recent = [x for x in data.get("rounds", []) if (x.get("startsAt") or 0) >= since and (x.get("finished") or x.get("ongoing"))]
        out.append(label + ("" if recent else ": no round in the last two days."))
        for round_ in recent[-2:]:
            pgn = _get(f"https://lichess.org/api/broadcast/round/{round_['id']}.pgn")
            if pgn is not None:
                out += [f"{round_['name']} ({'finished' if round_.get('finished') else 'in progress'}):", *_games(pgn.text)[:BOARDS]]
    return "\n".join(out) or None


def our_articles(event: dict, today: date, articles: Path = ARTICLES) -> list[str]:
    since = (today - timedelta(days=3)).isoformat()
    out = []
    for path in articles.glob("*.md"):
        text = path.read_text(encoding="utf-8")
        m = re.search(r'^publishDate:\s*"(\d{4}-\d{2}-\d{2})"', text, re.M)
        if not m or m.group(1) < since:
            continue
        title = re.search(r'^title:\s*"(.*)"', text, re.M)
        if any(n.lower() in text.lower() for n in event["names"]):
            out.append(f"{m.group(1)} {title.group(1) if title else path.stem} ({path.stem})")
    return sorted(out)


def main() -> None:
    today = date.fromisoformat(sys.argv[1]) if len(sys.argv) > 1 else datetime.now(timezone.utc).date()
    events = live_events(today)
    if not events:
        print("No event with a page is being played.")
    for event in events:
        print(f"\n=== {event['name']} ({event['start']} to {event['end']}) -- /events/{event['slug']}/")
        found = None
        try:
            if event["tnr"]:
                found = chess_results(event["tnr"])
                if found and event["tour"]:
                    # Chess-Results has every result, the broadcast the moves.
                    found += f"\nMoves (for a board): https://lichess.org/api/broadcast/{event['tour']}.pgn"
            if not found:
                found = lichess(event, today)
        except Exception as exc:  # noqa: BLE001 -- one event never stops the rest
            print(f"Results lookup failed: {exc}")
        print(found or "No results found: look them up by hand.")
        if not (event["tnr"] or event["listed"]):
            print("NO STANDINGS ON THE EVENT PAGE: add nextEdition.standings (label, Chess-Results url).")
        ours = our_articles(event, today)
        print("Our articles naming it, last three days:" if ours else "NOT COVERED by us in the last three days.")
        for line in ours:
            print("  " + line)


if __name__ == "__main__":
    main()
