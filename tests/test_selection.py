

def test_calendar_item_survives_zero_score(tmp_path, monkeypatch):
    import json, selection
    item = {"kind": "calendar-comingup", "continentCode": "AF", "sourceName": "Chess Tournament Calendar",
            "title": "What's coming up in Africa chess: December 2026", "summary": "", "url": "https://x/af"}
    p = tmp_path / "c.json"; p.write_text(json.dumps([item]))
    monkeypatch.setattr(selection, "CANDIDATES_PATH", p)
    out = tmp_path / "s.json"
    monkeypatch.setattr(selection, "SELECTED_PATH", out, raising=False)
    monkeypatch.delenv("ANTHROPIC_API_KEY", raising=False)
    selection.main()
    assert "Africa" in out.read_text()


def test_test_listings_are_skipped():
    import ingest
    assert ingest.is_test_listing({"name": "TEST 1"})
    assert not ingest.is_test_listing({"name": "Testa Open"})
    assert not ingest.is_test_listing({"name": "Premier Bet Rwabushenyi Memorial"})


def test_latest_round_named():
    import lichess_game
    assert lichess_game.latest_round_named("After round 6 of the event, and the sixth round") == 6
    assert lichess_game.latest_round_named("Following the eighth round, ...") == 8
    assert lichess_game.latest_round_named("No rounds here") == 0


def test_press_roundup_gets_no_event_bonuses(monkeypatch):
    import selection
    # Fixed, not read from the last week's articles: the test failed once the
    # title match was a week old (2026-12-26).
    monkeypatch.setattr(selection, "score_follow_up", lambda *a, **k: 25)
    item = {"title": "World Chess Championship: A look at the international press", "summary": "Gukesh Sindarov Geneva",
            "sourceName": "ChessBase", "kind": "rss", "url": "https://x/p"}
    game = dict(item, title="World Championship Game 1: A draw in the Berlin, not without tension")
    assert selection.score_item(item)[0] < selection.score_item(game)[0]


def test_same_game_number_merges_and_how_to_watch_skipped():
    import selection
    a = {"title": "World Championship Game 2: A London in Geneva", "summary": "Gukesh and Sindarov drew Game 2 of the World Championship",
         "sourceName": "ChessBase", "kind": "rss"}
    b = {"title": "Daniel King analyses: London System in Game 2", "summary": "World Championship Gukesh Sindarov",
         "sourceName": "ChessBase", "kind": "rss"}
    assert selection._same_game_number(a, b)
    assert selection.is_promotional({"title": "How To Watch FIDE World Championship 2026 Game 3", "summary": "", "sourceName": "Chess.com"})


def test_reported_round_uses_board_round_and_cardinal_words():
    import lichess_game as L
    url = "https://lichess.org/embed/broadcast/london-chess-classic-2026-masters/round-3/EuUwFT5O/KDVEQSTV"
    body = "He won in round three. Round four is next."
    assert L.latest_round_named(body) == 4
    assert L.reported_round(url, body) == 3
    assert L.reported_round("", body) == 4


def test_extend_with_later_rounds_and_set_fm():
    import json, draft
    from types import SimpleNamespace as N
    out = {"title": "Abdusattorov and Aronian Share the London Lead",
           "socialCopy": "s", "metaDescription": "m", "bodyMarkdown": "**Round four**\n\nText."}
    class M:
        def create(self, **k):
            assert "LATER ROUNDS" in k["messages"][0]["content"]
            return N(content=[N(type="text", text="```json\n" + json.dumps(out) + "\n```")])
    got = draft.extend_with_later_rounds(N(messages=M()), {"title": "t", "socialCopy": "s", "metaDescription": "m", "bodyMarkdown": "b"}, "Round 4 ...")
    assert got == out
    fm = ["---", 'title: "Old"', "image:", '  caption: "x"', "---"]
    draft._set_fm(fm, "title", 'New "one"')
    draft._set_fm(fm, "metaDescription", "d")
    assert fm[1] == 'title: "New \\"one\\""' and fm[-2] == 'metaDescription: "d"' and fm[-1] == "---"


