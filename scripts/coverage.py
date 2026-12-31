"""Cross-day duplicate check: drops a candidate that reports a news event one
of our own recently published articles already covered.

selection.py's merge_duplicate_stories only compares candidates within one
day's pool, and seen.json only tracks URLs -- so when a second outlet
reports an event days after the first (caught live, 2026-09-29: Chess.com's
write-up of the Total Chess field announcement, four days after we'd
published FIDE's), the late write-up looks brand new and gets drafted as a
near-duplicate.

A name-overlap heuristic (the kind _is_same_story uses within a day) can't
safely do this across days: a recurring event like the weekly Bullet Brawl
shares the same names and event vocabulary every single week, so name
overlap would drop each new week's genuinely new result as a "repeat" of
the last. Telling "same announcement, reported late" from "same event
series, new result" takes actually reading the two, so this asks a model,
once per run, over titles + short summaries only.

Before any of that, a candidate whose URL is already the source (main or
additional) of a recently published article is dropped outright -- no model
needed. Caught live, 2026-09-30: ChessBase's Uzbekistan winners' interview
came back a day after we'd published it under a headline ("The
Anti-Motivator and the Silent Killer") that gave the title comparison
nothing to match on.

Fails open everywhere: a missing API key, an API error, or an unparseable
answer keeps every candidate. A duplicate slipping through costs one
reviewable draft; a wrongly dropped story costs a story nobody sees.
"""

import json
import re
import sys
from datetime import datetime, timedelta, timezone
from pathlib import Path

ARTICLES_DIR = Path(__file__).parent.parent / "src" / "content" / "articles"

# Same model as draft.py's MODEL -- kept in sync by hand because draft.py
# imports selection.py, so selection.py (and this module) can't import it back.
COVERAGE_MODEL = "claude-sonnet-5-6"

LOOKBACK_DAYS = 7
MAX_CANDIDATES_CHECKED = 20
CANDIDATE_SUMMARY_CHARS = 600

SYSTEM_PROMPT = """\
You are the duplicate-story editor for a chess news site. You are given \
(1) articles the site published in the last week and (2) today's candidate \
stories from outside outlets. Identify each candidate that reports the SAME \
specific news event as a published article -- the same announcement, the \
same result, the same incident -- just written up by another outlet or on a \
later day.

Do NOT flag a candidate for merely sharing a topic, a player, a tournament, \
or a recurring event with a published article. A new round of the same \
tournament, a new week of a weekly event (a new Bullet Brawl winner), a \
follow-up development, or a different angle on a shared subject is a \
different story.

One exception to that: a round or mid-event report is also covered if a \
published article already reports that same event's FINAL result (the \
tournament is over and we have covered how it ended) -- the round report \
has gone stale. Caught live 2026-09-30: a round-10 "Uzbekistan lead going \
into the last round" report arrived after we had published the gold medal. \
A second exception: a fuller or later write-up of the SAME single event we \
already covered (same edition, same day -- e.g. a full festival report \
after we published that festival's headline result) is covered too, even \
when it adds side details, unless it reports a new result or development. \
Caught live 2026-10-04: ChessBase's full Judit Polgar festival report \
arrived three days after we had covered the same festival's simul result \
from Chess.com. \
When unsure, do not flag it -- a missed duplicate is \
cheap, a wrongly dropped story is not.

Answer with only a JSON object: {"already_covered": [{"candidate": <number>, \
"published_title": "<exact title of the matching published article>", \
"reason": "<one short sentence>"}]}. Use an empty list when nothing matches."""


