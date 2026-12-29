"""Story leads (scripts/story_leads.py) and the People bonus."""

import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "scripts"))

import selection  # noqa: E402
import story_leads as sl  # noqa: E402

SOURCE = {"days": [0], "stopAtMonthlyUsd": 4.0}


def raw(id_, text, likes=0, author="someone"):
    return {"id": id_, "text": text + " " + "x" * 60, "likes": likes, "created_timestamp": time.time(),
            "author": {"screen_name": author, "name": author}}


def test_paid_sources_stop_at_the_month_limit_or_when_usage_is_unknown():
    assert sl.due(SOURCE, 1.0, 0) == ""
    assert sl.due(SOURCE, 4.0, 0) and sl.due(SOURCE, None, 0) and sl.due(SOURCE, 1.0, 1)
    assert sl.due(SOURCE, 1.0, 1, any_day=True) == "" and sl.due(SOURCE, 4.0, 1, any_day=True)


def test_blocked_names_never_reach_the_leads():
    assert sl.line({"author": "a", "title": "Karjakin speaks"}) is None
    posts, _ = sl.x_posts(["someone"], fetch=lambda h: [raw("1", "Karjakin says"), raw("2", "Fine post")], pause=0)
    assert [p["id"] for p in posts] == ["2"]


def test_x_posts_come_most_liked_first_and_name_silent_accounts():
    data = {"a": [raw("1", "one", 5, "a"), raw("2", "two", 50, "a")], "b": []}
    posts, silent = sl.x_posts(["a", "b"], fetch=data.get, pause=0, passes=2)
    assert [p["id"] for p in posts] == ["2", "1"] and silent == ["b"]


def test_silent_accounts_are_asked_again():
    answers = {"a": [[], [raw("1", "one", 5, "a")]]}
    posts, silent = sl.x_posts(["a"], fetch=lambda h: answers[h].pop(0), pause=0)
    assert [p["id"] for p in posts] == ["1"] and silent == []


def test_each_wide_account_is_read_every_second_day_and_no_followed_one(monkeypatch):
    monkeypatch.setattr(sl.x_watch, "load_accounts", lambda: [{"handle": "fide_chess"}])
    wide = ["a", "b", "c", "FIDE_chess"]
    assert sl.todays_handles(wide, 0) == ["a", "c"] and sl.todays_handles(wide, 1) == ["b"]


def score(title):
    return selection.score_item({"kind": "news", "sourceName": "FIDE", "title": title, "summary": ""})


def test_people_bonus():
    assert score("Gukesh opens up about life beyond the World Championship")[1]["people"] == 20
    assert "people" in score("Nikita Vitiugov on six months as Javokhir Sindarov's second")[1]
    assert "people" not in score("Daniel King analyses Sindarov's second consecutive win in Geneva")[1]
    big = score('Kirill Shevchenko apologises for cheating: "I take full responsibility"')
    assert big[0] >= selection.PEOPLE_CEILING and "people" not in big[1]