def test_game_number_from_lede_when_headline_has_none():
    import selection
    a = {"title": "Daniel King goes over the first decisive game of the match in Geneva",
         "summary": "The fifth game of the World Championship match ... Daniel King shows the key moments of Game 5."}
    assert selection._game_numbers(a) == {5}
    assert selection._game_numbers({"title": "World Championship Game 5: Sindarov breaks the deadlock"}) == {5}


def test_reused_url_with_new_title_is_new():
    import ingest
    url = "https://www.chess.com/news/view/2026-fide-world-chess-championship-game-6"
    notice = {"sourceUrl": url, "title": "How To Watch FIDE World Championship 2026 Game 6"}
    report = {"sourceUrl": url, "title": "Gukesh Strikes Back In Game 6"}
    seen = {url, ingest.title_key(notice)}
    assert not ingest.is_new(notice, seen)
    assert ingest.is_new(report, seen)
    assert not ingest.is_new(report, {url})
    assert ingest.is_new({"sourceUrl": "https://x/new", "title": "t"}, seen)


def test_lichess_name_match_and_round_hint():
    import lichess_game as L, draft
    assert L._plays("Gukesh Dommaraju", L._tag_tokens("Gukesh D"))
    assert L._plays("Javokhir Sindarov", L._tag_tokens("Sindarov,Javokhir"))
    assert not L._plays("Levon Aronian", L._tag_tokens("Adams, Michael"))
    assert draft.article_round_hint("Sindarov Wins Game 5 in Geneva", "") == 5
    assert draft.article_round_hint("Aronian Leads", "He won in round 3 on Friday.") == 3
    assert draft.article_round_hint("Profile", "No numbers here.") is None


def test_fide_ticket_footer_is_not_a_notice_and_cadets_score():
    import selection
    report = {"sourceName": "FIDE", "title": "Salesforce FIDE World Championship Match 2026, Game 5: Sindarov strikes first",
              "summary": "Javokhir Sindarov took the first decisive game. " * 30 + "Tickets: https://tickets.fide.com/en"}
    assert not selection.is_promotional(report)
    notice = {"sourceName": "FIDE", "title": "Fan zone opens in Geneva",
              "summary": "Secure your place now at https://tickets.fide.com/en for the fan zone."}
    assert selection.is_promotional(notice)
    cadets = {"sourceName": "FIDE", "title": "Winners crowned at FIDE World Cadet Chess Championship 2026", "summary": "Batumi crowned its champions."}
    assert selection.score_item(cadets)[0] >= selection.MIN_PUBLISH_SCORE


def test_world_championship_game_headline_names_the_title_match():
    import selection as s
    fide = {"title": "Salesforce FIDE World Championship Match 2026, Game 6: Sindarov strikes again", "summary": ""}
    cb = {"title": "World Championship Game 6: Echoes of Kasparov as Sindarov wins brilliantly", "summary": ""}
    assert s._same_game_number(cb, fide)
    assert s._lead_event({"title": "Women's World Championship Game 3", "summary": ""}) is None


def test_calendar_skips_russian_events():
    import ingest
    is_russian_event = ingest.is_russian_event
    assert is_russian_event({"countryCode": "RU"})
    assert is_russian_event({"countryCode": "XX", "organizer": '"Russian Federation of Chess"'})
    assert not is_russian_event({"countryCode": "ES", "organizer": "Club Deportivo Tossal de la Cala"})


def test_rating_list_piece_skips_a_covered_month_and_hides_rus():
    import rating_list_piece as r
    assert r.already_covered("2026-12")  # the December piece is published
    row = r._row({"rank": 16, "name": "X", "federation": "RUS", "birthYear": 1990, "rating": 2725, "change": 6, "previousRank": 22})
    assert "RUS" not in row
    assert r.RATING_STORY_RE.search("Sindarov Leads Gukesh by 72 Points on the November FIDE List")


