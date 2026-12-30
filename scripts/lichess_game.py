"""Finds a real, embeddable Lichess board for a specific game a drafted
article centers on -- e.g. Erigaisi's Round 1 loss to Laohawirapap at the
46th Olympiad. Only called when draft.py's model output actually names two
players for a specific game (see @@GAME_LOOKUP@@ in NEWS_SYSTEM_PROMPT);
most articles don't name one and this is never invoked for them, since a
web_search call costs real money and most stories -- calendar aggregates,
team-score pieces, multi-game trend pieces -- have no single game to show.

Two paths, tried in order:
  0. KNOWN_BROADCAST_TOURNAMENTS fast path (find_round_via_known_tournament,
     below) -- for an event this pipeline already covers regularly, query
     Lichess's own broadcast API directly by tournament id and check each
     round's real PGN for the named players. Deterministic, free, and
     doesn't depend on a web search having indexed the right page recently.
     Added after a real miss: the Women's Olympiad section's Koneru-
     Dzagnidze game was never embedded because the web-search finder below
     ran out of its search budget before confirming a URL -- even though
     the exact same game was trivially findable via this API in under a
     minute by hand (Lichess's own round list for a known tournament id is
     a single deterministic HTTP call, not a search-engine guess). The
     wrong-game-picked bug fixed elsewhere in this file was a real,
     separate issue, but fixing it alone wouldn't have helped here: the
     "correct" game would have hit the exact same search-budget wall.
  1. If the event isn't in the registry (a one-off tournament this
     pipeline doesn't track by id), fall back to the original two-step
     process, deliberately split so the risky step (is this really the
     right game) is a plain string comparison against real data, not a
     model guess:
       a. Ask Claude (with the web_search tool) to find the Lichess
          broadcast round covering this game.
       b. Fetch that round's PGN from Lichess's own broadcast API
          (structured, official data, not scraped) and look for the one
          game whose White/Black tags match both players by surname. Only
          an unambiguous single match gets embedded -- zero or multiple
          matches means no embed, not a guess.
"""

import re

from game_links import is_unplayed
from datetime import datetime, timedelta, timezone
import sys
import time

import requests

USER_AGENT = "Chess-Herald-GameFinder/1.0 (https://chessherald.com; contact: https://chessherald.com/contact/)"
REQUEST_TIMEOUT = 15

# Lichess broadcast tournament ids for events this pipeline covers on a
# recurring, ongoing basis -- update by hand as new majors start, the same
# maintenance model as chess_results_standings.py's KNOWN_TOURNAMENTS.
# Matched against the drafted event string via plain substring containment
# (see find_round_via_known_tournament), so "46th Chess Olympiad" and "the
# Olympiad" both hit the "olympiad" entry.
#
# A single event can map to several tournament ids because large events
# split into parallel broadcasts by match-number range (top boards get
# their own dedicated broadcast; everything else is split into further
# brackets) -- which bracket a specific team/player falls into isn't
# knowable in advance, so every candidate for the event gets tried. This
# list is deliberately not exhaustive (lower-board brackets beyond what's
# listed here exist too) -- it only needs to cover the boards a "headline
# game" article is realistically going to name, and the web-search finder
# remains the fallback for anything this list doesn't catch.
KNOWN_BROADCAST_TOURNAMENTS: dict[str, list[str]] = {
    "olympiad": [
        "n1pPI5Q0",  # 46th FIDE Chess Olympiad Samarkand 2026 | Open | Matches 1-12
        "MSQXIzkK",  # 46th FIDE Chess Olympiad Samarkand 2026 | Open | Matches 13-37
        "HtMn014k",  # 46th FIDE Chess Olympiad Samarkand 2026 | Women | Matches 1-25
        "UjEVXNHv",  # 46th FIDE Chess Olympiad Samarkand 2026 | Women | Matches 26-50
        "oQuU2arG",  # 46th FIDE Chess Olympiad Samarkand 2026 | Women | Matches 76+
    ],
}

# 3 (the original value) wasn't enough -- caught live: a real lookup for a
# non-registry event found the right tournament within its budget but ran
# out of searches before it could narrow down to the specific round
# ("Given the tool limit for web searches has been exhausted for this
# session, I'm unable to verify the specific round slug/URL with certainty
# beyond the tournament-level broadcast page I found"). This fallback is
# still the only path for any event not in KNOWN_BROADCAST_TOURNAMENTS
# above, so it needs enough room for a realistic multi-step search
# (tournament, then round, then a confirming query) without hitting the
# same wall.
# Basic web search: the dynamic-filtering variant is not documented for Haiku.
WEB_SEARCH_TOOL = {"type": "web_search_20250305", "name": "web_search", "max_uses": 4}

FINDER_MODEL = "claude-haiku-5-5"

FINDER_SYSTEM_PROMPT = """You find the Lichess broadcast round covering one specific chess game.

You'll be given an event name and two player names. Search the web for a \
Lichess broadcast of that event and identify the round containing the game \
between those two players (searching something like "<event> <player1> \
lichess broadcast" usually works -- FIDE-relayed events are almost always \
on Lichess).

Respond with ONLY a Lichess broadcast round URL in the form \
https://lichess.org/broadcast/<tournament-slug>/<round-slug>/<roundId> (the \
roundId is the 8-character code in the path; a URL that also has a specific \
game/chapter id after the roundId is fine too, it'll be ignored). If you \
cannot find a real Lichess broadcast covering this specific event with \
reasonable confidence, respond with exactly NONE and nothing else. Never \
guess a plausible-looking URL -- an absent embed is fine, a broken or wrong \
one is not."""

# Matches a Lichess broadcast URL's tournament/round-slug/roundId segments --
# tolerant of an optional trailing /chapterId, which is ignored: the actual
# game gets found deterministically in find_game_in_round below, not trusted
# from the model's own URL pick.
BROADCAST_URL_RE = re.compile(r"lichess\.org/broadcast/([^/\s]+)/([^/\s]+)/(\w{8})(?:/\w{8})?")


def _surname(full_name: str) -> str:
    return full_name.strip().split()[-1].lower() if full_name.strip() else ""


def _name_tokens(full_name: str) -> set[str]:
    """A player's name parts of 3+ letters, any order ("Gukesh Dommaraju"
    -> {gukesh, dommaraju}). Matching on any of them (2026-11-30: Lichess
    lists him as "Gukesh D", so matching on the last word, "dommaraju",
    rejected the right round three days running)."""
    return {t for t in _tag_tokens(full_name) if len(t) >= 3}


def _plays(name: str, tag_tokens: set[str]) -> bool:
    toks = _name_tokens(name)
    return bool(toks) and bool(toks & tag_tokens)


