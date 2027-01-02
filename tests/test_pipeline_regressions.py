"""Regression tests for the pipeline bugs that reset the review streak.

Each test names the live incident it pins down (see the streak tracker in
CLAUDE.md). Model calls are replaced with stand-in clients, so this suite
runs offline and costs nothing.
"""
import types

import coverage
import draft
import images
import ingest
import selection


def news(title, summary="", source="ChessBase", url=None):
    return {
        "kind": "news",
        "title": title,
        "summary": summary,
        "sourceName": source,
        "sourceUrl": url or f"https://example.com/{abs(hash(title))}",
        "selectionScore": 1,
    }


class StubClient:
    """Stands in for anthropic.Anthropic(); returns a fixed text reply."""

    def __init__(self, reply):
        self.calls = 0
        outer = self

        class _Messages:
            @staticmethod
            def create(**kwargs):
                outer.calls += 1
                text = reply(kwargs) if callable(reply) else reply
                return types.SimpleNamespace(
                    content=[types.SimpleNamespace(type="text", text=text)], stop_reason="end_turn"
                )

        self.messages = _Messages()


# --- Story merging (2026-09-30, 10-01, 10-02) ---


def test_sentence_start_words_are_not_names():
    # 10-01: Turlov interview merged with a schools report on "What"/"They".
    names = selection._single_names(news("x", "What a day. They played well. Argentina, seeded 28th, beat Ukraine."))
    assert "what" not in names and "they" not in names
    assert {"argentina", "ukraine"} <= names


def test_grandmaster_is_not_a_name():
    # 09-30: Titled Tuesday merged with the London Classic on "Grandmasters".
    assert "grandmaster" not in selection._single_names(news("x", "The Grandmaster documentary."))


def test_merge_requires_model_confirmation():
    # 10-02: U.S. Championship merged with Freestyle Friday on "Anna", "Women"...
    a = news("Saint Louis to host America's chess elite",
             "Watch on YouTube and Twitch. The Women field has Jennifer Yu. Anna Sargsyan plays. Germany sends Kosteniuk. Central Time.")
    b = news("Freestyle Friday is back",
             "Watch on YouTube and Twitch. The Women field has Jennifer Shahade. Anna Muzychuk plays. Germany hosts Kosteniuk. Central Europe.", source="FIDE")
    assert selection._is_same_story(a, b)  # the name heuristic alone would merge them
    selection._merge_verdicts.clear()
    merged = selection.merge_duplicate_stories([a, b], StubClient("NO"))
    assert len(merged) == 2 and not merged[0].get("additionalSources")


def test_no_client_means_no_merge():
    selection._merge_verdicts.clear()
    a = news("FIDE Ratings - October 2026", "Nodirbek Abdusattorov Zhu Jiner Savitha Shri Lu Miaoyi Mariam Mkrtchyan")
    b = news("FIDE October 2026 rating list published", "Nodirbek Abdusattorov Zhu Jiner Savitha Shri Lu Miaoyi Mariam Mkrtchyan", source="FIDE")
    assert len(selection.merge_duplicate_stories([a, b], None)) == 2


def test_confirmed_merge_happens():
    selection._merge_verdicts.clear()
    a = news("FIDE Ratings - October 2026", "Nodirbek Abdusattorov Zhu Jiner Savitha Shri Lu Miaoyi Mariam Mkrtchyan")
    b = news("FIDE October 2026 rating list published", "Nodirbek Abdusattorov Zhu Jiner Savitha Shri Lu Miaoyi Mariam Mkrtchyan", source="FIDE")
    merged = selection.merge_duplicate_stories([a, b], StubClient("YES"))
    assert len(merged) == 1 and merged[0]["additionalSources"][0]["sourceName"] == "FIDE"


# --- Rating-list cap (2026-10-02) ---


def test_rating_list_headlines_are_recognised():
    for title in ["FIDE Ratings - October 2026", "FIDE October 2026 rating list published", "Stars Climb On October FIDE Rating List"]:
        assert selection.is_rating_list_story(news(title)), title
    assert not selection.is_rating_list_story(news("Turlov wins FIDE vote"))


# --- Duplicates and stale stories (2026-09-29, 09-30, 10-03) ---


def test_same_url_already_published_is_dropped():
    # 09-30: the Uzbekistan interview came back a day after we published it.
    url = "https://en.chessbase.com/post/uzbekistan-winners-interview-olympiad-2026"
    published = [{"title": "The Anti-Motivator", "date": "2026-09-29", "summary": "", "urls": {coverage._norm_url(url)}}]
    kept = coverage.drop_same_url([news("Interview with the Olympic winners", url=url + "?ref=x"), news("Other")], published)
    assert [i["title"] for i in kept] == ["Other"]


def test_same_batch_stale_preview_is_dropped():
    # 10-03: "Freestyle Friday Returns October 2" drafted next to its result.
    items = [news("Bluebaum Takes First Freestyle Friday"), news("Freestyle Friday Returns October 2")]
    client = StubClient('{"stale_previews": [{"candidate": 2, "result_candidate": 1, "reason": "x"}]}')
    assert [i["title"] for i in coverage.drop_superseded_previews(client, items)] == ["Bluebaum Takes First Freestyle Friday"]


def test_stale_preview_check_fails_open():
    items = [news("A"), news("B")]
    assert coverage.drop_superseded_previews(StubClient("not json"), items) == items
    assert coverage.drop_superseded_previews(None, items) == items


def test_truncated_teasers_are_detected():
    # 09-29: Chess.com's 250-char teaser ("GM Oleksa...") was drafted from.
    assert ingest.summary_is_truncated("GM Oleksa...")
    assert ingest.summary_is_truncated("Something …")
    assert not ingest.summary_is_truncated("A full sentence.")


def test_year_range_is_not_a_scoreline():
    # 09-27: "the 2024-2026 Olympiad cycle" read as a match score.
    assert not selection._SCORELINE_RE.search("the 2024-2026 Olympiad cycle")
    assert selection._SCORELINE_RE.search("Uzbekistan beat Ukraine 2.5-1.5")


# --- Photos (2026-10-01, 10-02, 10-03) ---


def test_run_together_names_match_and_short_first_names_count():
    # 10-03: "JonSpeelman24.jpg" skipped; "Speelman en Speelman" must not match.
    assert images._title_matches_query("File:JonSpeelman24.jpg", "Jon Speelman", True)
    assert images._title_matches_query("File:Jon_Speelman.jpg", "Jon Speelman", True)
    assert not images._title_matches_query("File:Speelman en Speelman 2024.jpg", "Jon Speelman", True)


def test_people_pieces_only_search_their_subject():
    # 10-03: the Speelman profile got a photo of Nigel Short.
    item = {"kind": "news", "sourceName": "ChessBase"}
    queries = [q[0] for q in images.build_query_cascade(item, "Jon Speelman at 70", ["Jon Speelman", "Nigel Short"], prefer_neutral=True)]
    assert not any("Short" in q for q in queries)


def test_calendar_photos_only_try_tournament_names():
    # 10-01: Europe's calendar piece got a Romanian arbiter's portrait.
    item = {"kind": "calendar-biggest", "continentCode": "EU", "continentName": "Europe",
            "tournamentData": [{"name": "Craiova Grand Prix Rapid 2026", "country": "Romania"}]}
    queries = [q[0] for q in images.build_query_cascade(item, "x")]
    assert queries == ["Craiova Grand Prix Rapid 2026"]


def test_neutral_fallback_skips_photos_already_in_use():
    # 10-01: two neighbouring articles got the same chess-pieces photo.
    first = images.fallback_image("some headline")
    second = images.fallback_image("some headline", {first["sourceUrl"]})
    assert second["sourceUrl"] != first["sourceUrl"]


# --- Drafting helpers (2026-10-01, 10-02, 10-03) ---


def test_calendar_counts_are_precomputed():
    data = [{"name": "A", "timeControl": "Rapid"}] * 3 + [{"name": "B", "timeControl": "Classical"}]
    facts = draft.aggregate_facts(data)
    assert "Entries in this list: 4" in facts and "rapid 3" in facts and "classical 1" in facts


def test_cut_off_tournament_names_end_on_a_whole_word():
    assert draft.clean_tournament_name("CHENNAI District - CM TROPHY 2026 - School Boys Ca") == "CHENNAI District - CM TROPHY 2026 - School Boys"
    assert draft.clean_tournament_name("Short Open 2026") == "Short Open 2026"


def test_verifier_round_trips_headline_and_body():
    # 10-01: headlines were never fact-checked ("Kasparov Named in...").
    parsed = {"title": "Kasparov Named in Plot", "socialCopy": "S", "metaDescription": "M" * 60, "bodyMarkdown": "Body. " * 40}

    def reply(kwargs):
        article = kwargs["messages"][0]["content"].split("ARTICLE TO FACT-CHECK:\n\n", 1)[1]
        return article.replace("Kasparov Named in Plot", "Kasparov Reportedly Warned")

    out = draft.verify_claims(StubClient(reply), parsed, news("x", "source text"))
    assert out["title"] == "Kasparov Reportedly Warned"


def test_rating_list_prompt_asks_for_rankings_links():
    prompt = draft.build_user_prompt({"kind": "news", "title": "FIDE Ratings - October 2026", "sourceUrl": "x", "sourceName": "ChessBase", "summary": "s"})
    assert "/rankings/" in prompt and "/rankings/women/" in prompt


def test_calendar_ranking_prefers_notable_over_big():
    """2026-10-05: calendar pieces rank by notability, not field size, and no
    country fills the list."""
    import ingest

    open_ = {"name": "Toronto Open", "countryCode": "CA", "timeControl": "Classical",
             "startDate": "2026-09-05", "endDate": "2026-09-07", "playersRegistered": 40}
    school = {"name": "Encuentro Escolar Rapid", "countryCode": "DO", "timeControl": "Rapid",
              "startDate": "2026-09-29", "endDate": "2026-09-29", "playersRegistered": 160}
    us = {"name": "61st American Open Chess Championship", "countryCode": "US",
          "timeControl": "Classical", "startDate": "2026-11-25", "endDate": "2026-11-30"}
    capped = {"name": "Labour Day Open 2026 Under Section", "countryCode": "CA",
              "timeControl": "Classical", "startDate": "2026-09-05", "endDate": "2026-09-07"}
    assert ingest._notability_score(open_) > ingest._notability_score(school)
    assert ingest._notability_score(us) > ingest._notability_score(school)
    assert ingest._notability_score(capped) < ingest._notability_score(open_)
    many_mx = [dict(open_, name=f"Copa {i}", countryCode="MX") for i in range(15)]
    ranked = ingest._rank_notable(many_mx + [school])
    assert sum(t["countryCode"] == "MX" for t in ranked[: ingest.MAX_PER_COUNTRY + 1]) == ingest.MAX_PER_COUNTRY


def test_game_links_only_link_mainline_moves():
    """2026-10-06: quoted moves link to the board only when they match the
    game's main line at that number and side."""
    import game_links

    pgn = '[White "A"]\n[Black "B"]\n\n1. e4 e5 2. Nf3 Nc6 3. Bb5 a6 1-0\n'
    body = "After 2.Nf3 Nc6 and 3.Bb5! Black chose 3...a6, not 3...Nf6. A typo: 2...Nf3."
    out, unmatched = game_links.link_moves(body, pgn)
    assert "[2.Nf3](#ply-3)" in out
    assert "[3.Bb5!](#ply-5)" in out
    assert "[3...a6](#ply-6)" in out
    assert unmatched == ["3...Nf6", "2...Nf3"]
    again, _ = game_links.link_moves(out, pgn)
    assert again == out  # already-linked moves are left alone


def test_game_pgn_picks_and_cleans_the_right_game():
    """2026-10-06: a source PGN with several games is only used when the
    game can be picked unambiguously; annotations never survive."""
    import game_pgn

    two = (
        '[Event "Olympiad"]\n[White "Rapport, Richard"]\n[Black "Demchenko, Anton"]\n[Result "0-1"]\n\n'
        "1. c4 {note} e5 (1... c5) 2. d3 $1 Nf6 0-1\n\n"
        '[Event "Olympiad"]\n[White "Kovalenko, Igor"]\n[Black "Mwadzura, Roy"]\n[Result "1-0"]\n\n'
        "1. c4 e6 2. g3?! Nf6 1-0\n"
    )
    games = game_pgn.split_games(two)
    assert len(games) == 2
    picked = game_pgn.pick_game(games, "", "Igor Kovalenko", "Roy Mwadzura")
    assert "Kovalenko" in picked
    assert game_pgn.pick_game(games, "Nothing about either game.") is None
    assert game_pgn.pick_game(games, "Rapport beat... no, Demchenko won.") == games[0]
    cleaned = game_pgn.clean_game(games[0])
    assert cleaned.endswith("1. c4 e5 2. d3 Nf6 0-1\n")
    assert "{" not in cleaned and "(" not in cleaned


def test_lichess_search_queries_drop_words_the_search_cannot_match():
    """2026-10-06: Lichess's broadcast search needs every word to match, so
    'Fagernes International Autumn Tournament 2026' found nothing."""
    import lichess_game

    q = lichess_game._search_queries("Fagernes International Autumn Tournament 2026")
    assert q[0] == "Fagernes International Autumn 2026"
    assert "Fagernes 2026" in q and "Fagernes" in q
    q = lichess_game._search_queries("46th Chess Olympiad Samarkand 2026")
    assert q[0] == "Olympiad Samarkand 2026" and "Olympiad 2026" in q


def test_calendar_small_field_penalty_only_for_known_counts():
    from ingest import _notability_score

    base = {"name": "Open X", "timeControl": "classical", "startDate": "2026-09-01", "endDate": "2026-09-05"}
    assert _notability_score({**base, "playersRegistered": 6}) < _notability_score(base)
    assert _notability_score({**base, "playersRegistered": 0}) == _notability_score(base)


