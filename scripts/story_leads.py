"""Raw material for stories of our own: posts on X, Reddit and Threads.

User's call, 2026-12-29 (two-week trial): People stories bring the clicks,
and many never reach the news sites we read. This job runs beside the daily
pipeline and prints the posts to its log; the morning review picks at most
one story a day, checks it against the person's own words or a second source,
and writes it by hand (rule in CLAUDE.md). Nothing here writes an article.

X: the wider list in data/story-sources.json, half of it each day, through fxtwitter (it answers GitHub's runners, not our sessions). Reddit and
Threads: Apify, whose free plan is shared with another project, so each run
has a cost cap and nothing starts once the month's usage passes a limit, or
when the usage can't be read. Every source is best effort.
"""

import json
import os
import sys
import time
from datetime import datetime, timezone
from pathlib import Path

import requests

import x_watch

ROOT = Path(__file__).resolve().parent.parent
SOURCES_PATH = ROOT / "data" / "story-sources.json"
APIFY = "https://api.apify.com/v2"
WINDOW_HOURS = 30  # a day, with some overlap for a late run
MIN_CHARS = 60
MAX_TEXT = 420
MAX_PER_ACCOUNT = 6
MAX_X_POSTS = 170
X_MINUTES = 15
# The mirror answers only some requests when there are many (2026-12-29: 19 of
# 96 accounts, FIDE's own among the silent), so silent accounts are asked again
# in later passes until the time is up.
X_PAUSE = 6


def fetch_once(handle: str) -> list[dict]:
    """One short try: x_watch's waits between retries are for a short list."""
    try:
        r = requests.get(x_watch.STATUSES_URL.format(handle=handle), headers={"User-Agent": x_watch.USER_AGENT}, timeout=10)
        return (r.json().get("results") or []) if r.status_code == 200 else []
    except (requests.RequestException, ValueError):
        return []


def todays_handles(wide: list[str], day: int) -> list[str]:
    """Half of the wide list, the other half tomorrow. The accounts of
    data/x-accounts.json are not read here: the daily pipeline reads them and
    saves their posts in data/x-posts.json."""
    known = {a["handle"].lower() for a in x_watch.load_accounts()}
    return [h for i, h in enumerate(h for h in wide if h.lower() not in known) if i % 2 == day % 2]


def x_posts(handles: list[str], fetch=fetch_once, pause: float = X_PAUSE, minutes: float = X_MINUTES,
            passes: int = 6) -> tuple[list[dict], list[str]]:
    """The window's posts, own, reposted and quoted, most liked first, and the
    accounts that never answered."""
    cutoff = time.time() - WINDOW_HOURS * 3600
    stop = time.time() + minutes * 60
    best, waiting = {}, list(handles)
    for _ in range(passes):
        silent = []
        for handle in waiting:
            raw = fetch(handle) if time.time() < stop else []
            if not raw:
                silent.append(handle)
            likes = {}
            for item in raw:
                for post in (item, item.get("quote")):
                    if isinstance(post, dict) and post.get("id"):
                        likes[str(post["id"])] = int(post.get("likes") or 0) + 2 * int(post.get("replies") or 0)
            posts = [p for p in x_watch.normalize(raw, {"handle": handle, "kind": "person"})
                     if p["ts"] >= cutoff and len(p["text"]) >= MIN_CHARS]
            for p in posts:
                p["heat"] = likes.get(p["id"], 0)
            for p in sorted(posts, key=lambda p: -p["heat"])[:MAX_PER_ACCOUNT]:
                best.setdefault(p["id"], p)
            if time.time() < stop:
                time.sleep(pause)
        waiting = silent
        if not waiting or time.time() >= stop:
            break
    return sorted(best.values(), key=lambda p: -p["heat"])[:MAX_X_POSTS], waiting