def _tag_tokens(tag_value: str) -> set[str]:
    """Lichess's broadcast PGNs give player names in whatever format the
    organizer's FIDE feed used -- "Surname, Firstname" and "Surname
    Firstname" (no comma) both show up in the same round's data. Returning
    every individual word (comma stripped) rather than picking one
    position as "the surname" is what makes the caller's match tolerant of
    both without needing to know which format a given game used."""
    # A team or region tag glued to the name ("Xiao, Tong(QD)") is dropped
    # (caught 2026-11-05: "tong(qd)" never matched "tong", so the Ding-Xiao
    # quarterfinal wasn't found on Lichess).
    tag_value = re.sub(r"\([^)]*\)", " ", tag_value)
    return {t.strip(",").lower() for t in tag_value.replace(",", " ").split()}


def find_broadcast_round(client, event: str, player1: str, player2: str) -> tuple[str, str, str] | None:
    """Returns (tournamentSlug, roundSlug, roundId) or None."""
    user_prompt = f"Event: {event}\nPlayer 1: {player1}\nPlayer 2: {player2}"
    # 1024 with no effort cap and no explicit budget for tool-result content
    # feeding back into later turns is the exact failure mode caught live
    # in production (2026-09-25's Wei Yi/Gumularz lookup: stop_reason
    # "max_tokens" with zero text content) -- the same shape of bug as
    # verify_claims/add_embed_scroll_link/fix_long_paragraphs, just not yet
    # caught here since this call had never been stress-tested. "low"
    # effort is enough for "read search results, pick a URL" -- it's a
    # lookup task, not one that benefits from deep reasoning -- but the
    # budget still needs real room for the web_search tool's own result
    # content flowing back into context across up to 4 total turns.
    create_kwargs = dict(
        model=FINDER_MODEL,
        max_tokens=4096,
        output_config={"effort": "low"},
        system=FINDER_SYSTEM_PROMPT,
        tools=[WEB_SEARCH_TOOL],
    )
    response = client.messages.create(messages=[{"role": "user", "content": user_prompt}], **create_kwargs)

    for _ in range(3):
        if response.stop_reason != "pause_turn":
            break
        response = client.messages.create(
            messages=[
                {"role": "user", "content": user_prompt},
                {"role": "assistant", "content": response.content},
            ],
            **create_kwargs,
        )

    text_blocks = [b.text for b in response.content if b.type == "text"]
    if not text_blocks or response.stop_reason == "max_tokens":
        print(
            f"    lichess lookup: find_broadcast_round got no usable text content "
            f"(stop_reason={response.stop_reason!r}) for event={event!r} "
            f"player1={player1!r} player2={player2!r}",
            file=sys.stderr,
        )
        return None

    reply = text_blocks[-1].strip()
    match = BROADCAST_URL_RE.search(reply)
    if match is None:
        print(
            f"    lichess lookup: finder model returned no usable URL for "
            f"event={event!r} player1={player1!r} player2={player2!r} "
            f"-- reply was {reply[:200]!r}",
            file=sys.stderr,
        )
        return None
    print(
        f"    lichess lookup: finder model matched round "
        f"{match.group(1)}/{match.group(2)} ({match.group(3)}) for "
        f"event={event!r} player1={player1!r} player2={player2!r}",
        file=sys.stderr,
    )
    return (match.group(1), match.group(2), match.group(3))


# The article body for the lookup in progress (set by find_game_embed), so
# a round holding several games between one pair can pick the one quoted.
_article_body = ""


def _quoted_moves_in(game_pgn: str, body: str) -> int:
    """How many moves quoted in the body ("58...hxg5") were played at that
    point in this game."""
    from game_links import MOVE_RE, _bare, mainline_sans, is_unplayed

    sans = mainline_sans(game_pgn)
    count = 0
    for m in MOVE_RE.finditer(body or ""):
        ply = 2 * int(m.group(1)) - (0 if m.group(2) else 1)
        if 1 <= ply <= len(sans) and _bare(sans[ply - 1]) == _bare(m.group(3)):
            count += 1
    return count


def _choose_pair_game(matches: list[tuple[str, str]]) -> str:
    """Picks one of several (GameURL, PGN) games between the same two
    players -- a match or tiebreak round, or a mini-match spread over two
    rounds (see find_game_near_round).

    Decisive games come first: a piece about a pair that produced a result
    is about that result (caught 2026-11-14: "Carlsen lost to Haik
    Martirosyan" got the next round's draw, because the draw held the
    article's one quoted move, 8.g4). Among those, the game with the most of
    the article's quoted moves (user's call, 2026-10-28: Clutch Chess game 1
    vs game 2), else the last one (the decider: 2026-10-13 Shenzhen's
    Armageddon, 2026-10-30 the Clutch final's game 17)."""
    matches = [m for m in matches if not is_unplayed(m[1])] or matches
    decisive = [m for m in matches if re.search(r'\[Result "(1-0|0-1)"\]', m[1])]
    pool = decisive or matches
    scores = [_quoted_moves_in(pgn, _article_body) for _, pgn in pool]
    if scores and max(scores) > 0 and scores.count(max(scores)) == 1:
        best = scores.index(max(scores))
        print(
            f"    lichess lookup: {len(matches)} games between the pair, taking the "
            f"{'decisive ' if decisive else ''}one with {scores[best]} of the article's quoted moves",
            file=sys.stderr,
        )
        return pool[best][0]
    print(
        f"    lichess lookup: {len(matches)} games between the pair, taking the last "
        f"{'decisive one' if decisive else 'one'}",
        file=sys.stderr,
    )
    return pool[-1][0]


def _pair_games(round_id: str, player1: str, player2: str) -> list[tuple[str, str]]:
    """Every (GameURL, PGN) between the two players in one round; empty on
    any failure."""
    global _collect_only
    _collect_only = []
    try:
        find_game_in_round(round_id, player1, player2)
        return list(_collect_only)
    finally:
        _collect_only = None


def find_game_near_round(rounds_newest_first: list[dict], index: int, player1: str, player2: str) -> str | None:
    """find_game_in_round for rounds_newest_first[index], except that when
    the pair also met in the round before (a two-game mini-match spread over
    consecutive rounds, as at the Total Chess pilot) both rounds' games are
    weighed together, so a decisive first game isn't lost behind a drawn
    return game (caught 2026-11-14)."""
    matches = _pair_games(rounds_newest_first[index]["id"], player1, player2)
    if not matches:
        return None
    if index + 1 < len(rounds_newest_first):
        matches = _pair_games(rounds_newest_first[index + 1]["id"], player1, player2) + matches
    if len(matches) == 1:
        return matches[0][0]
    return _choose_pair_game(matches)


# Lichess's documented pause after a 429.
_RATE_LIMIT_WAIT = 60
_search_blocked = False

# Set by _pair_games: when a list, find_game_in_round only collects the
# round's matching games into it.
_collect_only: list | None = None


