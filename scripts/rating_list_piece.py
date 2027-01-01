"""Write the monthly FIDE rating-list piece from our own data.

FIDE publishes its lists on the 1st, and the outlets don't always write it
up in time (2026-12-01: the December list was in data/fide-top100.json by
07:42 and no source had a story; user's call: write it ourselves). On the
1st-3rd of a month, when the data holds this month's list and no article of
ours (published or drafted) covers it yet, this drafts one from the data:
the open top 10 with changes, the biggest movers in the top 100, new
entries, and the women's, junior, girls, rapid and blitz leaders.

Runs after draft.py (so today's news drafts count as coverage) and writes a
draft that goes through the morning review like every other piece. The
article carries `ratingListPeriod: "YYYY-MM"`, so a later run the same
month skips.
"""

from __future__ import annotations

import json
import re
import sys
from datetime import datetime, timezone
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))


from model_client import make_client  # noqa: E402
from draft import ARTICLES_DIR, MODEL, RANKINGS_LINE, RUN_REPORT_PATH, slugify, used_image_source_urls  # noqa: E402
from wording import clean_article  # noqa: E402
from images import fallback_image  # noqa: E402

ROOT = Path(__file__).resolve().parent.parent
DATA_PATH = ROOT / "data" / "fide-top100.json"
PLAYERS_DIR = ROOT / "src" / "content" / "players"
LAST_DAY = 3  # write it on the 1st-3rd; later, the month has moved on

RATING_STORY_RE = re.compile(
    r"\b(rating list|fide ratings?\b|fide list|(january|february|march|april|may|june|july|august|"
    r"september|october|november|december) (fide )?(rating )?list)", re.IGNORECASE)


def _frontmatter(text: str) -> str:
    return text[3:].split("\n---", 1)[0] if text.startswith("---") else ""


def already_covered(period: str) -> str | None:
    """An article of ours (any status) on this month's list, by its
    ratingListPeriod or a rating-list headline dated this month."""
    for path in ARTICLES_DIR.glob("*.md"):
        fm = _frontmatter(path.read_text(encoding="utf-8"))
        if f'ratingListPeriod: "{period}"' in fm:
            return path.name
        date = re.search(r'^publishDate: "(\d{4}-\d{2})', fm, re.M)
        title = re.search(r'^title: "(.*)"$', fm, re.M)
        if date and title and date.group(1) == period and RATING_STORY_RE.search(title.group(1)):
            return path.name
    return None


def _row(p: dict) -> str:
    change = p.get("change") or 0
    prev = p.get("previousRank")
    fed = "" if p.get("federation") == "RUS" else f"{p.get('federation', '')}, "  # Russia rule
    return (f"{p['rank']}. {p['name']} ({fed}born {p.get('birthYear', '?')}) "
            f"{p['rating']} ({change:+d}; previous rank {prev if prev else 'not in the list'})")


def facts(data: dict) -> str:
    """Plain-text facts for the model: every number it may use."""
    top = data["players"]
    lines = [f"FIDE standard rating list, period {data['period']}.", "", "Open top 20:"]
    lines += [_row(p) for p in top[:20]]
    movers = sorted(top, key=lambda p: p.get("change") or 0)
    lines += ["", "Biggest gains in the open top 100:"]
    lines += [_row(p) for p in reversed(movers[-6:]) if (p.get("change") or 0) > 0]
    lines += ["", "Biggest losses in the open top 100:"]
    lines += [_row(p) for p in movers[:6] if (p.get("change") or 0) < 0]
    new = [p for p in top if not p.get("previousRank")]
    lines += ["", "New in the open top 100 (not on last month's list):"]
    lines += [_row(p) for p in new] or ["none"]
    for key, label in (("women", "Women's top 10"), ("juniors", f"Junior top 5 (born {data.get('juniorCutoff', '')} or later)"),
                       ("girls", "Girls top 5"), ("rapid", "Rapid top 5"), ("blitz", "Blitz top 5")):
        n = 10 if key == "women" else 5
        lines += ["", f"{label}:"] + [_row(p) for p in data.get(key, [])[:n]]
    return "\n".join(lines)


PROMPT = """You write for The Chess Herald, a chess news site. FIDE has published its {month} rating list. Write the news piece about it from these facts alone:

{facts}

Rules:
- Use only these facts. Every rating, change and rank must match them exactly. Don't explain a change with events or results the facts don't give (no "after his Total Chess run"): say what moved, not why, unless it is pure arithmetic.
- Today is {today}. The list is published today.
- Lead with the most interesting change at the top (a new No. 1, a tie, a big drop or rise among the leaders), then the rest of the top 10, the biggest movers and new entries in the top 100, then short paragraphs on the women's, junior, girls, rapid and blitz lists.
- Ties share a rank: say "joint second", not "second and third".
- Plain, factual news style. Short paragraphs of at most 3 sentences. Use **bold** sub-headings for sections. No tables, no bullet lists, no first person, no lines about the data or this article.
- Russia rule: don't present any player as Russia's or name Russia as a federation in a highlighted way; players with federation FID are just named.
- Headline: 40-80 characters, names the lead player, no semicolons, title case. Don't use "rating list shake-up"-style clichés.
- socialCopy: 1-2 sentences, under 280 characters, no hashtags, no "Chess.com"/"ChessBase".
- metaDescription: 120-160 characters.
- subject: the full name of the player the headline leads on, exactly as in the facts.

Answer with JSON only: {{"title": ..., "socialCopy": ..., "metaDescription": ..., "subject": ..., "body": ...}}"""