def test_calendar_sections_merge_and_youth_words():
    from ingest import MINOR_NAME_PATTERNS, _merge_sections

    assert MINOR_NAME_PATTERNS.search("Campeonato Intercolegiado 2026")
    common = {"countryCode": "AR", "city": "Rosario", "startDate": "2026-09-11"}
    pool = [
        {**common, "name": "Abierto Rosario - Grupo A", "playersRegistered": 40},
        {**common, "name": "Abierto Rosario - Grupo B", "playersRegistered": 30},
    ]
    merged = _merge_sections(pool)
    # One entry, keeping its own count: never the sections' sum.
    assert len(merged) == 1 and merged[0]["playersRegistered"] == 40


def test_aggregate_facts_lists_event_lengths():
    from draft import aggregate_facts

    facts = aggregate_facts([
        {"name": "Tigre", "startDate": "2026-09-04", "endDate": "2026-09-12"},
        {"name": "Rosario", "startDate": "2026-09-11", "endDate": "2026-09-20"},
    ])
    assert "Longest event: 10 days (Rosario)" in facts


def test_aggregate_facts_gives_whole_month_formats():
    from draft import aggregate_facts

    facts = aggregate_facts([{"name": "A", "timeControl": "classical"}], {"rapid": 514, "classical": 123}, 640)
    assert "All 640 tracked events this month, by format: rapid 514, classical 123" in facts


def test_social_copy_never_contains_chess_com_domain():
    from social_text import delink

    assert delink("Chess.com's Titled Tuesday on chess.com") == "Chesscom's Titled Tuesday on chesscom"


def test_person_caption_only_for_people():
    from images import person_caption

    url = "https://commons.wikimedia.org/wiki/File%3A"
    assert person_caption(url + "Rinat_Jumabayev_3rd_Uzchess_cup.jpg", ["Christian Gloeckler", "Rinat Jumabayev"]) == "Rinat Jumabayev"
    assert person_caption(url + "2021-Matthias-Bluebaum.JPG", ["Matthias Blübaum"]) == "Matthias Blübaum"
    assert person_caption(url + "FIDE_text_on_white.svg", ["FIDE"]) is None
    assert person_caption(url + "Jack_visits_Mamaia_again_in_the_World_Youth_Chess_Championships_2022.jpg", ["World Youth"]) is None


def test_us_championship_preview_beats_product_review():
    from selection import is_promotional, score_item

    preview = {"sourceName": "ChessBase", "sourceTier": "tier2", "kind": "news",
               "title": "Fabiano Caruana targets fifth consecutive US title",
               "summary": "When Fabiano Caruana begins his title defence at the 2026 US Championship in Saint Louis..."}
    review = {"sourceName": "ChessBase", "title": "Review: Robert Ris' FritzTrainers on openings",
              "summary": "Scandinavian Defence repertoire"}
    assert is_promotional(review)
    assert score_item(preview)[1]["majorTournament"] > 0
    assert "nordic" not in score_item(review)[1]


def test_player_title_is_not_a_major_event():
    from selection import score_major_tournament

    assert score_major_tournament("Dubov, the former world rapid chess champion, accepts a bullet challenge") == 0
    assert score_major_tournament("Caruana begins his title defence at the US Championship") > 0


def test_background_links_always_offered_and_event_links_checked():
    from draft import background_link_targets, check_article_links

    urls = {t["url"] for t in background_link_targets()}
    assert "/articles/chess-titles/" in urls
    assert "/events/chess-olympiad/#how-it-works" in urls
    assert not any("weekly-recap" in u for u in urls)
    body = "[a GM norm](/articles/chess-titles/) and [the format](/events/made-up-event/#how-it-works)"
    assert check_article_links(body) == ["/events/made-up-event/"]


def test_short_surname_must_match_photo():
    from images import _title_matches_query

    assert not _title_matches_query("File:Wesley_moraes_ferreira_da_silva-1556197874.jpg", "Wesley So", True)
    assert _title_matches_query("File:Wesley_So_Tata_2023_-_63.jpg", "Wesley So", True)


def test_passing_olympiad_mention_is_not_a_major_event_story():
    from selection import score_item

    freestyle = {"sourceName": "Chess.com", "title": "Maghsoodloo Wins Star-Studded Freestyle Friday",
                 "summary": "GM Parham Maghsoodloo took a step closer to qualifying for the 2027 FIDE Freestyle "
                            "Chess World Championship by taking out the latest edition of Freestyle Friday. He "
                            "scored 9/11, losing only to one of Uzbekistan's Olympiad heroes."}
    report = {"sourceName": "ChessBase", "title": "US Championships: So and Liang remain perfect",
              "summary": "Two players remain perfect after the second round of the US Chess Championship, 2-0."}
    assert score_item(freestyle)[1]["majorTournament"] == 0
    assert score_item(report)[1]["majorTournament"] > 0


def test_earlier_round_report_dropped_when_later_round_in_batch():
    from selection import drop_superseded_rounds

    r1 = {"sourceName": "Chess.com", "title": "So Starts U.S. Championship With Win",
          "summary": "So won in the first round of the 2026 U.S. Chess Championship."}
    r2 = {"sourceName": "Chess.com", "title": "So, Liang Lead",
          "summary": "So and Liang won again in round two of the 2026 U.S. Chess Championship."}
    assert drop_superseded_rounds([r1, r2]) == [r2]


def test_round_report_picks_the_lead_game():
    from game_pgn import pick_game

    g1 = '[Event "x"]\n[White "Sevian, Samuel"]\n[Black "Liang, Awonder"]\n\n1. e4 e5 1-0'
    g2 = '[Event "x"]\n[White "So, Wesley"]\n[Black "Xiong, Jeffery"]\n\n1. d4 d5 1-0'
    body = "Liang beat Sevian in a King's Indian Attack. Later, So beat Xiong."
    assert pick_game([g2, g1], body) == g1


def test_social_copy_fits_on_x():
    from social_text import X_COPY_LIMIT, fit_for_x

    long = ("Two perfect records, one tiebreak. Viernheim and Baden-Baden both have 6 match points in the "
            "Bundesliga, but Viernheim's 17½ board points, four more than Baden-Baden's, put the defending "
            "champions on top. Bayern sit third on 5, and 18-year-old Matic Lavrencic is 3/3.")
    copy, ok = fit_for_x(long)
    assert ok and len(copy) <= X_COPY_LIMIT and copy.endswith(".")


def test_novelty_marker_does_not_shift_move_links():
    from game_links import link_moves
    from game_pgn import clean_game

    pgn = clean_game('[Event "x"]\n[White "A"]\n[Black "B"]\n\n1. e4 e5 2. Nf3 Nc6 N 3. Bb5 a6 1-0')
    body, unmatched = link_moves("After 3.Bb5 Black played 3...a6.", pgn)
    assert not unmatched and "(#ply-5)" in body and "(#ply-6)" in body


def test_follow_up_bonus_only_for_followed_events():
    from selection import score_follow_up

    words = {"fagernes"}
    assert score_follow_up({"title": "Fagernes: Jumabayev takes title"}, words) > 0
    assert score_follow_up({"title": "Fagernes: round 8 report"}, words) == 0
    assert score_follow_up({"title": "Yu Yangyi wins Shenzhen Masters"}, words) == 0


def test_same_event_round_reports_reach_the_merge_check():
    # 2026-10-20: a player-led Club Cup round 3 headline never got a merge check.
    erdogmus = {"title": "15-Year-Old Erdogmus Climbs To World No. 15",
                "summary": "GM Yagiz Kaan Erdogmus is now world number-15 after winning on his 2026 European Chess Club Cup debut."}
    chessbase = {"title": "European Club Cup: Favourites set for direct encounters",
                 "summary": "Eleven teams remain tied for first place after three rounds."}
    other = {"title": "Rookie Rachael Li Leads Women", "summary": "Round nine of the U.S. Chess Championship."}
    assert selection._same_major_event(erdogmus, chessbase)
    assert not selection._same_major_event(erdogmus, other)


def test_fan_side_event_notices_are_skipped():
    assert selection.is_promotional({"title": "Where chess meets its fans: Join side activities of the Salesforce FIDE World Championship Match", "sourceName": "FIDE"})
    assert selection.is_promotional({"title": "Meet the legends in Geneva", "sourceName": "FIDE",
                                     "summary": "Registration details at: https://tickets.fide.com/en/events"})
    assert not selection.is_promotional({"title": "So, Li Lead By Full Point Ahead Of Final Round", "sourceName": "Chess.com"})


def test_photo_cooldown_matches_front_page():
    import re as _re
    page = open("src/pages/index.astro").read()
    secondary = int(_re.search(r"rest\.slice\(0,\s*(\d+)\)", page).group(1))
    assert draft.FRONT_PAGE_SIZE == 1 + secondary
    assert draft.RECENT_IMAGE_COOLDOWN == draft.FRONT_PAGE_SIZE


def test_fact_check_gets_who_is_who_rule_and_title_holders():
    # 2026-10-22: "defending champion" (Caruana in the source) was given to So.
    assert "Who each description belongs to" in draft._CLAIM_VERIFICATION_PROMPT
    note = draft.title_holders_note()
    assert "U.S. Chess Championship: Wesley So won the 2026 edition" in note
    assert "World Chess Championship: Javokhir Sindarov won the 2026 edition" in note

    sent = {}

    class FakeClient:
        class messages:
            @staticmethod
            def create(**kwargs):
                sent.update(kwargs)
                raise RuntimeError("stop")

    parsed = {"title": "T", "socialCopy": "S", "metaDescription": "M", "bodyMarkdown": "B"}
    item = {"kind": "news", "title": "T", "sourceName": "Chess.com", "summary": "text"}
    draft.verify_claims(FakeClient(), parsed, item)
    assert "OUR RECORDS" in sent["messages"][0]["content"]


def test_opening_paragraph_names_the_event():
    # 2026-10-22: four U.S. Championship round reports never named the event
    # in their body, so the build-time event link had nothing to attach to.
    assert "Naming the event" in draft.NEWS_SYSTEM_PROMPT
    assert "Event name: if the piece is about a tournament" in draft._CLAIM_VERIFICATION_PROMPT


def test_published_final_results_match_event_pages():
    import glob, json as _json, re as _re
    import event_results
    for path in glob.glob("src/content/articles/*.md"):
        text = open(path).read()
        if 'reviewStatus: "published"' not in text:
            continue
        m = _re.search(r'^eventResult: \{ event: "(.*?)", year: (\d{4}), winners: (\[.*?\]) \}$', text, _re.MULTILINE)
        if not m:
            continue
        listed = event_results.page_winners(m.group(1))
        assert listed.get(int(m.group(2))) == _json.loads(m.group(3)), path


def test_event_result_updates_the_page(tmp_path, monkeypatch):
    import event_results
    page = tmp_path / "demo-open.md"
    page.write_text(
        '---\nname: "Demo Open"\nnextEdition:\n  label: "Demo Open 2026"\n  start: "2026-10-08"\n'
        '  end: "2026-10-23"\nwinners:\n  - { year: 2025, names: ["A B"] }\n'
        'reviewStatus: "published"\nupdatedDate: "2026-01-01"\n---\n'
    )
    monkeypatch.setattr(event_results, "EVENTS_DIR", tmp_path)
    result = event_results.parse("demo-open | 2026 | C D")
    assert result == {"event": "demo-open", "year": 2026, "winners": ["C D"]}
    assert "added" in event_results.apply(result, "2026-10-23")
    assert event_results.page_winners("demo-open") == {2026: ["C D"], 2025: ["A B"]}
    text = page.read_text()
    assert "nextEdition" not in text and 'updatedDate: "2026-10-23"' in text
    assert event_results.parse("unknown-event | 2026 | C D") is None
    assert event_results.parse("") is None


def test_event_result_on_a_page_without_winners_list(tmp_path, monkeypatch):
    # 2026-11-21: the Total Chess page had no winners list and an unquoted
    # nextEdition date; the winner was reported as added but nothing changed.
    import event_results
    page = tmp_path / "new-tour.md"
    page.write_text(
        '---\nname: "New Tour"\nnextEdition:\n  label: "Pilot"\n  start: 2026-11-10\n  end: 2026-11-20\n'
        'reviewStatus: "published"\nupdatedDate: "2026-01-01"\n---\n'
    )
    monkeypatch.setattr(event_results, "EVENTS_DIR", tmp_path)
    event_results.apply({"event": "new-tour", "year": 2026, "winners": ["C D"]}, "2026-11-21")
    assert event_results.page_winners("new-tour") == {2026: ["C D"]}
    assert "nextEdition" not in page.read_text()


def test_final_result_updates_the_winners_player_page(tmp_path, monkeypatch):
    import types as _types
    import event_results
    events, players = tmp_path / "events", tmp_path / "players"
    events.mkdir(); players.mkdir()
    (events / "demo-open.md").write_text('---\nname: "Demo Open"\nreviewStatus: "published"\n---\n')
    (players / "c-d.md").write_text(
        '---\nname: "C D"\naliases:\n  - "C D"\nhighlights:\n  - "Two-time Demo Open winner"\n'
        'reviewStatus: "published"\nupdatedDate: "2026-01-01"\n---\n\nC D has won the Demo Open twice.\n'
    )
    monkeypatch.setattr(event_results, "EVENTS_DIR", events)
    monkeypatch.setattr(event_results, "PLAYERS_DIR", players)
    reply = "@@HIGHLIGHTS@@\nThree-time Demo Open winner\n@@BODY@@\nC D has won the Demo Open three times."

    class FakeClient:
        class messages:
            @staticmethod
            def create(**kwargs):
                return _types.SimpleNamespace(content=[_types.SimpleNamespace(type="text", text=reply)])

    notes = event_results.update_player_pages(
        FakeClient(), "m", {"event": "demo-open", "year": 2026, "winners": ["C D", "No Page"]}, "T", "B", "2026-10-23"
    )
    assert len(notes) == 1 and "updated" in notes[0]
    text = (players / "c-d.md").read_text()
    assert '- "Three-time Demo Open winner"' in text and "three times" in text
    assert 'updatedDate: "2026-10-23"' in text and 'name: "C D"' in text