def find_game_in_round(round_id: str, player1: str, player2: str) -> str | None:
    """Fetches the round's PGN from Lichess's broadcast API and returns the
    matched game's own GameURL tag if exactly one game's White/Black pair
    matches both players by surname -- None otherwise (no game found, or
    more than one candidate, which means the match isn't confident enough
    to trust)."""
    url = f"https://lichess.org/api/broadcast/round/{round_id}.pgn"
    cached = _ROUND_CACHE.get(round_id)
    try:
        response = cached or requests.get(url, headers={"User-Agent": USER_AGENT}, timeout=REQUEST_TIMEOUT)
        # Lichess answers bursts of requests with 429 and asks for a minute's
        # pause; one retry after it (caught 2026-11-15: round 7 hit a 429, so
        # only round 8 was seen and "Giri beat Mishra" got the drawn return
        # game).
        if getattr(response, "status_code", 200) == 429:
            print(f"    lichess lookup: rate-limited on round {round_id!r}, waiting {_RATE_LIMIT_WAIT}s", file=sys.stderr)
            time.sleep(_RATE_LIMIT_WAIT)
            response = requests.get(url, headers={"User-Agent": USER_AGENT}, timeout=REQUEST_TIMEOUT)
        response.raise_for_status()
        _ROUND_CACHE[round_id] = response
    except requests.RequestException as exc:
        print(f"    lichess lookup: round PGN fetch failed for round {round_id!r}: {exc}", file=sys.stderr)
        return None

    surname1, surname2 = _surname(player1), _surname(player2)
    if not surname1 or not surname2:
        print(
            f"    lichess lookup: empty surname from player1={player1!r} player2={player2!r}, skipping match",
            file=sys.stderr,
        )
        return None

    matches = []
    games_seen = 0
    for game_pgn in re.split(r"\n\n\n+", response.text.strip()):
        white = re.search(r'\[White\s+"([^"]+)"\]', game_pgn)
        black = re.search(r'\[Black\s+"([^"]+)"\]', game_pgn)
        game_url = re.search(r'\[GameURL\s+"([^"]+)"\]', game_pgn)
        if not (white and black and game_url):
            continue
        games_seen += 1
        white_tokens, black_tokens = _tag_tokens(white.group(1)), _tag_tokens(black.group(1))
        matched = (_plays(player1, white_tokens) and _plays(player2, black_tokens)) or (
            _plays(player2, white_tokens) and _plays(player1, black_tokens)
        )
        if matched:
            matches.append((game_url.group(1), game_pgn))

    if _collect_only is not None:
        _collect_only.extend(matches)
        return None
    if len(matches) == 1:
        print(f"    lichess lookup: matched exactly 1 game of {games_seen} in round {round_id!r}", file=sys.stderr)
        return matches[0][0]
    if len(matches) > 1:
        return _choose_pair_game(matches)
    print(
        f"    lichess lookup: {len(matches)} game(s) matched surnames "
        f"{surname1!r}/{surname2!r} out of {games_seen} in round {round_id!r} "
        f"-- need exactly 1 to trust it, giving up",
        file=sys.stderr,
    )
    return None


# How many of a candidate tournament's most recent finished rounds to
# check before moving on to the next candidate. A "headline game" article
# is realistically about recent news, not an early round from weeks ago,
# so this bounds the worst case (an event with several irrelevant
# candidate tournaments, e.g. a Women's player checked against the Open
# brackets first) to a handful of fetches per candidate instead of
# exhaustively walking all 11 rounds of each one before moving on --
# caught live: without this cap, a real lookup for a Women's-section game
# spent over two minutes walking all 22 rounds across both Open brackets,
# which will never match a Women's player, before it ever reached the
# Women's brackets where the real match was.
_RECENT_ROUNDS_TO_CHECK = 3


# Round PGNs and whole-broadcast exports fetched this run (one request each,
# reused by every later lookup: 2026-11-30, the round-by-round crawl kept
# hitting Lichess's rate limit and its 60-second waits).
_ROUND_CACHE: dict = {}
_EXPORT_CACHE: dict[str, str | None] = {}
_EXPORT_MAX_BYTES = 8_000_000

# The game or round the article is about ("Game 5", "round 3"), set by
# find_game_embed: among several games between one pair, that one is the
# board.
_round_hint: int | None = None


def _tour_export(tour_id: str) -> str | None:
    """Every game of a broadcast in one request (Lichess's tournament
    export), or None on failure or when too large to scan."""
    if tour_id in _EXPORT_CACHE:
        return _EXPORT_CACHE[tour_id]
    text = None
    url = f"https://lichess.org/api/broadcast/{tour_id}.pgn"
    for attempt in (1, 2):
        try:
            response = requests.get(url, headers={"User-Agent": USER_AGENT}, timeout=30, stream=True)
            if response.status_code == 429 and attempt == 1:
                print(f"    lichess lookup: rate-limited on export {tour_id!r}, waiting {_RATE_LIMIT_WAIT}s", file=sys.stderr)
                time.sleep(_RATE_LIMIT_WAIT)
                continue
            response.raise_for_status()
            chunks, size = [], 0
            for chunk in response.iter_content(65536):
                size += len(chunk)
                if size > _EXPORT_MAX_BYTES:
                    print(f"    lichess lookup: export of {tour_id!r} too large, using rounds", file=sys.stderr)
                    chunks = None
                    break
                chunks.append(chunk)
            if chunks is not None:
                text = b"".join(chunks).decode("utf-8", "replace")
        except requests.RequestException as exc:
            print(f"    lichess lookup: export fetch failed for {tour_id!r}: {exc}", file=sys.stderr)
        break
    _EXPORT_CACHE[tour_id] = text
    return text


def _game_round_number(game_pgn: str) -> int | None:
    m = re.search(r'\[Round\s+"(\d+)', game_pgn)
    return int(m.group(1)) if m else None


def find_game_in_export(tour_id: str, player1: str, player2: str) -> str | None | bool:
    """The pair's game in a broadcast, from its one-request export: the
    game of the article's round when known, else the usual pair choice
    (decisive first, then quoted moves, then the latest). False when the
    export couldn't be read (the caller falls back to round fetches)."""
    text = _tour_export(tour_id)
    if text is None:
        return False
    matches = []
    for game_pgn in re.split(r"\n\n\n+", text.strip()):
        white = re.search(r'\[White\s+"([^"]+)"\]', game_pgn)
        black = re.search(r'\[Black\s+"([^"]+)"\]', game_pgn)
        game_url = re.search(r'\[GameURL\s+"([^"]+)"\]', game_pgn)
        if not (white and black and game_url):
            continue
        w, b = _tag_tokens(white.group(1)), _tag_tokens(black.group(1))
        if (_plays(player1, w) and _plays(player2, b)) or (_plays(player2, w) and _plays(player1, b)):
            matches.append((game_url.group(1), game_pgn))
    if not matches:
        return None
    if _round_hint is not None:
        hinted = [m for m in matches if _game_round_number(m[1]) == _round_hint]
        if hinted:
            matches = hinted
    if len(matches) == 1:
        print(f"    lichess lookup: export of {tour_id!r} matched 1 game", file=sys.stderr)
        return matches[0][0]
    return _choose_pair_game(matches)


