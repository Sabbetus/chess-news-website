

def test_chesscom_match_game_takes_untagged_head_to_head(monkeypatch):
    from datetime import date, datetime, timezone
    import game_pgn

    def g(n, white, black, winner):
        ts = int(datetime(2026, 12, 9, 15, n, tzinfo=timezone.utc).timestamp())
        res = lambda side: "win" if side == winner else ("agreed" if winner is None else "resigned")
        return {"end_time": ts, "white": {"username": white, "result": res(white)},
                "black": {"username": black, "result": res(black)},
                "pgn": f'[Event "Live Chess"]\n[Round "-"]\n[White "{white}"]\n[Black "{black}"]\n[Result "*"]\n\n1. e4 e5 *'}
    games = [g(1, "GMWSO", "rpragchess", "GMWSO"), g(2, "rpragchess", "GMWSO", "rpragchess"),
             g(3, "GMWSO", "rpragchess", None), g(4, "GMWSO", "rpragchess", "rpragchess"),
             g(5, "rpragchess", "GMWSO", "GMWSO")]
    monkeypatch.setattr(game_pgn, "_archive", lambda *a, **k: games)
    monkeypatch.setattr(game_pgn, "_real_name", lambda u: {"gmwso": "Wesley So"}.get(u.lower(), "Praggnanandhaa Rameshbabu"))
    _, caption = game_pgn.chesscom_match_game(["Praggnanandhaa Rameshbabu", "Wesley So"], date(2026, 12, 12),
                                              {"praggnanandhaa rameshbabu": "rpragchess", "wesley so": "gmwso"})
    assert caption.startswith("Game 4: Wesley So - Praggnanandhaa Rameshbabu")