def recent_published(today: datetime | None = None) -> list[dict]:
    today = (today or datetime.now(timezone.utc)).date()
    cutoff = today - timedelta(days=LOOKBACK_DAYS)
    entries = []
    for path in ARTICLES_DIR.glob("*.md"):
        text = path.read_text(encoding="utf-8")
        if 'reviewStatus: "published"' not in text:
            continue
        title = re.search(r'^title:\s*"(.*?)"\s*$', text, re.M)
        date = re.search(r'^publishDate:\s*"(\d{4}-\d{2}-\d{2})"\s*$', text, re.M)
        if not title or not date:
            continue
        if datetime.strptime(date.group(1), "%Y-%m-%d").date() < cutoff:
            continue
        social = re.search(r'^socialCopy:\s*"(.*)"\s*$', text, re.M)
        urls = {_norm_url(u) for u in re.findall(r'^\s*(?:-\s*)?sourceUrl:\s*"(.*?)"\s*$', text, re.M)}
        entries.append(
            {"title": title.group(1), "date": date.group(1), "summary": social.group(1) if social else "", "urls": urls}
        )
    entries.sort(key=lambda e: e["date"], reverse=True)
    return entries


def _norm_url(url: str) -> str:
    return url.strip().split("#")[0].split("?")[0].rstrip("/").lower().replace("http://", "https://")


def drop_same_url(scored: list[dict], published: list[dict]) -> list[dict]:
    """Drop any news candidate whose own URL is already a source of a
    published article. Exact matching only, so it can never catch a
    different story by mistake."""
    by_url = {u: entry["title"] for entry in published for u in entry.get("urls", ())}
    kept = []
    for item in scored:
        title = by_url.get(_norm_url(item.get("sourceUrl", ""))) if item["kind"] == "news" else None
        if title:
            print(f"  Dropping already-covered story: {item['sourceName']}: {item['title']}")
            print(f"      already published as '{title}': same source URL")
            continue
        kept.append(item)
    return kept


def _build_prompt(candidates: list[dict], published: list[dict]) -> str:
    lines = ["PUBLISHED ARTICLES (last week):"]
    for entry in published:
        lines.append(f"- [{entry['date']}] {entry['title']} -- {entry['summary']}")
    lines.append("")
    lines.append("TODAY'S CANDIDATES:")
    for i, item in enumerate(candidates, start=1):
        summary = (item.get("summary") or "")[:CANDIDATE_SUMMARY_CHARS]
        lines.append(f"{i}. [{item['sourceName']}, {item.get('publishedAt') or 'undated'}] {item['title']} -- {summary}")
    return "\n".join(lines)


def _parse_covered(text: str, count: int) -> dict[int, dict]:
    start = text.find("{")
    if start == -1:
        raise ValueError("no JSON object in response")
    # Read the first object only: a reply with a note or a second object
    # after it failed to parse (2026-12-12: "Extra data", and the whole
    # cross-day check was skipped on the day Chess.com's backlog came in).
    data, _ = json.JSONDecoder().raw_decode(text[start:])
    covered = {}
    for entry in data.get("already_covered", []):
        number = entry.get("candidate")
        if isinstance(number, int) and 1 <= number <= count:
            covered[number - 1] = entry
    return covered


def drop_already_covered(client, scored: list[dict], published: list[dict] | None = None) -> list[dict]:
    """scored is sorted best-first. Only the top MAX_CANDIDATES_CHECKED
    external candidates are checked (a day selects at most a handful, so
    anything ranked lower is never reached); calendar aggregates are our
    own data, not outlet reporting, and are never checked."""
    published = recent_published() if published is None else published
    scored = drop_same_url(scored, published)
    checked = [item for item in scored if item["kind"] == "news"][:MAX_CANDIDATES_CHECKED]
    if client is None or not checked or not published:
        return scored

    try:
        response = client.messages.create(
            model=COVERAGE_MODEL,
            # Headroom for thinking at low effort, the same lesson as every
            # other call in this pipeline (see verify_claims in draft.py):
            # a tight cap lets thinking eat the whole budget before any text.
            max_tokens=4096,
            output_config={"effort": "low"},
            system=SYSTEM_PROMPT,
            messages=[{"role": "user", "content": _build_prompt(checked, published)}],
        )
        text = "".join(b.text for b in response.content if b.type == "text")
        if response.stop_reason == "max_tokens" or not text:
            raise ValueError(f"no usable answer (stop_reason={response.stop_reason!r})")
        covered = _parse_covered(text, len(checked))
    except Exception as exc:  # noqa: BLE001 -- fail open, see module docstring
        print(f"Cross-day duplicate check skipped ({type(exc).__name__}: {exc}) -- keeping all candidates.", file=sys.stderr)
        return scored

    drop_ids = set()
    for index, entry in covered.items():
        item = checked[index]
        print(f"  Dropping already-covered story: {item['sourceName']}: {item['title']}")
        print(f"      already published as '{entry.get('published_title', '?')}': {entry.get('reason', '')}")
        drop_ids.add(id(item))
    return [item for item in scored if id(item) not in drop_ids]


