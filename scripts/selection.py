"""
Selection: scores every candidate in data/candidates.json with a simple,
explainable heuristic and picks the day's articles.

Daily volume, per user decision:
  - At most 1 calendar-sourced (chesstournamentcalendar.com aggregate) article.
    Ingestion (see CALENDAR_SCHEDULE in ingest.py) already guarantees at most
    one such candidate exists on any given day, so this is really just "take
    it if it's there" -- but the cap is enforced here too, defensively.
  - 2 external (Chess.com / FIDE) articles guaranteed, up to 4 if enough of
    them clear the quality bar (SCORE_THRESHOLD_FOR_EXTRA).

This is a v1 heuristic, expected to need tuning once real data is flowing;
keep the scoring criteria named and separable so that's easy.

Output: data/selected.json -- ranked list of chosen candidates, each with
its score and score breakdown for auditability (shows up in the draft's
frontmatter downstream, so a reviewer can see *why* something got picked).
"""

import json
import os
import sys
import re
from datetime import datetime, timedelta, timezone
from pathlib import Path

from coverage import drop_already_covered, drop_superseded_previews
from model_client import available as model_client_available, make_client

DATA_DIR = Path(__file__).parent.parent / "data"
CANDIDATES_PATH = DATA_DIR / "candidates.json"
SELECTED_PATH = DATA_DIR / "selected.json"

MIN_EXTERNAL_ARTICLES = 2
MAX_EXTERNAL_ARTICLES = 4
MAX_CALENDAR_ARTICLES_PER_DAY = 1
SCORE_THRESHOLD_FOR_EXTRA = 20  # (60 before source and length points were removed, 2026-11-20) -- above this, external articles 3-4 are allowed through

CALENDAR_KINDS = {"calendar-biggest", "calendar-comingup"}
MIN_PUBLISH_SCORE = 15  # 50 before source and length points were removed (2026-11-20)

# Higher-traffic / more clearly newsworthy outlets get a base bump.
SOURCE_TIER_SCORE = {
    "drama": 25,    # Chess.com -- high engagement potential
    "serious": 20,  # FIDE -- official/authoritative
    "features": 22, # ChessBase -- interviews, portraits, columns; the source we
                    # add for people-centered stories the other two rarely run
    "own-data": 15, # calendar aggregates -- always relevant to us, but not breaking news
}

# Keyword weight groups: title/summary matches add points per hit (capped).
KEYWORD_WEIGHTS = {
    # High-interest storylines readers actually click on.
    "scandal": 20, "cheat": 20, "cheating": 20, "controversy": 15, "banned": 15,
    # Generic words that fire on nearly every report were removed
    # (user's call, 2026-12-08: a Freestyle Worlds postponement scored 15 on
    # "world championship" alone; "world champion" hit 66 of 92 candidates,
    # "grandmaster" 39, "prize" 27). The title match keeps its major-event
    # bonus.
    "record": 10, "youngest": 10, "gm title": 8,
    "upset": 8, "protest": 10, "investigation": 12,
    "rating list": 18, "fide rating": 14,
    # People-centered stories (ChessBase's interviews and portraits, and
    # the occasional one from the other two sources). Small weights: a round
    # report mentions a "post-game interview" in passing.
    "childhood": 6, "grew up": 6, "in his own words": 8,
    "in her own words": 8, "his story": 6, "her story": 6, "retire": 6,
}
MAX_KEYWORD_SCORE = 30

# The monthly FIDE rating list release (and chess.com/FIDE pieces built
# around it, e.g. "Praggnanandhaa Indian No. 1 On September FIDE Rating
# List") is a recurring, evergreen-interest story that the plain keyword
# score can lose to that day's scandal/drama pieces -- but unlike those,
# it only exists once a month, so losing the slot means it's just gone.
# Guarantee it a spot the same way calendar items get one.
# "FIDE Ratings - October 2026" (ChessBase's monthly headline) has no
# "rating list" in it -- caught live 2026-10-02 when it and FIDE's own
# list story were both drafted.
RATING_LIST_PATTERN = re.compile(
    r"\brating list\b|\bFIDE ratings?\b.{0,12}\b(?:january|february|march|april|may|june|july|august|september|october|november|december)\b",
    re.IGNORECASE,
)
MAX_RATING_LIST_ARTICLES_PER_DAY = 1


# The list story also gets a score bonus, not just a guaranteed slot --
# user's call 2026-11-01: the November list piece (70) was the day's most
# interesting story but sat behind a Total Chess prep piece (100).
RATING_LIST_BONUS = 40


def is_rating_list_story(item: dict) -> bool:
    # The headline or opening only (caught 2026-11-08/10: a Gukesh profile
    # and the Anuj 100th-GM story took the +40 list bonus from a passing
    # "26th on the FIDE rating list" deep in the text).
    text = f"{item.get('title', '')} {(item.get('summary') or '')[:200]}"
    return bool(RATING_LIST_PATTERN.search(text))


def covered_rating_list_periods() -> set[str]:
    """Months whose FIDE list we already have a piece on (any status),
    marked `ratingListPeriod` -- the piece scripts/rating_list_piece.py
    writes when no source covers the list on the 1st (2026-12-01)."""
    periods = set()
    for path in ARTICLES_DIR.glob("*.md"):
        m = re.search(r'^ratingListPeriod: "(\d{4}-\d{2})"', path.read_text(encoding="utf-8")[:3000], re.M)
        if m:
            periods.add(m.group(1))
    return periods


_LIST_MONTH_RE = re.compile(
    r"\b(january|february|march|april|may|june|july|august|september|october|november|december)\s+(20\d{2})\b",
    re.IGNORECASE,
)


def _rating_list_month(item: dict) -> str:
    """The month of the list a story is about: the one its headline names,
    else the month it came out. Chess.com's January 2027 story went up late
    on 31 December and was dropped as December's (caught 2027-01-01)."""
    m = _LIST_MONTH_RE.search(item.get("title") or "")
    if m:
        return datetime.strptime(f"{m.group(1).title()} {m.group(2)}", "%B %Y").strftime("%Y-%m")
    return str(item.get("publishedAt") or "")[:7] or datetime.now(timezone.utc).strftime("%Y-%m")


def drop_covered_rating_lists(items: list[dict], covered: set[str] | None = None) -> list[dict]:
    """A late source on a month's list we already wrote up is stale: dropped
    before drafting, not left to the model's duplicate check (user's call,
    2026-12-01)."""
    covered = covered_rating_list_periods() if covered is None else covered
    kept = []
    for item in items:
        month = _rating_list_month(item)
        if is_rating_list_story(item) and month in covered:
            print(f"  Rating list already covered ({month}): {item['sourceName']}: {item['title']}")
            continue
        kept.append(item)
    return kept

# Chess.com's RSS feed mixes real news with site-feature/product promotion
# posts ("Play In The Special Edition Of The Gambit Cup", "Get Coached By
# The Almighty Mittens"). These read as calls-to-action addressed straight
# at the reader, not declarative news headlines ("X Wins Y", "X Signs With
# Y") -- a title starting with an imperative verb aimed at the reader is a
# reliable tell. Hard veto rather than a score penalty: no legitimate news
# story is worth publishing as a companion piece to an ad.
PROMO_TITLE_PATTERNS = [
    r"^play in\b", r"^get coached\b", r"^sign up\b", r"^register (for|now)\b",
    r"^enter the\b", r"^join (the|us)\b", r"^watch (the|as)\b", r"^try (the|our)\b",
    # Site features: playable bot sets (caught 2026-11-03: "Challenge the
    # Grand Chess Auto Bots", a reward promotion, was drafted).
    r"^challenge (the|our)\b", r"\bbots\b",
    # Not anchored to the start -- this is a site-feature-update framing
    # ("Daily Puzzles Just Got More Exciting"), not something a real news
    # headline about a player/event/tournament result would ever say.
    r"just got (more|better|easier|faster)\b",
    # The site announcing its own deals (user's call, 2026-11-11: "Hikaru
    # Nakamura Renews With Chess.com" was dropped as self-promotion).
    r"\b(renews?|re-?signs?|signs?|extends?|joins?)\b.{0,40}\bwith chess\.com\b",
]


# ChessBase is also a software company: a large share of its feed is its own
# product marketing ("ChessBase\u00b426 -- Tips for Beginners, part 32"), DVD and
# book announcements ("Evans & Friends Vol.1 & 2"), puzzle columns, and
# "-- Live!" stubs that are just a link to a live board. None of that is news,
# and unlike Chess.com's promos it isn't phrased as an imperative, so it gets
# its own list, applied to ChessBase items only.
CHESSBASE_PROMO_TITLE_PATTERNS = [
    r"chessbase.{0,3}\d{2}\b", r"^chessbase\b", r"tips for beginners", r"players? guide",
    r"problem challenge", r"endgame challenge", r"upcoming tournaments", r"help us build",
    r"cloud power", r"\bvol\.?\s*\d", r"\blive!?\s*$", r"\d+ years ago",
    r"\bfritz", r"\bmega database\b", r"\bplaychess\b",
    # Reviews of ChessBase's own training products ("Review: Robert Ris'
    # FritzTrainers...", 2026-10-10) are advertising, not news.
    r"^review\b", r"\bfritztrainer", r"\bdvds?\b",
    # ChessBase's video columns that sell the author's courses (caught
    # 2026-10-29: "Dragons of the Olympiad 2026 - The Monthly Dragon").
    r"\bmonthly dragon\b", r"\bmonthly\s+\w+\s*$",
    # Reviews of ChessBase Magazine issues (caught 2026-11-12: "CBM 233:
    # Aronian and Pragg shine", a product review, scored 92).
    r"^cbm\b", r"\bcbm\s*\d{2,3}\b", r"\bchessbase magazine\b",
]


# Administrative notices, not news -- caught live 2026-10-13: a media-
# accreditation notice and a three-week-old Council decision list were both
# drafted.
ADMIN_NOTICE_TITLE_PATTERNS = [
    r"\baccreditation\b", r"\bregistration\b", r"\blist of decisions\b",
    r"\bcouncil meeting\b", r"\bcall for (bids|applications|nominations|candidates)\b",
    r"\bminutes\b", r"\bdeadline (extended|approaching)\b", r"\bvacanc(y|ies)\b",
    # Ticket and pass sales (caught 2026-10-15: World Championship tickets).
    # Press releases, no exceptions (user's rule, 2026-10-17).
    r"\bpress release\b",
    # Not a bare "ticket": "punches his ticket to the Candidates" is news.
    r"\bticket sales\b", r"\b(tickets|passes) (are |go |now )*on sale\b",
    # Fan side-event programmes (caught 2026-10-20: "Join side activities of
    # the ... World Championship Match", a sign-up notice).
    r"\bside (activities|events)\b", r"\bjoin (the )?(fan |side )?(activities|events)\b",
    # Entry rules ("FIDE Statement on late entries for the World Rapid and
    # Blitz", 2026-12-22: the model check caught it three days, then not).
    r"\blate entr(y|ies)\b",
    # Viewing notices ("How To Watch FIDE World Championship 2026 Game 3",
    # 2026-11-26: drafted next to that day's game report and dropped).
    r"^how to watch\b",
]

# The same kind of notice can hide behind a neutral headline; its body sends
# readers to a ticket or sign-up page.
NOTICE_LEAD_CHARS = 600
ADMIN_NOTICE_BODY_RE = re.compile(
    r"tickets\.fide\.com|secure your (place|spot|seat)"
    # A course or programme's sign-up pitch (caught 2026-10-27: KCF Academy).
    r"|registration (is )?(now )?open(s|ed)? for|to join, visit|sign[- ]?up (now|today|at)"
    # A ChessBase post whose text sends readers to its own shop.
    r"|in our chessbase shop|fritztrainers? (in|from) (the|our) (chessbase )?shop",
    re.IGNORECASE,
)


def is_promotional(item: dict) -> bool:
    title = (item.get("title") or "").strip().lower()
    if any(re.search(pattern, title) for pattern in PROMO_TITLE_PATTERNS):
        return True
    if any(re.search(pattern, title) for pattern in ADMIN_NOTICE_TITLE_PATTERNS):
        return True
    # Only the opening: a notice leads with its ticket or sign-up link, while
    # FIDE ends every World Championship game report with a ticket footer
    # (caught 2026-11-30: that footer silently discarded its Game 5 report,
    # and most likely Games 1-4).
    if ADMIN_NOTICE_BODY_RE.search((item.get("summary") or "")[:NOTICE_LEAD_CHARS]):
        return True
    return item.get("sourceName") == "ChessBase" and any(
        re.search(pattern, title) for pattern in CHESSBASE_PROMO_TITLE_PATTERNS
    )