def find_round_via_known_tournament(event: str, player1: str, player2: str) -> str | None:
    """Fast path for KNOWN_BROADCAST_TOURNAMENTS: returns a matched game's
    GameURL, or None if the event doesn't match a known entry (not an
    error -- most events aren't in the registry, and the caller falls back
    to the web-search finder for those)."""
    event_key = event.strip().lower()
    tour_ids = next((ids for key, ids in KNOWN_BROADCAST_TOURNAMENTS.items() if key in event_key), None)
    if not tour_ids:
        return None

    # Two passes: the most recent rounds of every bracket first (fast, and
    # where news reports usually are), then the older rounds. A recap or
    # column can single out a game from round 1 or 3 -- caught live
    # 2026-10-05: Speelman's Samarkand miniatures column (Rapport-Demchenko,
    # round 3) got no embed because only the last 3 rounds were ever checked.
    exports_read = 0
    for tour_id in tour_ids:
        found = find_game_in_export(tour_id, player1, player2)
        if found:
            print(f"    lichess lookup: known-tournament export matched {tour_id!r}", file=sys.stderr)
            return found
        exports_read += found is None
    if exports_read == len(tour_ids):
        return None

    rounds_by_tour: dict[str, list[dict]] = {}
    for tour_id in tour_ids:
        try:
            response = requests.get(
                f"https://lichess.org/api/broadcast/{tour_id}",
                headers={"User-Agent": USER_AGENT, "Accept": "application/json"},
                timeout=REQUEST_TIMEOUT,
            )
            response.raise_for_status()
            rounds = response.json().get("rounds", [])
        except (requests.RequestException, ValueError) as exc:
            print(f"    lichess lookup: known-tournament fetch failed for {tour_id!r}: {exc}", file=sys.stderr)
            continue
        rounds_by_tour[tour_id] = [r for r in reversed(rounds) if r.get("finished")]

    passes = (slice(0, _RECENT_ROUNDS_TO_CHECK), slice(_RECENT_ROUNDS_TO_CHECK, None))
    for window in passes:
        for tour_id, finished in rounds_by_tour.items():
            for offset, round_ in enumerate(finished[window]):
                game_url = find_game_near_round(finished, (window.start or 0) + offset, player1, player2)
                if game_url:
                    print(
                        f"    lichess lookup: known-tournament fast path matched "
                        f"{round_['name']!r} in {tour_id!r} for player1={player1!r} player2={player2!r}",
                        file=sys.stderr,
                    )
                    return game_url
    return None


# Words that make Lichess's broadcast search (which needs every word to
# match) miss: generic event words and ordinals the model adds ("46th",
# "Tournament") but organizers often leave out of the broadcast name.
_SEARCH_STOPWORDS = {
    "the", "of", "and", "chess", "tournament", "tournaments", "round", "rounds",
    "section", "group", "event", "festival", "championship", "championships",
    "match",
}
_ORDINAL_RE = re.compile(r"^\d+(st|nd|rd|th)$|^[ivxlc]+$", re.IGNORECASE)
_MAX_SEARCH_TOURS = 3
_MAX_ROUNDS_PER_TOUR = 12
_SEARCH_TIME_BUDGET = 120  # seconds, across all round fetches


def _search_queries(event: str) -> list[str]:
    """Progressively looser queries: the cleaned name, then shorter
    prefixes of it, then its distinctive words alone."""
    words = [w for w in re.findall(r"[\w'-]+", event) if w.lower() not in _SEARCH_STOPWORDS and not _ORDINAL_RE.match(w)]
    queries: list[str] = []
    for n in range(len(words), 0, -1):
        q = " ".join(words[:n])
        if q not in queries:
            queries.append(q)
    year = next((w for w in words if re.fullmatch(r"(19|20)\d\d", w)), None)
    names = [w for w in words if not re.fullmatch(r"\d+", w)]
    if year and names:
        queries.insert(1, f"{names[0]} {year}")
    queries = queries[:5]
    # Last, without a leading sponsor word (2026-12-03: "Salesforce FIDE
    # World Championship Match 2026" found nothing; the broadcast is "FIDE
    # World Chess Championship 2026").
    if len(words) > 2 and " ".join(words[1:]) not in queries:
        queries.append(" ".join(words[1:]))
    return queries[:6]


def _tour_matches_date(tour: dict, around: datetime) -> bool:
    dates = tour.get("dates") or []
    if not dates:
        return True
    start = datetime.fromtimestamp(dates[0] / 1000, tz=timezone.utc)
    end = datetime.fromtimestamp(dates[-1] / 1000, tz=timezone.utc)
    return start - timedelta(days=3) <= around <= end + timedelta(days=45)


def _tour_has_players(tour_id: str, player1: str, player2: str) -> int:
    """How many of the two players' names appear in the broadcast (0-2):
    from its cached one-request export when readable, else its two latest
    played rounds."""
    export = _tour_export(tour_id)
    if export is not None:
        tokens = _tag_tokens(" ".join(re.findall(r'\[(?:White|Black)\s+"([^"]+)"\]', export)))
        return sum(1 for name in (player1, player2) if name and _plays(name, tokens))
    try:
        response = requests.get(
            f"https://lichess.org/api/broadcast/{tour_id}",
            headers={"User-Agent": USER_AGENT, "Accept": "application/json"},
            timeout=REQUEST_TIMEOUT,
        )
        response.raise_for_status()
        rounds = response.json().get("rounds", [])
    except (requests.RequestException, ValueError):
        return 0
    played = [r for r in reversed(rounds) if r.get("finished") or r.get("ongoing")][:2]
    text = ""
    for round_ in played:
        try:
            pgn = requests.get(
                f"https://lichess.org/api/broadcast/round/{round_['id']}.pgn",
                headers={"User-Agent": USER_AGENT},
                timeout=REQUEST_TIMEOUT,
            )
            pgn.raise_for_status()
            text += pgn.text.lower()
        except requests.RequestException:
            continue
    return sum(1 for name in (player1, player2) if name and _surname(name) in text)


# Every broadcast found by a search in this run.
_FOUND_TOURS: dict[str, dict] = {}


