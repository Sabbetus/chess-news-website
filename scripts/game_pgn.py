"""Find the PGN of the game an article is about, for our own GameViewer.

Used only when the game is NOT on Lichess -- a Lichess game keeps the
Lichess embed, which lets readers switch to other games from the same
event (user's call, 2026-10-06). pgn_from_lichess_embed is kept for other
uses but draft.py doesn't call it for the board.

Source: the page itself. Chess.com reports show each game as a diagram
  whose PGN comes from Chess.com's diagram endpoint (see
  _chesscom_diagram_pgns). ChessBase articles load their board from a PGN
  file named in a data-url attribute. One file can hold several games, so
  a game is only used when it can be picked unambiguously (the players the
  draft named, or the only game whose two players both appear in the body).

Only the main line and a few headers are kept: the source's annotations
are its own work, not ours to republish.
"""

import html
import json
import re
from pathlib import Path
from datetime import date as datetime_date
import urllib.parse

import requests

import fetch_proxy

USER_AGENT = "Chess-Herald-Pipeline/1.0 (https://chessherald.com)"
TIMEOUT = 30
KEEP_HEADERS = ("Event", "Site", "Date", "Round", "White", "Black", "Result", "Variant", "SetUp", "FEN")
PGN_URL_RE = re.compile(r'data-url="([^"]+\.pgn)"', re.IGNORECASE)
CHESSCOM_DIAGRAM_RE = re.compile(r"diagram_\d+_(\d+)")
_PGN_TOKEN_RE = re.compile(
    r"\d+\.|1-0|0-1|1/2-1/2|\*|(?:[KQRBN]?[a-h]?[1-8]?x?[a-h][1-8](?:=[QRBN])?|O-O(?:-O)?|[PNBRQK]?@[a-h][1-8])[+#]?"
)
EMBED_RE = re.compile(r"lichess\.org/embed/broadcast/[^/]+/[^/]+/(\w{8})/(\w{8})")


def _get(url: str) -> str | None:
    try:
        response = fetch_proxy.get(url, headers={"User-Agent": USER_AGENT}, timeout=TIMEOUT)
        response.raise_for_status()
        response.encoding = response.encoding or "utf-8"
        return response.text
    except requests.RequestException:
        return None


def split_games(pgn: str) -> list[str]:
    games = re.split(r"\n\s*\n(?=\[Event )", pgn.strip().replace("\r\n", "\n"))
    return [g.strip() for g in games if g.strip().startswith("[")]


def headers(game: str) -> dict:
    return dict(re.findall(r'^\[(\w+) "([^"]*)"\]', game, re.MULTILINE))


def clean_game(game: str) -> str:
    """Headers we show plus the bare main line -- no comments, variations,
    NAGs or clock data."""
    head = headers(game)
    moves = game.split("\n\n", 1)[1] if "\n\n" in game else ""
    moves = re.sub(r"\{[^}]*\}", " ", moves)
    while True:
        stripped = re.sub(r"\([^()]*\)", " ", moves)
        if stripped == moves:
            break
        moves = stripped
    moves = re.sub(r"\$\d+|\d+\.\.\.", " ", moves)
    moves = re.sub(r"(?<=[\w+#=])[!?]+", "", moves)  # "a5??" -> "a5"
    # Annotation glyphs standing as their own token: "N" for a novelty
    # (Chess.com, caught live 2026-10-11 -- it shifted every later move by a
    # ply), and evaluation signs.
    # Anything else that isn't a move, a move number or the result goes
    # too (Chess.com's diagram PGNs carry a "\u2612" glyph, caught 2026-11-02).
    moves = " ".join(t for t in moves.split() if _PGN_TOKEN_RE.fullmatch(t))
    kept = "\n".join(f'[{k} "{head[k]}"]' for k in KEEP_HEADERS if k in head)
    return kept + "\n\n" + " ".join(moves.split()) + "\n"


def _surnames(tag: str) -> set[str]:
    return {t.lower() for t in re.split(r"[\s,.]+", tag) if len(t) >= 3}


def _plays(game: str, name: str) -> bool:
    if not name:
        return False
    head = headers(game)
    surname = name.strip().split()[-1].lower()
    return surname in _surnames(head.get("White", "")) | _surnames(head.get("Black", ""))