# A governance story (an election, a congress, a council decision), by its
# headline. Used to keep such stories out of the results bonus below and out
# of merges with results reports.
GOVERNANCE_TITLE_RE = re.compile(
    r"\belect(?:ed|s|ion|ions)\b|\bfide congress\b|\bpresidential\b|\bvice[- ]president\b"
    r"|\bgeneral assembly\b|\bcouncil\b",
    re.IGNORECASE,
)


# People-centered stories (an interview, a portrait, a personal column) --
# ChessBase's specialty -- are ranked by score like everything else, in a
# deliberate order of priority: major tournament results, then these, then
# governance elections (see the three bonuses below). Not a guaranteed slot:
# a slot would let an interview displace a major-results report on exactly
# the days results should come first. Instead a feature gets FEATURE_BONUS,
# sized to land between the two, and none of the results/governance bonuses
# (an interview about the Olympiad mentions its results and would otherwise
# earn the results bonus, outscoring the actual round reports -- caught in
# testing: the Olympic winners' interview scored 127 against round reports'
# 112-121).
FEATURE_BONUS = 15
# (2026-12-17, user's call: features had +40 and a guaranteed 80-89 band,
# so Speelman's teaching column led the front page at 80 over the world
# champion's Speed Chess win at 20. The band is gone and the bonus is 15,
# like the other specific signals: a profile or column fills a slot on a
# slow day, and a top-20 player in its headline adds +15 as for any story.)
# Birthday and anniversary pieces get a smaller bonus and skip the feature
# band (user's call, 2026-11-05: ChessBase's Torre 75th-birthday portrait
# scored 86 and outranked a live Bavarian Championship report, 67). They can
# run any day; an event's news can't.
FEATURE_ANNIVERSARY_BONUS = 10
_ANNIVERSARY_RE = re.compile(
    r"\bturns \d{2,3}\b|\bbirthday\b|\banniversary\b|\b\d{2,3} years ago\b|\bwould have (?:been|turned) \d{2,3}\b"
    r"|\bborn (?:on )?\d{1,2} \w+ \d{4}\b",
    re.IGNORECASE,
)


def is_anniversary_story(item: dict) -> bool:
    lead = f"{item.get('title', '')} {(item.get('summary') or '').strip()[:300]}"
    return bool(_ANNIVERSARY_RE.search(lead))
# Keyword hits in a feature's full text (thousands of characters, so nearly
# every generic keyword lands) are capped lower so they can't lift it into
# the results band.
FEATURE_MAX_KEYWORD_SCORE = 15
FEATURE_KEYWORD_RE = re.compile(
    r"\binterview\b|\bportrait\b|\bin conversation\b|\bopens? up\b|\bremembering\b|\bstory\b",
    re.IGNORECASE,
)
# "Firstname Lastname: ..." -- ChessBase's profile headline shape. Case-
# sensitive on purpose (it's detecting capitalized names), and a weaker
# signal than the keywords above: it also fits a plain news item about a
# person ("Bodhana Sivanandan: Youngest-Ever WGM at 11"), so a keyword match
# outranks it for the slot.
# Also "Firstname Lastname \u2013 ..." (2026-11-21: "Javokhir Sindarov \u2013 the
# next World Champion?", a full ChessBase profile, got no feature bonus and
# scored 30 against a docuseries teaser's 50).
FEATURE_PROFILE_RE = re.compile(r"^[A-Z][\w'\u2019.\-]+(?: [A-Z][\w'\u2019.\-]+){1,2}(?::| [\u2013\u2014]) ")

# Announcements of films, docuseries, podcasts and the like tease content we
# can't report on; naming top players in them is no sign of a strong story
# (user's call, 2026-11-21: the Gukesh docuseries teaser took the elite-field
# bonus and outscored the Sindarov profile). No elite-field bonus.
MEDIA_ANNOUNCEMENT_RE = re.compile(
    r"\b(docu-?series|documentar(?:y|ies)|film|movie|trailer|podcast|episodes?)\b", re.IGNORECASE)
# Press and media round-ups ("A look at the international press") are about
# the coverage, not the event: they get none of the event bonuses (user's
# call, 2026-11-25: the press review scored 110, level with the Game 1
# report, while the arbiter dispute was the better story).
PRESS_ROUNDUP_RE = re.compile(
    r"\b(press (review|round-?up)|media (review|round-?up)|look at the (international |world )?(press|media)"
    r"|what the (press|papers|media) (say|said|wrote)|in the (world )?press|press coverage|media coverage)\b",
    re.IGNORECASE)
COLUMN_PART_RE = re.compile(r"[\u2013\u2014:,(-]\s*part (?:\d+|one|two|three|four|five)\)?\s*$", re.IGNORECASE)
FEATURE_EXCLUDE_TITLE_RE = re.compile(r"\bR\d{1,2}\b|\bround \d+|\bday \d+", re.IGNORECASE)


_EVENT_WORD_RE = re.compile(
    r"\b(chess|masters|open|cup|championships?|showdown|memorial|classic|tour|liga|league|olympiad|festival"
    r"|invitational|brawl|tuesday|friday|rapid|blitz|tournament|series)\b",
    re.IGNORECASE,
)


def is_feature_story(item: dict) -> bool:
    if item.get("sourceName") != "ChessBase":
        return False
    title = item.get("title") or ""
    if FEATURE_EXCLUDE_TITLE_RE.search(title):
        return False
    # An instalment of a teaching series is a column, whatever event its
    # example comes from (2026-12-30: "Chess rules in practice ... Part 1"
    # took the event-page, follow-up and live-event points of the title
    # match that ended on 11 December, 80 in all).
    if COLUMN_PART_RE.search(title):
        return True
    # "US Championships: So and Liang remain perfect" has the profile shape
    # but names an event, not a person (caught live 2026-10-11).
    if _mentions_major_event(title.split(":", 1)[0].lower()):
        return False
    # "KazChess Masters: ..." and "Clutch Chess: ..." are events, not
    # people (caught 2026-10-29: both got the +40 feature bonus).
    if _EVENT_WORD_RE.search(title.split(":", 1)[0]):
        return False
    return bool(FEATURE_KEYWORD_RE.search(title) or FEATURE_PROFILE_RE.search(title))


# (A Nordic bonus of +15 used to sit here. Removed 2026-10-10, user's call:
# it matched "Scandinavian Defence" and lifted a product review over the
# U.S. Championship.)

# The major recurring/marquee tournaments -- not just the Olympiad -- are
# the biggest events on the calendar while they're running, and their
# daily round coverage should reliably outscore other same-day stories,
# even ones that happen to rack up more of the generic high-value
# keywords below through unrelated phrase matches. "Olympiad" used to
# just be one entry in KEYWORD_WEIGHTS worth 12 points, diluted by the
# same 30-point cap every other story competes for -- pulled out into its
# own uncapped bonus instead
# (caught live: a Total Chess Tour field announcement scored 80 purely
# from two different "world championship" phrasings, "youngest" and
# "grandmaster" -- all just describing players in its own roster, nothing
# about that story's actual newsworthiness -- while the real Olympiad Round 7 recap scored only 52 with
# "olympiad" contributing a mere 12 of that).
MAJOR_TOURNAMENT_KEYWORDS = [
    "olympiad", "candidates tournament", "world championship match",
    "grand chess tour", "sinquefield cup", "cairns cup", "tata steel",
    "norway chess", "fide world cup", "world team championship",
    "european team championship", "world rapid", "world blitz",
    # National title events of the top chess countries -- caught live
    # 2026-10-10: the U.S. Championship's opening-day preview scored 47 and
    # lost to a ChessBase product review.
    "u.s. championship", "us championship", "u.s. chess championship",
    "u.s. women's championship", "us women's championship", "american cup",
    "world junior", "world cup",
    # Caught 2026-10-18: a ChessBase preview (67) beat Chess.com's round 1
    # report (54) because the Club Cup had no major-event bonus.
    "european club cup", "european chess club cup", "women's club cup",
]
MAJOR_TOURNAMENT_BONUS = 45
# The same events without results yet (a preview, a field announcement):
# well above routine stories, still below the event's own round reports.
MAJOR_EVENT_PREVIEW_BONUS = 25

# A new FIDE president is a once-every-few-years governance story, not a
# routine federation announcement -- worth guaranteeing a slot the way the
# major-tournament and rating-list stories already are, but it should
# still lose to that day's actual tournament-results coverage when both
# land the same day (caught live: 2026-09-26's Turlov-elected-president
# story scored 45 and 33 under the plain keyword/specificity scoring,
# both well under SCORE_THRESHOLD_FOR_EXTRA -- so it never ran at all,
# even though it's arguably the single biggest governance story of the
# whole Olympiad). GOVERNANCE_ELECTION_BONUS is deliberately smaller than
# MAJOR_TOURNAMENT_BONUS so an Olympiad round recap (or similar) always
# outscores it when both are candidates the same day, but large enough to
# clear SCORE_THRESHOLD_FOR_EXTRA on its own.
#
# Narrow and proximity-based on purpose, same reasoning as
# tournament_has_round_context below: "fide" and "president" both
# appearing somewhere in a long piece (an awards gala thanking dignitaries
# who happen to hold the word "president" in an unrelated title, say)
# isn't the same as the piece actually being about a FIDE presidential
# election -- require one of a small set of phrases that only a genuine
# election story would use.
GOVERNANCE_ELECTION_RE = re.compile(
    r"elected\s+(?:as\s+)?(?:the\s+)?(?:new\s+)?president\s+of\s+fide"
    r"|elected\s+(?:new\s+)?fide\s+president"
    r"|new\s+fide\s+president"
    r"|fide\s+presidential\s+election",
    re.IGNORECASE,
)
GOVERNANCE_ELECTION_BONUS = 35


def score_governance_election(text: str) -> int:
    return GOVERNANCE_ELECTION_BONUS if GOVERNANCE_ELECTION_RE.search(text) else 0

# A tournament name alone isn't enough -- a story can mention "the
# Olympiad" purely as a dateline or backdrop ("signed on the sidelines of
# the 46th Chess Olympiad") without being about its competition at all
# (caught live: a Commonwealth-Chessveda partnership announcement and a
# FIDE Women's Commission meeting recap both mentioned "Olympiad" -- the
# former four times, more than the genuine round recap's one -- purely as
# location/context, and both would have wrongly earned the same bonus as
# actual round coverage on a raw keyword-presence check). Require it to
# co-occur with an actual result/standings signal: a scoreline, explicit
# round/day labeling, or a result verb -- the same kind of language any
# genuine round recap uses and a dateline mention never does.
# \d{1,2}, not \d+ -- an unbounded digit count also matches a year range like
# "2024-2026" (caught live: an awards-ceremony article said "the 2024-2026
# Olympiad cycle," an en-dash year range sitting right next to the word
# "Olympiad," and the unbounded version read it as a match score, wrongly
# attaching a round-results standings table to a piece with zero actual
# round-by-round results). No real chess team-match score reaches 3 digits.
_SCORELINE_RE = re.compile(r"\b\d{1,2}(?:\.5)?\s*[-–]\s*\d{1,2}(?:\.5)?\b")
# Digit form ("Round 9", "Day 8") AND spelled-out form ("round two", "round
# nine", "after six rounds") -- Chess.com's own round recaps consistently
# spell round numbers out in prose (caught live: real stored summaries for
# rounds 2, 6, and 9 read "round two", "after six rounds", "round nine" --
# every one of them would have silently failed a digit-only check, which
# would have broken tournament_has_round_context's same-sentence proximity
# test for genuine Olympiad recaps, not just excluded false positives).
_NUMBER_WORDS = (
    r"one|two|three|four|five|six|seven|eight|nine|ten|eleven|twelve|thirteen|fourteen|fifteen"
)
_ROUND_LABEL_RE = re.compile(
    rf"\b(?:round|day)\s+(?:\d+|{_NUMBER_WORDS})\b|\b(?:{_NUMBER_WORDS})\s+rounds?\b",
    re.IGNORECASE,
)
# Deliberately narrow to words that are near-exclusively used for an
# actual competitive result in chess-news prose -- broader verbs like
# "wins"/"leads"/"drew" look precise but aren't: they're common enough in
# ordinary English (a commission "leading" outreach efforts, someone who
# "drew on her experience") that a policy or business story clears them
# almost by accident (caught live, both from the same Women's Commission
# meeting recap and a Total Chess Tour announcement that also happened to
# name "Norway Chess" as the format's inventor rather than as a place
# where a game was actually played).
RESULT_SIGNAL_WORDS = ["beat", "beats", "defeat", "defeated", "match point", "standings", "qualifie", "eliminat"]
# Word-boundary, not substring: a plain `w in text_lower` check matches "beat"
# inside a name like "Beatriz" -- and a leading-\b-only fix doesn't actually
# close that gap, since "beat" also starts at a genuine word boundary in
# "Beatriz" (caught live: WGM Beatriz Irene Franco Valencia, named in a
# ChessMom Project human-interest piece with zero actual results content,
# wrongly satisfied this gate and pulled in an unrelated Olympiad standings
# table). Every complete word in the list gets both boundaries; only
# "qualifie"/"eliminat" are deliberate truncated stems (qualifie[d/r],
# eliminat[ed/ion]) and keep a trailing-open match.
_RESULT_SIGNAL_RE = re.compile(
    r"\bbeats?\b|\bdefeat(?:ed)?\b|\bmatch point\b|\bstandings\b|\bqualifie|\beliminat",
    re.IGNORECASE,
)