def _sibling_tours(event: str, around: datetime) -> list[dict]:
    """The other sections of broadcasts already found in this run, when the
    event shares their name (caught 2026-12-27: the World Rapid open's
    board was found, then the search for the women's section only got
    429s, though both belong to one broadcast group)."""
    wanted = {w.lower() for w in re.findall(r"[a-zA-Z]{4,}", event)}
    tours: list[dict] = []
    groups: set[str] = set()
    for tour_id, found in list(_FOUND_TOURS.items()):
        if len(wanted & set(re.findall(r"[a-z]{4,}", (found.get("slug") or "").lower()))) < 2 or not _tour_matches_date(found, around):
            continue
        try:
            response = requests.get(
                f"https://lichess.org/api/broadcast/{tour_id}",
                headers={"User-Agent": USER_AGENT, "Accept": "application/json"},
                timeout=REQUEST_TIMEOUT,
            )
            response.raise_for_status()
            group = response.json().get("group") or {}
        except (requests.RequestException, ValueError):
            continue
        if group.get("id") in groups:
            continue
        groups.add(group.get("id"))
        for t in group.get("tours", []):
            name = f"{group.get('name', '')} | {t.get('name', '')}"
            tours.append({"id": t["id"], "name": name, "slug": re.sub(r"[^a-z0-9]+", "-", name.lower())})
    return tours


def _search_tours(event: str, around: datetime) -> list[dict]:
    """Broadcasts matching the event name and date, best name match first."""
    global _search_blocked
    tours: list[dict] = []
    seen: set[str] = set()
    waited = False
    for query in [] if _search_blocked else _search_queries(event):
        try:
            for _ in range(2):
                response = requests.get(
                    "https://lichess.org/api/broadcast/search",
                    params={"q": query},
                    headers={"User-Agent": USER_AGENT, "Accept": "application/json"},
                    timeout=REQUEST_TIMEOUT,
                )
                # One pause per event, as Lichess asks (caught 2026-12-24:
                # every query for the North American Junior got a 429, so its
                # broadcast was never found).
                if getattr(response, "status_code", 200) != 429 or waited:
                    break
                waited = True
                print(f"    lichess lookup: search rate-limited, waiting {_RATE_LIMIT_WAIT}s", file=sys.stderr)
                time.sleep(_RATE_LIMIT_WAIT)
            if getattr(response, "status_code", 200) == 429:
                # Still refused after the pause: leave the search alone for
                # the rest of the run and use the broadcasts already known
                # (2026-12-30: the same refusal cost a minute eight times).
                print("    lichess lookup: search still rate-limited, not searching again this run", file=sys.stderr)
                _search_blocked = True
                break
            response.raise_for_status()
            results = response.json().get("currentPageResults", [])
        except (requests.RequestException, ValueError) as exc:
            print(f"    lichess lookup: broadcast search failed for {query!r}: {exc}", file=sys.stderr)
            continue
        for result in results:
            tour = result.get("tour") or {}
            if tour.get("id") and tour["id"] not in seen and _tour_matches_date(tour, around):
                seen.add(tour["id"])
                tours.append(tour)
        if tours:
            break
    _FOUND_TOURS.update({t["id"]: t for t in tours})
    if not tours:
        tours = _sibling_tours(event, around)
    # A year in the event name must be in the broadcast's name too (a 1968
    # game must not scan this year's event of the same name), and the
    # broadcasts sharing the most words with the event are tried first.
    year = next((w for w in re.findall(r"\d{4}", event) if w.startswith(("19", "20"))), None)
    if year:
        tours = [t for t in tours if year in (t.get("name", "") + t.get("slug", ""))]
    wanted = {w.lower() for w in re.findall(r"[a-zA-Z]{4,}", event)} - _SEARCH_STOPWORDS
    tours.sort(key=lambda t: -len(wanted & set(re.findall(r"[a-z]{4,}", (t.get("slug") or "").lower()))))
    return tours


def find_round_via_search(event: str, player1: str, player2: str, around: datetime | None = None) -> str | None:
    """Lichess's own broadcast search, for events not in the known registry
    and never covered before -- caught live 2026-10-06: the Fagernes Autumn
    GM group was on Lichess, but the web-search finder answered NONE.
    Returns a matched game's GameURL, or None."""
    around = around or datetime.now(timezone.utc)
    tours = _search_tours(event, around)
    if not tours:
        print(f"    lichess lookup: broadcast search found no tournament for event={event!r}", file=sys.stderr)
        return None
    deadline = time.monotonic() + _SEARCH_TIME_BUDGET

    if len(tours) > _MAX_SEARCH_TOURS:
        # Big events split into one broadcast per section (the World
        # U7-U17 has twelve); only the first few were ever scanned, so a
        # game outside them was never found (caught 2026-10-17: the
        # Under-9 Girls mate of the day). Put the sections whose recent
        # boards include either player first.
        tours.sort(key=lambda t: -_tour_has_players(t["id"], player1, player2))

    for tour in tours[:_MAX_SEARCH_TOURS]:
        found = find_game_in_export(tour["id"], player1, player2)
        if found:
            print(f"    lichess lookup: broadcast search matched {tour.get('slug')!r} (export)", file=sys.stderr)
            return found
        if found is None:
            continue
        try:
            response = requests.get(
                f"https://lichess.org/api/broadcast/{tour['id']}",
                headers={"User-Agent": USER_AGENT, "Accept": "application/json"},
                timeout=REQUEST_TIMEOUT,
            )
            response.raise_for_status()
            rounds = response.json().get("rounds", [])
        except (requests.RequestException, ValueError) as exc:
            print(f"    lichess lookup: tournament fetch failed for {tour.get('slug')!r}: {exc}", file=sys.stderr)
            continue
        played = [r for r in reversed(rounds) if r.get("finished") or r.get("ongoing")][:_MAX_ROUNDS_PER_TOUR]
        for index, round_ in enumerate(played):
            if time.monotonic() > deadline:
                print(f"    lichess lookup: broadcast search time budget used up for event={event!r}", file=sys.stderr)
                return None
            game_url = find_game_near_round(played, index, player1, player2)
            if game_url:
                print(
                    f"    lichess lookup: broadcast search matched {tour.get('slug')!r} {round_.get('name')!r}",
                    file=sys.stderr,
                )
                return game_url
    return None


def embed_url_from_game_url(game_url: str) -> str:
    """https://lichess.org/broadcast/<ts>/<rs>/<roundId>/<gameId> ->
    https://lichess.org/embed/broadcast/<ts>/<rs>/<roundId>/<gameId>, the
    exact embeddable form (verified against Lichess's own route table)."""
    return game_url.replace("lichess.org/broadcast/", "lichess.org/embed/broadcast/", 1)