def test_paragraph_split_never_breaks_a_quote():
    assert draft._quotes_balanced('He said "Kudos to Sam. He had a tough tournament."')
    assert not draft._quotes_balanced('He said "Kudos to Sam. He had a tough tournament.')


def test_pipeline_commits_event_and_player_page_edits():
    # 2026-10-23: the event and player page updates were made on the runner
    # but never committed (git add covered only src/content/articles/).
    workflow = open(".github/workflows/pipeline.yml").read()
    assert "git add data/ src/content/\n" in workflow


def test_finnish_section_only_for_club_cup_headlines():
    import club_cup
    assert club_cup.is_club_cup({"title": "Leaders Caught As 3 Teams Tie For Top Before Euro Club Cup Final Round"})
    assert club_cup.is_club_cup({"title": "European Club Cup: Novy Bor and SuperChess remain perfect"})
    assert not club_cup.is_club_cup({"title": "Bodhana, 11, Breaks Judit Polgar's Record To Become Youngest Female IM",
                                     "summary": "securing her third norm at the European Club Cup in Budva"})


def test_milestone_without_subject_photo_uses_next_person(monkeypatch):
    # 2026-10-24: Bodhana's IM record got a generic board; Polgar was next.
    calls = []

    def fake_search(query, *args):
        calls.append(query)
        return {"url": "u", "sourceUrl": "s"} if "Polgar" in query else None

    monkeypatch.setattr(images, "search_image", fake_search)
    monkeypatch.setattr(images, "fallback_image", lambda *a, **k: {"src": "pool"})
    # Bodhana has a player page since 2026-11-18; this test is about the
    # case where the subject has no photo anywhere.
    monkeypatch.setattr(images, "player_page_photo", lambda *a, **k: None)
    item = {"kind": "news", "sourceName": "Chess.com", "title": "Bodhana, 11, Breaks Polgar's Record", "lens": "results", "summary": ""}
    got = images.pick_image_for_item(item, item["title"], ["Bodhana Sivanandan", "Judit Polgar"], set(), prefer_neutral=True)
    assert got == {"url": "u", "sourceUrl": "s"}
    assert any("Bodhana" in q for q in calls)


def test_old_top_hits_fall_back_to_newest_uploads(monkeypatch):
    # 2026-10-25: Nakamura's top Commons hits were all 2008-2016, dropped by
    # the recency rule, so the piece got a pool photo; newer ones exist.
    calls = []

    def fake_titles(query, limit=5, newest=False):
        calls.append(newest)
        return ["File:New.jpg"] if newest else ["File:Old.jpg"]

    def fake_fetch(titles, *a, **k):
        return {"sourceUrl": "new"} if titles == ["File:New.jpg"] else None

    monkeypatch.setattr(images, "_search_titles", fake_titles)
    monkeypatch.setattr(images, "_fetch_first_licensed_file", fake_fetch)
    assert images.search_image("Hikaru Nakamura") == {"sourceUrl": "new"}
    assert calls == [False, True]
    calls.clear()
    assert images.search_image("Hikaru Nakamura", historical=True) is None
    assert calls == [False]


def test_old_game_on_a_current_story_gets_a_caption():
    # 2026-10-26: the Clutch Chess preview showed a 2025 game unexplained.
    old = '[Event "Clutch Chess Champions Showdown 2025"]\n[Date "2025.10.27"]\n'
    assert draft.game_caption(old, "money-angle", 2026) == "From the Clutch Chess Champions Showdown 2025"
    assert draft.game_caption(old.replace(" 2025\"", "\""), "news", 2026) == "From the Clutch Chess Champions Showdown, 2025"
    assert draft.game_caption(old, "historical-parallel", 2026) is None
    assert draft.game_caption(old.replace("2025.", "2026."), "news", 2026) is None


def test_organisation_bylines_and_signup_pitches_are_skipped():
    # 2026-10-27: "by Kasparov Chess Foundation", a 2027 sign-up pitch.
    import article_text
    assert article_text.is_press_release_page('<span class="blog-author-line">by Kasparov Chess Foundation</span>')
    assert article_text.is_press_release_page('<span class="blog-author-line">by Press release</span>')
    assert not article_text.is_press_release_page('<span class="blog-author-line">by Johannes Fischer</span>')
    assert selection.is_promotional({"title": "KCF Academy: Third Season Highlights",
                                     "summary": "For more information and to join, visit kcfacademy.org"})


def test_club_prefix_is_not_an_organisation_logo():
    # 2026-10-27: "SK Weisse Dame Hamburg" searched for an "SK" logo.
    assert not images._is_organisation("SK Weisse Dame Hamburg")
    assert images._organisation_name("FIDE Council") == "FIDE"


def test_finnish_section_only_on_club_cup_results():
    # 2026-10-27: an amateur's post-event diary repeated the final's section.
    import club_cup
    assert not club_cup.is_club_cup({"title": "European Club Cup: Amateurs rub shoulders with the pros"})
    assert club_cup.is_club_cup({"title": "European Club Cup 2026: Round 3"})
    assert club_cup.is_club_cup({"title": "Bayegan Pendik and Monte-Carlo are 2026 European Club Cup champions"})


def test_reports_naming_the_same_event_reach_the_merge_check():
    # 2026-10-28: both Clutch Chess day-one reports were drafted.
    a = {"title": "Clutch Chess: Nakamura leads after lively first day of action",
         "summary": "Hikaru Nakamura took the early lead at the Clutch Chess: Champions Showdown tournament"}
    b = {"title": "Nakamura Leads After Wins Vs. Caruana & Praggnanandhaa",
         "summary": "GM Hikaru Nakamura leads by half a point after day one of Clutch Chess: Champions Showdown 2026."}
    assert selection._same_major_event(a, b)


def test_board_link_only_on_a_move_of_the_embedded_game():
    # 2026-10-28: 58...hxg5 (game 1) was linked to the embedded game 2.
    import game_links
    pgn = '[Event "x"]\n\n1. e4 e5 2. Nf3 Nc6 3. Bb5 a6 *'
    body = "First [2...d6](#game-embed) in another game, then 3...a6 here."
    assert game_links.fix_embed_link(body, pgn) == "First 2...d6 in another game, then [3...a6](#game-embed) here."


def test_editor_notes_are_stripped_from_the_body():
    # 2026-10-28: "The leads and format text are unchanged below, with one link added."
    body = "The leads and format text are unchanged below, with one link added.\n\nNakamura leads."
    assert draft.strip_editor_notes(body) == "Nakamura leads."


def test_quoted_moves_pick_the_game_among_a_pairs_games():
    # 2026-10-28: Clutch Chess pairs two players twice per round.
    import lichess_game
    game1 = '[Event "x"]\n\n1. e4 e5 2. Nf3 Nc6 *'
    game2 = '[Event "x"]\n\n1. d4 d5 2. c4 e6 *'
    body = "After 1.e4 e5 2.Nf3 the game was level."
    assert lichess_game._quoted_moves_in(game1, body) == 2
    assert lichess_game._quoted_moves_in(game2, body) == 0


def test_ongoing_event_gets_the_follow_up_bonus():
    # 2026-10-29: Clutch Chess day two scored 40 the day after day one ran.
    item = {"title": "Praggnanandhaa Jumps From Last To 1st With Hat Trick",
            "summary": "GM Praggnanandhaa Rameshbabu is at the top of Clutch Chess: Champions Showdown 2026 after day two."}
    assert selection.score_follow_up(item, recent_events={"clutch champions showdown"}) == selection.FOLLOW_UP_ONGOING_BONUS
    assert selection.score_follow_up(item, recent_events={"tata steel masters"}) == 0


def test_chessbase_shop_columns_are_promotional():
    # 2026-10-29: "Dragons of the Olympiad 2026 - The Monthly Dragon".
    assert selection.is_promotional({"title": "Dragons of the Olympiad 2026 - The Monthly Dragon", "sourceName": "ChessBase"})
    # 2026-11-12: a ChessBase Magazine issue review is a product review.
    assert selection.is_promotional({"title": "CBM 233: Aronian and Pragg shine", "sourceName": "ChessBase"})
    assert selection.is_promotional({"title": "Some column", "summary": "his three FritzTrainers in our ChessBase shop"})


def test_business_named_files_are_not_person_photos():
    # 2026-10-29: "Chris Ward Autos in Tangier Road - geograph.org.uk".
    assert images._BUSINESS_OR_STREET_RE.search("File:Chris Ward Autos in Tangier Road - geograph.org.uk - 859647.jpg")
    assert not images._BUSINESS_OR_STREET_RE.search("File:Rameshbabu Praggnanandhaa in 2023 (52638384854).jpg")


def test_lichess_lookup_gets_the_body_that_exists():
    # 2026-10-29: find_game_embed was passed body_markdown before it existed.
    import inspect
    source = inspect.getsource(draft)
    call = source[source.index("embed = find_game_embed("):][:300]
    assert "body_for_recheck" in call and "body_markdown" not in call


def test_event_headlines_with_a_colon_are_not_profiles():
    # 2026-10-29: "KazChess Masters: ..." got the +40 feature bonus.
    assert not selection.is_feature_story({"sourceName": "ChessBase", "title": "KazChess Masters: Mamedov and Makhnev set the pace in Almaty"})
    assert not selection.is_feature_story({"sourceName": "ChessBase", "title": "Clutch Chess: Nakamura leads after lively first day of action"})


def test_elite_field_outscores_a_regular_masters():
    # 2026-10-29: Clutch Chess (Caruana, Nakamura, Pragg, Sindarov) scored
    # below the KazChess Masters.
    item = {"title": "Praggnanandhaa Jumps From Last To 1st With Hat Trick",
            "summary": "Praggnanandhaa won twice against Hikaru Nakamura and once against Fabiano Caruana. Javokhir Sindarov is second."}
    assert selection.score_elite_field(item) == selection.ELITE_FIELD_BONUS[3]
    assert selection.score_elite_field({"title": "Mamedov and Makhnev lead in Almaty", "summary": "Dubov is half a point back."}) == 0


def test_player_page_photo_is_used_for_a_named_player():
    # 2026-10-29: KazChess got a generic photo though Dubov has a page photo.
    photo = images.player_page_photo("Daniil Dubov", set())
    assert photo and photo["src"].startswith("./_images/")
    assert images.player_page_photo("Daniil Dubov", {photo["sourceUrl"]}) is None


def test_pair_lookup_prefers_the_last_decisive_game(monkeypatch):
    # 2026-10-30: the Clutch final's King's Indian win (game 17) lost to the
    # game-18 draw between the same pair.
    import lichess_game

    pgn = (
        '[White "Nakamura, Hikaru"]\n[Black "Sindarov, Javokhir"]\n[Result "0-1"]\n[GameURL "u/win"]\n\n1. d4 Nf6 0-1\n\n\n'
        '[White "Sindarov, Javokhir"]\n[Black "Nakamura, Hikaru"]\n[Result "1/2-1/2"]\n[GameURL "u/draw"]\n\n1. e4 e5 1/2-1/2'
    )

    class R:
        text = pgn
        def raise_for_status(self):
            pass

    monkeypatch.setattr(lichess_game.requests, "get", lambda *a, **k: R())
    monkeypatch.setattr(lichess_game, "_article_body", "")
    assert lichess_game.find_game_in_round("r", "Hikaru Nakamura", "Javokhir Sindarov") == "u/win"


def test_mini_match_over_two_rounds_prefers_the_decisive_game(monkeypatch):
    # 2026-11-14: "Carlsen lost to Haik Martirosyan" (round 5) got the round 6
    # draw, which held the article's one quoted move (8.g4), and round 5 was
    # never looked at once round 6 matched.
    import lichess_game

    loss = '[White "Martirosyan, Haik M."]\n[Black "Carlsen, Magnus"]\n[Result "1-0"]\n[GameURL "u/r5"]\n\n1. d4 Nf6 1-0'
    draw = ('[White "Carlsen, Magnus"]\n[Black "Martirosyan, Haik M."]\n[Result "1/2-1/2"]\n[GameURL "u/r6"]\n\n'
            '1. e4 c6 2. d4 d5 3. Nc3 dxe4 4. Nxe4 Nd7 5. Nf3 Ngf6 6. Nxf6+ Nxf6 7. c3 Bf5 8. g4 1/2-1/2')
    texts = {"r6": draw, "r5": loss}

    class R:
        def __init__(self, url):
            self.text = texts[url.rsplit("/", 1)[1].split(".")[0]]
        def raise_for_status(self):
            pass

    monkeypatch.setattr(lichess_game.requests, "get", lambda url, *a, **k: R(url))
    monkeypatch.setattr(lichess_game, "_article_body", "Carlsen tried 8.g4!? in the second game.")
    rounds = [{"id": "r6"}, {"id": "r5"}]
    assert lichess_game.find_game_near_round(rounds, 0, "Magnus Carlsen", "Haik Martirosyan") == "u/r5"


def test_round_fetch_retries_after_a_rate_limit(monkeypatch):
    # 2026-11-15: a 429 on round 7 hid Giri's win over Mishra; only the
    # round 8 draw was seen.
    import lichess_game

    win = '[White "Giri, Anish"]\n[Black "Mishra, Abhimanyu"]\n[Result "1-0"]\n[GameURL "u/r7"]\n\n1. e4 e5 1-0'
    calls = []

    class R:
        def __init__(self, code):
            self.status_code, self.text = code, win
        def raise_for_status(self):
            if self.status_code >= 400:
                raise lichess_game.requests.HTTPError("429")

    def fake_get(url, *a, **k):
        calls.append(url)
        return R(429 if len(calls) == 1 else 200)

    monkeypatch.setattr(lichess_game.requests, "get", fake_get)
    monkeypatch.setattr(lichess_game.time, "sleep", lambda s: None)
    monkeypatch.setattr(lichess_game, "_article_body", "")
    assert lichess_game.find_game_in_round("r7", "Anish Giri", "Abhimanyu Mishra") == "u/r7"
    assert len(calls) == 2


