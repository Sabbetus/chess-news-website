

def test_published_round_cover_finds_our_later_round(tmp_path):
    import lichess_game
    (tmp_path / "ours.md").write_text('---\nreviewStatus: "published"\ngameEmbed:\n  url: "https://lichess.org/embed/broadcast/wch-2026/game-13/AbCdEfGh/x"\n---\n')
    (tmp_path / "draft.md").write_text('---\nreviewStatus: "draft"\ngameEmbed:\n  url: "https://lichess.org/embed/broadcast/other/game-14/AbCdEfGh/x"\n---\n')
    board = "https://lichess.org/embed/broadcast/wch-2026/game-11/ZZZZZZZZ/y"
    assert lichess_game.published_round_cover(board, ["Game 12", "Game 13"], tmp_path) == "ours"
    assert lichess_game.published_round_cover(board, ["Game 12", "Game 13", "Game 14"], tmp_path) is None


def test_round_headline_gate():
    import sys
    sys.path.insert(0, "scripts")
    from draft import ROUND_HEADLINE_RE
    assert ROUND_HEADLINE_RE.search("London Classic Round 3: Aronian leads")
    assert ROUND_HEADLINE_RE.search("Gukesh wins Game 11")
    assert not ROUND_HEADLINE_RE.search("Who is the best chess player in the world?")