def _first_mention(tag: str, text: str) -> int | None:
    """Where the article first names this player ("Fischer, Robert James" ->
    "fischer"; "Praggnanandhaa R" -> "praggnanandhaa"), or None."""
    surname = tag.split(",")[0] if "," in tag else tag
    spots = [m.start() for w in re.findall(r"[\w'-]{3,}", surname.lower())
             for m in [re.search(r"\b" + re.escape(w) + r"\b", text)] if m]
    return min(spots) if spots else None


def pick_game(games: list[str], body: str, player1: str = "", player2: str = "") -> str | None:
    if player1 and player2:
        named = [g for g in games if _plays(g, player1) and _plays(g, player2)]
        if len(named) == 1:
            return named[0]
    text = body.lower()
    in_body = []
    for g in games:
        head = headers(g)
        white, black = _first_mention(head.get("White", ""), text), _first_mention(head.get("Black", ""), text)
        if white is not None and black is not None:
            # Where the pair is first discussed: the later of the two names'
            # first mentions.
            in_body.append((max(white, black), g))
    if not in_body:
        return None
    # A round report names many games; the lead game is the one whose
    # players the article reaches first (2026-10-11, U.S. Championship).
    first = min(spot for spot, _ in in_body)
    lead = [g for spot, g in in_body if spot == first]
    if len(lead) > 1:
        # Several games between the same pair (an arena, a knockout match):
        # the one the article quotes moves from -- caught 2026-11-02,
        # Firouzja's 2...d6 win over Nakamura, not Nakamura's earlier win.
        # When the moves don't tell them apart, the last decisive game, the
        # one that settled it, like the Lichess lookup -- caught 2026-11-05:
        # Ding's exit to Xiao Tong showed a drawn rapid game, not the blitz
        # tiebreak Xiao won.
        quoted = [_quoted_in(g, body) for g in lead]
        best = max(quoted)
        if best > 0:
            return lead[quoted.index(best)]
        decisive = [g for g in lead if headers(g).get("Result") in ("1-0", "0-1")]
        return (decisive or lead)[-1]
    return lead[0]


def _quoted_in(game: str, body: str) -> int:
    from game_links import link_moves

    linked, _ = link_moves(body, clean_game(game))
    return linked.count("](#ply-")


def pgn_from_lichess_embed(embed_url: str) -> str | None:
    m = EMBED_RE.search(embed_url or "")
    if not m:
        return None
    round_id, game_id = m.groups()
    return _get(f"https://lichess.org/api/study/{round_id}/{game_id}.pgn")


def _chesscom_diagram_pgns(page: str) -> str | None:
    """Chess.com reports show games as diagrams ("diagram_3_15843838"); each
    one's PGN comes from its public diagram endpoint. Added 2026-10-11 so
    the U.S. Championship (not on Lichess) gets our own board."""
    games = []
    for diagram_id in dict.fromkeys(CHESSCOM_DIAGRAM_RE.findall(page)):
        try:
            response = fetch_proxy.get(f"https://www.chess.com/callback/diagram/{diagram_id}",
                                    headers={"User-Agent": USER_AGENT}, timeout=TIMEOUT)
            response.raise_for_status()
            data = response.json()
        except (requests.RequestException, ValueError):
            continue
        if data.get("type") != "chessGame":
            continue
        for setup in data.get("setup") or []:
            if (setup.get("pgn") or "").strip().startswith("["):
                games.append(_with_real_names(setup["pgn"].strip()))
    # An online game's Event is just "Live Chess"; the report's own title
    # names the event ("Bullet Brawl Oct 31, 2026: Firouzja Snaps...").
    title = re.search(r"<title>\s*([^<:]+):", page)
    if title:
        event = html.unescape(title.group(1)).strip().replace('"', "'")
        games = [re.sub(r'^\[Event "Live Chess"\]', f'[Event "{event}"]', g, flags=re.MULTILINE) for g in games]
    return "\n\n".join(games) or None


_REAL_NAMES: dict[str, str] = {}


def _real_name(username: str) -> str:
    """A Chess.com username's profile name ("Firouzja2003" -> "Alireza
    Firouzja"), or the username when the profile gives none. Caught
    2026-11-02: Bullet Brawl games carry usernames only, so no game matched
    the players the article names and the piece got no board."""
    key = username.lower()
    if key not in _REAL_NAMES:
        name = ""
        try:
            response = requests.get(f"https://api.chess.com/pub/player/{urllib.parse.quote(key)}",
                                    headers={"User-Agent": USER_AGENT}, timeout=TIMEOUT)
            if response.ok:
                name = (response.json().get("name") or "").strip()
        except (requests.RequestException, ValueError):
            pass
        _REAL_NAMES[key] = name or username
    return _REAL_NAMES[key]