def _has_result_signal(text_lower: str) -> bool:
    if _SCORELINE_RE.search(text_lower) or _ROUND_LABEL_RE.search(text_lower):
        return True
    return bool(_RESULT_SIGNAL_RE.search(text_lower))


_TOURNAMENT_PROXIMITY_WINDOW = 60


def tournament_has_round_context(text_lower: str, tournament_key: str) -> bool:
    """True only if `tournament_key` sits within `_TOURNAMENT_PROXIMITY_WINDOW`
    characters of an actual round/day label or scoreline -- not just
    somewhere in the same article.

    A raw "tournament name anywhere + result signal anywhere" check (what
    attach_standings_table used to do) is too coarse: a story can mention a
    tournament purely as a backdrop/contrast ("They aren't playing in the
    Olympiad...") while having its own, unrelated result language elsewhere
    in the piece (caught live: a Chess.com bullet-event recap said "They
    aren't playing in the Olympiad, but... joined a tie atop the
    standings" -- "olympiad" and "standings" both genuinely present, neither
    a substring collision, yet the story has nothing to do with the
    Olympiad's own results).

    A same-SENTENCE check (an earlier version of this function) is the
    obvious next idea, but chess journalism is full of periods that aren't
    sentence-ends -- "U.S." above all, but also "GM.", "IM." -- and a naive
    splitter treats every one as a hard break (caught live: the real stored
    summary for Round 9, "...regained sole lead of the 46th Chess Olympiad
    2026 after beating top seed U.S. in round nine," got its own tournament
    name and round label split into two different "sentences" by the
    U.S./round-nine period, which would have wrongly excluded a genuine
    round recap). A character-distance window sidesteps sentence-boundary
    detection entirely. The window size is calibrated against every
    genuine round recap's actual archived source text (data/selected.json
    history) checked so far: the tournament name and its round/day label or
    scoreline never sit more than 37 characters apart in any of them, while
    both known false positives (the "3+0 Thursday" bullet recap and a
    Disability Olympiad recap) have no round-label/scoreline match in the
    entire text at all, at any distance -- so this isn't a close call tuned
    to one example, there's a wide margin on both sides.
    """
    tournament_spans = [m.span() for m in re.finditer(re.escape(tournament_key), text_lower)]
    if not tournament_spans:
        return False
    label_spans = [m.span() for m in _ROUND_LABEL_RE.finditer(text_lower)]
    label_spans += [m.span() for m in _SCORELINE_RE.finditer(text_lower)]
    for t_start, t_end in tournament_spans:
        for l_start, l_end in label_spans:
            gap = max(l_start - t_end, t_start - l_end, 0)
            if gap <= _TOURNAMENT_PROXIMITY_WINDOW:
                return True
    return False


# An age-group event is not the World Championship (2026-11-20: the World
# Junior's opening report took "world championship" and "world champion").
_AGE_GROUP_RE = re.compile(r"\b(junior|youth|cadet|senior|u-?\d{2}|under[- ]\d{2}|school|amateur|girls)\b", re.IGNORECASE)
_WORLD_TITLE_KEYWORDS = {"world champion", "world championship"}
AGE_GROUP_WORLDS_BONUS = 30
# Rapid or blitz age-group worlds count like a national title (2026-12-14,
# user's call: the World U7-17 Rapid got 30, above the Italian Championship).
AGE_GROUP_FAST_WORLDS_BONUS = 15
_FAST_RE = re.compile(r"\b(rapid|blitz|bullet)\b", re.IGNORECASE)
AGE_GROUP_WORLDS_RE = re.compile(
    r"\bworld\b[^.]*\b(cadets?|youth|juniors?|u-?\d{1,2}|under[- ]\d{1,2})\b[^.]*\b(winners?|champions?|crowned|wins?|won|titles?|gold|medals?|dominates?)\b"
    r"|\b(winners?|champions?|crowned|dominates?)\b[^.]*\bworld\b[^.]*\b(cadets?|youth|juniors?|u-?\d{1,2}|under[- ]\d{1,2})\b",
    re.IGNORECASE,
)


# Keywords count only in the headline and the story's opening, as whole
# words (2026-12-08: "recorded" counted as "record", a product page as
# "cheat", and a passing mention deep in a report as the story's subject).
KEYWORD_OPENING_CHARS = 700  # one window for every opening signal (400 missed Bodhana's "11-year-old" at 643; 700 for all changed one of 92 past scores)


def score_keywords(text: str, title: str = "") -> int:
    """Each keyword once; one contained in a longer keyword that matched at
    the same place doesn't count again ("world champion" inside "world
    championship" -- caught 2026-11-20, 15 points twice from one phrase)."""
    text_lower = text[: len(title or "") + 1 + KEYWORD_OPENING_CHARS].lower()
    spans = []
    for kw in KEYWORD_WEIGHTS:
        for m in re.finditer(r"\b" + re.escape(kw) + r"\b", text_lower):
            spans.append((m.start(), m.end(), kw))
    age_group = bool(_AGE_GROUP_RE.search(title or ""))
    counted = set()
    for start, end, kw in spans:
        if kw in counted:
            continue
        if any(s <= start and end <= e and (e - s) > (end - start) for s, e, _ in spans):
            continue
        if age_group and kw in _WORLD_TITLE_KEYWORDS:
            continue
        counted.add(kw)
    return min(sum(KEYWORD_WEIGHTS[kw] for kw in counted), MAX_KEYWORD_SCORE)



# "former world rapid chess champion" is a player's title, not the event --
# caught live 2026-10-10: a streamer's bullet challenge to Dubov earned the
# full major-event bonus from his bio line and outscored the U.S.
# Championship.
_TITLE_AFTER_EVENT_RE = re.compile(r"\s+(?:chess\s+)?champion\b(?!ship)")


def _mentions_major_event(text_lower: str) -> bool:
    for kw in MAJOR_TOURNAMENT_KEYWORDS:
        for m in re.finditer(re.escape(kw), text_lower):
            if _TITLE_AFTER_EVENT_RE.match(text_lower, m.end()):
                continue
            # "Esports World Cup" is not the FIDE World Cup (caught
            # 2026-11-07: an EWC 2027 announcement took the full bonus).
            if kw == "world cup" and re.search(r"e-?sports\s+$", text_lower[: m.start()]):
                continue
            return True
    return False


# How much of the summary counts as the story's opening for the event check:
# about one sentence. (A sentence split breaks on "U.S.".)
MAJOR_EVENT_LEAD_CHARS = 200


# A headline that announces the start is a preview, whatever last year's
# results its body recaps (caught 2026-10-18: "The European Club Cup kicks
# off in Budva" got the results bonus from last year's medal list).
PREVIEW_TITLE_RE = re.compile(r"\b(kicks? off|preview|gets? under ?way|set to (start|begin)|ahead of)\b", re.IGNORECASE)


def score_major_tournament(text: str, lead: str | None = None) -> int:
    """The event has to be named in the headline or opening (`lead`), not
    just mentioned in passing -- caught live 2026-10-11: a Freestyle Friday
    report got the full Olympiad bonus from "one of Uzbekistan's Olympiad
    heroes" and outscored both U.S. Championship round reports."""
    text_lower = text.lower()
    if not _mentions_major_event((lead if lead is not None else text).lower()):
        return 0
    return MAJOR_TOURNAMENT_BONUS if _has_result_signal(text_lower) else MAJOR_EVENT_PREVIEW_BONUS


def score_specificity(item: dict) -> int:
    """Longer, more detailed summaries tend to indicate a substantive story."""
    summary = item.get("summary") or ""
    words = len(re.findall(r"\w+", summary))
    if words >= 40:
        return 15
    if words >= 20:
        return 8
    return 0


# Priority bands for the three story types whose relative order is a policy,
# not an accident of keyword counts: major tournament results first, then
# people-centered features, then governance elections. Summing bonuses alone
# left the ranges overlapping (results down to 85, features up to 107,
# elections up to 86), so each type is clamped into its own band -- results
# at or above the floor, features inside theirs, elections at or below the
# ceiling -- and the clamp shows up as scoreBreakdown.bandAdjustment. Every
# other kind of story is untouched and competes by score as before.
RESULTS_SCORE_FLOOR = 90
FEATURE_SCORE_FLOOR = 80
FEATURE_SCORE_CEILING = 89
ELECTION_SCORE_CEILING = 79
# Raw feature scores (tier + capped keywords + specificity + FEATURE_BONUS) run
# about 65-105; that range maps onto the feature band.
FEATURE_RAW_LOW = 65
FEATURE_RAW_HIGH = 105


def _apply_priority_band(total: int, breakdown: dict, governance: bool) -> int:
    if breakdown.get("majorTournament") == MAJOR_TOURNAMENT_BONUS:
        return max(total, RESULTS_SCORE_FLOOR)
    if governance:
        return min(total, ELECTION_SCORE_CEILING)
    return total


# The final result of an event we've been covering -- caught live
# 2026-10-13: ChessBase's Fagernes final report (Jumabayev wins, Gloeckler's
# second GM norm) scored 51 and was left out after we had followed the
# event from round two.
FOLLOW_UP_RESULT_BONUS = 25
FOLLOW_UP_WINDOW_DAYS = 21
_FINAL_RESULT_RE = re.compile(
    r"\bwins?\b|\btakes? (?:the )?title\b|\bchampion\b|\btriumphs?\b|\bclinch(?:es)?\b|\bwinner\b",
    re.IGNORECASE,
)
_COMMON_TITLE_WORDS = {
    "chess", "round", "rounds", "after", "championship", "championships", "open", "tournament",
    "world", "first", "second", "third", "three", "final", "title", "leads", "wins", "weekly", "recap",
    "record", "points", "board", "field", "player", "players", "history", "straight", "becomes",
    "heads", "fills", "draws", "anchor", "biggest", "medal", "bronze", "silver", "slate", "rapid",
    "blitz", "classical", "january", "february", "march", "april", "june", "july", "august",
    "september", "october", "november", "december", "russian", "season", "event", "events",
    # Weekly online series: each week is a new event, not a follow-up.
    "titled", "tuesday", "freestyle", "friday", "bullet", "brawl", "thursday",
}
ARTICLES_DIR = Path(__file__).parent.parent / "src" / "content" / "articles"


