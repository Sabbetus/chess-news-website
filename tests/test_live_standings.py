"""Standings on the pages of events being played (scripts/live_standings.py)."""

import re
import sys
from datetime import date, datetime, timezone
from pathlib import Path

import requests

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "scripts"))

import live_standings as ls  # noqa: E402

NOW = datetime(2026, 12, 29, 12, tzinfo=timezone.utc)


def page(heading, *rows, head=("Rk.", "SNo", "", "", "Name", "FED", "RtgI", "Pts.")):
    cells = lambda r: "<tr>" + "".join(f"<td>{c}</td>" for c in r) + "</tr>"  # noqa: E731
    return f"<h2>{heading}</h2><table>{cells(head)}{''.join(cells(r) for r in rows)}</table>"


def test_parse_reads_names_titles_and_half_points():
    t = ls.parse(page("Rank after Round 7", ("1", "3", "", "GM", "Lei, Tingjie", "CHN", "2488", "10,5"),
                      ("2", "9", "", "", "Ivanov", "LAT", "0", "0,5")))
    assert t["round"] == 7 and not t["final"]
    assert t["rows"][0] == {"rank": 1, "title": "GM", "name": "Tingjie Lei", "fed": "CHN", "rating": "2488", "points": "10½"}
    assert t["rows"][1]["title"] == "" and t["rows"][1]["points"] == "½"


def test_nothing_before_round_one_and_no_team_tables():
    row = ("1", "1", "", "GM", "A, B", "NOR", "2800", "0")
    assert ls.parse(page("Rank after Round 0", row)) is None
    assert ls.parse(page("Rank after Round 3", row, head=("Rk.", "SNo", "", "", "Team", "FED", "RtgI", "TB1"))) is None


def test_a_failed_read_uses_the_published_table(tmp_path, monkeypatch):
    monkeypatch.setattr(ls, "wanted", lambda *_: [{"label": "Open", "url": "u"}])

    def fail(_url):
        raise requests.ConnectionError

    event = [{"slug": "x", "tnr": "1"}]
    old = {"u": {"label": "?", "url": "u", "updatedAt": "earlier", "round": 2}}
    assert ls.build(event, NOW, fail, lambda _: old)["x"][0]["updatedAt"] == "earlier"
    assert ls.build(event, NOW, fail, lambda _: {}) == {}


def test_every_listed_standings_link_is_a_chess_results_tournament():
    import event_watch
    for path in event_watch.EVENTS.glob("*.md"):
        for s in ls.wanted(path.stem, None):
            assert "chess-results.com/tnr" in s["url"], path.name
    assert event_watch.live_events(date(2026, 12, 29))


PAIRS = ("Bo.", "No.", "", "Name", "Rtg", "Pts.", "Result", "Pts.", "", "Name", "Rtg", "No.")
DONE = ("1", "1", "GM", "A, B", "2600", "1", "½ - ½", "1", "GM", "C, D", "2500", "2")
PLAYING = ("2", "3", "GM", "E, F", "2600", "1", "", "1", "GM", "G, H", "2500", "4")
BYE = ("3", "5", "", "I, J", "2000", "0", "", "", "", "bye", "", "")
UNPAIRED = ("4", "6", "", "K, L", "2000", "0", "", "", "", "not paired", "", "")


def test_a_round_is_open_until_every_game_has_a_result():
    assert ls.round_open(page("Round 3", DONE, PLAYING, BYE, head=PAIRS))
    assert not ls.round_open(page("Round 3", DONE, BYE, UNPAIRED, head=PAIRS))


def test_the_table_stays_on_the_last_completed_round(monkeypatch):
    def site(pairings, latest):
        row = ("1", "1", "", "GM", "A, B", "NOR", "2800", "2")

        def get(url, **_):
            rd = re.search(r"rd=(\d+)", url)
            text = page("Round", *pairings, head=PAIRS) if "art=2" in url else page(f"Rank after Round {rd.group(1) if rd else latest}", row)
            return type("R", (), {"text": text, "raise_for_status": lambda self: None})()
        monkeypatch.setattr(ls.requests, "get", get)

    site([DONE, PLAYING], 3)
    assert ls.read("https://chess-results.com/tnr1.aspx")["round"] == 2
    site([DONE, BYE], 3)
    assert ls.read("https://chess-results.com/tnr1.aspx")["round"] == 3
    site([DONE, PLAYING], 1)
    assert ls.read("https://chess-results.com/tnr1.aspx") is None