def test_single_game_needs_its_players_named():
    # 2026-10-31: the only game read (the page's first file) was used though
    # the article never names Papapostolou.
    import game_pgn
    game = '[White "Papapostolou, Christos"]\n[Black "Myagmarsuren, Lhamsuren"]\n\n1. e4 c5 0-1'
    assert game_pgn.pick_game([game], "Fischer beat Myagmarsuren at Sousse.") is None
    fischer = game.replace("Papapostolou, Christos", "Fischer, Robert James")
    assert game_pgn.pick_game([game, fischer], "Fischer beat Myagmarsuren at Sousse.") == fischer
    pragg = '[White "Praggnanandhaa R"]\n[Black "Sindarov, Javokhir"]\n\n1. e4 0-1'
    assert game_pgn.pick_game([pragg], "Sindarov beat Praggnanandhaa.") == pragg


def test_chess960_games_keep_their_start_position():
    # 2026-10-31: the cleaner dropped a Freestyle Friday game's FEN, and the
    # board couldn't replay "O-O". The start position now stays with the game.
    import game_pgn
    g960 = ('[White "Movahed, Sina"]\n[Black "Yakubboev, Nodirbek"]\n[Variant "Chess960"]\n[SetUp "1"]\n'
            '[FEN "brqnnkrb/pppppppp/8/8/8/8/PPPPPPPP/BRQNNKRB w GBgb - 0 1"]\n\n1. d4 b5 1-0')
    cleaned = game_pgn.clean_game(g960)
    assert '[Variant "Chess960"]' in cleaned and '[FEN "brqnnkrb/' in cleaned


def test_headline_names_the_person_in_the_photo():
    # 2026-10-31: runner-up Yakubboev's photo under "Movahed Wins Freestyle
    # Friday After Starting 1.5/3".
    class Block:
        type = "text"
        def __init__(self, text):
            self.text = text

    class Client:
        def __init__(self, reply, check="YES"):
            self.messages = self
            self.replies = reply if isinstance(reply, list) else [reply]
            self.checks = check if isinstance(check, list) else [check]
            self.prompts = []
        def create(self, **kwargs):
            if kwargs.get("system") == draft._RETITLE_CHECK_PROMPT:
                text = self.checks.pop(0) if len(self.checks) > 1 else self.checks[0]
            else:
                self.prompts.append(kwargs["messages"][0]["content"])
                text = self.replies.pop(0) if len(self.replies) > 1 else self.replies[0]
            return type("R", (), {"content": [Block(text)]})()

    old = "Movahed Wins Freestyle Friday After Starting 1.5/3"
    new = "Movahed Beats Leader Yakubboev to Win Freestyle Friday"
    assert draft.match_title_to_photo(Client(new), old, "body", "Nodirbek Yakubboev") == new
    # Already named, or a reply that doesn't name him: the headline stays.
    assert draft.match_title_to_photo(Client(new), new, "body", "Nodirbek Yakubboev") == new
    assert draft.match_title_to_photo(Client("Movahed Wins Again"), old, "body", "Nodirbek Yakubboev") == old
    # 2026-11-16: a rewrite the body doesn't support is retried with the
    # checker's reason; naming the photographed person is a hard rule, so
    # when no attempt passes the last one is still used and reported.
    bad = "Yakubboev Wins Freestyle Friday on Tiebreak"
    client = Client([bad, new], check=["NO: he won outright", "YES"])
    assert draft.match_title_to_photo(client, old, "body", "Nodirbek Yakubboev") == new
    assert "he won outright" in client.prompts[1]
    draft.RETITLE_NOTES.clear()
    assert draft.match_title_to_photo(Client(bad, check="NO: he won outright"), old, "body", "Nodirbek Yakubboev") == bad
    assert draft.RETITLE_NOTES and "he won outright" in draft.RETITLE_NOTES[0][1]
    draft.RETITLE_NOTES.clear()


def test_photo_cooldown_leaves_room_for_this_runs_drafts(monkeypatch):
    # 2026-11-01: a photo on a piece four new drafts would push off the
    # front page still blocked Dubov's player-page photo.
    monkeypatch.setattr(draft, "_session_used_urls", set())
    monkeypatch.setattr(draft, "_batch_size", 0)
    full = draft.used_image_source_urls()
    monkeypatch.setattr(draft, "_batch_size", 4)
    shorter = draft.used_image_source_urls()
    assert shorter <= full and len(shorter) < len(full)


def test_titles_never_use_semicolons():
    assert draft.no_semicolons("So and Liang Lead Open at 2/2; Bottom Seeds Top the Women") == \
        "So and Liang Lead Open at 2/2, Bottom Seeds Top the Women"
    import glob
    for path in glob.glob("src/content/articles/*.md"):
        title = next(line for line in open(path) if line.startswith("title:"))
        assert ";" not in title, path


def test_sentence_counter_handles_moves_and_abbreviations():
    from draft import count_sentences

    assert count_sentences("White's 17.f5? was a mistake. After 17...Nb4! 18.Rg1? Wei won.") == 2
    assert count_sentences("She played 37.Qxf2 rather than the engine's 37.Qg1. Sargsyan then erred.") == 2
    assert count_sentences("The U.S. Championship resumes at 1 p.m. ET. Dr. Seven agreed.") == 2


def test_published_articles_respect_paragraph_limits():
    """Every article published from 2026-10-19 on (when the 350-character /
    3-sentence limits came in) -- this also covers hand edits made during
    review, which never pass through draft.py's own check."""
    import re
    from pathlib import Path

    from draft import check_paragraph_lengths

    articles = Path(__file__).resolve().parent.parent / "src" / "content" / "articles"
    problems = []
    for path in articles.glob("*.md"):
        text = path.read_text(encoding="utf-8")
        date = re.search(r'^publishDate:\s*"(\d{4}-\d{2}-\d{2})"', text, re.MULTILINE)
        if 'reviewStatus: "published"' not in text or not date or date.group(1) < "2026-10-19":
            continue
        offenders = check_paragraph_lengths(text.split("---", 2)[2])
        if offenders:
            problems.append(f"{path.stem}: {offenders}")
    assert not problems, "\n".join(problems)


def test_rating_list_story_gets_score_bonus():
    total, breakdown = selection.score_item(news("Sindarov Leads On November FIDE Rating List"))
    assert breakdown["ratingList"] == selection.RATING_LIST_BONUS
    _, other = selection.score_item(news("Carlsen and Abdusattorov prepare for Total Chess"))
    assert other["ratingList"] == 0


# --- 2026-11-02: Chess.com body cut at a table; illegal written lines ---


def test_chesscom_text_reads_past_nested_divs():
    from article_text import extract_chesscom_text

    page = (
        '<div class="post-view-content"><p>Firouzja won on 170.</p>'
        '<div class="table-content-responsive"><table><tr><td>1</td><td>Firouzja</td></tr></table></div>'
        '<div class="chess-viewer"><script>x()</script></div>'
        "<p>Carlsen also played, from Spain.</p></div><div><p>Footer</p></div>"
    )
    text = extract_chesscom_text(page)
    assert "Carlsen also played" in text and "1 | Firouzja" in text
    assert "Footer" not in text and "x()" not in text


def test_written_line_is_linked_only_if_every_move_is_the_games():
    import game_links

    pgn = '[Event "?"]\n\n1. e4 e5 2. Nf3 Nc6 3. Bb5 *'
    body, unmatched = game_links.link_moves("Caro-Kann: 1.e4 c6 2.d4 d5. Here 1.e4 e5 2.Nf3 came.", pgn)
    assert "Caro-Kann: 1.e4 c6 2.d4" in body and "[2.Nf3](#ply-3)" in body
    assert unmatched == ["1.e4", "2.d4"]


def test_illegal_written_lines_are_reported():
    from game_links import illegal_lines

    assert illegal_lines("Panov: 1.e4 c6 2.d4 d5 3.cxd5 cxd5 4.c4.") == ["1.e4 c6 2.d4 d5 3.cxd5"]
    assert illegal_lines("Panov: 1.e4 c6 2.d4 d5 3.exd5 cxd5 4.c4, and 1.d4 Nf6.") == []


def test_arena_game_picked_by_quoted_moves():
    from game_pgn import pick_game

    first = '[White "Alireza Firouzja"]\n[Black "Hikaru Nakamura"]\n[Result "0-1"]\n\n1. e4 e5 2. Nc3 Nc6 0-1'
    decider = '[White "Hikaru Nakamura"]\n[Black "Alireza Firouzja"]\n[Result "0-1"]\n\n1. e4 c6 2. Nc3 d6 0-1'
    body = "Firouzja beat Nakamura with the Caro-Kann, answering with 2...d6."
    assert pick_game([first, decider], body) == decider



def test_bot_promotions_are_skipped():
    assert selection.is_promotional(news("Challenge the Grand Chess Auto Bots"))
    assert selection.is_promotional(news("Meet Our New Halloween Bots"))



def test_lichess_name_tokens_drop_region_tags():
    import lichess_game
    assert "tong" in lichess_game._tag_tokens("Xiao, Tong(QD)")


def test_knockout_board_takes_last_decisive_game():
    from game_pgn import pick_game
    g = lambda w, b, r: f'[White "{w}"]\n[Black "{b}"]\n[Result "{r}"]\n\n1. e4 e5 {r}'
    games = [g("Xiao, Tong", "Ding, Liren", "1/2-1/2"), g("Ding, Liren", "Xiao, Tong", "1/2-1/2"), g("Xiao, Tong", "Ding, Liren", "1-0")]
    assert pick_game(games, "Ding Liren lost to Xiao Tong in blitz.")[-30:].endswith("1-0")


def test_retitle_keeps_headline_lead_name():
    assert draft._headline_lead_name("Besou, 15, Beats Peter Acs", "Hussain Besou beat Acs.") == "Besou"
    assert draft._headline_lead_name("Five Players Start 3/3", "Five players lead.") == ""


def test_event_page_bonus_for_events_with_a_page():
    assert selection.score_event_page("Bavarian Championship: 15-year-old Besou joins the leaders") == selection.EVENT_PAGE_BONUS
    assert selection.score_event_page("Rilton Cup: Xu Xiangyu wins") == selection.EVENT_PAGE_BONUS
    assert selection.score_event_page("Firouzja wins Titled Tuesday") == 0


def test_anniversary_features_get_the_smaller_bonus():
    assert selection.is_anniversary_story(news("Eugenio Torre: Asia's first grandmaster turns 75"))
    assert selection.is_anniversary_story(news("Vasily Panov", "Born on 1 November 1906, Vasily Panov was..."))
    assert not selection.is_anniversary_story(news("Hou Yifan opens up about her return"))


def test_place_named_after_a_person_is_not_their_photo():
    url = "https://commons.wikimedia.org/wiki/File%3A2024-07-20_Entrance_to_Nona_Gaprindashvili_Chess_Palace.jpg"
    assert images.person_caption(url, ["Nona Gaprindashvili"]) is None
    assert images.person_caption("https://commons.wikimedia.org/wiki/File%3APeter_Leko_2025.jpg", ["Peter Leko"]) == "Peter Leko"


def test_photo_year_takes_the_earlier_of_date_and_file_name():
    assert images.photo_year({"photoDate": "2019-04-01", "sourceUrl": "https://x/File%3APia_Cramling_2016.jpg"}) == "2016"
    assert images.photo_year({"photoDate": "0000-00-00", "sourceUrl": "https://x/File%3ACramling.jpg"}) == ""


def test_logo_word_alone_does_not_match_unrelated_logo():
    # 2026-11-07: "Facebook f logo (2019).svg" was picked for a Bavarian
    # Championship piece on the word "logo" alone.
    import images
    assert not images._title_matches_query(
        "File:Facebook f logo (2019).svg", "Bavarian Chess Championship logo", False
    )
    assert images._title_matches_query("File:FIDE text on white.svg", "FIDE logo", False)


def test_event_scoring_weekly_online_vs_live_events():
    # 2026-11-07 (user's call): Freestyle Friday (115) topped the batch and
    # an Esports World Cup 2027 announcement (91) beat a live Bavarian
    # Championship round (70).
    import selection as s
    assert s.is_weekly_online("Yakubboev Continues Freestyle Friday Championship Push")
    assert not s._mentions_major_event("chess returns to esports world cup in 2027")
    assert s._mentions_major_event("the fide world cup final")
    weekly, _ = s.score_item({"title": "Yakubboev Wins Freestyle Friday", "summary": "GM Nodirbek Yakubboev won Freestyle Friday.", "sourceTier": "major"})
    bavarian, b = s.score_item({"title": "Bavarian Championship: Gopal emerges as sole leader", "summary": "Gopal leads after round six.", "sourceTier": "major"})
    assert b["liveEvent"] == s.LIVE_EVENT_BONUS
    assert bavarian > weekly


def test_repeated_headline_phrase():
    import draft
    body = "Gopal leads. Twelve players are half a point back, among them Piorun."
    assert draft.repeated_headline_phrase(
        "Gopal Leads, Piorun Among 12 Half a Point Back", body, ["Gaprindashvili Half a Point Back in the Women 65+"]
    ) == "Half a Point Back"
    assert draft.repeated_headline_phrase(
        "Gopal Leads, Piorun Among 12 Half a Point Behind", body, ["Gaprindashvili Half a Point Back in the Women 65+"]
    ) is None