def _recent_event_words(days: int = FOLLOW_UP_WINDOW_DAYS) -> set[str]:
    """Distinctive capitalised words (place and event names) found in at
    least two titles of articles published in the last `days` days, today's
    own batch excluded."""
    from datetime import date, timedelta

    cutoff = (date.today() - timedelta(days=days)).isoformat()
    today = date.today().isoformat()
    counts: dict[str, int] = {}
    for path in ARTICLES_DIR.glob("*.md"):
        text = path.read_text(encoding="utf-8")
        if 'reviewStatus: "published"' not in text or 'type: "recap"' in text:
            continue
        published = re.search(r'^publishDate:\s*"(\d{4}-\d{2}-\d{2})"', text, re.M)
        title = re.search(r'^title:\s*"(.*)"', text, re.M)
        if published and title and cutoff <= published.group(1) < today:
            for w in {w.lower() for w in re.findall(r"\b[A-Z][a-z]{4,}\b", title.group(1))}:
                counts[w] = counts.get(w, 0) + 1
    # An event we've been following shows up in at least two headlines; a
    # one-off name match doesn't count, and neither do players' names (the
    # photo captions list them) -- a player winning again is not a follow-up.
    people: set[str] = set()
    for path in ARTICLES_DIR.glob("*.md"):
        caption = re.search(r'^  caption:\s*"(.*)"', path.read_text(encoding="utf-8"), re.M)
        if caption:
            people |= {w.lower() for w in re.findall(r"[A-Za-z]+", caption.group(1))}
    return {w for w, n in counts.items() if n >= 2} - _COMMON_TITLE_WORDS - people


FOLLOW_UP_ONGOING_BONUS = 25


def _recent_event_phrases(days: int = FOLLOW_UP_WINDOW_DAYS) -> set[str]:
    """Event names in the openings of our articles from the last `days` days."""
    from datetime import date, timedelta

    cutoff = (date.today() - timedelta(days=days)).isoformat()
    phrases: set[str] = set()
    for path in ARTICLES_DIR.glob("*.md"):
        text = path.read_text(encoding="utf-8")
        if 'reviewStatus: "published"' not in text or 'type: "recap"' in text:
            continue
        published = re.search(r'^publishDate:\s*"(\d{4}-\d{2}-\d{2})"', text, re.M)
        title = re.search(r'^title:\s*"(.*)"', text, re.M)
        if not (published and title and published.group(1) >= cutoff):
            continue
        body = text.split("\n---\n", 1)[-1]
        body = re.sub(r"\[([^\]]*)\]\([^)]*\)", r"\1", body)
        phrases |= _lead_event_phrases({"title": title.group(1), "summary": body.strip()})
    return phrases


def score_follow_up(item: dict, recent_words: set[str] | None = None, recent_events: set[str] | None = None) -> int:
    title = item.get("title") or ""
    if not _FINAL_RESULT_RE.search(title):
        # A later round or day of an event we're covering right now
        # (caught 2026-10-28: Clutch Chess day two scored 40, under a
        # video column, the day after we published day one).
        recent_events = _recent_event_phrases() if recent_events is None else recent_events
        return FOLLOW_UP_ONGOING_BONUS if _lead_event_phrases(item) & recent_events else 0
    recent_words = _recent_event_words() if recent_words is None else recent_words
    title_words = {w.lower() for w in re.findall(r"\b[A-Z][a-z]{4,}\b", title)} - _COMMON_TITLE_WORDS
    return FOLLOW_UP_RESULT_BONUS if title_words & recent_words else 0


# An event with several of the world's top players is top-level news even
# when it isn't on the major list (user's call, 2026-10-29: Clutch Chess,
# with Caruana, Nakamura, Pragg and Sindarov, scored below the KazChess
# Masters).
ELITE_RANK_LIMIT = 20
ELITE_FIELD_BONUS = {2: 20, 3: 40}
_elite_tokens_cache: list[set[str]] | None = None


def _elite_name_tokens() -> list[set[str]]:
    global _elite_tokens_cache
    if _elite_tokens_cache is None:
        try:
            data = json.loads((Path(__file__).resolve().parent.parent / "data" / "fide-top100.json").read_text())
            players = [p for p in data.get("players", []) if p.get("rank", 999) <= ELITE_RANK_LIMIT]
        except (OSError, ValueError):
            players = []
        _elite_tokens_cache = [
            {w.lower() for w in re.findall(r"[A-Za-z][\w'-]+", p["name"]) if len(w) >= 4} for p in players
        ]
    return _elite_tokens_cache


# An event we gave its own event page is one we've judged notable (user's
# call, 2026-11-05: the Bavarian Championship's round report got no event
# bonus at all). A report naming one in its headline or opening gets this.
EVENT_PAGE_BONUS = 25
EVENTS_DIR = Path(__file__).resolve().parent.parent / "src" / "content" / "events"
_EVENT_ALIASES: list[re.Pattern] | None = None


def _event_page_patterns() -> list[re.Pattern]:
    global _EVENT_ALIASES
    if _EVENT_ALIASES is None:
        names = set()
        for path in EVENTS_DIR.glob("*.md"):
            text = path.read_text(encoding="utf-8")
            name = re.search(r'^name:\s*"([^"]+)"', text, re.MULTILINE)
            if name:
                names.add(name.group(1))
            block = re.search(r"^aliases:\n((?:\s+- .*\n)+)", text, re.MULTILINE)
            if block:
                names.update(m.strip().strip('"') for m in re.findall(r"-\s*(.+)", block.group(1)))
        _EVENT_ALIASES = [re.compile(r"(?<![\w])" + re.escape(n) + r"(?![\w])", re.IGNORECASE) for n in names if len(n) >= 4]
    return _EVENT_ALIASES


def score_event_page(lead: str) -> int:
    return EVENT_PAGE_BONUS if any(p.search(lead) for p in _event_page_patterns()) else 0


# Events are not equal (user's call, 2026-11-07: a weekly online Freestyle
# Friday topped the batch, and an Esports World Cup announcement for 2027
# outscored a live round of the Bavarian Championship). A round or result of
# a live over-the-board event -- one on the major list or with an event page
# -- gets LIVE_EVENT_BONUS; a weekly online series gets WEEKLY_ONLINE_PENALTY
# and none of the follow-up or elite-field bonuses (each week is a new,
# small event, and the same elite names play every week).
LIVE_EVENT_BONUS = 30
WEEKLY_ONLINE_PENALTY = -10  # -15 until 2026-12-08 (user's call: a top player's notable weekly win may fill a slow day)
WEEKLY_ONLINE_RE = re.compile(
    r"\b(titled tuesday|freestyle friday|bullet brawl|titled arena|blitz brawl|bullet chess championship qualifier|3\s*\+?\s*0 thursdays?)\b",
    re.IGNORECASE,
)
_ONLINE_RE = re.compile(r"\b(online|e-?sports|chess\.com|lichess|speed chess championship)\b", re.IGNORECASE)


def is_weekly_online(lead: str) -> bool:
    return bool(WEEKLY_ONLINE_RE.search(lead))


def _event_page_matches(text: str) -> set[str]:
    return {p.pattern for p in _event_page_patterns() if p.search(text)}


def score_event_page_follow_up(lead: str, days: int = 7) -> int:
    """A later round of an event-page event we covered in the last `days`
    days (caught 2026-11-07: the Bavarian round 6 report got no follow-up
    bonus -- yesterday's piece said "Tegernsee", today's "Bavarian
    Championship", and the phrase match missed it). Aliases tie them."""
    from datetime import date, timedelta

    wanted = _event_page_matches(lead)
    if not wanted:
        return 0
    cutoff = (date.today() - timedelta(days=days)).isoformat()
    today = date.today().isoformat()
    for path in ARTICLES_DIR.glob("*.md"):
        text = path.read_text(encoding="utf-8")
        published = re.search(r'^publishDate:\s*"(\d{4}-\d{2}-\d{2})"', text, re.M)
        if 'reviewStatus: "published"' not in text or not published or not (cutoff <= published.group(1) < today):
            continue
        title = re.search(r'^title:\s*"(.*)"', text, re.M)
        body = text.split("\n---\n", 1)[-1][:400]
        if wanted & _event_page_matches(f"{title.group(1) if title else ''} {body}"):
            return FOLLOW_UP_ONGOING_BONUS
    return 0


def score_elite_field(item: dict) -> int:
    lead = f"{item.get('title', '')} {(item.get('summary') or '').strip()[:400]}".lower()
    words = set(re.findall(r"[a-z][\w'-]+", lead))
    count = sum(1 for tokens in _elite_name_tokens() if tokens & words)
    return ELITE_FIELD_BONUS[min(count, 3)] if count >= 2 else 0


TOP_PLAYER_BONUS = 15
NOTABLE_FEAT_BONUS = 10
YOUNG_OR_RECORD_BONUS = 15
TITLE_NORM_BONUS = 15
OBITUARY_BONUS = 15
NATIONAL_TITLE_BONUS = 15
# A prodigy's feat (2026-12-12, user's call: Faustino Oro becoming
# Argentina's youngest-ever champion at 13 scored 50 and sat last on the
# front page, under a Speed Chess match). A player aged 15 or under in the
# headline or opening, with a win, title, norm or record in the headline.
PRODIGY_BONUS = 50
# A cheating case is a controversy and scores high on its own (user's call,
# 2026-12-18: ChessBase's "Kirill Shevchenko apologises" -- Sindarov's
# second, banned for hiding a phone in 2024 -- scored 0 and was not
# drafted). A cheating word in the headline or opening: an accusation,
# ban, fair-play breach, hidden phone or engine use. Anti-cheating
# explainers and tools don't count.
CHEATING_BONUS = 60
CHEATING_RE = re.compile(
    r"(?<!anti-)(?<!anti )\bcheat(?:s|ed|ing|er|ers)?\b"
    r"|\bfair[- ]play (?:rules?|violations?|breach(?:es)?|case|investigation)\b"
    r"|\b(?:conceal(?:ed|ing)?|hid(?:ing|den)?|hide) (?:a |his |her )?(?:mobile )?phone\b"
    r"|\bengine (?:use|assistance|help)\b|\b(?:banned|suspended) (?:for|from)\b"
    r"|\b(?:title|grandmaster title|GM title) (?:revoked|stripped)\b",
    re.IGNORECASE)


def is_cheating_story(item: dict) -> bool:
    text = f"{item.get('title') or ''} {lead_opening(item, KEYWORD_OPENING_CHARS)}"
    return bool(CHEATING_RE.search(text))
PRODIGY_MAX_AGE = 15
# Ages read anywhere in the opening ("13-year-old", "13 years old", "aged
# 13", "age of 13", "at just 13"); a bare "at 13" or ", 13," only in the
# headline -- in a body they are clock times, dates and scores ("at 9").
_PRODIGY_AGE_RE = re.compile(
    r"(?<!\.)\b(\d{1,2})-year-old\b|(?<!\.)\b(\d{1,2})\s+years?\s+old\b|\b(?:aged|age of)\s+(\d{1,2})\b"
    r"|\bat\s+(?:just|only)\s+(\d{1,2})\b", re.IGNORECASE)
_PRODIGY_TITLE_AGE_RE = re.compile(r"\bat\s+(\d{1,2})\s*$|\bat\s+(\d{1,2})\b(?!\s*[:.%/-])|,\s+(\d{1,2}),", re.IGNORECASE)
PRODIGY_FEAT_RE = re.compile(
    r"\b(youngest|record|champion|crowned|wins?|won|titles?|norms?|grandmaster|GM|IM|beats?|stuns?)\b",
    re.IGNORECASE)


def is_prodigy_story(item: dict) -> bool:
    title = item.get("title") or ""
    if not PRODIGY_FEAT_RE.search(title):
        return False
    matches = [*_PRODIGY_TITLE_AGE_RE.finditer(title),
               *_PRODIGY_AGE_RE.finditer(lead_opening(item, KEYWORD_OPENING_CHARS))]
    for m in matches:
        age = int(next(g for g in m.groups() if g))
        if 5 <= age <= PRODIGY_MAX_AGE:
            return True
    return False