def test_late_rating_list_source_dropped_when_we_covered_the_month():
    import selection
    late = {"sourceName": "ChessBase", "title": "FIDE rating list December: Caruana joins Nakamura", "summary": "", "publishedAt": "2026-12-02T09:00:00Z"}
    other = {"sourceName": "ChessBase", "title": "World Championship Game 7", "summary": "", "publishedAt": "2026-12-02T09:00:00Z"}
    next_month = dict(late, publishedAt="2027-01-01T09:00:00Z")
    kept = selection.drop_covered_rating_lists([late, other, next_month], covered={"2026-12"})
    assert kept == [other, next_month]
    assert "2026-12" in selection.covered_rating_list_periods()
    # Chess.com's January story went up late on 31 December (2027-01-01).
    early = {"sourceName": "Chess.com", "title": "Carlsen Starts 18th Year As World No. 1: January 2027 FIDE Rating List", "summary": "", "publishedAt": "2026-12-31T22:08:00+00:00"}
    assert selection.drop_covered_rating_lists([early], covered={"2026-12"}) == [early]
    assert selection.drop_covered_rating_lists([early], covered={"2027-01"}) == []


def test_lichess_search_drops_a_leading_sponsor():
    import lichess_game
    qs = lichess_game._search_queries("Salesforce FIDE World Championship Match 2026")
    assert "FIDE World 2026" in qs


def test_one_failing_feed_does_not_stop_ingest(monkeypatch, tmp_path):
    import ingest, requests
    calls = []
    def fake(url, name, tier, max_age_days=None):
        calls.append(name)
        if name == "Chess.com":
            raise requests.HTTPError("403")
        return []
    monkeypatch.setattr(ingest, "fetch_rss", fake)
    monkeypatch.setattr(ingest, "fetch_calendar_aggregates", lambda: [])
    monkeypatch.setattr(ingest, "restore_full_text", lambda items: (items, [], []))
    monkeypatch.setattr(ingest, "save_seen", lambda seen: None)
    monkeypatch.setattr(ingest, "load_seen", lambda: set())
    monkeypatch.setattr(ingest, "CANDIDATES_PATH", tmp_path / "candidates.json")
    try:
        ingest.main()
    except Exception as exc:  # later steps may need real files; the feeds are what matter
        assert "403" not in str(exc)
    assert calls == ["Chess.com", "FIDE", "ChessBase"]


def test_merged_story_is_led_by_its_fullest_report():
    import selection
    item = {"sourceName": "ChessBase", "sourceUrl": "cb", "title": "King video", "summary": "x" * 300,
            "additionalSources": [{"sourceName": "FIDE", "sourceUrl": "fide", "title": "Game 8 report", "summary": "y" * 3000}]}
    selection._lead_with_fullest([item])
    assert item["sourceName"] == "FIDE" and item["additionalSources"][0]["sourceName"] == "ChessBase"


def test_prodigy_feat_gets_bonus():
    from selection import is_prodigy_story, score_item, PRODIGY_BONUS
    oro = {"title": "Faustino Oro Becomes Youngest-Ever Argentinian Champion At 13",
           "summary": "GM Faustino Oro continues to reach new heights. On Friday, the 13-year-old won."}
    assert is_prodigy_story(oro)
    assert score_item(oro)[1].get("prodigy") == PRODIGY_BONUS
    # Clock times, a verb "champions" and adults don't count.
    assert not is_prodigy_story({"title": "Praggnanandhaa Pulls Off Record Comeback",
                                 "summary": "The match started at 9 a.m."})
    assert not is_prodigy_story({"title": "Rachel Reeves champions girls' chess",
                                 "summary": "girls aged 11 to 16 took part"})
    assert not is_prodigy_story({"title": "Sindarov Wins At 21", "summary": ""})


def test_italian_title_and_u7_17_rapid_score():
    from selection import score_item
    it = {"title": "Lorenzo Lodici and Olga Zimina claim 2026 Italian Chess Championship titles",
          "summary": "GM Lorenzo Lodici and IM Olga Zimina won. Lodici claimed his second national title."}
    assert score_item(it)[1].get("nationalTitle") == 15
    u = {"title": "Uzbekistan and Kazakhstan dominate FIDE World U7-17 Rapid Championship",
         "summary": "Young players claimed two-thirds of all medals."}
    assert score_item(u)[1].get("ageGroupWorlds") == 15
    c = {"title": "Winners crowned at FIDE World Cadet Chess Championship 2026", "summary": ""}
    assert score_item(c)[1].get("ageGroupWorlds") == 30