def test_quality_floor_and_headline_window():
    import draft
    import selection
    assert selection.MIN_PUBLISH_SCORE == 15  # 50 before 2026-11-20 rescaling
    assert draft.RECENT_HEADLINE_DAYS == 14


def test_social_copy_phrase_check_ignores_scores():
    import draft
    body = "Begmuratov won on 7.5/9. Twelve players are half a point back."
    assert draft.repeated_headline_phrase("Begmuratov won on 7.5/9 without a loss.", body, ["Svane scored 6/9 without a loss."]) is None
    assert draft.repeated_headline_phrase(
        "Twelve players sit half a point back.", body, ["Gaprindashvili is half a point back in the 65+."]
    ) == "half a point back"


def test_social_queue_withdraws_removed_and_refreshes_pending():
    # 2026-11-07: a removed article was still posted, and a pending post
    # used its old copy.
    import social_post as sp
    queue = [
        {"slug": "gone", "title": "Gone", "socialCopy": "x", "publishDate": "2026-11-07", "selectionScore": 91,
         "postedFacebookAt": None, "postedThreadsAt": None},
        {"slug": "kept", "title": "Old", "socialCopy": "half a point back", "publishDate": "2026-11-07",
         "selectionScore": 70, "postedFacebookAt": None, "postedThreadsAt": None},
    ]
    articles = [{"slug": "kept", "title": "New", "socialCopy": "half a point behind", "publishDate": "2026-11-07",
                 "selectionScore": 125}]
    out = sp.refresh_pending(queue, articles)
    assert out[0]["withdrawn"] is True
    assert out[1]["socialCopy"] == "half a point behind" and out[1]["selectionScore"] == 125


def test_press_release_credit_line_in_story():
    import article_text
    assert article_text.is_press_release_page('<div class="full-story"><p style="text-align: right;"><em>Press release by FIDE</em></p>')
    assert not article_text.is_press_release_page("<p>FIDE issued a press release on Monday.</p>")


def test_headline_game_number():
    import game_pgn
    assert game_pgn.headline_game_number("Bullet Grandpa Wins Game 28 and Spoils Dubov's 100-0 Sweep") == 28
    assert game_pgn.headline_game_number("Carlsen Wins the Final") is None


def test_strip_russia_labels():
    import draft
    assert draft.strip_russia_labels("Russia's Valeria Kleymenova won. Veronika Iudina of Russia was third.") == "Valeria Kleymenova won. Veronika Iudina was third."
    assert draft.strip_russia_labels("GM Evgeny Vorobiov (Russia) scored 8") == "GM Evgeny Vorobiov scored 8"
    assert draft.strip_russia_labels("He left Russia in 2022.") == "He left Russia in 2022."


def test_craft_object_not_a_person_photo_and_rating_list_needs_lead():
    import re
    import images
    import selection
    title = "Mikhail Botvinnik - Mikhail Tal - World Championship 23th Moscovo (6), 1960-03-26 - wood handicraft chess board.JPG"
    assert images._BUSINESS_OR_STREET_RE.search(re.sub(r"[_\W\d]+", " ", title))
    assert not selection.is_rating_list_story({"title": "Gukesh Heads to Geneva", "summary": "x " * 200 + "26th on the FIDE rating list"})
    assert selection.is_rating_list_story({"title": "FIDE Ratings - November 2026", "summary": ""})


def test_social_platforms_have_separate_queues():
    import social_post as sp
    q = [
        {"slug": "a", "selectionScore": 133, "publishDate": "2026-11-09", "postedFacebookAt": None, "postedThreadsAt": "x"},
        {"slug": "b", "selectionScore": 90, "publishDate": "2026-11-09", "postedFacebookAt": None, "postedThreadsAt": None},
    ]
    assert [e["slug"] for e in sp._next_for(q, "postedThreadsAt")] == ["b"]
    assert [e["slug"] for e in sp._next_for(q, "postedFacebookAt")] == ["a"]


def test_future_edition_is_a_preview():
    import selection
    total, b = selection.score_item({"title": "Abdusattorov, Sindarov Top Tata Steel Chess 2027 Field", "summary": "Defending champion Abdusattorov tops the field for Tata Steel Chess 2027.", "sourceTier": "major"})
    assert b["majorTournament"] == selection.MAJOR_EVENT_PREVIEW_BONUS
    assert b["liveEvent"] == 0


def test_chesscom_own_deal_is_promotion():
    import re
    import selection
    pats = [re.compile(p, re.I) for p in selection.PROMO_TITLE_PATTERNS]
    assert any(p.search("Hikaru Nakamura Renews With Chess.com") for p in pats)
    assert not any(p.search("Nakamura Wins Bullet Brawl On Chess.com") for p in pats)


def test_same_round_reports_merge_without_the_model():
    # 2026-11-15: Chess.com's "day 5" and FIDE's "Day 4" of the Total Chess
    # pilot (the same rounds) were both drafted after the model said
    # "different stories".
    a = {"title": "Firouzja, Caruana, Giri, MVL Lead Before Final Day", "publishedAt": "2026-11-14T21:56:00+00:00",
         "summary": "GM Magnus Carlsen can no longer win the Total Chess World Championship Tour Pilot 2026. Day six starts on Sunday."}
    b = {"title": "Giri takes Group C lead as So wins twice on Day 4 in Budapest", "publishedAt": "2026-11-14T22:15:03+00:00",
         "summary": "Three players share the Group D lead. " + "x " * 40 + "The Total Chess World Championship Tour Pilot continues."}
    assert selection._same_round_reports(a, b)
    # The next day's report of the same event is a different story.
    later = dict(b, publishedAt="2026-11-15T22:15:03+00:00")
    assert not selection._same_round_reports(a, later)
    # No dates: left to the model check.
    assert not selection._same_round_reports(a, dict(b, publishedAt=None))


def test_board_link_sentence_must_match_the_game():
    # 2026-11-14/15: "Carlsen lost to Haik Martirosyan" and "Giri beat
    # Mishra" both linked to the drawn return game.
    from game_links import check_embed_sentence
    loss = '[White "Martirosyan, Haik M."]\n[Black "Carlsen, Magnus"]\n[Result "1-0"]\n\n1. e4 1-0'
    draw = '[White "Carlsen, Magnus"]\n[Black "Martirosyan, Haik M."]\n[Result "1/2-1/2"]\n\n1. e4 1/2-1/2'
    text = "He was rattled. [Carlsen lost to Haik Martirosyan](#game-embed) of Armenia. Then more."
    assert check_embed_sentence(text, loss) == (text, None)
    body, note = check_embed_sentence(text, draw)
    assert note and "(#game-embed)" not in body and "Carlsen lost to Haik Martirosyan" in body
    drew = "Carlsen [drew with Martirosyan](#game-embed) in the return."
    assert check_embed_sentence(drew, draw)[1] is None
    assert check_embed_sentence(drew, loss)[1]


def test_time_words_must_fit_the_publication_date():
    from datetime import date
    pub = date(2026, 11, 15)  # a Sunday
    assert draft.check_time_words("The final round is today, Sunday, November 15. It resumes Friday, 4 December.", pub) == []
    notes = draft.check_time_words("Rounds five and six come on Friday, November 12, and today, Saturday.", pub)
    assert any("is a Thursday" in n for n in notes)
    assert any("today is Sunday" in n for n in notes)


def test_promotion_check_drops_promos_and_keeps_news():
    class Msg:
        def __init__(self, t): self.content = [type("B", (), {"type": "text", "text": t})()]
    class C:
        class messages:
            @staticmethod
            def create(**k):
                return Msg("PROMO" if "CBM" in k["messages"][0]["content"] else "NEWS")
    items = [{"sourceName": "ChessBase", "title": "CBM 233 review"}, {"sourceName": "FIDE", "title": "Round 5 report"}]
    assert [i["title"] for i in selection.drop_promotions(C, items, 3)] == ["Round 5 report"]
    assert selection.drop_promotions(None, items, 3) == items


def test_board_is_swapped_to_the_game_the_sentence_describes(monkeypatch):
    # 2026-11-15 (user's call): fix the board, don't just flag it. "Giri beat
    # Mishra" linked to the round 8 draw; the round 7 win is swapped in.
    import json
    import board_fix

    draw = '[White "Mishra, Abhimanyu"]\n[Black "Giri, Anish"]\n[Result "1/2-1/2"]\n[GameURL "https://lichess.org/broadcast/t/round-8/R8/g8"]\n\n1. e4 1/2-1/2'
    win = '[White "Giri, Anish"]\n[Black "Mishra, Abhimanyu"]\n[Result "1-0"]\n[GameURL "https://lichess.org/broadcast/t/round-7/R7/g7"]\n\n1. e4 1-0'
    pages = {
        "https://lichess.org/api/broadcast/-/-/R8": json.dumps({"tour": {"id": "T"}}),
        "https://lichess.org/api/broadcast/T": json.dumps({"rounds": [{"id": "R7"}, {"id": "R8"}, {"id": "R9"}]}),
        "https://lichess.org/api/broadcast/round/R7.pgn": win,
        "https://lichess.org/api/broadcast/round/R8.pgn": draw,
        "https://lichess.org/api/broadcast/round/R9.pgn": "",
    }

    class R:
        def __init__(self, text): self.text = text
        def json(self): return json.loads(self.text)

    monkeypatch.setattr(board_fix, "_get", lambda url, accept=None: R(pages[url]))
    body = "Anish Giri [beat Abhimanyu Mishra](#game-embed) in the day's Game of the Day."
    url, pgn = board_fix.matching_pair_game("https://lichess.org/embed/broadcast/t/round-8/R8/g8", draw, body)
    assert url == "https://lichess.org/embed/broadcast/t/round-7/R7/g7" and '"1-0"' in pgn


def test_publication_time_is_stamped_only_when_plausible(tmp_path, monkeypatch):
    # 2026-11-15: publishedAt gives feeds a real time instead of midnight UTC;
    # a git time far from publishDate is a bulk edit's, not the publication's.
    import stamp_publish_times as sp
    from datetime import datetime, timezone

    def article(date):
        p = tmp_path / f"a-{date}.md"
        p.write_text(f'---\ntitle: "x"\npublishDate: "{date}"\nreviewStatus: "published"\n---\n\nBody\n')
        return p

    now = datetime(2026, 11, 15, 9, 30, tzinfo=timezone.utc)
    monkeypatch.setattr(sp, "git_publish_time", lambda path: None)
    fresh = article("2026-11-15")
    assert sp.stamp(fresh, now, dry_run=False) == "2026-11-15T09:30:00Z"
    assert 'publishedAt: "2026-11-15T09:30:00Z"' in fresh.read_text()
    assert sp.stamp(fresh, now, dry_run=False) is None  # idempotent
    old = article("2026-10-01")
    assert sp.stamp(old, now, dry_run=False) is None  # no believable time: left alone
    assert "publishedAt" not in old.read_text()
    monkeypatch.setattr(sp, "git_publish_time", lambda path: datetime(2026, 10, 1, 7, 55, tzinfo=timezone.utc))
    assert sp.stamp(old, now, dry_run=False) == "2026-10-01T07:55:00Z"


def test_player_page_crop_uses_uncropped_original_on_articles():
    # 2026-11-16: Vachier-Lagrave's "(cropped)" page photo zoomed into eyes
    # and nose in the article hero; the uncropped original is in our store.
    import images
    photo = images.player_page_photo("Maxime Vachier-Lagrave", set())
    assert photo and "cropped" not in photo["src"].lower() and "cropped" not in photo["sourceUrl"].lower()


def test_fide_lists_juniors_and_names():
    # 2026-11-18: junior and girls lists filter the standard list by birth
    # year (20 or younger in the list's year); FIDE status tags are dropped.
    import fide_ratings as f
    assert f.display_name("Xiao, Tong(QD)", "CHN") == "Xiao Tong"
    cur = [
        {"fideId": "1", "name": "A", "sex": "M", "birthYear": 2006, "rating": 2700, "federation": "X", "title": "GM", "games": 0},
        {"fideId": "2", "name": "B", "sex": "F", "birthYear": 2008, "rating": 2500, "federation": "X", "title": "IM", "games": 0},
        {"fideId": "3", "name": "C", "sex": "M", "birthYear": 2005, "rating": 2800, "federation": "X", "title": "GM", "games": 0},
    ]
    t = f.build_table("NOV26", cur, cur)
    assert [p["name"] for p in t["juniors"]] == ["A", "B"]
    assert [p["name"] for p in t["girls"]] == ["B"]
    assert t["juniorCutoff"] == 2006
    t = f.build_table("NOV26", cur, cur, {"rapid": (cur, cur)})
    assert [p["name"] for p in t["rapidGirls"]] == ["B"] and len(t["rapid"]) == 3


def test_name_inside_a_longer_name_is_someone_else():
    # 2026-11-19: "Maria_Jose_Martinez_Sanchez" (tennis) matched GM Jose Martinez.
    assert not images._title_matches_query("File:Neal_Skupski_&_Maria_Jose_Martinez_Sanchez_(50010024671).jpg", "Jose Martinez", True)
    assert images._title_matches_query("File:Jose_Martinez_2023.jpg", "Jose Martinez", True)
    assert images._title_matches_query("File:Tata_Steel_Magnus_Carlsen_Round_3.jpg", "Magnus Carlsen", True)
    assert images._title_matches_query("File:Erwin_l_Ami_&_Peter_Leko_2025.jpg", "Peter Leko", True)


def test_ran_out_of_time_sentence_checked_against_the_board():
    # 2026-11-19: "Caruana ran out of time after Firouzja's 44th move" linked
    # to the fast classical game Caruana won.
    from game_links import check_embed_sentence
    body = "[Caruana ran out of time after Firouzja's 44th move](#game-embed)."
    pgn = '[White "Caruana, Fabiano"]\n[Black "Firouzja, Alireza"]\n[Result "1-0"]'
    assert check_embed_sentence(body, pgn)[1]