def _player_photo(name: str, exclude: set[str]) -> dict | None:
    """The subject's photo from our player page, unless it is in the
    front-page cooldown."""
    for path in PLAYERS_DIR.glob("*.md"):
        fm = _frontmatter(path.read_text(encoding="utf-8"))
        if not re.search(rf'^name: "{re.escape(name)}"$', fm, re.M):
            continue
        img = re.search(r'^image:\n  src: "\.\./articles/(.+?)"\n  credit: "(.+?)"\n  sourceUrl: "(.+?)"', fm, re.M)
        if img and img.group(3) not in exclude:
            return {"src": f"./{img.group(1)}", "credit": img.group(2), "sourceUrl": img.group(3), "caption": name}
    return None


def _month_name(period: str) -> str:
    return datetime.strptime(period + "-01", "%Y-%m-%d").strftime("%B")


def with_rankings_link(body: str) -> str:
    """The piece always links our main rankings page, not only the women's or
    rapid tables (user's call, 2027-01-01)."""
    body = body.strip()
    return body if "](/rankings/)" in body else f"{body}\n\n{RANKINGS_LINE}"


def write_piece(data: dict, today: str, client) -> Path:
    period = data["period"]
    resp = client.messages.create(
        model=MODEL, max_tokens=16000, output_config={"effort": "medium"},
        messages=[{"role": "user", "content": PROMPT.format(month=_month_name(period), facts=facts(data), today=today)}],
    )
    # A thinking block can come before the text.
    raw = "".join(b.text for b in resp.content if b.type == "text").strip()
    piece = json.loads(raw[raw.index("{"): raw.rindex("}") + 1])
    exclude = used_image_source_urls()
    photo = _player_photo(piece.get("subject", ""), exclude)
    if photo is None:
        # Anyone else in the top 10 the piece names, before a neutral photo.
        for p in data["players"][:10]:
            if p["name"] in piece["body"]:
                photo = _player_photo(p["name"], exclude)
                if photo:
                    break
    photo = photo or fallback_image(piece["title"], exclude)

    def q(s: str) -> str:
        return s.replace("\\", "\\\\").replace('"', '\\"')

    fm = [
        "---",
        f'title: "{q(piece["title"])}"',
        f'publishDate: "{today}"',
        'sourceName: "FIDE"',
        'sourceUrl: "https://ratings.fide.com/"',
        'lens: "results"',
        'continent: "global"',
        "selectionScore: 100",
        'reviewStatus: "draft"',
        f'socialCopy: "{q(piece["socialCopy"])}"',
        f'metaDescription: "{q(piece["metaDescription"])}"',
        f'searchTitle: "FIDE Rating List {datetime.strptime(period, "%Y-%m"):%B %Y}: Top 10 and Biggest Movers"',
        f'ratingListPeriod: "{period}"',
    ]
    if photo:
        fm += ["image:", f'  src: "{photo["src"]}"', f'  credit: "{q(photo["credit"])}"', f'  sourceUrl: "{photo["sourceUrl"]}"']
        if photo.get("caption"):
            fm.append(f'  caption: "{q(photo["caption"])}"')
    fm.append("---")
    dest = ARTICLES_DIR / f"{slugify(piece['title'])}.md"
    dest.write_text(clean_article("\n".join(fm) + "\n\n" + with_rankings_link(piece["body"]) + "\n"), encoding="utf-8")
    return dest


def main() -> None:
    now = datetime.now(timezone.utc)
    period_now = now.strftime("%Y-%m")
    data = json.loads(DATA_PATH.read_text(encoding="utf-8"))
    if now.day > LAST_DAY:
        return
    if data.get("period") != period_now:
        print(f"Rating-list piece: data still on {data.get('period')}, not {period_now}.")
        return
    covered = already_covered(period_now)
    if covered:
        print(f"Rating-list piece: {period_now} already covered by {covered}.")
        return
    client = make_client()
    dest = write_piece(data, now.strftime("%Y-%m-%d"), client)
    print(f"Rating-list piece: wrote {dest.name} from our own data.")
    with RUN_REPORT_PATH.open("a", encoding="utf-8") as f:
        f.write(
            f"\nRating-list piece written from our own FIDE data (no source had covered the "
            f"{_month_name(period_now)} list): `{dest.name}` -- check every rating, change and rank "
            f"against data/fide-top100.json.\n"
        )


if __name__ == "__main__":
    main()