SUPERSEDED_PROMPT = """\
You are given today's candidate chess news stories. Find any story that is a \
PREVIEW or announcement of an event (looking ahead: "returns on", "starts \
tomorrow", "who is playing") when ANOTHER story in the same list already \
reports that same event's RESULT -- a final result OR any round report of the \
event (round 1 included). Once a round has been played, a preview or \
"kicks off" piece is stale and should be dropped. Also flag a report on an EARLIER \
day or round of an event when another story in the list reports a LATER day or \
round, or the final result, of the same event and covers the same section; a \
joint report on the open and women's events covers both. A different \
edition or a different event does not count. When unsure, do not flag it. \
(Caught 2026-12-31: the women's World Blitz day one report was drafted next to \
the final result. Caught 2026-10-18: ChessBase's European Club Cup preview was kept alongside \
Chess.com's round 1 report.)

Answer with only a JSON object: {"stale_previews": [{"candidate": <number>, \
"result_candidate": <number>, "reason": "<one short sentence>"}]}. Use an \
empty list when nothing matches."""


def drop_superseded_previews(client, scored: list[dict]) -> list[dict]:
    """Same-batch counterpart to drop_already_covered: a preview and its own
    result can arrive together (caught live 2026-10-03: "Freestyle Friday
    Returns October 2" was drafted alongside the October 2 result). They are
    different stories, so neither the merge check nor the published-article
    check catches it. Fails open like the rest of this module."""
    checked = [item for item in scored if item["kind"] == "news"][:MAX_CANDIDATES_CHECKED]
    if client is None or len(checked) < 2:
        return scored
    lines = []
    for i, item in enumerate(checked, start=1):
        summary = (item.get("summary") or "")[:CANDIDATE_SUMMARY_CHARS]
        lines.append(f"{i}. [{item['sourceName']}, {item.get('publishedAt') or 'undated'}] {item['title']} -- {summary}")
    try:
        response = client.messages.create(
            model=COVERAGE_MODEL,
            max_tokens=4096,
            output_config={"effort": "low"},
            system=SUPERSEDED_PROMPT,
            messages=[{"role": "user", "content": "\n".join(lines)}],
        )
        text = "".join(b.text for b in response.content if b.type == "text")
        start, end = text.find("{"), text.rfind("}")
        flagged = json.loads(text[start : end + 1]).get("stale_previews", []) if start != -1 else []
    except Exception as exc:  # noqa: BLE001 -- fail open
        print(f"Stale-preview check skipped ({type(exc).__name__}: {exc}) -- keeping all candidates.", file=sys.stderr)
        return scored
    drop_ids = set()
    for entry in flagged:
        n, r = entry.get("candidate"), entry.get("result_candidate")
        if isinstance(n, int) and 1 <= n <= len(checked) and n != r:
            item = checked[n - 1]
            print(f"  Dropping stale preview or earlier report: {item['sourceName']}: {item['title']}")
            print(f"      result already in today's batch: {entry.get('reason', '')}")
            drop_ids.add(id(item))
    return [item for item in scored if id(item) not in drop_ids]