def test_chesscom_player_game_for_events_without_a_broadcast(monkeypatch):
    # 2026-11-19: the Chess Club Showdown piece had no board; the event was
    # played only on Chess.com.
    import game_pgn

    def game(white, black, wres, bres, end, slug, moves="1. e4 e5 2. Nf3 Nc6 3. Bb5 a6 4. Ba4 Nf6 5. O-O Be7 1-0"):
        return {"white": {"username": white, "result": wres}, "black": {"username": black, "result": bres},
                "end_time": end, "tournament": f"https://api.chess.com/pub/tournament/{slug}",
                "pgn": f'[Event "Live Chess"]\n[Site "Chess.com"]\n[White "{white}"]\n[Black "{black}"]\n[Result "1-0"]\n\n{moves}'}

    games = [
        game("Jospem", "a", "win", "resigned", 1795017751, "chess-club-showdown-31194542"),
        game("b", "Jospem", "win", "resigned", 1795024475, "chess-club-showdown-31194542"),
        game("Jospem", "c", "win", "resigned", 1795020000, "titled-tuesday-blitz-1"),
    ]

    class R:
        ok = True
        def json(self):
            return {"games": games}

    monkeypatch.setattr(game_pgn.requests, "get", lambda *a, **k: R())
    monkeypatch.setattr(game_pgn, "_real_name", lambda u: {"Jospem": "Jose Martinez"}.get(u, u))
    from datetime import date
    pgn, caption = game_pgn.chesscom_player_game("9z Wins Chess Club Showdown", ["Jose Martinez"], date(2026, 11, 19))
    assert caption == "Chess Club Showdown: Jose Martinez - a, 1-0"  # his win, not the later loss
    assert game_pgn.chesscom_player_game("Unrelated story", ["Jose Martinez"], date(2026, 11, 19)) is None
    # The final, filed under no tournament, right after the arena; the body
    # gives its length.
    final = game("Jospem", "d", "win", "resigned", 1795025849, "", moves=" ".join(f"{i}. a3 a6" for i in range(1, 23)) + " 1-0")
    final["tournament"] = ""
    games.append(final)
    _, caption = game_pgn.chesscom_player_game("Chess Club Showdown", ["Jose Martinez"], date(2026, 11, 19),
                                                body="He won his first game in 22 moves.")
    assert caption == "Chess Club Showdown: Jose Martinez - d, 1-0"


def test_board_round_type_must_match_the_linked_sentence():
    # 2026-11-20: "The fast classic ... was the Game of the Day" linked to the rapid game.
    from game_links import check_embed_sentence
    body = "The fast classic, worth eight points, was the [Game of the Day](#game-embed)."
    pgn = '[White "Giri, Anish"]\n[Black "Firouzja, Alireza"]\n[Result "1-0"]'
    assert check_embed_sentence(body, pgn, "https://lichess.org/embed/broadcast/t/game-6-rapid/6x8Y9PvG/q9cI1jAo")[1]
    assert check_embed_sentence(body, pgn, "https://lichess.org/embed/broadcast/t/game-7-fast-classic/glKGdlBO/xU7HNTir")[1] is None


def test_keywords_count_once_whole_words_in_the_opening():
    # 2026-12-08 (user's call): the world-title keywords are gone (they hit
    # 66 of 92 candidates); keywords are whole words in the opening only.
    import selection
    assert "world championship" not in selection.KEYWORD_WEIGHTS
    assert selection.score_keywords("hosting a world championship") == 0
    assert selection.score_keywords("Nakamura recorded a recap") == 0
    assert selection.score_keywords("A new record") == selection.KEYWORD_WEIGHTS["record"]
    assert selection.score_keywords("x" * 900 + " scandal") == 0


def test_generic_world_title_story_falls_below_floor():
    # 2026-12-08: the Freestyle Worlds postponement scored 15 on
    # "world championship" alone and was published.
    import selection as S
    item = {"title": "Freestyle Chess targets November/December 2027 for Open and Women's World Championships",
            "summary": "The 2027 FIDE Freestyle Chess World Championships will not take place in February. "
                       "The decision was taken in coordination with FIDE.", "sourceName": "FIDE"}
    assert S.score_item(item)[0] < S.MIN_PUBLISH_SCORE


def test_top_player_feat_and_young_player_signals():
    import selection as S
    bullet = {"title": "Nakamura Skips More Than 30 Minutes Of Bullet Brawl, Still Wins",
              "summary": "GM Hikaru Nakamura achieved one of the most astonishing feats in Bullet Brawl history, "
                         "winning by a record 15-point margin ahead of 195 titled players.", "sourceName": "Chess.com"}
    assert S.score_item(bullet)[0] >= S.MIN_PUBLISH_SCORE
    bodhana = {"title": "Rachel Reeves champions girls' chess",
               "summary": "x" * 640 + " support the 11-year-old chess prodigy Bodhana Sivanandan.", "sourceName": "ChessBase"}
    assert S.score_item(bodhana)[1].get("youngOrRecord") == S.YOUNG_OR_RECORD_BONUS
    assert S.TITLE_NORM_RE.search("Yip Scores 3rd GM Norm In Challengers")


def test_dash_profile_headline_is_feature_and_media_teaser_gets_no_elite_bonus():
    # 2026-11-21 (user's call): the Sindarov profile scored 30 against a
    # docuseries teaser's 50.
    import selection as S
    prof = {"sourceName": "ChessBase", "title": "Javokhir Sindarov – the next World Champion?",
            "summary": "Sindarov faces Gukesh in Geneva."}
    assert S.is_feature_story(prof)
    doc = {"sourceName": "Chess.com", "title": "Docuseries Featuring Gukesh, Other Top Indian GMs Begins November 22",
           "summary": "Gukesh, Praggnanandhaa and Arjun Erigaisi feature in the series."}
    assert S.score_item(doc)[1]["eliteField"] == 0
    assert S.score_item(prof)[0] > S.score_item(doc)[0]


def test_headline_verdict_read_from_last_line():
    # 2026-11-22: reasoning first, then a bare "YES", was reported as failed.
    import draft
    assert draft._parse_headline_verdict("Maghsoodloo beat Eljanov (body: yes).\n\nYES")[0]
    assert draft._parse_headline_verdict("YES")[0]
    assert not draft._parse_headline_verdict("NO: the body says he drew.")[0]
    assert not draft._parse_headline_verdict("NO: unsupported.\nYES")[0]


def test_tweets_placed_after_the_paragraph_about_them():
    # 2026-11-22 (user's call): tweets go after the paragraph discussing
    # them, not in a block at the end; a paragraph that only names the
    # author (a pairing) is not enough.
    import json, subprocess
    script = """
import { tweetParagraphIndex } from './scripts/inline-tweets-core.mjs';
const paras = [
  'The final-round pairings are Assaubayeva against Vachier-Lagrave and Niemann against So.',
  'Wesley So criticized the 45+30 time control on social media, writing it feels like blitz.',
];
const so = { author: 'Wesley So', handle: 'GMWSO', text: 'To call 45+30 games classical is ridiculous, it feels like blitz.' };
const mvl = { author: 'MVL', handle: 'Vachier_Lagrave', text: 'Correction: that a crybaby decided to make his own headlines.' };
const anchored = { ...mvl, after: 'final-round pairings' };
console.log(JSON.stringify([tweetParagraphIndex(paras, so), tweetParagraphIndex(paras, mvl), tweetParagraphIndex(paras, anchored)]));
"""
    out = subprocess.run(["node", "--input-type=module", "-e", script], capture_output=True, text=True, check=True)
    assert json.loads(out.stdout) == [1, -1, 0]


def test_x_watch_finds_reposted_original_and_inserts_sentence():
    # 2026-11-22 (user's call): the chief arbiter's letter, reposted by a
    # followed relay account, must come out quotable; a relay's own
    # paraphrase is a lead only. The added sentence goes in as its own
    # paragraph, with the post anchored to it.
    import x_watch
    x_watch.load_accounts = lambda: [{"handle": "davidllada", "kind": "relay"}, {"handle": "WesleySo_", "kind": "person"}]
    now = 1795300000
    results = [
        {"id": "1", "text": "Dear Mr Turlov and Mr Anand, as Chief Arbiter I defend the ten arbiters.",
         "author": {"screen_name": "SorokinaChess", "name": "Anastasia Sorokina"}, "created_timestamp": now},
        {"id": "2", "text": "REPORT: Wesley So backed Chief Arbiter Sorokina against FIDE today.",
         "author": {"screen_name": "davidllada", "name": "David Llada"}, "created_timestamp": now},
    ]
    posts = x_watch.normalize(results, {"handle": "davidllada", "kind": "relay"})
    by_id = {p["id"]: p for p in posts}
    assert by_id["1"]["quotable"] and by_id["1"]["via"] == "davidllada"
    assert not by_id["2"]["quotable"]
    body = "FIDE accused the arbiters of Total Chess.\n\nAnastasia Sorokina was the chief arbiter.\n\nThe end."
    cands = x_watch.candidates_for("FIDE Takes On Carlsen", body, posts)
    assert cands[0]["id"] == "1"
    new_body, embeds = x_watch.apply_adds(
        body, [{"id": "1", "sentence": "Sorokina answered on X that the arbiters followed the rules.", "after_paragraph": 2}], posts
    )
    paras = new_body.strip().split("\n\n")
    assert paras[2].startswith("Sorokina answered on X") and len(paras) == 4
    assert embeds[0]["handle"] == "SorokinaChess" and embeds[0]["after"].startswith("Sorokina answered")


def test_x_watch_top_names():
    # 2026-11-22 (user's call): a top name's considered opinion may be added
    # even when they are not a party; "top" is decided in code.
    import x_watch
    tops = x_watch.top_names()
    assert x_watch.is_top_name({"name": "Gukesh D", "handle": "DGukesh"}, tops)
    assert x_watch.is_top_name({"name": "Viswanathan Anand", "handle": "vishy64theking"}, tops)
    assert not x_watch.is_top_name({"name": "Wadim Rosenstein", "handle": "WadimRosenstein"}, tops)
    assert not x_watch.is_top_name({"name": "Anastasia Sorokina", "handle": "SorokinaChess"}, tops)


def test_recap_repairs_a_mangled_slug_only_when_unambiguous():
    # 2026-11-22: the recap linked "...-pressure-well" for "...-pressure-of-the-title".
    import weekly_recap
    entries = [{"slug": "gukesh-admits-he-hasn-t-handled-the-pressure-of-the-title"},
               {"slug": "carlsen-forfeits-two-rapid-games"}, {"slug": "carlsen-forfeits-two-blitz-games"}]
    body = "[a](/articles/gukesh-admits-he-hasn-t-handled-the-pressure-well/) [b](/articles/carlsen-forfeits-two-games/)"
    fixed, notes = weekly_recap.repair_recap_links(body, entries)
    assert "/articles/gukesh-admits-he-hasn-t-handled-the-pressure-of-the-title/" in fixed
    assert "/articles/carlsen-forfeits-two-games/" in fixed  # two candidates: left for the review
    assert len(notes) == 1


def test_board_check_catches_game_number_and_unplayed_games():
    # 2026-11-23: "In game two's time scramble she walked into a pin" linked
    # to game 3; Carlsen's fast-classic win linked to his forfeited game.
    from game_links import check_embed_sentence, is_unplayed
    played = '[White "Muzychuk, Anna"]\n[Black "Lagno, Kateryna"]\n[Result "0-1"]\n\n1. e4 e5 2. Nf3 Nc6 3. Bb5 a6 0-1'
    body = "In game two's time scramble Lagno [walked into a pin](#game-embed) and lost."
    url3 = "https://lichess.org/embed/broadcast/wr-final-blitz/finals-game-3/lk0Ka0Bn/cy2tj6Oz"
    url2 = "https://lichess.org/embed/broadcast/wr-final-blitz/finals-game-2/ff2YiGIS/tNt6R94w"
    assert check_embed_sentence(body, played, url3)[1] and "game 2" in check_embed_sentence(body, played, url3)[1]
    assert check_embed_sentence(body, played, url2)[1] is None
    forfeit = '[White "Artemiev, Vladislav"]\n[Black "Carlsen, Magnus"]\n[Result "1-0"]\n[Termination "Unplayed"]\n\n1. d4 { [%clk 0:03:02] } 1-0'
    assert is_unplayed(forfeit) and not is_unplayed(played)
    assert "unplayed" in check_embed_sentence("Carlsen [won the fast classic](#game-embed).", forfeit, "")[1]


def test_titled_players_obituary_scores_a_slot():
    import selection
    item = {"title": "Igor Novikov (1962-2026)", "source": "ChessBase",
            "summary": "Ukrainian-born grandmaster Igor Novikov died last Sunday while travelling in Thailand. "
                       "He won silver at the 1996 Olympiad with Ukraine."}
    score, breakdown = selection.score_item(item)
    assert breakdown.get("obituary") == selection.OBITUARY_BONUS
    assert score >= selection.MIN_PUBLISH_SCORE
    plain = {"title": "Remembering a great club evening", "source": "ChessBase", "summary": "A grandmaster visited."}
    assert not selection.score_item(plain)[1].get("obituary")


def test_chesscom_goes_through_the_fetch_proxy_only_when_configured(monkeypatch):
    import fetch_proxy
    calls = []
    monkeypatch.setattr(fetch_proxy.requests, "get", lambda url, **kw: calls.append((url, kw)) or "ok")
    monkeypatch.delenv("FETCH_PROXY_URL", raising=False)
    monkeypatch.delenv("FETCH_PROXY_KEY", raising=False)
    fetch_proxy.get("https://www.chess.com/rss/news", headers={"User-Agent": "ua"})
    assert calls[-1][0] == "https://www.chess.com/rss/news"
    monkeypatch.setenv("FETCH_PROXY_URL", "https://proxy.example")
    monkeypatch.setenv("FETCH_PROXY_KEY", "k")
    fetch_proxy.get("https://www.chess.com/rss/news", headers={"User-Agent": "ua"})
    url, kw = calls[-1]
    assert url == "https://proxy.example" and kw["params"] == {"url": "https://www.chess.com/rss/news"}
    assert kw["headers"]["X-Proxy-Key"] == "k" and kw["headers"]["X-Upstream-User-Agent"] == "ua"
    fetch_proxy.get("https://en.chessbase.com/feed", headers={"User-Agent": "ua"})
    assert calls[-1][0] == "https://en.chessbase.com/feed"