# A national championship's result (2026-12-11, user's call: FIDE's
# "Indian National Championship 2026: Abhijeet Gupta and Rakshitta Ravi win
# titles" scored 0 once the generic "championship" keyword was gone).
# Slow days only on its own, like obituaries; age-group events excluded.
NATIONAL_TITLE_RE = re.compile(r"\bnational\s+(?:\w+\s+){0,2}?championships?\b|\bnational\s+(?:(?:open|women's|chess)\s+){0,2}(?:champions?|titles?|crowns?)\b", re.IGNORECASE)
# "National Chess Champions" and "crowned" added 2027-01-02: FIDE's
# "11-year-old Nathaniel Manyeki ... crowned 2026 Kenya National Chess
# Champions" scored 15 and was left out.
# "Turkish Championship", "Italian Chess Championship" in the headline
# (2026-12-15: FIDE's "Adar Tarhan wins 2026 Turkish Championship" never
# says "national"). Continental and multi-nation events are not national.
NATIONAL_HEADLINE_RE = re.compile(
    r"\b(?!(?:European|Asian|African|American|Pan-American|Ibero-American|Arab|Nordic|Balkan|Mediterranean|"
    r"Commonwealth|Continental|Oceanian|Oceania|Zonal|Central American|Baltic|Caribbean|Russian|Clutch|Global|Speed)\b)"
    r"[A-Z][a-z]+(?:ian|ish|ese|an|ic|ch|i)\s+(?:Chess\s+)?Championships?\b")
NATIONAL_RESULT_RE = re.compile(r"\b(wins?|won|winners?|champions?|crowned|titles?|clinch(?:es|ed)?)\b", re.IGNORECASE)
# A titled player's obituary (2026-12-10: ChessBase's "Igor Novikov
# (1962-2026)" scored 0 once the generic "grandmaster" keyword was gone;
# obituaries had scored 43-52 before and were published).
OBITUARY_TITLE_RE = re.compile(
    r"\(\d{4}\s*[-\u2013]\s*\d{4}\)|\b(dies|died|passes away|passed away|in memoriam|obituary)\b", re.IGNORECASE)
OBITUARY_TITLED_RE = re.compile(
    r"\b(grandmaster|GM|international master|IM|WGM|WIM|world champion|olympiad|champion)\b")
NOTABLE_FEAT_RE = re.compile(
    r"\b(\d+(st|nd|rd|th) straight|back-to-back|unbeaten|perfect score|record|in a row|streak)\b", re.IGNORECASE)
YOUNG_OR_RECORD_RE = re.compile(r"\b(\d{1,2}-year-old|youngest|record)\b", re.IGNORECASE)
TITLE_NORM_RE = re.compile(
    r"\b(gm norm|im norm|wgm norm|wim norm|grandmaster norm|becomes? (a |\w+'s )?(grandmaster|gm)"
    # "Earns Grandmaster Title" (2026-12-24: Tani Adewumi's scored 21, last
    # of the day).
    r"|(earns?|clinch(es)?|gets?|secures?|completes?|gains?) (the |his |her |a )?(final )?"
    r"(gm|im|wgm|wim|(woman )?grandmaster|international master) title"
    r"|\d+(st|nd|rd|th) (gm|grandmaster))\b", re.IGNORECASE)


def lead_opening(item: dict, chars: int) -> str:
    return f"{item.get('title', '')} {(item.get('summary') or '').strip()[:chars]}"


# A live over-the-board invitational with no event page and not on the major
# list (user's call, 2026-12-20: the Gashimov Memorial, Niemann, Erdogmus,
# Tabatabaei, Sadhwani in Shusha, scored 15 below a weekly online Bullet
# Brawl at 30). Two or more open top-100 players named in the headline or
# opening, nothing online, gets OTB_FIELD_BONUS. A Lichess-broadcast check
# was considered but selection runs before the event's name is known.
OTB_FIELD_BONUS = 20
# The headline must name a tournament of its own (interviews, verdicts and
# title-match game reports named two top players and matched otherwise).
OTB_EVENT_RE = re.compile(
    r"\b(memorial|invitational|open|cup|masters|festival|tournament|super\s?bet|round\s+\d+)\b",
    re.IGNORECASE,
)
_top100_tokens_cache: list[set[str]] | None = None


def _top100_name_tokens() -> list[set[str]]:
    global _top100_tokens_cache
    if _top100_tokens_cache is None:
        try:
            data = json.loads((Path(__file__).resolve().parent.parent / "data" / "fide-top100.json").read_text())
            players = data.get("players", [])
        except (OSError, ValueError):
            players = []
        # Surname-like tokens only: the longest word of each name.
        _top100_tokens_cache = [
            {max((w.lower() for w in re.findall(r"[A-Za-z][\w'-]+", p["name"]) if len(w) >= 4), key=len, default="")} - {""}
            for p in players
        ]
    return _top100_tokens_cache


def top100_count(text: str) -> int:
    words = set(re.findall(r"[a-z][\w'-]+", text.lower()))
    return sum(1 for tokens in _top100_name_tokens() if tokens and tokens & words)


def _top_player_in(title: str) -> bool:
    words = set(re.findall(r"[a-z][\w'-]+", title.lower()))
    return any(tokens & words for tokens in _elite_name_tokens())


# Interviews and personal stories (user's call, 2026-12-29: in Google's
# numbers a People article got 1.7 clicks, a results report 0.3). It never
# lifts a story past PEOPLE_CEILING, so an interview still sits below the
# day's big results (user's call, 2026-12-17).
PEOPLE_BONUS = 20
PEOPLE_CEILING = 50
PEOPLE_TITLE_RE = re.compile(
    r"\binterview\b|\bopens? up\b|\bin conversation\b|\bportrait\b|\bmemoir\b|\bautobiography\b"
    r"|['\u2019]s (?:former )?(?:coach|trainer|father|mother|parents|family)\b"
    # "Sindarov's second", not "Sindarov's second consecutive win"
    r"|['\u2019]s (?:former )?seconds?(?=\s*$|[,:;.?!]|\s(?:on|at|in|and|says|tells|reveals|explains)\b)"
    r"|, \d{2}, on\b|\bon (?:quitting|leaving|losing|coaching|life)\b"
    r"|: ?[\"\u201c]|\brefugees?\b",
    re.IGNORECASE)


def is_people_story(item: dict) -> bool:
    title = item.get("title") or ""
    return bool(PEOPLE_TITLE_RE.search(title)) and not (
        FEATURE_EXCLUDE_TITLE_RE.search(title) or PRESS_ROUNDUP_RE.search(title))


def score_item(item: dict) -> tuple[int, dict]:
    breakdown = {}
    # No base points for the source or the summary's length any more (user's
    # call, 2026-11-20): every source got 20-25 and, with full texts
    # ingested, nearly every story the full 15 for length, so neither
    # separated anything.
    breakdown["sourceTier"] = 0

    text = f"{item.get('title', '')} {item.get('summary', '')}"
    feature = is_feature_story(item)
    # An election tally ("110-85") reads like a scoreline and a congress is
    # held during the Olympiad, so a governance story matches the results
    # bonus's own test -- caught in testing: the Turlov election piece scored
    # 150 against the round report's 153. Not a result; no bonus.
    governance = not feature and bool(GOVERNANCE_TITLE_RE.search(item.get("title") or ""))
    kw_score = score_keywords(text, item.get("title", ""))
    breakdown["keywords"] = min(kw_score, FEATURE_MAX_KEYWORD_SCORE) if feature else kw_score
    lead = f"{item.get('title', '')} {(item.get('summary') or '').strip()[:MAJOR_EVENT_LEAD_CHARS]}"
    breakdown["majorTournament"] = 0 if (feature or governance) else score_major_tournament(text, lead)
    if breakdown["majorTournament"] and PREVIEW_TITLE_RE.search(item.get("title", "")):
        breakdown["majorTournament"] = MAJOR_EVENT_PREVIEW_BONUS
    # A later year's edition hasn't been played: a field announcement, not a
    # result (caught 2026-11-11: "Abdusattorov, Sindarov Top Tata Steel Chess
    # 2027 Field" took the results bonus and the live-event bonus, 150).
    from datetime import date as _today
    if breakdown["majorTournament"] and any(
        int(y) > _today.today().year for y in re.findall(r"\b(20\d\d)\b", item.get("title") or "")
    ):
        breakdown["majorTournament"] = MAJOR_EVENT_PREVIEW_BONUS
    breakdown["governanceElection"] = 0 if feature else score_governance_election(text)
    anniversary = feature and is_anniversary_story(item)
    breakdown["feature"] = (FEATURE_ANNIVERSARY_BONUS if anniversary else FEATURE_BONUS) if feature else 0
    breakdown["specificity"] = 0
    breakdown["followUp"] = 0 if (feature or governance) else score_follow_up(item)
    breakdown["eliteField"] = 0 if (feature or governance or breakdown["majorTournament"]) else score_elite_field(item)
    breakdown["ratingList"] = RATING_LIST_BONUS if is_rating_list_story(item) else 0
    breakdown["eventPage"] = 0 if (feature or governance or breakdown["majorTournament"]) else score_event_page(lead)
    if breakdown["eventPage"] and not breakdown["followUp"]:
        breakdown["followUp"] = score_event_page_follow_up(lead)
    # An announcement of a later year's edition is not a follow-up of this
    # year's (caught 2026-11-07: "Chess Returns To Esports World Cup In 2027").
    from datetime import date as _date
    if any(int(y) > _date.today().year for y in re.findall(r"\b(20\d\d)\b", item.get("title") or "")):
        breakdown["followUp"] = 0
    if MEDIA_ANNOUNCEMENT_RE.search(item.get("title") or ""):
        breakdown["eliteField"] = 0
    weekly = not feature and is_weekly_online(lead)
    if weekly:
        breakdown["followUp"] = 0
        breakdown["eliteField"] = 0
        # A passing mention of another event (2026-12-12: "covered the last
        # game of the World Chess Championship") is not this event's page.
        breakdown["eventPage"] = 0
        # Nor is it a result of that event (2026-12-30: "most of the top
        # players spent December 29 at the World Blitz" gave Titled Tuesday
        # the major-event result and 90 points).
        if WEEKLY_ONLINE_RE.search(item.get("title") or ""):
            breakdown["majorTournament"] = 0
        breakdown["weeklyOnline"] = WEEKLY_ONLINE_PENALTY
    live = (
        not (feature or governance or weekly)
        and (breakdown["eventPage"] or breakdown["majorTournament"] == MAJOR_TOURNAMENT_BONUS)
        and not _ONLINE_RE.search(lead)
        # Nor is a later year's edition being played now (2026-12-24: "Chennai
        # ... to host ... in March 2027" took 30 live-event points).
        and not any(int(y) > _date.today().year for y in re.findall(r"\b(20\d\d)\b", item.get("title") or ""))
    )
    breakdown["liveEvent"] = LIVE_EVENT_BONUS if live else 0
    if (
        not live
        and not (feature or governance or weekly)
        and not _ONLINE_RE.search(lead)
        and not MEDIA_ANNOUNCEMENT_RE.search(item.get("title") or "")
        and not any(int(y) > _date.today().year for y in re.findall(r"\b(20\d\d)\b", item.get("title") or ""))
        and OTB_EVENT_RE.search(item.get("title") or "")
        and not re.search(r"world championship", item.get("title") or "", re.IGNORECASE)
        and top100_count(lead_opening(item, KEYWORD_OPENING_CHARS)) >= 2
    ):
        breakdown["liveEvent"] = OTB_FIELD_BONUS
    if PRESS_ROUNDUP_RE.search(item.get("title") or ""):
        for key in ("followUp", "eventPage", "liveEvent", "eliteField", "majorTournament"):
            breakdown[key] = 0

    # Specific signals that replace the generic keywords (user's call,
    # 2026-12-08). A top-20 player in the headline (+15; two or more already
    # get the elite-field bonus), a notable feat by them in the opening
    # (+10: "8th straight", "back-to-back", "unbeaten", "record"...), a young
    # player or record in the opening (+15), a title or norm in the
    # headline (+15).
    if feature and _top_player_in(item.get("title") or ""):
        breakdown["topPlayer"] = TOP_PLAYER_BONUS
    if not (feature or governance):
        title = item.get("title") or ""
        if breakdown["eliteField"] == 0 and _top_player_in(title):
            breakdown["topPlayer"] = TOP_PLAYER_BONUS
            if NOTABLE_FEAT_RE.search(lead_opening(item, KEYWORD_OPENING_CHARS)):
                breakdown["notableFeat"] = NOTABLE_FEAT_BONUS
        if YOUNG_OR_RECORD_RE.search(lead_opening(item, KEYWORD_OPENING_CHARS)):
            breakdown["youngOrRecord"] = YOUNG_OR_RECORD_BONUS
        if TITLE_NORM_RE.search(title):
            breakdown["titleNorm"] = TITLE_NORM_BONUS
        if is_prodigy_story(item):
            breakdown["prodigy"] = PRODIGY_BONUS
    if not governance and is_cheating_story(item):
        breakdown["cheating"] = CHEATING_BONUS
    _title = item.get("title") or ""
    _opening = lead_opening(item, KEYWORD_OPENING_CHARS)
    if (not (feature or governance) and (NATIONAL_TITLE_RE.search(_opening) or NATIONAL_HEADLINE_RE.search(_title))
            and NATIONAL_RESULT_RE.search(_title) and not _AGE_GROUP_RE.search(_title)):
        breakdown["nationalTitle"] = NATIONAL_TITLE_BONUS
    if OBITUARY_TITLE_RE.search(item.get("title") or "") and OBITUARY_TITLED_RE.search(
            lead_opening(item, KEYWORD_OPENING_CHARS)):
        breakdown["obituary"] = OBITUARY_BONUS

    # A world age-group championship result (cadets, youth, juniors) lost
    # the world-title keyword in the 2026-11-20 rescale and could score 0
    # (2026-11-30, user's call: FIDE's World Cadet champions were dropped
    # unseen). Its winners get back what the keyword gave.
    if not feature and AGE_GROUP_WORLDS_RE.search(item.get("title") or ""):
        bonus = AGE_GROUP_FAST_WORLDS_BONUS if _FAST_RE.search(item.get("title") or "") else AGE_GROUP_WORLDS_BONUS
        if breakdown["keywords"] < bonus:
            breakdown["ageGroupWorlds"] = bonus

    if not governance and is_people_story(item):
        room = PEOPLE_CEILING - sum(breakdown.values())
        if room > 0:
            breakdown["people"] = min(PEOPLE_BONUS, room)

    raw_total = sum(breakdown.values())
    total = raw_total if anniversary else _apply_priority_band(raw_total, breakdown, governance)
    if total != raw_total:
        breakdown["bandAdjustment"] = total - raw_total
    return total, breakdown