def find_game_embed(client, event: str, player1: str, player2: str, body: str = "", round_hint: int | None = None) -> dict | None:
    """Top-level entry point: returns {"url": <embed url>} or None. Never
    raises for a "just didn't find it" outcome -- only network/programming
    errors propagate, since a missing embed is an expected, normal result
    for most calls (only invoked when draft.py's model named two players
    for one specific game in the first place).

    Logs the exact event/player1/player2 it was called with, plus each
    stage's outcome, to stderr -- caught live: draft.py's own per-article
    log line said only "requested" / "embed not found", with no visibility
    into which of the two lookup stages actually failed or what values the
    model's self-report had produced, making a real miss (Wei Yi's game
    against Indjic, round 4) undiagnosable from the CI log alone.

    Tries the free, deterministic KNOWN_BROADCAST_TOURNAMENTS path first --
    see its own docstring for why the web-search finder alone isn't
    reliable enough on its own for events this pipeline tracks regularly."""
    global _article_body, _round_hint
    _article_body = body
    _round_hint = round_hint
    print(f"    lichess lookup: event={event!r} player1={player1!r} player2={player2!r} round_hint={round_hint}", file=sys.stderr)

    game_url = find_round_via_known_tournament(event, player1, player2)
    if game_url:
        return {"url": embed_url_from_game_url(game_url)}

    game_url = find_round_via_search(event, player1, player2)
    if game_url:
        return {"url": embed_url_from_game_url(game_url)}
    # The web-search finder is not tried here: the source's own game file on
    # our board comes first (user's call, 2026-11-30 -- the finder was the
    # costliest step and guessed wrong rounds); draft.py calls
    # find_game_embed_last_resort only when there is neither.
    return None


def find_game_embed_last_resort(client, event: str, player1: str, player2: str, body: str = "", round_hint: int | None = None) -> dict | None:
    """The web-search finder (a model call with web search): only when the
    free Lichess lookups and the source's own game file all found nothing.
    The game it points to must still match both players."""
    global _article_body, _round_hint
    _article_body = body
    _round_hint = round_hint
    round_ref = find_broadcast_round(client, event, player1, player2)
    if round_ref is None:
        return None
    _, _, round_id = round_ref

    game_url = find_game_in_round(round_id, player1, player2)
    if game_url is None:
        return None

    return {"url": embed_url_from_game_url(game_url)}


# Matches a numbered SAN move (e.g. "37.Ng6", "50...Qg7", "38.Bg8+",
# "22...O-O"), the same shape the model writes into a body's prose whenever
# it quotes a specific game's moves. Not used to gate the recheck below --
# it can't catch every qualifying case (a title-clinching paragraph that
# just names winners by board, with no moves quoted, qualifies just as
# much -- see GAME_LOOKUP_CRITERIA) -- kept only as a diagnostic signal in
# draft.py's per-article log line, so a miss where the body plainly quotes
# moves but still got skipped is easy to spot in CI logs at a glance.
SAN_MOVE_RE = re.compile(
    r"\b\d{1,3}\.(?:\.\.)?\s?(?:O-O-O|O-O|[KQRBN]?[a-h]?[1-8]?x?[a-h][1-8](?:=[QRBN])?)[+#!?]*\b"
)

# Single source of truth for what counts as embed-worthy -- imported into
# both NEWS_SYSTEM_PROMPT's own @@GAME_LOOKUP@@ field (the model's first,
# inline self-report while it's writing the piece) and RECHECK_SYSTEM_PROMPT
# below (an independent second pass over the finished body). Keeping one
# copy of the criteria means the recheck can't silently drift from what the
# model was originally told to look for.
GAME_LOOKUP_CRITERIA = """Fill this in whenever the piece gives ONE specific game real, headline-level treatment -- named players, and either a notable moment (a blunder, a sacrifice, a specific rating/seed gap) or enough of the game's shape to be worth seeing on a real board. This is NOT limited to pieces that are about nothing else: a round-recap piece that covers several results but still singles out one specific game by name, with real detail, qualifies just as much as a piece built entirely around one game -- Erigaisi's blunder-loss to Laohawirapap qualified even though that piece also covered the ceremony and other results, and a round recap that leads with "Liang's Shock Loss" and gives it a real paragraph (the 258-point rating gap, the opening, the result) qualifies on exactly the same basis, even though the same piece also covers Montenegro's draw and other matches. This also covers a title-clinching or decisive-match paragraph that names individual winners and their opponents, even without describing how any single game actually played out move-by-move -- the named result itself (who beat whom, on which board, to seal a title or a match) is the headline-level detail; a real board to show alongside it is worth more than the prose describing it (caught live: "Poland's Rollercoaster Ends in Gold at Samarkand" named three individual winners who clinched the title match against the Philippines by name and board, with no separate move-level description, and shipped with no embed -- any one of those three games qualified). What does NOT qualify: a bare team score with no players named at all ("India beat Thailand 3-1"), or a trend with no specific game attached ("the standings flipped again"). If more than one game in the piece would qualify on its own, pick the one the piece treats as its actual headline (usually whichever is named in the title) -- not whichever game happens to have the flashiest tactics or the most vivid description, if that game is a secondary mention rather than the result the title itself is about (caught live: "Madaminov's Unbeaten 5.5/7 Seals Uzbekistan's Second Gold" named Madaminov's game as the actual title-clinching result, but the self-report instead picked a sharper-sounding tactical game from deep in the Women's section -- Humpy Koneru's queen sacrifice against Dzagnidze -- which wasn't even the game the headline was about). Check the title first, then confirm the named player(s) in it actually have a game described in the body before picking anything else. For a multi-winner clinching paragraph with no other basis to rank them, pick the highest-rated or highest-titled player among them. When genuinely unsure whether a mention has enough detail to count, err toward filling this in rather than leaving it empty -- a lookup that finds nothing costs little, but skipping a piece that deserved a real embed is the worse failure mode."""

RECHECK_MODEL = "claude-sonnet-5-6"

RECHECK_SYSTEM_PROMPT = f"""You are given the finished Markdown body of a chess news article. A separate pass already decided this piece has no game worth embedding -- your job is to independently re-check that call against the same criteria, since that first pass has missed real qualifying pieces before. Read the body fresh, as if grading someone else's judgment call, not your own.

{GAME_LOOKUP_CRITERIA}

If the body qualifies under these criteria, respond with exactly these three lines and nothing else:
event: <tournament/event name>
player1: <first player's full name>
player2: <second player's full name>

If it genuinely does not qualify, respond with exactly NONE and nothing else."""