def test_same_game_merge_reads_merged_sources_and_spelled_numbers():
    # 2026-12-11: King's "final game" analysis was drafted beside FIDE's
    # title report, whose merged ChessBase source said "game thirteen".
    import selection
    fide = {"title": "Javokhir Sindarov is the new World Champion", "sourceName": "FIDE",
            "summary": "Javokhir Sindarov has been crowned the 19th World Champion at the Salesforce FIDE World Championship Match 2026 after the penultimate game.",
            "additionalSources": [{"title": "Javokhir Sindarov becomes the 19th undisputed world chess champion!", "sourceName": "ChessBase",
                                   "summary": "Javokhir Sindarov became the 19th undisputed world chess champion after holding a 69-move draw against Gukesh Dommaraju in game thirteen of their match."}]}
    king = {"title": "Daniel King analyses the final game of the 2026 World Championship in Geneva", "sourceName": "ChessBase",
            "summary": "The thirteenth game of the World Championship match between defending champion Gukesh Dommaraju and challenger Javokhir Sindarov started off with a Sicilian Alapin."}
    assert 13 in selection._story_game_numbers(fide)
    assert selection._same_game_number(king, fide)


def test_fetch_proxy_url_without_scheme_gets_https(monkeypatch):
    import fetch_proxy
    monkeypatch.setenv("FETCH_PROXY_URL", "fetch-proxy.example.workers.dev")
    monkeypatch.setenv("FETCH_PROXY_KEY", "k")
    assert fetch_proxy._proxy() == ("https://fetch-proxy.example.workers.dev", "k")


def test_national_championship_result_scores_a_slow_day_slot():
    import selection
    item = {"title": "Indian National Championship 2026: Abhijeet Gupta and Rakshitta Ravi win titles", "source": "FIDE",
            "summary": "GM Abhijeet Gupta and WGM Rakshitta Ravi are the newly crowned Indian chess champions. "
                       "The 63rd Indian National Championship and the 52nd Indian National Women's Championship ran almost concurrently."}
    score, b = selection.score_item(item)
    assert b.get("nationalTitle") == selection.NATIONAL_TITLE_BONUS and score >= selection.MIN_PUBLISH_SCORE
    junior = {"title": "National Junior Championship: Kumar wins title", "source": "FIDE", "summary": "The national junior championship ended."}
    assert not selection.score_item(junior)[1].get("nationalTitle")


def test_cross_day_check_reads_first_json_object_only():
    import coverage
    text = '{"already_covered": [{"candidate": 2, "reason": "x"}]}\n\n{"note": "extra"}'
    assert list(coverage._parse_covered(text, 3)) == [1]


def test_only_round_reports_get_later_rounds():
    # 2026-12-12: an interview naming Game 6 was rewritten as a Games 7-13 report.
    assert "people" not in draft.ROUND_REPORT_LENSES and "results" in draft.ROUND_REPORT_LENSES


def test_linked_x_status_found():
    import tweets
    html = '<p>He <a href="https://x.com/Chesser_22/status/2133087238758031388">posted the statement on X</a>.</p>'
    assert tweets.find_linked_tweets(html) == [("Chesser_22", "2133087238758031388")]


def test_every_game_file_has_moves():
    # 2026-12-19: a hand edit truncated a published article's PGN to 0
    # bytes and the page silently lost its board (the viewer renders
    # nothing on an unreadable game).
    import re
    from pathlib import Path
    root = Path(__file__).resolve().parent.parent / "src" / "content" / "articles"
    bad = []
    for md in root.glob("*.md"):
        m = re.search(r'^gamePgn:\s*"([^"]+)"', md.read_text(), re.M)
        if not m:
            continue
        pgn = root / "_games" / m.group(1)
        if not pgn.exists() or not re.search(r"\b1\.\s*\S", pgn.read_text()):
            bad.append(md.stem)
    assert not bad, bad


def test_misfiled_continental_listing_skipped():
    import ingest
    t = {"name": "European Women's Rapid & Blitz Chess Championship", "countryCode": "EC"}
    assert ingest.is_misfiled_event(t, "SA")
    assert not ingest.is_misfiled_event(t, "EU")


def test_daily_puzzles_are_legal_and_daily():
    """data/puzzles.json (user's call, 2026-12-21): one puzzle per date,
    no gaps or repeats, every move legal, and the solver's last move
    ends the line."""
    import json
    from datetime import date, timedelta
    from pathlib import Path

    import chess

    puzzles = json.loads((Path(__file__).resolve().parent.parent / "data" / "puzzles.json").read_text())["puzzles"]
    assert len(puzzles) >= 365
    assert len({p["id"] for p in puzzles}) == len(puzzles)
    first = date.fromisoformat(puzzles[0]["date"])
    for i, p in enumerate(puzzles):
        assert p["date"] == (first + timedelta(days=i)).isoformat()
        assert len(p["moves"]) % 2 == 0
        board = chess.Board(p["fen"])
        for uci in p["moves"]:
            move = chess.Move.from_uci(uci)
            assert move in board.legal_moves, (p["id"], uci)
            board.push(move)


def test_cut_off_draft_fails_instead_of_shipping():
    """2026-12-22: Sonnet 5.6 used up the 4096-token limit and two articles
    went into the PR cut off mid-story; the reply still parsed."""
    from types import SimpleNamespace

    import pytest

    import draft

    text = "@@TITLE@@\nA title\n@@BODY_MARKDOWN@@\nHalf a story"
    reply = SimpleNamespace(stop_reason="max_tokens", content=[SimpleNamespace(type="text", text=text)])
    client = SimpleNamespace(messages=SimpleNamespace(create=lambda **kw: reply))
    item = {"kind": "news", "title": "X", "summary": "Y", "sourceName": "Z", "sourceUrl": "https://example.com/a"}
    with pytest.raises(RuntimeError, match="cut off"):
        draft.draft_one(client, item)
    assert draft.DRAFT_MAX_TOKENS >= 16000


def test_pr_report_never_mentions_github_users():
    """2026-12-22: X handles in the PR report notified GitHub users of that name."""
    text = "ADDED @anishgiri: said so (@CNN) -- https://youtube.com/@chess `@done`"
    assert draft.no_github_mentions(text) == (
        "ADDED `@anishgiri`: said so (`@CNN`) -- https://youtube.com/@chess `@done`"
    )


def test_place_file_with_scattered_name_words_is_not_the_player():
    """2026-12-23: a Lima park photo ("... Granda en 29 de julio") ran as Julio Granda."""
    park = "Alameda_Chabuca_Granda_en_29_de_julio.jpg"
    url = "https://commons.wikimedia.org/wiki/File:"
    assert not images._title_matches_query("File:" + park, "Julio Granda", True)
    assert not images._title_matches_query("File:Granda_en_29_de_julio.jpg", "Julio Granda", True)
    assert images.person_caption(url + "Granda_en_29_de_julio.jpg", ["Julio Granda"]) is None
    assert images.person_caption(url + "Julio_Granda_Zuniga_2014.jpg", ["Julio Granda"]) == "Julio Granda"
    assert images._title_matches_query("File:Dommaraju_Gukesh_Tata.jpg", "Gukesh Dommaraju", True)


def test_decimal_age_is_not_a_prodigy():
    """2026-12-24: "just 3.5 years old" read as a 5-year-old's record (+50)."""
    title = "15th India National Schools Chess Championship breaks participation record"
    assert not selection.is_prodigy_story(news(title, "The youngest participant, Krishna Gang, was just 3.5 years old."))
    assert selection.is_prodigy_story(news("Oro wins title", "Oro, 13 years old, won."))


def test_search_waits_once_when_lichess_rate_limits(monkeypatch):
    """2026-12-24: every search query got a 429, so no broadcast was found."""
    import lichess_game
    from datetime import datetime, timezone
    calls, naps = [], []

    class Reply:
        def __init__(self, code):
            self.status_code = code

        def raise_for_status(self):
            if self.status_code != 200:
                raise lichess_game.requests.HTTPError("429")

        def json(self):
            return {"currentPageResults": [{"tour": {"id": "x", "name": "North American Junior 2026", "slug": "north-american-junior-2026"}}]}

    def get(url, **kwargs):
        calls.append(url)
        return Reply(429 if len(calls) == 1 else 200)

    monkeypatch.setattr(lichess_game.requests, "get", get)
    monkeypatch.setattr(lichess_game.time, "sleep", naps.append)
    monkeypatch.setattr(lichess_game, "_tour_matches_date", lambda tour, around: True)
    tours = lichess_game._search_tours("North American Junior 2026", datetime.now(timezone.utc))
    assert [t["id"] for t in tours] == ["x"] and len(naps) == 1


def test_earning_the_grandmaster_title_gets_the_title_bonus():
    """2026-12-24: "Tani Adewumi Earns Grandmaster Title" missed the +15."""
    assert selection.TITLE_NORM_RE.search("16-Year-Old Tani Adewumi Earns Grandmaster Title, America's 3rd Black GM")
    assert not selection.TITLE_NORM_RE.search("Grandmaster title revoked")


def test_slug_keeps_accented_letters_as_plain_ones():
    # 2026-12-25: "Türkiye Hosts ..." became "t-rkiye-hosts-...".
    import draft

    assert draft.slugify("Türkiye Hosts Erdoğmuş, Łódź and Işık") == "turkiye-hosts-erdogmus-lodz-and-isik"


def test_edged_never_appears_on_the_site():
    # User's rule, 2026-12-26.
    import wording

    assert wording.no_edged("Carlsen Edges Nakamura on Tiebreaks") == "Carlsen Narrowly Beats Nakamura on Tiebreaks"
    assert wording.no_edged("Caruana edged out Nakamura") == "Caruana narrowly beat Nakamura"
    assert wording.no_edged("he was edged out by Keymer") == "he was narrowly beaten by Keymer"
    assert wording.no_edged("grinding out small edges over volume") == "grinding out small edges over volume"
    assert wording.no_edged("Humpy edged up slightly") == "Humpy moved up slightly"
    assert wording.no_edged("a 30-minute clock edge in Game 1") == "a 30-minute clock edge in Game 1"
    assert wording.no_edged("[he won](/articles/carlsen-edges-nakamura/)") == "[he won](/articles/carlsen-edges-nakamura/)"
    from pathlib import Path
    content = Path(__file__).resolve().parent.parent / "src" / "content"
    bad = [p.name for p in content.rglob("*.md") if wording.clean_article(p.read_text()) != p.read_text()]
    assert not bad


def test_mars_is_replaced_by_a_plain_word():
    # User's rule, 2026-12-31. test_edged_never_appears checks every page.
    import wording

    assert wording.no_edged("Draw Claim Mars Bodhana's Final") == "Draw Claim Spoils Bodhana's Final"
    assert wording.no_edged("a final marred by a dispute") == "a final spoiled by a dispute"
    for ok in ("Dr Mehmet Mars Seven", "from Rosario to Mar del Plata", "mehmet.mars.seven@kcl.ac.uk"):
        assert wording.no_edged(ok) == ok


def test_undated_photo_from_commons_first_years_counts_as_old():
    # 2026-12-27: a 2000s photo of Humpy Koneru led a current story.
    assert images.player_page_photo("Humpy Koneru", set()) is None
    assert images.player_page_photo("Humpy Koneru", set(), historical=True)


def test_other_sections_of_a_found_broadcast_are_used_when_search_fails(monkeypatch):
    # 2026-12-27: the women's World Rapid search only got 429s.
    from datetime import datetime, timezone

    import lichess_game

    class Reply:
        def __init__(self, code, data=None):
            self.status_code, self.data = code, data

        def raise_for_status(self):
            if self.status_code != 200:
                raise lichess_game.requests.HTTPError("429")

        def json(self):
            return self.data

    group = {"id": "g", "name": "FIDE World Rapid & Blitz Championships 2026", "tours": [{"id": "o", "name": "Rapid | Open"}, {"id": "w", "name": "Rapid | Women"}]}
    monkeypatch.setattr(lichess_game.requests, "get", lambda url, **k: Reply(429) if "search" in url else Reply(200, {"group": group}))
    monkeypatch.setattr(lichess_game.time, "sleep", lambda s: None)
    monkeypatch.setattr(lichess_game, "_FOUND_TOURS", {"o": {"id": "o", "slug": "fide-world-rapid-blitz-championships-2026-rapid-open"}})
    now = datetime.now(timezone.utc)
    assert "w" in [t["id"] for t in lichess_game._search_tours("Women's World Rapid Championship 2026", now)]
    assert lichess_game._search_tours("London Chess Classic 2026", now) == []


def test_open_section_ranks_above_the_womens_section():
    # 2026-12-27: both World Rapid day-one reports scored 90.
    womens = {"title": "Women's World Rapid: Tan, Dzagnidze, Song and Mkrtchyan lead", "summary": "Four players share the lead after the first day of the Women's World Rapid Championship.", "selectionScore": 90, "sourceUrl": ""}
    opened = {"title": "Sarana Leads On Perfect 5/5, 4-Way Tie In Women", "summary": "Sarana leads the 2026 FIDE World Rapid Championship.", "selectionScore": 90, "sourceUrl": ""}
    ranked = selection.rank_open_section_first([dict(womens), dict(opened)])
    assert [i["title"] for i in ranked] == [opened["title"], womens["title"]]
    assert ranked[0]["selectionScore"] == 90 and ranked[1]["selectionScore"] == 85
    # At the quality floor the open report moves up; the women's stays in.
    low = selection.rank_open_section_first([dict(womens, selectionScore=15), dict(opened, selectionScore=15)])
    assert [i["selectionScore"] for i in low] == [20, 15]
    # A women's event with no open report in the batch keeps its score.
    alone = selection.rank_open_section_first([dict(womens), {"title": "Nakamura wins Titled Tuesday", "summary": "", "selectionScore": 15, "sourceUrl": ""}])
    assert alone[0]["selectionScore"] == 90