def _with_real_names(pgn: str) -> str:
    if '[Site "Chess.com"]' not in pgn:
        return pgn
    return re.sub(r'^\[(White|Black) "([^"]+)"\]', lambda m: f'[{m.group(1)} "{_real_name(m.group(2))}"]',
                  pgn, flags=re.MULTILINE)


def pgn_from_source_page(source_url: str) -> str | None:
    page = _get(source_url) if source_url else None
    if not page:
        return None
    # Every game file on the page, not just the first (caught 2026-10-31:
    # the Myagmarsuren obituary got the 1960 game listed first, never seeing
    # the Fischer and Larsen games the piece is about).
    urls = list(dict.fromkeys(PGN_URL_RE.findall(page)))
    if urls:
        files = [_get(urllib.parse.urljoin(source_url, u)) for u in urls]
        joined = "\n\n".join(f.strip() for f in files if f)
        return joined or None
    if "chess.com" in urllib.parse.urlparse(source_url).netloc:
        return _chesscom_diagram_pgns(page)
    return None


def find_game_pgn(source_url: str | list[str], embed_url: str, body: str, player1: str = "", player2: str = "") -> str | None:
    """Returns a cleaned single-game PGN, or None. source_url may be a list:
    every source of a merged story is tried in order, since the primary one
    may have no games (ChessBase's U.S. Championship round 4 report, while
    the merged Chess.com report had all four -- caught live 2026-10-14)."""
    urls = [source_url] if isinstance(source_url, str) else list(source_url)
    candidates = [pgn_from_lichess_embed(embed_url) if embed_url else None]
    candidates += [pgn_from_source_page(url) for url in urls if url]
    for raw in candidates:
        if not raw:
            continue
        game = pick_game(split_games(raw), body, player1, player2)
        if game:
            return clean_game(game)
    return None


# "Game 28" in a headline names the one game the story is about; a source
# that only annotates other games of the match doesn't give it (user's call,
# 2026-11-08: the Bullet Grandpa's single win over Dubov, game 28 of 100,
# was only a video clip, and the piece showed one of Dubov's wins).
_GAME_NUMBER_RE = re.compile(r"\bgame\s+(\d{1,3})\b", re.IGNORECASE)
_HANDLE_RE = re.compile(r"(?<![\w.])@([A-Za-z0-9_-]{3,25})\b")


def headline_game_number(title: str) -> int | None:
    m = _GAME_NUMBER_RE.search(title or "")
    return int(m.group(1)) if m else None


def chesscom_numbered_game(text: str, number: int, around: datetime_date) -> tuple[str, str] | None:
    """Game `number` of a match between a Chess.com account named in the
    source (@handle) and the opponent it played most often on one day within
    three days before `around`, counted in the order the games ended.
    Returns (PGN with real names, caption) or None."""
    from datetime import datetime, timedelta, timezone

    for handle in dict.fromkeys(h.lower() for h in _HANDLE_RE.findall(text or "")):
        games = []
        for month in {(around - timedelta(days=d)).strftime("%Y/%m") for d in (0, 3)}:
            try:
                response = requests.get(f"https://api.chess.com/pub/player/{handle}/games/{month}",
                                        headers={"User-Agent": USER_AGENT}, timeout=TIMEOUT)
                if response.ok:
                    games += response.json().get("games", [])
            except (requests.RequestException, ValueError):
                continue
        days: dict[tuple[str, str], list[dict]] = {}
        for game in games:
            day = datetime.fromtimestamp(game.get("end_time", 0), timezone.utc).date()
            if not (around - timedelta(days=3) <= day <= around):
                continue
            white, black = game["white"]["username"], game["black"]["username"]
            opponent = black if white.lower() == handle else white
            days.setdefault((day.isoformat(), opponent.lower()), []).append(game)
        if not days:
            continue
        (day, _), match = max(days.items(), key=lambda kv: len(kv[1]))
        if len(match) < number:
            continue
        match.sort(key=lambda g: g["end_time"])
        game = match[number - 1]
        pgn = game.get("pgn") or ""
        white = _real_name(game["white"]["username"])
        black = _real_name(game["black"]["username"])
        pgn = re.sub(r'^\[White "[^"]*"\]', f'[White "{white}"]', pgn, flags=re.M)
        pgn = re.sub(r'^\[Black "[^"]*"\]', f'[Black "{black}"]', pgn, flags=re.M)
        pgn = re.sub(r'^\[Round "[^"]*"\]', f'[Round "{number}"]', pgn, flags=re.M)
        result = re.search(r'^\[Result "([^"]+)"\]', pgn, re.M)
        caption = f"Game {number}: {white} - {black}, {(result.group(1) if result else '').replace('1/2-1/2', 'draw')}"
        print(f"  numbered game: {handle} v {black if white.lower() != handle else white}, {day}, {caption}")
        return clean_game(pgn), caption.rstrip(", ")
    return None