def recheck_game_lookup(client, body_markdown: str) -> dict | None:
    """Independent second pass over a finished body, run whenever the
    model's own inline @@GAME_LOOKUP@@ self-report came back empty --
    unconditionally, not gated on SAN_MOVE_RE or any other heuristic, since
    the qualifying criteria cover cases (a named clinching-match winner
    with no moves quoted) that no regex over the text can reliably detect.
    Splitting "write the piece" and "does this piece qualify" into two
    separate calls is the actual fix: asking the model to notice its own
    body qualifies in the same generation that wrote it has missed real
    cases in practice (Liang's shock loss, Yu Yangyi's forced mate vs.
    Georgiev, and Poland's title-clinching wins over the Philippines all
    shipped with no embed despite clearly qualifying) -- a fresh read with
    no drafting task competing for the model's attention catches what the
    inline self-report doesn't. Returns the same {"event", "player1",
    "player2"} shape parse_game_lookup produces, or None."""
    response = client.messages.create(
        model=RECHECK_MODEL,
        # Same audit as find_broadcast_round just above: no effort cap and
        # a floor (256) sized for the 3-line output alone left no room for
        # any thinking at all before hitting max_tokens. This one runs
        # unconditionally on every non-aggregate article, so an unnoticed
        # failure here silently loses the embed for pieces that would have
        # qualified -- exactly the failure mode this recheck exists to
        # catch in the first place, just one level removed.
        max_tokens=1024,
        output_config={"effort": "low"},
        system=RECHECK_SYSTEM_PROMPT,
        messages=[{"role": "user", "content": body_markdown}],
    )
    text_blocks = [b.text for b in response.content if b.type == "text"]
    if not text_blocks or response.stop_reason == "max_tokens":
        return None
    text = text_blocks[-1]

    event = re.search(r"^event:\s*(.+)$", text, re.IGNORECASE | re.MULTILINE)
    player1 = re.search(r"^player1:\s*(.+)$", text, re.IGNORECASE | re.MULTILINE)
    player2 = re.search(r"^player2:\s*(.+)$", text, re.IGNORECASE | re.MULTILINE)
    if not (event and player1 and player2):
        return None
    return {
        "event": event.group(1).strip(),
        "player1": player1.group(1).strip(),
        "player2": player2.group(1).strip(),
    }


_EMBED_LINK_SYSTEM_PROMPT = """You are given the finished Markdown body of a chess news article. An interactive board for one specific game -- between {player1} and {player2} -- is embedded on the same page, right after this body's text ends, at the in-page anchor "#game-embed".

Find the single spot in the body that most directly describes this specific game (a quoted move like "26...Bd3!!", a phrase like "resigned soon after", or if no move is quoted, the moment the game was decided) and wrap that short existing phrase in a Markdown link to "#game-embed" -- e.g. turn `26...Bd3!!` into `[26...Bd3!!](#game-embed)` -- so a reader can jump straight to the board.

Rules:
- Change nothing else in the body -- same words, same punctuation, same paragraph breaks, everywhere except this one added link.
- Wrap the SHORTEST natural phrase that makes sense as a link -- a few words at most, ideally a quoted move or a short result phrase. Never wrap a whole sentence, and never wrap a phrase that's already inside a different Markdown link.
- Add exactly one such link, in whichever paragraph most directly describes this specific game.
- Respond with the ENTIRE body Markdown, verbatim except for that one added link, and nothing else -- no preamble, no explanation, no code fence."""


def embed_game_pgn(embed_url: str) -> str | None:
    """The PGN of the one game an embed URL shows
    (.../embed/broadcast/<tour>/<round>/<roundId>/<gameId>), or None."""
    parts = embed_url.rstrip("/").split("/")
    if len(parts) < 2:
        return None
    round_id, game_id = parts[-2], parts[-1]
    try:
        response = requests.get(
            f"https://lichess.org/api/broadcast/round/{round_id}.pgn",
            headers={"User-Agent": USER_AGENT},
            timeout=REQUEST_TIMEOUT,
        )
        response.raise_for_status()
    except requests.RequestException:
        return None
    for game in re.split(r"\n\n(?=\[Event )", response.text):
        if f"/{game_id}" in game:
            return game.strip()
    return None


def add_embed_scroll_link(client, body_markdown: str, player1: str, player2: str) -> str:
    """Wrap one short, already-existing phrase describing the embedded game
    in a Markdown link to "#game-embed", so a reader can jump straight to
    the board from the prose that mentions it -- the embed itself always
    renders well after the body (see the article page layout), so without
    this a reader has no way to jump to it from wherever the game is
    actually discussed.

    A small, surgical model call (same pattern as fix_long_paragraphs in
    draft.py) rather than a regex over quoted moves: the qualifying
    criteria for an embed explicitly include games described with no
    moves quoted at all (a named clinching-match winner), which no regex
    can reliably find an anchor phrase for.

    Falls back to the original body, unmodified, if the response doesn't
    look like a safe edit (missing the expected link, or a suspiciously
    different length) -- a missing scroll-link costs nothing; a mangled
    body would ship a broken article.
    """
    response = client.messages.create(
        model=RECHECK_MODEL,
        # len(body_markdown) as a token count, not len // 2 -- this call
        # always echoes back the ENTIRE body (one added link aside), so
        # shrinking the floor to half the body's character count already
        # leaves a real gap even before accounting for any thinking tokens
        # "low" effort still uses. See verify_claims in draft.py for the
        # concrete failure mode this shape of bug caused once already this
        # session (fix_long_paragraphs, a floor sized the same way).
        max_tokens=max(8192, len(body_markdown)),
        system=_EMBED_LINK_SYSTEM_PROMPT.format(player1=player1, player2=player2),
        output_config={"effort": "low"},
        messages=[{"role": "user", "content": body_markdown}],
    )
    text_blocks = [b.text for b in response.content if b.type == "text"]
    if not text_blocks:
        return body_markdown
    # A max_tokens stop is a truncation failure even when some text came
    # back -- see verify_claims in draft.py for why this needs its own
    # explicit check rather than relying on the length-diff guard below to
    # catch it incidentally.
    if response.stop_reason == "max_tokens":
        return body_markdown
    edited = text_blocks[-1].strip()

    if "(#game-embed)" not in edited:
        return body_markdown
    # A real edit only adds a few characters ("[", "](#game-embed)") --
    # anything wildly different in length means the model rewrote or
    # truncated the body instead of making the one surgical edit asked for.
    if abs(len(edited) - len(body_markdown)) > 200:
        return body_markdown

    return edited