_ROUND_WORDS = {"first": 1, "second": 2, "third": 3, "fourth": 4, "fifth": 5, "sixth": 6, "seventh": 7,
                "eighth": 8, "ninth": 9, "tenth": 10, "eleventh": 11, "one": 1, "two": 2, "three": 3,
                "four": 4, "five": 5, "six": 6, "seven": 7, "eight": 8, "nine": 9, "ten": 10, "eleven": 11}
_ROUND_RE = re.compile(
    r"\bround\s+(\d{1,2}|one|two|three|four|five|six|seven|eight|nine|ten|eleven)\b"
    r"|\b(first|second|third|fourth|fifth|sixth|seventh|eighth|ninth|tenth|eleventh)\s+round\b",
    re.IGNORECASE,
)


def _report_round(item: dict) -> tuple[str, int] | None:
    """(event, round) for a round report, read from its headline and
    opening -- None when the opening names no major event or no round."""
    lead = f"{item.get('title', '')} {(item.get('summary') or '').strip()[:MAJOR_EVENT_LEAD_CHARS + 100]}".lower()
    event = next((kw for kw in MAJOR_TOURNAMENT_KEYWORDS if kw in lead), None)
    m = _ROUND_RE.search(lead)
    if not event or not m:
        return None
    word = (m.group(1) or m.group(2)).lower()
    return event.replace("u.s.", "us").replace(" chess ", " "), int(word) if word.isdigit() else _ROUND_WORDS[word]


OPEN_SECTION_LEAD = 5


def _is_womens_section(item: dict) -> bool:
    """A report on an event's women's section only, by its headline or URL.
    A joint report ("Sarana leads Open, 4-way tie in Women") is not one."""
    title = (item.get("title") or "").lower().replace("\u2019", "'")
    if re.search(r"\bopen\b", title):
        return False
    return "women's" in title or bool(re.search(r"\bwomens?\b", (item.get("sourceUrl") or "").lower()) and "women" not in title)


def _section_events(item: dict) -> set[str]:
    """The events an item opens on, named without their section."""
    names = _lead_event_phrases(item) | {_lead_event(item) or ""}
    out = set()
    for name in names:
        words = [w for w in name.replace("\u2019", "'").split() if w not in {"women's", "open", "fide"}]
        if words:
            out.add(" ".join(words))
    return out


def rank_open_section_first(scored: list[dict]) -> list[dict]:
    """When a batch has a report on an event's open section and one on its
    women's section, the open one leads (user's call, 2026-12-27: both World
    Rapid reports scored 90 and the women's sat on top of the front page).
    Cheating and prodigy stories are news of their own and keep their score."""
    for womens in scored:
        if not _is_womens_section(womens) or is_cheating_story(womens) or is_prodigy_story(womens):
            continue
        events = _section_events(womens)
        opens = [i for i in scored if i is not womens and not _is_womens_section(i) and events & _section_events(i)]
        if not opens:
            continue
        lead = max(opens, key=lambda i: i["selectionScore"])
        # draft.py then keeps the women's results to one paragraph here.
        lead["womensReportInBatch"] = True
        if womens["selectionScore"] <= lead["selectionScore"] - OPEN_SECTION_LEAD:
            continue
        # Never below the quality floor: then the open report moves up.
        new = min(womens["selectionScore"], max(lead["selectionScore"] - OPEN_SECTION_LEAD, MIN_PUBLISH_SCORE))
        print(f"  Women's section ranked below the open: {womens['title']} ({womens['selectionScore']} -> {new})")
        womens["selectionScore"] = new
        lead["selectionScore"] = max(lead["selectionScore"], new + OPEN_SECTION_LEAD)
    scored.sort(key=lambda x: x["selectionScore"], reverse=True)
    return scored


def drop_superseded_rounds(scored: list[dict]) -> list[dict]:
    """A report on an earlier round of an event is stale once a later
    round's report is in the same batch -- caught live 2026-10-11: the U.S.
    Championship's round 1 and round 2 reports were both drafted, and round
    1's "round 2 is on Saturday" had already happened by publication."""
    latest: dict[str, int] = {}
    for item in scored:
        found = _report_round(item)
        if found:
            latest[found[0]] = max(latest.get(found[0], 0), found[1])
    kept = []
    for item in scored:
        found = _report_round(item)
        if found and found[1] < latest[found[0]]:
            print(f"  Dropping superseded round report: {item['sourceName']}: {item['title']}")
            print(f"      round {found[1]} of {found[0]}; round {latest[found[0]]} is in this batch")
            continue
        kept.append(item)
    return kept


def dedupe_by_topic(scored: list[dict]) -> list[dict]:
    """Very light dedup: avoid picking near-identical titles on the same day."""
    seen_titles: list[str] = []
    result = []
    for item in scored:
        title_key = re.sub(r"\W+", " ", item["title"].lower()).strip()
        if any(title_key[:30] == seen[:30] for seen in seen_titles):
            continue
        seen_titles.append(title_key)
        result.append(item)
    return result


# --- Same-story merging ---
#
# Two different outlets often cover the exact same event under totally
# different headlines ("Samarkand Olympiad Day 1: Favourites, fireworks
# and a shock" vs "Thai IM Upsets Indian Number-2 As Favorites Prevail"),
# which dedupe_by_topic's title-prefix check never catches -- it only
# matches near-identical wording, not near-identical events. Detect this
# instead by shared distinctive names (players, specific people) between
# title+summary, and merge every match into one candidate rather than
# publishing the same story twice.
#
# Deliberately never drops one in favor of the other, even though that
# was considered: a quick word-overlap check against a real duplicate
# pair (FIDE's 401-significant-word recap vs Chess.com's 21-word blurb
# of the same event) showed the two texts can look almost entirely
# different by any similarity score purely because of a length mismatch,
# while the short one still carried its own genuinely unique fact (a
# second upset FIDE's piece didn't mention). There's no cheap, reliable
# way to tell "pure repeat" from "shorter but complementary" apart from
# actually reading both -- so always merge and let draft.py's own
# synthesis (which does read both in full) decide what's worth using
# from each, rather than risk silently discarding a source that had
# something the other didn't.

# Capitalized words that recur across unrelated stories -- organization
# names, honorifics, dates, generic event vocabulary -- rather than the
# distinctive player/person names that actually indicate two write-ups
# cover the same specific event. A bigram touching one of these is
# skipped rather than treated as a real name match.
GENERIC_NAME_WORDS = {
    "the", "this", "that", "these", "those", "a", "an", "and", "or", "but",
    "with", "from", "after", "before", "chess", "olympiad", "world", "fide",
    "gm", "im", "cm", "wgm", "wim", "fm", "wfm", "champion", "championship",
    "tournament", "round", "day", "team", "open", "cup", "league",
    "international", "national", "federation", "committee", "council",
    "president", "interim", "vice", "chief", "arbiter", "commission",
    "congress", "games", "game", "presidential", "samarkand",
    # Titles written out in full ("grandmaster", unlike "gm", is 4+ letters
    # so the length floor doesn't catch it). Caught live 2026-09-30: a Titled
    # Tuesday report and the London Classic announcement merged on
    # Firouzja's name plus "Grandmaster"/"Grandmasters" alone.
    "grandmaster", "grandmasters", "master", "masters",
    "monday", "tuesday", "wednesday",
    "thursday", "friday", "saturday", "sunday", "january", "february",
    "march", "april", "may", "june", "july", "august", "september",
    "october", "november", "december", "in", "of", "for", "as", "on", "at", "to", "by",
}

# A bigram match (e.g. "Arjun Erigaisi" in both) is a strong, low-noise
# signal on its own -- two outlets independently spelling out the same
# full name essentially never happens by coincidence, so 2 of those is
# enough. A single-word match (e.g. "Argentina") is much weaker on its
# own -- team-event recaps routinely share a host country or an unrelated
# team name by coincidence -- so it takes more of them alone to count.
MIN_SHARED_BIGRAMS_FOR_SAME_STORY = 2
MIN_SHARED_SINGLE_NAMES_FOR_SAME_STORY = 4


def _enumeration_spans(text: str) -> list[tuple[int, int]]:
    """Character spans covered by an enumerated list of 3+ proper names --
    a field/roster announcement packs in far more distinct names than a
    narrative story does, purely because it's enumerating a list, not
    because it's substantively about all of them. Names found only inside
    a span like this are excluded from _name_bigrams/_single_names
    entirely (caught live: a 24-player Total Chess Tour field announcement
    false-matched three unrelated Olympiad-adjacent stories as "the same
    story" purely because a couple of its 24 listed players are also
    protagonists of real, unrelated Olympiad narratives -- a coincidence
    any large-enough roster is bound to produce against same-day chess
    news). Two distinct list shapes, both seen in real source text:

    - Comma-and-"and"-separated prose ("Levon Aronian, Liem Le, Jorden
      van Foreest, Abhimanyu Mishra, Shakhriyar Mamedyarov and Andrew
      Hong").
    - A ranked table flattened to plain text with no commas at all
      ("Magnus Carlsen (Norway) - World No. 1 Fabiano Caruana (United
      States) - World No. 3 ..."), where the actual tell is 3+
      parenthetical annotations recurring close together rather than any
      particular connecting punctuation."""
    spans = []

    name = r"[A-Z][a-zA-Z'\-]+(?:\s+[A-Za-z][a-zA-Z'\-]*){0,3}"
    run_re = re.compile(rf"{name}(?:\s*,\s*{name}){{2,}}(?:\s*,?\s+and\s+{name})?")
    spans += [m.span() for m in run_re.finditer(text)]

    # A run of 3+ "(...)" annotations within PAREN_CLUSTER_GAP characters
    # of each other, whatever sits between them -- the recurring
    # parenthetical is itself the list signature here, not the separator.
    PAREN_CLUSTER_GAP = 50
    parens = list(re.finditer(r"\([^)]{1,40}\)", text))
    i = 0
    while i < len(parens):
        j = i
        while j + 1 < len(parens) and parens[j + 1].start() - parens[j].end() <= PAREN_CLUSTER_GAP:
            j += 1
        if j - i + 1 >= 3:
            # Extend back far enough to also cover the name immediately
            # before the first parenthetical in the cluster.
            start = max(0, parens[i].start() - 60)
            spans.append((start, parens[j].end()))
        i = j + 1

    return spans


def _in_spans(pos: int, spans: list[tuple[int, int]]) -> bool:
    return any(start <= pos < end for start, end in spans)