# Chess.com accounts of players we cover (data/chesscom-handles.json, each
# checked: a titled account whose profile carries the player's name). Kept
# internal for now (user's call, 2026-11-19), not shown on player pages.
_HANDLES_PATH = Path(__file__).resolve().parent.parent / "data" / "chesscom-handles.json"
_EVENT_STOP = {"chess", "the", "and", "with", "from", "into", "after", "wins", "lead", "leads", "beats", "straight", "third"}


def _handles() -> dict[str, str]:
    try:
        return json.loads(_HANDLES_PATH.read_text())
    except (OSError, ValueError):
        return {}


def chesscom_player_game(event_text: str, players: list[str], around: datetime_date, body: str = "") -> tuple[str, str] | None:
    """A Chess.com game from the event by a player the article names, for a
    results piece about an event played only on Chess.com, which has no
    Lichess broadcast (user's call, 2026-11-19: the Chess Club Showdown
    piece had no board though Martinez's games were in his archive). The
    game must come from a Chess.com tournament whose name shares a word with
    the event text; the player's latest win there, else latest decisive game, else the latest
    (games under five moves skipped). Returns (PGN with real names, caption)."""
    from datetime import datetime, timedelta, timezone

    handles = {k.lower(): v for k, v in _handles().items()}
    words = {w.lower() for w in re.findall(r"[A-Za-z]{4,}", event_text or "")} - _EVENT_STOP
    if not words:
        return None
    for player in players:
        handle = handles.get(player.lower())
        if not handle:
            surname = player.split()[-1].lower()
            handle = next((h for n, h in handles.items() if n.split()[-1] == surname), None)
        if not handle:
            continue
        games = []
        for month in {(around - timedelta(days=d)).strftime("%Y/%m") for d in (0, 3)}:
            try:
                response = requests.get(f"https://api.chess.com/pub/player/{handle.lower()}/games/{month}",
                                        headers={"User-Agent": USER_AGENT}, timeout=TIMEOUT)
                if response.ok:
                    games += response.json().get("games", [])
            except (requests.RequestException, ValueError):
                continue
        def _moves(g: dict) -> int:
            return len(re.findall(r"\b\d+\.\s", re.sub(r"\{[^}]*\}", "", (g.get("pgn") or "").split("\n\n", 1)[-1])))

        picked, untagged = [], []
        for game in games:
            day = datetime.fromtimestamp(game.get("end_time", 0), timezone.utc).date()
            if not (around - timedelta(days=3) <= day <= around):
                continue
            slug = (game.get("tournament") or game.get("match") or "").rstrip("/").rsplit("/", 1)[-1]
            if not slug:
                untagged.append(game)
                continue
            slug_words = {w for w in re.split(r"[-\d]+", slug.lower()) if len(w) >= 4}
            if slug_words & words and _moves(game) >= 5:
                picked.append((game["end_time"], slug, game))
        # A final or playoff after the arena is often filed under no
        # tournament (2026-11-19: the Showdown final): games the player
        # finished within three hours after their last event game count too.
        if picked:
            last_end, slug0 = max((p[0], p[1]) for p in picked)
            for game in untagged:
                if 0 < game["end_time"] - last_end <= 3 * 3600 and _moves(game) >= 5:
                    picked.append((game["end_time"], slug0, game))
        if not picked:
            continue
        picked.sort(key=lambda t: t[0])
        # The player's own latest win first: the story is about them.
        def _won(g: dict) -> bool:
            side = "white" if g["white"]["username"].lower() == handle.lower() else "black"
            return g[side].get("result") == "win"

        wins = [p for p in picked if _won(p[2])]
        # The game the article describes, when it gives its length ("won his
        # first game in 22 moves"): a win of exactly that many moves.
        lengths = {int(n) for n in re.findall(r"\bin (\d{1,3}) moves\b", body or "")}
        described = [p for p in wins if _moves(p[2]) in lengths]
        if described:
            wins = described
        decisive = [p for p in picked if '[Result "1/2-1/2"]' not in p[2].get("pgn", "")]
        _, slug, game = (wins or decisive or picked)[-1]
        event = " ".join(w.capitalize() for w in re.split(r"-", re.sub(r"-\d+$", "", slug)) if w)
        pgn = game.get("pgn") or ""
        white = _real_name(game["white"]["username"])
        black = _real_name(game["black"]["username"])
        pgn = re.sub(r'^\[White "[^"]*"\]', f'[White "{white}"]', pgn, flags=re.M)
        pgn = re.sub(r'^\[Black "[^"]*"\]', f'[Black "{black}"]', pgn, flags=re.M)
        pgn = re.sub(r'^\[Event "[^"]*"\]', f'[Event "{event}"]', pgn, flags=re.M)
        result = re.search(r'^\[Result "([^"]+)"\]', pgn, re.M)
        caption = f"{event}: {white} - {black}, {(result.group(1) if result else '').replace('1/2-1/2', 'draw')}"
        print(f"    chess.com game: {handle} {caption}")
        return clean_game(pgn), caption.rstrip(", ")
    return chesscom_match_game(players, around, handles)