def find_player_game(event: str, players: list[str], around: datetime | None = None) -> tuple[str, str] | None:
    """A game from the event's Lichess broadcast played by someone the
    article names, for a results piece whose source quotes no game (user's
    rule, 2026-11-07: the World Junior Rapid report had no board though
    Begmuratov's games were on Lichess). Players are tried in the order
    given (the story's main subject first); for the first one found, the
    latest decisive game, else the latest game. Returns (PGN, caption)."""
    around = around or datetime.now(timezone.utc)
    tours = _search_tours(event, around)
    if not tours:
        print(f"    player game: no broadcast found for event={event!r}", file=sys.stderr)
        return None
    surnames = [_surname(p) for p in players if _surname(p)]
    if len(tours) > _MAX_SEARCH_TOURS:
        tours.sort(key=lambda t: -_tour_has_players(t["id"], players[0] if players else "", players[1] if len(players) > 1 else ""))
    deadline = time.monotonic() + _SEARCH_TIME_BUDGET
    for surname in surnames:
        for tour in tours[:_MAX_SEARCH_TOURS]:
            try:
                response = requests.get(
                    f"https://lichess.org/api/broadcast/{tour['id']}",
                    headers={"User-Agent": USER_AGENT, "Accept": "application/json"},
                    timeout=REQUEST_TIMEOUT,
                )
                response.raise_for_status()
                rounds = response.json().get("rounds", [])
            except (requests.RequestException, ValueError):
                continue
            games = []
            for round_ in [r for r in rounds if r.get("finished") or r.get("ongoing")]:
                if time.monotonic() > deadline:
                    break
                try:
                    pgn = requests.get(
                        f"https://lichess.org/api/broadcast/round/{round_['id']}.pgn",
                        headers={"User-Agent": USER_AGENT},
                        timeout=REQUEST_TIMEOUT,
                    )
                    pgn.raise_for_status()
                except requests.RequestException:
                    time.sleep(2)
                    continue
                for game in re.split(r"\n\n\n+", pgn.text.strip()):
                    white = re.search(r'\[White\s+"([^"]+)"\]', game)
                    black = re.search(r'\[Black\s+"([^"]+)"\]', game)
                    result = re.search(r'\[Result\s+"([^"]+)"\]', game)
                    if not (white and black and result) or result.group(1) == "*" or is_unplayed(game):
                        continue
                    if surname in _tag_tokens(white.group(1)) | _tag_tokens(black.group(1)):
                        games.append((round_.get("name") or "", white.group(1), black.group(1), result.group(1), game))
            if not games:
                continue
            decisive = [g for g in games if g[3] in ("1-0", "0-1")]
            name, white, black, result, game = (decisive or games)[-1]
            def _plain(tag: str) -> str:
                last, _, first = (p.strip() for p in tag.partition(","))
                # "Pranav, V" stays "Pranav V": an initial goes after the name.
                return tag if not first else (f"{last} {first}" if len(first.strip(".")) <= 2 else f"{first} {last}")

            caption = f"{name}: {_plain(white)} - {_plain(black)}, {result.replace('1/2-1/2', 'draw')}".strip(": ")
            # The broadcast's Event tag is the pairing; the viewer shows the event.
            game = re.sub(r'^\[Event "[^"]*"\]', lambda _m: f'[Event "{tour.get("name", "").split(" | ")[0]}"]', game, count=1, flags=re.M)
            print(f"    player game: {tour.get('slug')!r} {caption}", file=sys.stderr)
            return game, caption
    print(f"    player game: no finished game found for {players!r} in event={event!r}", file=sys.stderr)
    return None


_ORDINALS = {w: i for i, w in enumerate(
    "first second third fourth fifth sixth seventh eighth ninth tenth eleventh twelfth thirteenth".split(), 1)}
_CARDINALS = {w: i for i, w in enumerate(
    "one two three four five six seven eight nine ten eleven twelve thirteen".split(), 1)}
_BROADCAST_RE = re.compile(r"lichess\.org/(?:embed/)?broadcast/([^/\s\"]+)/([^/\s\"]+)/([A-Za-z0-9]{8})")


def latest_round_named(body: str) -> int:
    """The highest round number the text names ("round 6", "sixth round"); 0 if none."""
    nums = [int(n) for n in re.findall(r"\b[Rr]ounds?\s+(\d{1,2})\b", body)]
    nums += [_ORDINALS[w.lower()] for w in re.findall(r"\b(" + "|".join(_ORDINALS) + r")\s+round\b", body, re.I)]
    nums += [_CARDINALS[w.lower()] for w in re.findall(r"\b[Rr]ounds?\s+(" + "|".join(_CARDINALS) + r")\b", body, re.I)]
    return max(nums, default=0)


def reported_round(text_with_board_url: str, body: str) -> int:
    """The round a report covers: the board's broadcast round when it has a
    number (2026-11-29: the London round 3 report also previewed "round
    four", so the highest round named hid that round 4 was already played),
    else the highest round the text names."""
    m = _BROADCAST_RE.search(text_with_board_url or "")
    if m:
        n = re.search(r"(\d+)", m.group(2))
        if n:
            return int(n.group(1))
    return latest_round_named(body)


def published_round_cover(text_with_board_url: str, rounds: list[str], articles_dir) -> str | None:
    """The slug of a published article whose board is from the same
    broadcast at or past the last of `rounds` (2026-12-13: Chess.com's
    "11 Conclusions" named Game 11 and was extended with Games 12-13 into a
    second title report, two days after ours). None when no such piece."""
    m = _BROADCAST_RE.search(text_with_board_url or "")
    numbers = [int(n) for r in rounds for n in re.findall(r"(\d+)", r)[:1]]
    if not m or not numbers:
        return None
    last = max(numbers)
    from pathlib import Path
    for path in sorted(Path(articles_dir).glob("*.md")):
        text = path.read_text(errors="ignore")
        if 'reviewStatus: "published"' not in text:
            continue
        for b in _BROADCAST_RE.finditer(text):
            n = re.search(r"(\d+)", b.group(2))
            if b.group(1) == m.group(1) and n and int(n.group(1)) >= last:
                return path.stem
    return None


def finished_rounds_after(text_with_board_url: str, named_round: int) -> list[str]:
    """Names of finished rounds of the board's broadcast numbered above
    `named_round` (2026-11-25: FIDE's "after round 6" World Junior report
    was drafted when rounds 7 and 8 were already played). Empty on any
    failure or when nothing later is finished."""
    m = _BROADCAST_RE.search(text_with_board_url or "")
    if not m or not named_round:
        return []
    try:
        r = requests.get(f"https://lichess.org/api/broadcast/{m.group(1)}/{m.group(2)}/{m.group(3)}",
                         headers={"User-Agent": USER_AGENT, "Accept": "application/json"}, timeout=REQUEST_TIMEOUT)
        tour_id = r.json()["tour"]["id"]
        rounds = requests.get(f"https://lichess.org/api/broadcast/{tour_id}",
                              headers={"User-Agent": USER_AGENT}, timeout=REQUEST_TIMEOUT).json().get("rounds", [])
    except Exception:  # noqa: BLE001
        return []
    later = []
    for rd in rounds:
        n = re.search(r"(\d+)", rd.get("name", ""))
        if rd.get("finished") and n and int(n.group(1)) > named_round:
            later.append(rd["name"])
    return later
