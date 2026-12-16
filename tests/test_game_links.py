

def test_embed_sentence_with_foreign_moves_is_unlinked():
    from game_links import check_embed_sentence
    pgn = '[White "Gukesh D"]\n[Black "Sindarov, Javokhir"]\n[Result "0-1"]\n\n1. e4 c5 2. Nf3 g6 3. d4 cxd4 4. Nxd4 Nc6 0-1'
    body = "Despite time on the clock, Gukesh played Qd2, missed Ra5 and [lost on the spot](#game-embed). Next."
    fixed, note = check_embed_sentence(body, pgn)
    assert "(#game-embed)" not in fixed and note and "Qd2" in note
    ok = "Gukesh played Nf3 and [lost](#game-embed). Next."
    assert check_embed_sentence(ok, pgn)[0] == ok