def _name_bigrams(item: dict) -> set[tuple[str, str]]:
    """Adjacent-word pairs where both words are capitalized and neither is
    generic -- a cheap proxy for "this text names a specific person or
    place", reliable enough to tell "Arjun Erigaisi" apart from ordinary
    capitalized sentence starts without needing real NER. Skips any pair
    that falls inside an _enumeration_spans() run (see there)."""
    text = f"{item.get('title', '')} {item.get('summary', '')}"
    spans = _enumeration_spans(text)
    words = [(m.group(), m.start()) for m in re.finditer(r"[A-Za-z']+", text)]
    bigrams = set()
    for (a, pos_a), (b, pos_b) in zip(words, words[1:]):
        if not (a[:1].isupper() and b[:1].isupper()):
            continue
        if _in_spans(pos_a, spans) or _in_spans(pos_b, spans):
            continue
        la, lb = a.lower().rstrip("'s"), b.lower().rstrip("'s")
        if la in GENERIC_NAME_WORDS or lb in GENERIC_NAME_WORDS:
            continue
        bigrams.add((la, lb))
    return bigrams


# Ordinary words that are only capitalized because they open a sentence --
# a real name opening a sentence ("Argentina, seeded 28th, ...") must still
# count, so this is a word list rather than a blanket sentence-start rule.
SENTENCE_START_WORDS = set("""
what when where which while who whom whose why how they them their there these those
this that then than thus this here have having been being were will would could should
must might shall also after before during since until unless although though because
some many most more much each every both either neither other another such only even
just still already never always often sometimes once twice first last next later
early earlier today yesterday tomorrow tonight however meanwhile instead perhaps
indeed asked speaking according despite following given including like unlike with
without within into onto from about above below between among against along across
over under again further while once
""".split())


def _single_names(item: dict) -> set[str]:
    """Standalone capitalized, non-generic words -- catches the same-event
    case _name_bigrams misses: two outlets covering the same team-event
    round often name the same countries/players, but with an ordinary
    lowercase word breaking up the adjacency bigrams need ("Argentina,
    seeded 28th, defeated Ukraine" vs. "Iran overcame eighth-seeded
    France" -- Argentina/Ukraine/Iran/France never sit next to another
    capitalized word, so two round-3 Olympiad recaps sharing all four of
    those names still scored zero shared bigrams and were drafted as two
    separate articles covering the same round). Filtered the same way as
    bigrams (including the same enumeration-span exclusion); only used
    together with MIN_SHARED_SINGLE_NAMES_FOR_SAME_STORY precisely because
    a lone word is weaker evidence than a matched pair."""
    # Newline, not a space, between headline and summary: the summary's
    # first word starts a sentence too.
    text = f"{item.get('title', '')}\n{item.get('summary', '')}"
    spans = _enumeration_spans(text)
    names = set()
    for m in re.finditer(r"[A-Za-z']+", text):
        w = m.group()
        if not w[:1].isupper():
            continue
        if _in_spans(m.start(), spans):
            continue
        # A capital that only marks the start of a sentence says nothing
        # about the word being a name. Caught live 2026-10-01: the Turlov
        # interview merged with a schools-tournament report on "What",
        # "They", "School" and "European" alone.
        if w.lower() in SENTENCE_START_WORDS and re.search(r'(^|\n|[.!?:]["\u201c\u2018\']?)\s*$', text[: m.start()]):
            continue
        lw = w.lower().rstrip("'s")
        if lw in GENERIC_NAME_WORDS or len(lw) < 4:
            continue
        names.add(lw)
    return names


def _is_same_story(a: dict, b: dict) -> bool:
    shared_bigrams = _name_bigrams(a) & _name_bigrams(b)
    if len(shared_bigrams) >= MIN_SHARED_BIGRAMS_FOR_SAME_STORY:
        return True
    shared_singles = _single_names(a) & _single_names(b)
    if len(shared_singles) >= MIN_SHARED_SINGLE_NAMES_FOR_SAME_STORY:
        return True
    # A broad roundup piece (many teams/players named) and a narrow
    # single-match spotlight piece from the same event/day can share very
    # few names overall even when they're substantially the same story --
    # the roundup's name pool dilutes any count-based threshold (caught
    # live: FIDE's round-4 "eight teams still perfect" survey and
    # Chess.com's round-4 "U.S. sweeps Ukraine" spotlight both centered on
    # Aronian's win over Ukraine, but shared only one bigram and three
    # singles total -- under both thresholds above). One matched full name
    # (a bigram) is on its own too weak a signal by itself, since two
    # unrelated pieces can easily both mention the same famous player in
    # passing on the same day -- but a bigram match PLUS at least one
    # further shared name beyond that bigram's own two words is a much
    # more specific combination: not just the same person mentioned twice,
    # but the same person tied to the same additional context (an
    # opponent, a team, an event detail) in both pieces.
    bigram_words = {w for bg in shared_bigrams for w in bg}
    extra_singles = shared_singles - bigram_words
    return len(shared_bigrams) >= 1 and len(extra_singles) >= 1


# --- Merge guards ---
#
# _is_same_story only asks "do these two texts share enough names", which
# can't tell an election story, or an interview, from the round report it
# happens to share names with (caught in testing with ChessBase added: the
# Turlov election piece was folded into the Olympiad "Day 10" results piece,
# and the Olympic winners' interview into the round report -- which would
# have erased the interview as a piece of its own). Different kinds of story
# never merge, and a feature never merges with anything.


def _story_kind(item: dict) -> str:
    if is_feature_story(item):
        return "feature"
    if GOVERNANCE_TITLE_RE.search(item.get("title") or ""):
        return "governance"
    return "other"


def _compatible_for_merge(a: dict, b: dict) -> bool:
    kind_a, kind_b = _story_kind(a), _story_kind(b)
    return "feature" not in (kind_a, kind_b) and kind_a == kind_b


MERGE_CHECK_MODEL = "claude-sonnet-5-6"
_merge_verdicts: dict = {}


def confirm_same_story(client, a: dict, b: dict) -> bool:
    """The name-overlap test above only proposes a merge; a short model
    check decides. Name overlap stopped being a usable signal once ingest
    started pulling full article text -- long pieces share plenty of common
    names (caught live 2026-10-02: the U.S. Championship announcement merged
    with Freestyle Friday and a stalking case on "Anna", "Women",
    "YouTube"). Without a client (local runs) nothing merges: a missed
    merge costs a near-duplicate draft a reviewer drops, a wrong merge
    publishes another story's facts."""
    if client is None:
        return False
    key = (a.get("sourceUrl"), b.get("sourceUrl"))
    if key in _merge_verdicts:
        return _merge_verdicts[key]
    prompt = (
        "Do these two chess news items report the SAME specific news event "
        "(the same announcement, result, list or incident), so one article "
        "could cover both? Sharing a tournament, a player or a topic is not "
        "enough. But two reports on the same round (or day) of the same "
        "tournament ARE the same event, even when one headline leads on a "
        "single player's result or a rating milestone from that round. "
        # Caught 2026-11-15: Chess.com's "day 5" and FIDE's "Day 4" of the
        # Total Chess pilot were the same rounds (FIDE counted days of the
        # group stage, Chess.com days of the event) and were judged
        # different stories, so both were drafted.
        "Sources number days and rounds differently (one may count days of "
        "the whole event, another days of one stage), so a different day or "
        "round number alone does not make them different events: judge by "
        "the games, results and leaders each one reports, and the dates. "
        "Answer only YES or NO.\n\n"
        f"A ({a.get('publishedAt') or 'date unknown'}): {a.get('title')}\n{(a.get('summary') or '')[:800]}\n\n"
        f"B ({b.get('publishedAt') or 'date unknown'}): {b.get('title')}\n{(b.get('summary') or '')[:800]}"
    )
    try:
        response = client.messages.create(
            model=MERGE_CHECK_MODEL,
            max_tokens=2048,
            output_config={"effort": "low"},
            messages=[{"role": "user", "content": prompt}],
        )
        text = "".join(b_.text for b_ in response.content if b_.type == "text").strip().upper()
        verdict = text.startswith("YES")
    except Exception as exc:  # noqa: BLE001 -- fail closed: no merge
        print(f"  Merge check failed ({type(exc).__name__}: {exc}) -- not merging.", file=sys.stderr)
        verdict = False
    if not verdict:
        print(f"  Not merging (model says different stories): {a['title']} / {b['title']}")
    _merge_verdicts[key] = verdict
    return verdict


_TITLE_MATCH_RE = re.compile(r"(?<!women's )(?<!women\u2019s )\bworld (?:chess )?championship(?: \d{4})?,? (?:game|match)\b")


def _lead_event(item: dict) -> str | None:
    lead = f"{item.get('title', '')} {(item.get('summary') or '').strip()[:MAJOR_EVENT_LEAD_CHARS]}".lower()
    event = next((kw for kw in MAJOR_TOURNAMENT_KEYWORDS if kw in lead), None)
    # "World Championship Game 6" and "World Chess Championship" name the
    # title match too (2026-12-01: ChessBase's "World Championship Game 6"
    # report wasn't matched to FIDE's "Salesforce FIDE World Championship
    # Match 2026, Game 6", so both were drafted).
    if event is None and _TITLE_MATCH_RE.search(lead):
        event = "world championship match"
    # "European Chess Club Cup" and "European Club Cup" are one event.
    return re.sub(r"\bchess\s+", "", event.replace("u.s.", "us")) if event else None


# A named event in an item's opening: a few capitalised words ending in an
# event word ("Clutch Chess: Champions Showdown", "Serbian Super Liga").
_EVENT_PHRASE_RE = re.compile(
    r"((?:[A-Z][\w'\u2019.&-]*:?\s+){1,5}(?:Championships?|Cup|Showdown|Open|Memorial|Classic|Tour|Liga"
    r"|League|Olympiad|Festival|Masters|Invitational|Brawl|Tuesday|Friday))\b"
)


def _lead_event_phrases(item: dict) -> set[str]:
    lead = f"{item.get('title', '')}. {(item.get('summary') or '').strip()[:MAJOR_EVENT_LEAD_CHARS]}"
    out = set()
    for phrase in _EVENT_PHRASE_RE.findall(lead):
        words = re.sub(r"[:.]", " ", phrase.lower()).split()
        words = [w for w in words if w not in {"the", "chess", "2025", "2026", "2027"}]
        if len(words) >= 2:
            out.add(" ".join(words))
    return out


def _same_major_event(a: dict, b: dict) -> bool:
    """Both open on the same event -- enough to ask the model, even when
    the name overlap misses. Caught live 2026-10-20: Chess.com's Club Cup
    round 3 report, headlined on Erdogmus, and ChessBase's round 3 report
    were both drafted. And 2026-10-28: both Clutch Chess day-one reports,
    an event not on the major list -- any shared event name counts."""
    event = _lead_event(a)
    if event is not None and event == _lead_event(b):
        return True
    return bool(_lead_event_phrases(a) & _lead_event_phrases(b))


_ROUND_REPORT_LEAD_CHARS = 700


def _lead_event_phrases_wide(item: dict) -> set[str]:
    lead = f"{item.get('title', '')}. {(item.get('summary') or '').strip()}"
    out = set()
    for phrase in _EVENT_PHRASE_RE.findall(lead):
        words = re.sub(r"[:.]", " ", phrase.lower()).split()
        words = [w for w in words if w not in {"the", "chess", "2025", "2026", "2027"}]
        if len(words) >= 2:
            out.add(" ".join(words))
    return out


_GAME_NO_RE = re.compile(r"\bgame\s+(\d{1,2})\b", re.IGNORECASE)


def _same_game_number(a: dict, b: dict) -> bool:
    """Two items on the same numbered game of the same major event are one
    story even from one outlet (2026-11-26: ChessBase's "World Championship
    Game 2" report and its Daniel King analysis "London System in Game 2"
    were both drafted -- the merge skipped same-source pairs)."""
    na, nb = _story_game_numbers(a), _story_game_numbers(b)
    return bool(na & nb) and _same_major_event(a, b)


def _story_game_numbers(item: dict) -> set[int]:
    """Game numbers of an item and of the sources already merged into it
    (2026-12-11: FIDE's "Javokhir Sindarov is the new World Champion" names
    no game number, ChessBase's merged report says "game thirteen", and
    Daniel King's "final game" analysis was drafted beside them)."""
    nums = _game_numbers(item)
    for extra in item.get("additionalSources", []):
        nums |= _game_numbers(extra)
    return nums