def month_usage(token: str) -> float | None:
    """USD used in the current Apify month, or None when it can't be read."""
    try:
        r = requests.get(f"{APIFY}/users/me/limits", headers={"Authorization": f"Bearer {token}"}, timeout=30)
        r.raise_for_status()
        return float(r.json()["data"]["current"]["monthlyUsageUsd"])
    except (requests.RequestException, ValueError, KeyError, TypeError) as exc:
        print(f"  Apify usage could not be read ({type(exc).__name__}).")
        return None


def due(source: dict, used: float | None, weekday: int, any_day: bool = False) -> str:
    """Why a paid source is skipped today; "" when it runs."""
    if weekday not in source["days"] and not any_day:
        return "not one of its days"
    if used is None:
        return "month's usage unknown"
    if used >= source["stopAtMonthlyUsd"]:
        return f"${used:.2f} used this month, limit ${source['stopAtMonthlyUsd']:.2f}"
    return ""


def apify_items(source: dict, token: str) -> list[dict]:
    r = requests.post(
        f"{APIFY}/acts/{source['actor']}/run-sync-get-dataset-items",
        params={"maxTotalChargeUsd": source["maxRunUsd"], "timeout": 240},
        headers={"Authorization": f"Bearer {token}"}, json=source["input"], timeout=300,
    )
    r.raise_for_status()
    items = r.json()
    return items if isinstance(items, list) else []


def first(item: dict, *keys: str) -> str:
    for key in keys:
        value = item.get(key)
        if value not in (None, "", [], {}):
            return str(value)
    return ""


def line(item: dict) -> str | None:
    """One Reddit or Threads post as a line; None for a blocked or empty one."""
    author = first(item, "author", "username", "authorUsername")
    text = " -- ".join(t for t in (first(item, "title"), first(item, "selfText", "body", "text", "caption")) if t)
    text = " ".join(text.split())
    if not text or x_watch.is_blocked(author, "", text):
        return None
    heat = f"{first(item, 'score', 'ups', 'likeCount', 'likes') or 0} likes, {first(item, 'numComments', 'commentCount', 'replyCount', 'comments') or 0} replies"
    return f"[{heat}] {author}: {text[:MAX_TEXT]} | {first(item, 'permalink', 'url', 'postUrl')}"


def main() -> None:
    sources = json.loads(SOURCES_PATH.read_text())
    now = datetime.now(timezone.utc)
    handles = todays_handles(sources["x"], now.toordinal())
    token = os.environ.get("APIFY_TOKEN", "").strip()
    weekday = now.weekday()
    used = month_usage(token) if token else None
    for name in ("reddit", "threads"):
        print(f"\n=== {name.upper()} ===")
        reason = "no APIFY_TOKEN" if not token else due(sources[name], used, weekday, os.environ.get("EVERY_SOURCE") == "true")
        if reason:
            print(f"Skipped: {reason}.")
            continue
        try:
            items = apify_items(sources[name], token)
        except (requests.RequestException, ValueError) as exc:
            # Never the message: it can hold the request's address.
            print(f"Failed: {type(exc).__name__} {getattr(getattr(exc, 'response', None), 'status_code', '')}")
            continue
        lines = [x for x in map(line, items) if x]
        print(f"{len(lines)} of {len(items)} item(s)" + (f"; fields: {sorted(items[0])}" if items and not lines else ""))
        print("\n".join(lines))
    if token and used is not None:
        print(f"\nApify used this month before today's runs: ${used:.2f}")

    if os.environ.get("SKIP_X") == "true":
        return
    print("\n=== X ===", flush=True)
    posts, silent = x_posts(handles)
    print(f"{len(posts)} post(s) from {len(handles) - len(silent)}/{len(handles)} account(s). Silent: {', '.join(silent) or 'none'}")
    for p in posts:
        via = f" (via {p['via']})" if p["via"] else ""
        print(f"[{p['heat']}] @{p['handle']} {p['name']}{via}: {' '.join(p['text'].split())[:MAX_TEXT]} | {p['url']}")


if __name__ == "__main__":
    sys.exit(main())