def _archive(handle: str, around: datetime_date, days: int) -> list[dict]:
    from datetime import timedelta

    games = []
    for month in sorted({(around - timedelta(days=d)).strftime("%Y/%m") for d in (0, days)}):
        try:
            response = requests.get(f"https://api.chess.com/pub/player/{handle.lower()}/games/{month}",
                                    headers={"User-Agent": USER_AGENT}, timeout=TIMEOUT)
            if response.ok:
                games += response.json().get("games", [])
        except (requests.RequestException, ValueError):
            continue
    return games


def chesscom_match_game(players: list[str], around: datetime_date, handles: dict[str, str] | None = None,
                        days: int = 5) -> tuple[str, str] | None:
    """A game from a head-to-head match between two players the article
    names, played as private challenges with no tournament tag (caught
    2026-12-12: the Speed Chess Championship's Praggnanandhaa-So match, 23
    games in both archives, got no board). The match is the pair's games on
    one day (at least four); the first-named player's latest win, else the
    last decisive game, captioned "Game N" in finishing order."""
    from datetime import datetime, timedelta, timezone

    handles = handles if handles is not None else {k.lower(): v for k, v in _handles().items()}

    def handle_of(player: str) -> str | None:
        found = handles.get(player.lower())
        if not found:
            surname = player.split()[-1].lower()
            found = next((h for n, h in handles.items() if n.split()[-1] == surname), None)
        return found.lower() if found else None

    named = [(p, handle_of(p)) for p in players]
    named = [(p, h) for p, h in named if h]
    for i, (_, handle) in enumerate(named):
        for _, other in named[i + 1:]:
            if other == handle:
                continue
            days_games: dict[str, list[dict]] = {}
            for game in _archive(handle, around, days):
                day = datetime.fromtimestamp(game.get("end_time", 0), timezone.utc).date()
                if not (around - timedelta(days=days) <= day <= around):
                    continue
                pair = {game["white"]["username"].lower(), game["black"]["username"].lower()}
                if pair == {handle, other}:
                    days_games.setdefault(day.isoformat(), []).append(game)
            if not days_games:
                continue
            match = max(days_games.values(), key=len)
            if len(match) < 4:
                continue
            match.sort(key=lambda g: g["end_time"])

            def won(g: dict) -> bool:
                side = "white" if g["white"]["username"].lower() == handle else "black"
                return g[side].get("result") == "win"

            decisive = [g for g in match if g["white"].get("result") == "win" or g["black"].get("result") == "win"]
            game = ([g for g in match if won(g)] or decisive or match)[-1]
            number = match.index(game) + 1
            pgn = game.get("pgn") or ""
            white = _real_name(game["white"]["username"])
            black = _real_name(game["black"]["username"])
            pgn = re.sub(r'^\[White "[^"]*"\]', f'[White "{white}"]', pgn, flags=re.M)
            pgn = re.sub(r'^\[Black "[^"]*"\]', f'[Black "{black}"]', pgn, flags=re.M)
            pgn = re.sub(r'^\[Round "[^"]*"\]', f'[Round "{number}"]', pgn, flags=re.M)
            result = re.search(r'^\[Result "([^"]+)"\]', pgn, re.M)
            caption = f"Game {number}: {white} - {black}, {(result.group(1) if result else '').replace('1/2-1/2', 'draw')}"
            print(f"    chess.com match game: {handle} v {other}, {caption}")
            return clean_game(pgn), caption.rstrip(", ")
    return None