def test_national_headline_but_not_continental():
    from selection import score_item
    t = {"title": "Adar Tarhan wins 2026 Turkish Championship", "summary": "GM Adar Tarhan won the title."}
    assert score_item(t)[1].get("nationalTitle") == 15
    e = {"title": "Lazavik wins European Rapid Chess Championship", "summary": "Lazavik won gold."}
    assert not score_item(e)[1].get("nationalTitle")


def test_feature_gets_no_band():
    import selection
    col = {"sourceName": "ChessBase", "title": "Jon Speelman: Learning through teaching",
           "summary": "In his latest column, Jon Speelman reflects on teaching before a game from the London Chess Classic Open."}
    assert selection.score_item(col)[0] == selection.FEATURE_BONUS


def test_cheating_story_scores_high():
    import selection
    item = {"sourceName": "ChessBase", "title": 'Kirill Shevchenko apologises: "I take full responsibility"',
            "summary": "Kirill Shevchenko has publicly apologised for concealing a mobile phone during the 2024 Spanish Team Championship."}
    assert selection.score_item(item)[0] >= selection.CHEATING_BONUS
    explainer = {"sourceName": "ChessBase", "title": "How anti-cheating tools work", "summary": "Anti-cheating software explained."}
    assert not selection.is_cheating_story(explainer)


def test_otb_invitational_with_top100_field_gets_live_bonus():
    import selection as S
    item = {"title": "Niemann and Erdogmus among six contenders at Gashimov Memorial",
            "summary": "Hans Niemann, Ediz Gurel Erdogmus, Parham Maghsoodloo and Raunak Sadhwani play in Shusha."}
    assert S.score_item(item)[1]["liveEvent"] == S.OTB_FIELD_BONUS
    online = dict(item, summary=item["summary"] + " Played online on Chess.com.")
    assert S.score_item(online)[1]["liveEvent"] == 0


def test_late_entries_statement_is_a_notice():
    import selection as S
    assert S.is_promotional({"title": "FIDE Statement on late entries for the World Rapid and Blitz Championships 2026 in Istanbul", "summary": ""})


def test_rating_list_pieces_link_the_main_rankings_page():
    import rating_list_piece as r
    from pathlib import Path
    assert "](/rankings/)" in r.with_rankings_link("Hou leads the [women's list](/rankings/women/).")
    assert r.with_rankings_link("See [the list](/rankings/).").count("/rankings/") == 1
    for p in Path("src/content/articles").glob("*.md"):
        text = p.read_text(encoding="utf-8")
        if "\nratingListPeriod:" in text:
            assert "](/rankings/)" in text, p.name


def test_kenyan_prodigy_and_national_champions_score():
    """2027-01-02: this FIDE headline scored 15 and missed the batch."""
    from selection import score_item, PRODIGY_BONUS, NATIONAL_TITLE_BONUS
    b = score_item({"title": "11-year-old Nathaniel Manyeki and Elizabeth Cassidy crowned 2026 Kenya National Chess Champions",
                    "summary": "Kenyan chess has witnessed another defining moment. Eleven-year-old Candidate Master."})[1]
    assert b.get("prodigy") == PRODIGY_BONUS
    assert b.get("nationalTitle") == NATIONAL_TITLE_BONUS


def test_person_story_uses_page_photos_of_others_before_the_pool(monkeypatch):
    """2027-01-02: the Ramesh interview got a generic photo of pieces though
    the players it names have photos on their pages."""
    import images
    monkeypatch.setattr(images, "search_image", lambda *a, **k: None)
    monkeypatch.setattr(images, "player_page_photo",
                        lambda s, *a, **k: {"src": "x"} if s == "Ediz Gurel" else None)
    photo = images.pick_image_for_item({"title": "t", "lens": "people", "kind": "news", "summary": "", "source": "ChessBase"}, "Ramesh Takes Over",
                                       ["R.B. Ramesh", "Ediz Gurel"], set(), prefer_neutral=True)
    assert photo == {"src": "x"}