def test_search_title_is_kept_only_when_it_fits():
    # 2026-12-27: search titles name the event; without a usable one the
    # page falls back to the headline.
    import draft

    assert draft.clean_search_title(' "World Rapid 2026, Day 1: Sarana Leads on 5/5" ') == "World Rapid 2026, Day 1: Sarana Leads on 5/5"
    assert draft.clean_search_title("x" * 66) == "" and draft.clean_search_title(None) == ""
    assert "@@SEARCH_TITLE@@" in draft._CLAIM_VERIFICATION_PROMPT
    parsed = draft.parse_response("@@LENS@@\nresults\n@@TITLE@@\nT\n@@SEARCH_TITLE@@\nWorld Cup 2027 Final\n@@BODY_MARKDOWN@@\nBody")
    assert parsed["searchTitle"] == "World Cup 2027 Final"


def test_calendar_rows_link_to_real_event_pages():
    import json
    from pathlib import Path

    root = Path(__file__).resolve().parent.parent
    data = json.loads((root / "data" / "chess-calendar.json").read_text(encoding="utf-8"))
    for row in data["events"] + data["undated"]:
        assert "event" not in row or (root / "src/content/events" / f"{row['event']}.md").exists(), row
    for row in data["events"]:
        assert row["start"] <= row["end"], row


def test_queued_guides_publish_in_order_without_dead_links(tmp_path):
    """guides-queue/ (2026-12-27): publishing day by day never links to a
    guide that isn't out yet, and every guide fits the paragraph limits."""
    import shutil
    from pathlib import Path

    from draft import check_paragraph_lengths
    from publish_guide import publish_due

    root = Path(__file__).resolve().parent.parent
    queue, articles = tmp_path / "queue", tmp_path / "articles"
    shutil.copytree(root / "src" / "content" / "articles", articles, ignore=shutil.ignore_patterns("_images", "_games"))
    queue.mkdir()
    for f in (root / "guides-queue").glob("*.md"):
        shutil.copy(f, queue)
        assert not check_paragraph_lengths(f.read_text(encoding="utf-8").split("---", 2)[2]), f.name
    for day in sorted(f.name[:10] for f in queue.glob("*.md")):
        assert len(publish_due(day, queue, articles)) == 1
    assert not list(queue.glob("*.md"))


def test_event_watch_finds_live_events_and_their_results_page(tmp_path):
    """2026-12-27: the Rilton Cup was being played and in none of our feeds."""
    from datetime import date

    import event_watch as ew

    page = """---
name: "Test Open"
aliases:
  - "The Test"
nextEdition:
  label: "2027"
  start: "2027-01-02"
  end: "2027-01-05"
  sourceUrl: "https://chesstournamentcalendar.com/tournament/test-open-2027-1475608/"
---

Body.
"""
    (tmp_path / "test-open.md").write_text(page, encoding="utf-8")
    assert ew.live_events(date(2027, 1, 1), tmp_path) == []
    live = ew.live_events(date(2027, 1, 7), tmp_path)
    assert live[0]["tnr"] == "1475608" and live[0]["tour"] is None
    assert ew.live_events(date(2027, 1, 8), tmp_path) == []
    # A Lichess address wins over the name search, which finds namesakes.
    assert ew.lichess_tour_id({"resultsUrl": "https://lichess.org/broadcast/german-bundesliga/jJzJv14g"}) == "jJzJv14g"
    rows = ew.table_rows("<tr><td>Date</td><td>x</td></tr><tr><td>Bo.</td><td>a</td><td>b</td><td>c</td><td>d</td></tr>"
                         "<tr><td>1</td><td>GM</td><td>Xu</td><td>1 - 0</td><td>Aarav</td></tr>")
    assert rows[1] == ["1", "GM", "Xu", "1 - 0", "Aarav"]


def test_recap_prefers_a_photo_no_recent_recap_has(monkeypatch):
    """2026-12-28: /recaps/ is a photo grid, and two pairs repeated."""
    import weekly_recap as wr

    used = {"src": "a", "credit": "", "sourceUrl": "File:Javokhir_Sindarov_a.jpg", "inRecap": True}
    also = {**used, "inRecap": False}
    free = {"src": "b", "credit": "", "sourceUrl": "File:Javokhir_Sindarov_b.jpg", "inRecap": False}
    monkeypatch.setattr(wr, "_real_photo_dates", lambda urls: {used["sourceUrl"]: "2026-09-01", free["sourceUrl"]: "2024-01-01"})
    monkeypatch.setattr(wr, "all_published_images", lambda: [used, also, free])
    assert wr.pick_recap_image("Javokhir Sindarov")["src"] == "b"
    monkeypatch.setattr(wr, "all_published_images", lambda: [used, also])
    assert wr.pick_recap_image("Javokhir Sindarov")["src"] == "a"
    from datetime import datetime, timedelta, timezone

    day = lambda n: (datetime.now(timezone.utc) - timedelta(days=n)).strftime('publishDate: "%Y-%m-%d"')
    assert wr._recent(day(14)) and not wr._recent(day(70))


def test_every_published_photo_was_checked_for_a_face():
    """2026-12-28: Khagan Ahmad's chin was cut off. The crops read
    data/photo-faces.json; for a photo added by hand, run
    scripts/photo_faces.py (needs opencv-python-headless)."""
    import json
    import re
    from pathlib import Path

    root = Path(__file__).resolve().parent.parent
    faces = json.loads((root / "data" / "photo-faces.json").read_text())
    missing = set()
    for f in (root / "src/content/articles").glob("*.md"):
        text = f.read_text()
        photo = re.search(r'^  src: "\./_images/([^"]+\.webp)"', text, re.M)
        if photo and 'reviewStatus: "published"' in text and photo[1] not in faces:
            missing.add(photo[1])
    assert not missing


def test_every_event_page_is_on_the_calendar():
    """User's rule, 2026-12-28: five featured events were missing."""
    import json
    import re
    from pathlib import Path

    root = Path(__file__).resolve().parent.parent
    data = json.loads((root / "data" / "chess-calendar.json").read_text(encoding="utf-8"))
    listed = {r.get("event") for r in data["events"] + data["undated"]}
    listed |= {slug for slug, year in data["laterThisCycle"].items() if year > data["year"]}
    missing = []
    for page in (root / "src/content/events").glob("*.md"):
        text = page.read_text(encoding="utf-8")
        start = re.search(r'^  start: "?(\d{4})', text, re.M)
        if 'reviewStatus: "published"' in text and page.stem not in listed and not (start and int(start[1]) == data["year"]):
            missing.append(page.stem)
    assert not missing


def test_event_dates_lists_what_to_look_up(tmp_path):
    """User's call, 2026-12-28: calendar dates are filled in once announced."""
    from datetime import date

    from event_dates import to_check

    head = 'name: "{}"\nreviewStatus: "published"\n'
    (tmp_path / "over.md").write_text("---\n" + head.format("Over") + 'nextEdition:\n  start: "2027-01-02"\n  end: "2027-01-05"\n  checked: "2026-12-01"\n---\n\nText')
    (tmp_path / "far.md").write_text("---\n" + head.format("Far") + 'nextEdition:\n  start: "2027-09-02"\n  end: "2027-09-05"\n  checked: "2026-12-01"\n---\n\nText')
    calendar = {"year": 2027, "undated": [{"name": "Cup", "when": "Autumn", "place": "Rome"}],
                "events": [{"start": "2027-10-05", "end": "2027-10-21", "name": "Champs", "place": "Saint Louis (tentative dates)"}]}
    names = [n for n, _ in to_check(date(2027, 2, 1), tmp_path, calendar)]
    assert names == ["Cup", "Champs", "Over"]


def test_titled_tuesday_takes_no_points_from_a_passing_major_event():
    import selection
    score, parts = selection.score_item({
        "sourceName": "Chess.com", "title": "Firouzja Final Titled Tuesday Victor Of 2026",
        "summary": "Most of the world's top players spent December 29 at the FIDE World Blitz Championships, but the "
                   "final Titled Tuesday was also on the menu. GM Alireza Firouzja scored 10/11 to win outright."})
    assert parts["majorTournament"] == 0 and score < selection.MIN_PUBLISH_SCORE


def test_a_teaching_series_is_a_column_not_a_live_event():
    import selection
    score, parts = selection.score_item({
        "sourceName": "ChessBase", "title": "Chess rules in practice: Learning from common mistakes \u2013 Part 1",
        "summary": "When breaches of the rules occur during the World Chess Championship match between Javokhir "
                   "Sindarov and Gukesh Dommaraju, they are perhaps worth a closer look."})
    assert parts["liveEvent"] == parts["eventPage"] == parts["followUp"] == 0
    assert score == selection.FEATURE_BONUS


def test_lichess_search_stops_for_the_run_when_still_refused(monkeypatch):
    import lichess_game
    from datetime import datetime, timezone
    calls = []
    refused = type("R", (), {"status_code": 429})()
    monkeypatch.setattr(lichess_game.requests, "get", lambda *a, **k: calls.append(1) or refused)
    monkeypatch.setattr(lichess_game.time, "sleep", lambda s: None)
    monkeypatch.setattr(lichess_game, "_sibling_tours", lambda *a: [])
    monkeypatch.setattr(lichess_game, "_search_blocked", False)
    now = datetime.now(timezone.utc)
    assert lichess_game._search_tours("Rilton Cup 2026", now) == []
    assert lichess_game._search_tours("Gashimov Memorial 2026", now) == []
    assert len(calls) == 2


def test_festival_banner_stays_out_of_the_short_answer_box():
    # 2026-12-31: a guide's third paragraph was inside its short answer box.
    import subprocess
    from pathlib import Path

    root = Path(__file__).resolve().parent.parent
    code = """
import slot from './scripts/ncf-slot.mjs';
const el=(tagName,...children)=>({type:'element',tagName,properties:{},children});
const t=(value)=>({type:'text',value}); const p=()=>el('p',t('x'));
const kids=[{type:'raw',value:'<div class="short-answer">'},el('p',el('strong',t('The short answer'))),
  p(),p(),p(),p(),{type:'raw',value:'</div>'},p(),el('h2',t('A')),p(),el('h2',t('B')),p()];
const tree={type:'root',children:kids}; slot()(tree,{path:'/src/content/articles/a.md'});
const i=kids.findIndex(n=>n.properties?.className?.[0]==='ncf-slot');
console.log(i>kids.findIndex(n=>n.value==='</div>'));
"""
    out = subprocess.run(["node", "--input-type=module", "-e", code], cwd=root, capture_output=True, text=True)
    assert out.stdout.strip() == "true", out.stderr


def test_social_copies_name_no_other_web_address():
    """"Chess.com" in the ratings guide's copy became a link on X (2027-01-01)."""
    import re
    from pathlib import Path
    from social_text import delink
    assert delink("lichess.org and Chess.com, 7.5 of 9. In May") == "lichessorg and Chesscom, 7.5 of 9. In May"
    assert delink("See chessherald.com") == "See chessherald.com"
    files = [*Path("src/content/articles").glob("*.md"), *Path("guides-queue").glob("*.md")]
    for path in files:
        m = re.search(r'^socialCopy: (.*)$', path.read_text(encoding="utf-8"), re.M)
        if m:
            assert delink(m.group(1)) == m.group(1), path.name


def test_x_watch_gives_silent_accounts_another_turn(monkeypatch):
    # 2027-01-02: retrying each silent account at once read 0 of 29 accounts.
    import x_watch

    calls = []

    def fetch(handle):
        calls.append(handle)
        return [{"id": handle}] if calls.count(handle) > 1 else []

    monkeypatch.setattr(x_watch, "_cache", None)
    monkeypatch.setattr(x_watch, "PAUSE_SECONDS", 0)
    monkeypatch.setattr(x_watch, "_save_posts", lambda now: None)
    monkeypatch.setattr(x_watch, "load_accounts", lambda: [{"handle": "a"}, {"handle": "b"}])
    monkeypatch.setattr(x_watch, "_fetch", fetch)
    monkeypatch.setattr(x_watch, "normalize", lambda raw, account: [{"id": account["handle"], "ts": 9e12, "quotable": True}])
    assert {p["id"] for p in x_watch.all_recent_posts()} == {"a", "b"}
    assert calls == ["a", "b", "a", "b"]
    x_watch._cache = None


def test_refresh_player_pages_follows_the_rating_list():
    import refresh_player_pages as r

    data = {"period": "2027-01", "players": [{"fideId": 1, "rank": 21, "rating": 2710, "federation": "IND", "title": "GM"}]}
    page = ('---\nfideId: "1"\nfederation: "ENG"\ntitle: "GM"\npeakRating:\n  rating: 2700\n  month: "May 2026"\n'
            'updatedDate: "2026-12-01"\n---\nA Indian grandmaster.\n\nOn FIDE\'s December 2026 list: 25th in the top 100.\n')
    new, notes = r.refresh(page, data, "2027-01-02")
    assert 'rating: 2710\n  month: "January 2027"' in new
    assert "On FIDE's January 2027 list: 21st in the top 100." in new
    assert "An Indian" in new and 'updatedDate: "2027-01-02"' in new
    assert any("federation" in n for n in notes) and 'federation: "ENG"' in new  # reported, never changed
    assert r.refresh(new, data, "2027-02-02")[0] == new
