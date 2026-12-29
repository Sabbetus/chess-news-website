"""Standings for the pages of events being played right now.

User's call, 2026-12-29: while an event is on, its page opens with the current
top 10 and our newest reports. Runs in deploy.yml before every build (the site
rebuilds every hour or two) and writes data/live-standings.json, which is not
committed. The tables are Chess-Results' own, in its tiebreak order: those
listed in the page's `nextEdition.standings` ({label, url}), else the event's
one tournament, after the last round whose games all have a result. A table that can't be read is taken from the published site
when that copy is under MAX_AGE_HOURS old; with nothing at all the page simply
shows no table. Never fails a build.
"""

import html
import json
import re
import sys
from datetime import datetime, timedelta, timezone
from pathlib import Path

import requests
import yaml

import event_watch

ROOT = Path(__file__).resolve().parent.parent
OUT = ROOT / "data" / "live-standings.json"
PUBLISHED = "https://chessherald.com/live-standings.json"
TOP = 10
MAX_AGE_HOURS = 20


def wanted(slug: str, tnr: str | None, events: Path = event_watch.EVENTS) -> list[dict]:
    """[{label, url}] of the tables to show for one event."""
    page = yaml.safe_load((events / f"{slug}.md").read_text(encoding="utf-8").split("---")[1])
    listed = (page.get("nextEdition") or {}).get("standings") or []
    if listed:
        return [{"label": s["label"], "url": s["url"]} for s in listed]
    return [{"label": "", "url": f"https://chess-results.com/tnr{tnr}.aspx"}] if tnr else []


def parse(page: str) -> dict | None:
    """{round, final, rows} of an individual standings page; None before the
    first round is ranked, and for team tables, which have no Name column."""
    m = re.search(r"(Final Ranking|Rank) after (?:Round )?(\d+)", html.unescape(page))
    rows = event_watch.table_rows(page)
    if not m or int(m.group(2)) == 0 or len(rows) < 2 or "Name" not in rows[0] or "Pts." not in rows[0]:
        return None
    head = rows[0]
    name, pts = head.index("Name"), head.index("Pts.")
    fed = head.index("FED") if "FED" in head else None
    rating = next((head.index(k) for k in ("RtgI", "Rtg") if k in head), None)
    out = []
    for r in rows[1:TOP + 1]:
        if len(r) != len(head) or not r[0].isdigit():
            return None
        out.append({
            "rank": int(r[0]),
            "title": r[name - 1] if re.fullmatch(r"W?[GIFC]M|W?NM|AGM|AFM", r[name - 1]) else "",
            "name": " ".join(reversed(r[name].split(", ", 1))),
            "fed": r[fed] if fed is not None else "",
            "rating": r[rating] if rating is not None else "",
            "points": re.sub(r"^0(?=½)", "", re.sub(r",5$", "½", r[pts])),
        })
    return {"round": int(m.group(2)), "final": m.group(1) == "Final Ranking", "rows": out}


def round_open(page: str) -> bool:
    """True while a pairings page has a game without a result. A bye or an
    unpaired player has none either, and doesn't count."""
    rows = event_watch.table_rows(page)
    head = next((r for r in rows if "Result" in r and r.count("Pts.") == 2), None)
    if not head:
        return False
    result = head.index("Result")
    for r in rows[rows.index(head) + 1:]:
        if len(r) != len(head) or not r[0].isdigit():
            continue
        if not r[result] and any(c.isalpha() for c in "".join(r[result + 1:])) \
                and not {"bye", "not paired"} & set(r):
            return True
    return False


def read(url: str) -> dict | None:
    """The table after the last completed round: Chess-Results ranks a round
    while its games are still going (user's call, 2026-12-29)."""
    tnr = re.search(r"tnr(\d+)", url)
    if not tnr:
        return None

    def get(query: str) -> str:
        r = requests.get(f"https://chess-results.com/tnr{tnr.group(1)}.aspx?lan=1&{query}&zeilen=99999",
                         headers=event_watch.HEADERS, timeout=30)
        r.raise_for_status()
        return r.text

    table = parse(get("art=1"))
    if not table or not round_open(get(f"art=2&rd={table['round']}")):
        return table
    last = table["round"] - 1
    earlier = parse(get(f"art=1&rd={last}")) if last else None
    return earlier if earlier and earlier["round"] == last else None


def published(now: datetime) -> dict:
    """url -> table on the live site, the ones that aren't too old."""
    try:
        r = requests.get(PUBLISHED, headers=event_watch.HEADERS, timeout=20)
        r.raise_for_status()
        limit = (now - timedelta(hours=MAX_AGE_HOURS)).strftime("%Y-%m-%dT%H:%M:%SZ")
        return {t["url"]: t for tables in r.json().values() for t in tables if t["updatedAt"] >= limit}
    except (requests.RequestException, ValueError, KeyError, TypeError, AttributeError):
        return {}


def build(events: list[dict], now: datetime, fetch=read, old=published) -> dict:
    out, backup = {}, None
    for event in events:
        tables = []
        for want in wanted(event["slug"], event["tnr"]):
            try:
                table = fetch(want["url"])
            except (requests.RequestException, ValueError, IndexError) as exc:
                print(f"Standings for {event['slug']} not read: {type(exc).__name__}", file=sys.stderr)
                backup = old(now) if backup is None else backup
                if want["url"] in backup:
                    tables.append({**backup[want["url"]], "label": want["label"]})
                continue
            if table:
                tables.append({**want, "updatedAt": now.strftime("%Y-%m-%dT%H:%M:%SZ"), **table})
        if tables:
            out[event["slug"]] = tables
    return out


def main() -> None:
    now = datetime.now(timezone.utc)
    data = {}
    try:
        data = build(event_watch.live_events(now.date()), now)
    except Exception as exc:  # noqa: BLE001 -- the site is built either way
        print(f"Live standings failed: {type(exc).__name__}: {exc}", file=sys.stderr)
    OUT.write_text(json.dumps(data, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
    for slug, tables in data.items():
        print(f"{slug}: " + ", ".join(f"{t['label'] or 'standings'} after round {t['round']}" for t in tables))


if __name__ == "__main__":
    main()