_GAME_ORDINALS = {w: i for i, w in enumerate(
    "first second third fourth fifth sixth seventh eighth ninth tenth eleventh twelfth thirteenth fourteenth".split(), 1)}
_GAME_ORD_RE = re.compile(r"\b(" + "|".join(_GAME_ORDINALS) + r")\s+game\b", re.IGNORECASE)
_GAME_CARDINALS = {w: i for i, w in enumerate(
    "one two three four five six seven eight nine ten eleven twelve thirteen fourteen".split(), 1)}
_GAME_CARD_RE = re.compile(r"\bgame\s+(" + "|".join(_GAME_CARDINALS) + r")\b", re.IGNORECASE)


def _game_numbers(item: dict) -> set[int]:
    """Game numbers the headline names, else the opening 300 characters
    (2026-11-30: ChessBase's "Daniel King goes over the first decisive game
    of the match" names Game 5 only in its first lines, so it was drafted
    next to ChessBase's own Game 5 report)."""
    nums = {int(n) for n in _GAME_NO_RE.findall(item.get("title") or "")}
    if nums:
        return nums
    lede = (item.get("summary") or item.get("body") or "")[:300]
    nums = {int(n) for n in _GAME_NO_RE.findall(lede)}
    nums |= {_GAME_ORDINALS[w.lower()] for w in _GAME_ORD_RE.findall(lede)}
    nums |= {_GAME_CARDINALS[w.lower()] for w in _GAME_CARD_RE.findall(lede)}
    return nums


def _same_round_reports(a: dict, b: dict) -> bool:
    """Two round/day reports of the same named event in one batch are one
    story: they merge without the model's veto (user's call, 2026-11-15,
    after Chess.com's "day 5" and FIDE's "Day 4" of the Total Chess pilot,
    the same rounds 7-8, were both drafted because the model check said
    "different stories" -- the sixth same-event pair drafted twice since
    October). Both must open on a round/day label or scoreline, and be
    published within 12 hours of each other (dates required; daily reports of
    consecutive days come about 24 hours apart)."""
    # A wider opening than the major-event check: FIDE's report named the
    # event only in its second paragraph.
    def phrases(item: dict) -> set[str]:
        wide = dict(item, summary=(item.get("summary") or "")[:_ROUND_REPORT_LEAD_CHARS])
        return {p for p in _lead_event_phrases_wide(wide)}

    if not (_same_major_event(a, b) or phrases(a) & phrases(b)):
        return False
    for item in (a, b):
        lead = f"{item.get('title', '')} {(item.get('summary') or '')[:_ROUND_REPORT_LEAD_CHARS]}".lower()
        if not (_ROUND_LABEL_RE.search(lead) or _SCORELINE_RE.search(lead)):
            return False
    try:
        da = datetime.fromisoformat(str(a.get("publishedAt")).replace("Z", "+00:00"))
        db = datetime.fromisoformat(str(b.get("publishedAt")).replace("Z", "+00:00"))
    except (TypeError, ValueError):
        return False  # no dates: leave it to the model check
    # Daily reports of consecutive days land about 24 hours apart; two
    # outlets' reports of the same day, within a few hours.
    return abs((da - db).total_seconds()) <= 12 * 3600


def merge_duplicate_stories(scored: list[dict], client=None) -> list[dict]:
    """scored is sorted by selectionScore descending, so the first member
    of any same-story group encountered is already the highest-scoring
    one -- it stays as the item's own fields, and every later match in
    the group is folded into its "additionalSources" list instead of
    appearing as its own separate candidate. Calendar aggregates are
    exempt: they're built from our own tournament data, not outlet
    reporting, so "two outlets covered the same event" doesn't apply.

    At most one member per distinct sourceName: merging exists to combine
    independent outlets' coverage of the same event (a FIDE recap + a
    Chess.com recap of the same round), not to accumulate everything one
    outlet's own _is_same_story() heuristic happens to flag. Caught live
    (2026-09-25): a genuine FIDE+Chess.com merge of the real Round 8
    recap also absorbed a second, completely unrelated FIDE article (an
    education summit piece) purely on shared name-overlap -- the word-
    count heuristic couldn't reliably tell that pairing apart from a
    real match (confirmed: both scored the same 8 shared "single name"
    words). A second item from a source already represented in the group
    is exactly the shape of case where that heuristic is least trustworthy
    (a single outlet's own multiple same-day stories share bylines,
    datelines, and recurring names for reasons that have nothing to do
    with being the same story), and correctly excluding it costs nothing
    real: it still gets scored and considered as its own standalone
    candidate, exactly like any other story that didn't merge with
    anything."""
    result: list[dict] = []
    for item in scored:
        if item["kind"] in CALENDAR_KINDS:
            result.append(item)
            continue
        match = next(
            (
                existing
                for existing in result
                if existing["kind"] not in CALENDAR_KINDS
                and _compatible_for_merge(item, existing)
                and (_is_same_story(item, existing) or _same_major_event(item, existing))
                and (
                    _same_game_number(item, existing)
                    or (
                        item["sourceName"] != existing["sourceName"]
                        and item["sourceName"] not in {s["sourceName"] for s in existing.get("additionalSources", [])}
                    )
                )
                and (_same_round_reports(existing, item) or _same_game_number(item, existing) or confirm_same_story(client, existing, item))
            ),
            None,
        )
        if match is None:
            result.append(item)
            continue
        match.setdefault("additionalSources", []).append(
            {
                "sourceName": item["sourceName"],
                "sourceUrl": item["sourceUrl"],
                "title": item["title"],
                "summary": item.get("summary", ""),
            }
        )
    _lead_with_fullest(result)
    return result

def _lead_with_fullest(result: list[dict]) -> None:
    # The fullest report leads a merged story (2026-12-04: Daniel King's
    # Game 8 video page, a stub, led and FIDE's full report was the extra
    # source). A merged source whose text is three times longer than a short
    # primary's swaps places with it; the score stays the group's.
    for item in result:
        extras = item.get("additionalSources") or []
        if not extras:
            continue
        own = len(item.get("summary") or "")
        best = max(extras, key=lambda x: len(x.get("summary") or ""))
        if own < 1500 and len(best.get("summary") or "") >= 3 * max(own, 1):
            swapped = {k: item.get(k, "") for k in ("sourceName", "sourceUrl", "title", "summary")}
            for k in ("sourceName", "sourceUrl", "title", "summary"):
                item[k] = best.get(k, "")
            extras[extras.index(best)] = swapped



PROMO_CHECK_MODEL = "claude-sonnet-5-6"

_PROMO_CHECK_PROMPT = (
    "Is this item from a chess news feed actual NEWS (a result, a game, an "
    "interview, a profile, an event announcement, a rating list, a ruling, "
    "a history piece) -- or is it the outlet or an organisation promoting "
    "something: a product or product review (magazines, DVDs, courses, "
    "software, books), a site feature or bot, a sign-up, ticket or "
    "registration notice, an accreditation or other administrative notice, "
    "a press release, a sponsorship or partnership deal the outlet itself "
    "announces, or a shop column? Event announcements, prize funds and "
    "player transfers are news. Answer only NEWS or PROMO.\n\n"
)


def drop_promotions(client, items: list[dict], need: int) -> list[dict]:
    """A model check on top of the title patterns (is_promotional): those
    catch only the kinds seen before, and each new kind got through once
    before it got a pattern -- the CBM 233 review (2026-11-12), the bot
    challenge, ticket sales, KCF Academy's sign-up pitch. Run on the
    highest-scoring items only, until `need` news items are kept, so the
    cost stays a few calls a day. Without a client (local runs) nothing is
    dropped; a failed check keeps the item."""
    if client is None:
        return items
    kept: list[dict] = []
    for index, item in enumerate(items):
        if len(kept) >= need:
            return kept + items[index:]
        prompt = _PROMO_CHECK_PROMPT + f"{item['sourceName']}: {item.get('title')}\n{(item.get('summary') or '')[:1200]}"
        try:
            response = client.messages.create(
                model=PROMO_CHECK_MODEL,
                max_tokens=1024,
                output_config={"effort": "low"},
                messages=[{"role": "user", "content": prompt}],
            )
            verdict = "".join(b.text for b in response.content if b.type == "text").strip().upper()
        except Exception as exc:  # noqa: BLE001 -- keep the item on a failed check
            print(f"  Promotion check failed ({type(exc).__name__}: {exc}) -- keeping: {item['title']}", file=sys.stderr)
            verdict = "NEWS"
        if verdict.startswith("PROMO"):
            print(f"  Skipping promotion (model check): {item['sourceName']}: {item['title']}")
            continue
        kept.append(item)
    return kept


def main() -> None:
    if not CANDIDATES_PATH.exists():
        print("No candidates.json found -- run ingest.py first.")
        return

    candidates = json.loads(CANDIDATES_PATH.read_text())

    scored = []
    for item in candidates:
        if is_promotional(item):
            print(f"  Skipping promotion/notice: {item.get('sourceName')}: {item.get('title')}")
            continue
        total, breakdown = score_item(item)
        # Calendar pieces always run on their scheduled day, whatever they
        # score: since source points were removed (2026-11-20) they score 0,
        # and Africa's December preview was silently dropped on 22 November.
        if total <= 0 and item.get("kind") not in CALENDAR_KINDS:
            print(f"  Scored 0, not considered: {item.get('sourceName')}: {item.get('title')}")
            continue
        scored.append({**item, "selectionScore": total, "scoreBreakdown": breakdown})

    scored.sort(key=lambda x: x["selectionScore"], reverse=True)
    scored = dedupe_by_topic(scored)
    # Without an API key or the subscription route -- a local run -- the model
    # checks are skipped rather than failing.
    client = make_client() if model_client_available() else None
    scored = merge_duplicate_stories(scored, client)
    scored = drop_already_covered(client, scored)
    scored = drop_superseded_previews(client, scored)
    scored = drop_superseded_rounds(scored)
    scored = rank_open_section_first(scored)

    calendar_items = [item for item in scored if item["kind"] in CALENDAR_KINDS][:MAX_CALENDAR_ARTICLES_PER_DAY]
    external_items = [item for item in scored if item["kind"] not in CALENDAR_KINDS]
    # A quality floor (user's rule, 2026-11-07, after an Esports World Cup
    # 2027 announcement scoring 46 was published): below MIN_PUBLISH_SCORE
    # nothing but the calendar pieces is drafted, even on a thin day.
    for item in external_items:
        if item["selectionScore"] < MIN_PUBLISH_SCORE:
            print(f"  Below the quality floor ({item['selectionScore']} < {MIN_PUBLISH_SCORE}): {item['sourceName']}: {item['title']}")
    external_items = [item for item in external_items if item["selectionScore"] >= MIN_PUBLISH_SCORE]

    external_items = drop_promotions(client, external_items, MAX_EXTERNAL_ARTICLES + MAX_RATING_LIST_ARTICLES_PER_DAY)
    external_items = drop_covered_rating_lists(external_items)

    rating_list_items = [item for item in external_items if is_rating_list_story(item)][:MAX_RATING_LIST_ARTICLES_PER_DAY]
    remaining_external = [item for item in external_items if item not in rating_list_items]

    guaranteed_external = remaining_external[:MIN_EXTERNAL_ARTICLES]
    extra_pool = remaining_external[MIN_EXTERNAL_ARTICLES:MAX_EXTERNAL_ARTICLES]
    extra_external = [item for item in extra_pool if item["selectionScore"] >= SCORE_THRESHOLD_FOR_EXTRA]

    selected = calendar_items + rating_list_items + guaranteed_external + extra_external

    DATA_DIR.mkdir(parents=True, exist_ok=True)
    SELECTED_PATH.write_text(json.dumps(selected, indent=2))

    print(f"Selected {len(selected)} item(s) from {len(candidates)} candidate(s):")
    for item in selected:
        print(f"  [{item['selectionScore']:>3}] {item['sourceName']}: {item['title']}")
        for extra in item.get("additionalSources", []):
            print(f"        + merged with {extra['sourceName']}: {extra['title']}")


if __name__ == "__main__":
    main()
