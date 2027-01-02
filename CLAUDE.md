# Standing rules for this repo

- **"Merge [the article/PR] to main" means publish it.** An article PR
  merging to main does NOT make it go live by itself -- the site only
  renders `reviewStatus: "published"` articles (see
  `docs/review-workflow.md`). Before merging an article PR (as opposed to
  a pure pipeline/infra-code PR with no article files), flip every article
  file's `reviewStatus` from `draft` to `published` first, as part of the
  same merge action -- don't wait for a separate explicit "publish" ask.
  (Caught live 2026-09-20: PR #29's weekly recap was merged without this
  step and silently never went live.)

- **Article review means checking every claim/link in the piece, not a
  sample of them.** Spot-checking one or two paragraphs and generalizing
  ("looks fine") is not a review -- verify every fact, every date, and
  every internal `/articles/<slug>/` link against its real source
  individually, for the whole piece, every time. (Caught live 2026-09-20:
  reviewing the weekly recap, a stale linked article was found and
  removed, but the paragraph right after it -- with the exact same
  problem -- was missed because the rest of the piece wasn't actually
  checked, just assumed fine after fixing the first spot.)

- **Judge our own additions on whether they are sound, not on whether
  the source says them.** Analysis, chess explanation and background the
  drafter adds are meant to be there; flag them only when they are wrong
  or misleading (user's rule, 2026-10-09).

- **Avoiding generic photos outranks everything else in photo choice**
  (user's rule, 2026-11-04, after I swapped a named player's photo for a
  neutral pool photo). A real photo of a person in the story -- even a
  side figure -- beats a generic/neutral image every time; the headline
  is changed to name them rather than the photo dropped. Never replace a
  person photo with a generic one, and never add pipeline logic that
  does, unless the photo itself is wrong (wrong person, front-page
  duplicate, too old under the 8-year rule, a cropped face). The 8-year
  rule only applies while a recent photo of someone in the story exists;
  otherwise an older person photo is used, captioned with its year ("Pia
  Cramling in 2016"; user's call, 2026-11-06). A neutral photo is only for
  stories where no usable person photo exists at all.

- **Never publish an article or event page without a photo**
  (2026-11-05, after the Bavarian Championship event page went out bare
  while two photos of its champion sat in our own image store). Check
  src/content/articles/_images first (and how other pages of the same
  kind are illustrated -- event pages show a recent champion), then
  Commons. Only if both fail, say so plainly; a Commons rate limit is not
  a reason to skip the local store. Player pages are different (user's
  call, 2026-11-18): try just as hard for a photo, but a page without one
  is published.

- **Results pieces get a board even when the source quotes no game**
  (user's rule, 2026-11-07: the World Junior Rapid report had none). When
  no source PGN or named game is found, draft.py searches the event's
  Lichess broadcast for a game by a player the piece names (main subject
  first; their latest decisive game, else latest game) and adds it with a
  "Round N: White - Black, result" caption. Reviews check it is from the
  right event and section.

- **Board lookup order** (user's call, 2026-11-30, after the Lichess
  search was the costliest step and still found nothing): (1) the Lichess
  broadcast through the free lookups -- our known broadcasts and
  Lichess's own search, each broadcast read in one request (its full
  export, cached for the run), players matched on any name part ("Gukesh
  D"), and among several games of one pair the game or round the piece
  names; (2) the source's own game file on our board; (3) only when both
  find nothing, the web-search finder (Haiku, once per article), whose
  game must still match both players. Lichess first everywhere: readers
  can scroll the round's other games.

- **Late sources get the newer rounds added** (user's call, 2026-11-29,
  after the London round 3 report was dropped as stale on a day round 4
  was already played). When a drafted round report's board broadcast
  has finished later rounds, draft.py fetches those rounds' results and
  the standings from the Lichess broadcast (broadcast_facts.later_rounds)
  and rewrites the piece as a multi-round report led by the latest round,
  adding only who played whom, colours and results for the new rounds.
  The PR report lists each extended piece; reviews check every added
  result and the standings against the broadcast.

- **We write the FIDE rating-list piece when the sources don't** (user's
  call, 2026-12-01, after no outlet covered the December list). On the
  1st-3rd of a month, once data/fide-top100.json holds the new list and
  no article of ours covers it (`ratingListPeriod`, or a rating-list
  headline dated this month), scripts/rating_list_piece.py drafts one
  from the data alone (open top 10, biggest movers and new entries in the
  top 100, women's, junior, girls, rapid and blitz leaders; photo of the
  headline's player from our player pages). Reviews check every rating,
  change and rank against the data file. A source's rating-list story
  for a month we already covered is dropped as stale in selection
  (drop_covered_rating_lists). Every rating-list piece has
  `ratingListPeriod`, which puts a "Ratings: <month>" tag on its
  cards, and links the main /rankings/ page in its opening; a test checks the
  link (user's call, 2027-01-01).

- **A game named in the headline is the board** (user's call,
  2026-11-08: the Bullet Grandpa piece showed one of Dubov's 99 wins, not
  game 28, Smith's only win, which Chess.com's report gave only as a video
  clip). For a Chess.com story whose headline names "Game N", draft.py
  takes game N of the match from the Chess.com game archive of an @handle
  the source names (the opponent it played most that day, in finishing
  order), captioned "Game N: White - Black, result". Reviews check it.

- **Quality floor: nothing below a score of 50 is published** (user's
  rule, 2026-11-07, after an Esports World Cup 2027 announcement scoring
  46 went out; it was removed). Calendar pieces are the only exception.
  selection.py drops anything else under MIN_PUBLISH_SCORE before
  drafting; a review drops any draft below it. Rescaled
  2026-11-20 (user's call): source and summary-length points were removed
  from scoring (they gave every story 35-40 points), keywords count once
  and age-group events no longer get the world-title keyword; the floor
  moved from 50 to 15 and the extra-article threshold from 60 to 20, which
  keep the same past stories in (checked on 144 items since mid-October).
  2026-11-21 (user's call: a full profile outranks a teaser): "Name – ..."
  profile headlines get the feature bonus like "Name: ...", and film,
  docuseries, podcast and trailer announcements get no elite-field bonus
  (Sindarov profile 30 -> 80, Gukesh docuseries teaser 50 -> 30; no other
  story of 162 since mid-October changed).
  2026-11-25 (user's call: the press review was "borderline trash" at
  110, level with the Game 1 report, while the arbiter dispute was the
  better story): press and media round-ups get no follow-up, event-page,
  live-event, elite or major-event bonus (selection.PRESS_ROUNDUP_RE; the
  press review rescored 110 -> 30).
  2026-12-08 (user's call, after a Freestyle Worlds postponement scored
  15 on "world championship" alone and was published, then removed):
  generic keywords are gone (world champion/championship, grandmaster,
  prize, interview, opens up -- "world champion" hit 66 of 92 candidates);
  keywords count as whole words in the headline and the opening 700
  characters only (one window for every signal). Specific signals replace them: a top-20 player in the
  headline +15, a notable feat by them in the opening +10 ("8th
  straight", "back-to-back", "unbeaten", "record"...), a young player or
  record in the opening +15, a title or norm in the
  headline +15. The weekly-online penalty is -10 (was -15): a top
  player's notable weekly win scores 15, so it fills a slot only on a
  slow day (slots 3-4 need 20). Replayed on all 92 candidates in git
  history: out -- Freestyle postponement, two ChessBase products, the
  press review, the Brazilian corporate championship; in -- Nakamura's
  Bullet Brawl skip, his Titled Tuesday streaks (slow days only), the
  Bodhana funding piece (15), Lazavik's European Rapid title (15).
  2026-12-10/11 (user's calls): a titled player's obituary gets +15 and a
  national championship result +15 (age-group events excluded), so each
  fills a slot on a slow day; only the Indian Championship of 109 recent
  candidates matched the national signal.
  2026-12-12 (user's call: Faustino Oro's youngest-ever Argentine title at
  13 scored 50 and sat last on the front page): a prodigy's feat gets +50
  -- a player aged 15 or under in the headline or opening ("13-year-old",
  "at just 13", "aged 11"; a bare "At 13" or ", 13," in the headline
  only) with a win, title, norm or record in the headline (Oro 50 -> 100;
  of 138 candidates since mid-September only Oro, Bodhana's IM record,
  Aarit Kapil's IM norm and Vaz's World Junior title matched).
  2026-12-14 (user's calls, after FIDE's Italian Championship and the
  World U7-17 Rapid both scored 0 and were dropped unseen): the national
  signal also reads "national title(s)" and "national crown(s)" in the
  opening (Italian 0 -> 15); the age-group worlds headline rule also
  takes "medal(s)" and "dominate(s)" as result words, and U-numbers
  ("U7-17", "under 12") when the result word comes first. World
  age-group results in rapid, blitz or bullet get 15, like a national
  title (U7-17 Rapid 0 -> 15); classical cadet, youth and junior worlds
  keep 30. Replayed on all candidates since 15 November: no other score
  changed.
  2026-12-17 (user's call: Speelman's teaching column led the front page
  at 80, over Sindarov-Caruana at 20): the feature band (80-89, a +40
  adjustment) is gone and the feature bonus is 15 (was 40; anniversaries
  10, was 20), so profiles, interviews and columns fill a slot on a slow
  day like an obituary; a top-20 player in a feature's headline adds +15.
  Replayed: Speelman 80 -> 15, Vidonyak interview 80 -> 15, Dragon
  history 80 -> 15, Sindarov profile (21 November) 80 -> 30.
  2026-12-18 (user's call: a cheating issue is automatically a
  high-scoring controversy): a cheating word in the headline or opening
  (cheat/cheating, fair-play breach, a hidden or concealed phone, engine
  use, banned or suspended for, a title revoked; not "anti-cheating")
  gets +60 (selection.CHEATING_BONUS), features included. Replayed on
  183 candidates since mid-September: Shevchenko's apology 0 -> 60, the
  Sindarov team piece (already published) 35 -> 95; nothing else matched.
  2026-12-20 (user's call: the Gashimov Memorial, a live invitational,
  scored 15 under a weekly online Bullet Brawl at 30): an over-the-board
  event with no event page and off the major list gets +20 live-event
  points when two or more open top-100 players are named in the headline
  or opening and the headline names a tournament (memorial, invitational,
  open, cup, masters, festival, tournament, round N; not the title
  match); nothing online. Replayed on 265 candidates since mid-September:
  only the Gashimov piece changed (15 -> 35).
  2027-01-02 (pipeline fix after FIDE's "11-year-old Nathaniel Manyeki ...
  crowned 2026 Kenya National Chess Champions" scored 15): "crowned" counts
  as a prodigy's feat and "National Chess Champions" as a national title
  (15 -> 80; no other candidate since mid-November changed).
  2026-12-15 (pipeline fix after FIDE's "Adar Tarhan wins 2026 Turkish
  Championship" scored 0): a "<Nationality> (Chess) Championship"
  headline counts for the national signal too; continental and
  multi-nation names (European, Asian, Pan-American, Nordic...) don't.

- **The open section ranks above the women's section of the same event**
  (user's call, 2026-12-27: both World Rapid day-one reports scored 90 and
  the women's sat on top). When a batch has a report on each,
  selection.rank_open_section_first puts the women's one 5 points below
  the open one (never under the floor; the open one moves up then).
  Women's events with no open report that day keep their score, and so do
  cheating and prodigy stories. Reviews keep the same order when scores
  are changed by hand.

- **Articles have a separate search title** (user's call, 2026-12-27,
  after the SEO audit: half the headlines named no event). `searchTitle`
  (at most 65 characters) names the event or person and the year, and only
  sets the page's <title> tag; the headline is untouched. The drafter writes
  it, reviews check its facts and that it still fits after a headline or
  story change, and hand-written pieces get one too.
- **Learn guides have their own format** (user's call, 2026-12-27): a "short
  answer" box on top (`<div class="short-answer">`), headings, small tables,
  common questions at the end, about 700-1,000 words, no lens. They are
  listed in src/lib/guides.ts. The user reads the header and the short
  answer first; headers are plain and natural, and the user checks every
  guide before it is published. Rules and figures come from FIDE's current
  handbook; the quarterly review rechecks them.
- **Two weeks of guides, one a day** (user's call, 2026-12-27: 28 December
  to 10 January, approved in advance). Every morning check runs
  `python3 scripts/publish_guide.py` before its tests and build, even on a
  day with no batch, pushes it with the batch and gives the guide's social
  copy in the recap. Guides score 0, so they sit below the day's news.
  Before fide-rating (30 December) and time-controls (6 January), check
  whether FIDE's 27 December General Assembly changed the November rules on
  60+30 and 45+30, and correct the queued file. Guides don't count towards
  the streaks. Remove this rule when guides-queue/ is empty.
- **Event dates and the calendar** (user's call, 2026-12-27). Event pages'
  `nextEdition` feeds /events/calendar/, a lasting page that moves on to the
  next year; events without a page are in data/chess-calendar.json. The
  morning review adds or corrects a date when a source we cover announces
  one; a past edition stops showing by itself. An event over the new
  year is listed in the month and year it starts (Rilton Cup: December).
  Every event page is always on the calendar (user's rule, 2026-12-28; a
  test checks it), under "Exact dates still to come" while there is no date.
- **Calendar dates are looked up every Monday** (user's call, 2026-12-28:
  dates must be filled in by themselves once published). The Monday morning
  check runs `python3 scripts/event_dates.py`, which lists events with no
  dates or host, tentative dates, finished editions with no next one, and
  events within 60 days not confirmed for a month. It also prints
  FIDE's own events calendar, which is official (user's call): take its dates
  and hosts unless the organiser or the European Chess Union has announced a
  later change (FIDE still listed the 2027 European Women's in Malta after it
  moved to Crete). Look the rest up at the organiser, the European Chess
  Union or ChessBase; update the event
  page (`nextEdition`: dates, place, `sourceUrl`, `checked`) or
  data/chess-calendar.json, move a dated event out of `undated`, and push it
  with the batch. Only an announced date goes in, never a guess from last
  year; "tentative" stays in the place text until confirmed. The recap names
  what changed. From mid-November it also collects next year's dates.
- **Calendar updates may be pushed without asking** (user's call,
  2026-12-28): dates, hosts and entries on the calendar and in event pages'
  `nextEdition`, and upkeep of the weekly lookup, on any day, once the tests
  and the site build pass; tell the user what changed. New event pages, page
  design and everything else still need the go-ahead.

- **We follow every event that has a page** (user's call, 2026-12-27, after
  the Rilton Cup's first round was in none of our feeds). Every morning
  check runs `python3 scripts/event_watch.py` after the pipeline: it lists
  each event being played (or ended in the last two days) with its latest
  results, standings and our recent articles. When rounds were played and no
  source gave us a report, the review writes one itself from those results:
  always for the first round and the final result, and on the days between
  when there is a story (a new leader, an upset, a change at the top); a day
  skipped is named in the recap with the reason. One round report per event a
  day; a side story from the event (a dispute, a profile) doesn't count as
  it, and a top seed held by a much lower-rated player is a story (user's
  call, 2026-12-29, after Rilton round 2 was skipped). It says only what the results show (who beat whom, colours, ratings,
  scores, next pairings), nothing about how a game went unless we have its
  moves; source is the results page. Scored by the usual rules, never under
  the floor. The final result updates the event page (`eventResult`). Keep
  `nextEdition.resultsUrl` (Chess-Results or Lichess broadcast) filled in
  for events about to start: a name search can find a namesake.

- **Headlines and social copies don't reuse set phrases from the last two
  weeks** (user's rule, 2026-11-07: "Half a Point Back" twice). Regular
  readers remember them. draft.py rewrites a headline or social copy
  sharing a run of 4+ ordinary words (not names or scores) with any
  headline / social copy of the last 14 days; reviews check the same.

- **Social copies name no web address but ours** (user's rule, 2027-01-01:
  "Chess.com" in a copy became a link on X). Write "Chesscom". Facebook and
  Threads posts are cleaned in code (scripts/social_text.py), but X copies are
  pasted by hand from the recap, so a test fails on any article or queued
  guide whose copy has an address.

- **Never "edged" for a narrow win** (user's rule, 2026-12-26: it has a
  double meaning). Not in headlines, social copies, body text or event and
  player pages: "narrowly beat" or "beat" instead. scripts/wording.py
  rewrites it in every draft and a test fails on any page that has it;
  other people's quotes are left alone.

- **Plain words in headlines** (user's call, 2026-12-31, after "Mars
  Bodhana's Final"): no newspaper shorthand a non-native reader may not
  know ("mars", "nixes", "woes", "vies"). "Mars" is banned
  everywhere on the site (user's rule): scripts/wording.py turns it into
  "spoils" and a test fails on any page that has it.

- **Reviews check the built page's automatic player/event links too**
  (2026-11-17: "Magnus Carlsen Sanico", a namesake, linked to Carlsen's
  page). The build links full names to our player and event pages; each
  link must point at the person or event the sentence means.

- **Every review includes looking at every article photo**, not just its
  file name: right person (or a neutral image where that's the rule),
  not the same photo as another article on the front page, not a tight
  "(cropped)" face crop. Weekly recaps are exempt from the front-page
  duplicate check (user's call, 2026-11-22): the front page shows a
  recap only as a text block, never its photo. But /recaps/ is a photo
  grid (user's call, 2026-12-28), so recaps less than
  eight weeks apart don't share a photo; after that, reuse is fine. (Added 2026-10-02 after a repeated Turlov photo
  slipped through a review that only read file names.)

- **Crops keep the whole face** (user's call, 2026-12-28: Khagan Ahmad's
  chin was cut off). The usual crop stays as it is for every photo it
  suits; src/lib/photoCrop.mjs moves it only when it would cut the main
  face, and a share card shows the photo smaller over a blurred copy when
  the face is too tall for it. Face positions are in data/photo-faces.json:
  the pipeline fills it, and after adding a photo by hand run
  `python3 scripts/photo_faces.py` (a test fails when one is missing).
  Reviews look at the photo as it appears on the built front page, and at
  the cards' text there too, not only at the article page.

- **Russia: skip only what represents Russia** (user's rule, clarified
  2026-10-19). Leave out content where a player, team, tournament or
  anything else clearly represents Russia (Russian national teams, Russian
  events, players presented as Russia's). Russian-born players competing
  under the FIDE flag or for foreign clubs are ordinary subjects (e.g.
  Murzin playing for Bayegan Pendik at the Club Cup). Neutral statistics
  that include Russia's federation (e.g. GM counts by federation) are fine
  (user's call, 2026-11-10). A complete list (every participating country
  named) keeps Russia: leaving it out would make the list wrong. Only a
  highlighted mention (Russia singled out, a team or player presented as
  Russia's) is skipped (user's call, 2026-11-20). Never take Russia out
  where it carries the war or its fallout -- e.g. a Ukrainian and a
  Russian player not shaking hands: the nationalities are the story
  (user's call, 2026-11-23, after I cut "Lagno, from Russia" from the
  Stuttgart blitz piece).

- **Top players' tweets about current events stay** (user's call,
  2026-11-21, after I removed MVL's "crybaby" tweet from the Total Chess
  final piece). A pointed or insulting tweet by a top player about recent
  events is part of the story, even when it names no one; don't remove it
  or ask for context. Allegations and legal-sensitive claims are still
  held back for the user.

- **Reactions on X come from followed accounts** (user's call,
  2026-11-22, after the chief arbiter's open letter answering FIDE was
  found by hand). scripts/x_watch.py reads the last 48 hours of posts from
  the accounts in data/x-accounts.json (via fxtwitter; best effort) --
  news relays that repost and quote reactions, officials, and people. For
  each draft a model may add up to two quotable posts (a person's own
  post, or an original reached through a repost or quote) with one
  attributed sentence each, quoted right after it -- only when the author
  is a party to the story (a player, official, arbiter, organiser or body
  the article is about, or someone it says was accused) and the post gives
  their side, a decision or a new fact. Karjakin gets no visibility under any
  circumstances (user's call, 2026-11-23): his posts, posts mentioning
  him and posts quoting him are dropped before the model sees them
  ("blocked" in data/x-accounts.json), so they never reach an article
  or the PR report. The block is for X only: factual, historically
  relevant mentions in articles (e.g. Carlsen's 2016 title match against
  him) stay (user's call, 2026-11-24, after I cut that line). Opinions by non-parties are not
  added (user's call, 2026-11-22: an opinion may be stupid or not
  relevant), with one exception (widened 2026-11-25, user's call: the
  rule was too strict, 1-2 top players' views improve a piece): up to two
  opinions per article that add value -- an argument, proposal, clear
  stance with a reason, or an informed verdict on a game (its quality, a
  critical moment, a risk for one side), not a jab or one-liner -- by top
  names, meaning the current FIDE top 50 or a world champion past or
  present (decided in code, x_watch.is_top_name). The first such opinion needs only be somewhat useful to a
  reader -- a pointed one-liner or jab counts (Giri's "forgotten his
  prep" on Game 8); a second one needs the considered-opinion bar above
  (user's call, 2026-12-04). The PR report lists other notable opinions,
  and a relay's paraphrase, for the review to add by hand. New reactions to the last two days'
  controversy pieces are listed for the morning review, which suggests a
  separate follow-up piece when one is due -- the published piece is not
  extended. Posts a source article embeds or links (tweets.py, through
  the fetch proxy) are added whatever their age; every review reads
  data/x-posts.json and the source's own posts, for hand-written pieces
  too (user's call, 2026-12-18). Quoted posts sit after the paragraph about them
  (scripts/inline-tweets.mjs), else in the end block. The quarterly
  review keeps the account list current.
  Silent accounts are tried again after all the others (2027-01-02: retrying
  each at once had read 0-6 of 29 a day since 30 December). When the daily
  log still shows few accounts read, that is the service, not the accounts:
  don't drop any for it.

- **Bold claims the source reasonably supports are fine** (user's call,
  2026-10-24). Don't flag or soften strong wording of what the source
  says ("the increment was his call" when the source has him designing
  the format and explaining the increment). Flag only claims that go
  beyond the source or contradict it.

- **Hedged, plausible speculation is welcome** (user's call, 2026-10-19):
  "likely Madaminov" for a second the source calls "almost certainly" is
  the kind of reasonable reading wanted -- flag only guesses stated as
  fact, not well-hedged ones.

- **Event pages follow our own final results** (user's rule, 2026-10-22).
  When we publish the final result of an edition of an event that has an
  event page, the page's winners list gets that winner in the same PR. The
  pipeline does it (`eventResult` in the article, `scripts/event_results.py`
  edits the page, the PR report lists it); every review checks the page edit
  along with the article, and adds it by hand for a hand-written piece. A
  test fails if a published `eventResult` and its page disagree. The
  winner's player page, if we have one, gets its highlights/summary edited
  in the same PR (check the edit in review); its Titles list is built from
  the event pages, so it needs no edit.

- **"How it works" on event pages is for unusual events only** (user's
  call, 2026-12-25). Include it when a chess fan couldn't guess how the
  event works from its one-line format: title-cycle and team events, and
  special formats (Norway Chess, Speed Chess, Total Chess, Grand Chess
  Tour, World Rapid & Blitz). Regular opens and invitational round-robins
  don't get it, and its content isn't moved elsewhere on the page. The
  U.S. Championship keeps its section.
- **Event pages stay short** (user's call, 2026-12-25). The history is
  about 60-100 words, like the other opens: who, where, since when, a few
  notable winners. No tiebreak details, no notes on similarly named
  events, no "last checked" or where-we-sourced-it lines.

- **Morning batch: fix and publish** (user's rule, 2026-11-03). The
  morning check no longer waits for approval. Review the draft PR as
  always, apply the fixes judged appropriate, drop what existing rules
  say to drop, publish the rest and push -- this is standing permission
  for the morning batch only; any other push still needs the user's
  go-ahead. Hold back (leave as draft) only an article that needs a
  judgment call no rule covers (a new reason to drop or keep, allegations
  or legal-sensitive claims, an unclear Russia-rule case). Reporting a
  filed official case (regulator, court, prosecutor), with the accused's
  side, is news and is published (user's call, 2026-12-05: the SEC charges
  against Turlov). Pipeline fixes
  for the problems found: small to medium work is done right away, only
  very large work is left for the user. Tests and the site build must
  pass before the push. The recap opens with a "please double-check" list
  (anything not fully certain, with the exact sentence or photo and why),
  then the usual fixes/drops/held/pipeline/streak summary and the social
  copies with URLs (each copy's text first, its URL on the line after;
  user's call, 2026-11-12). After the push, close the batch's draft PR
  (it stayed open on 2026-11-16). Weekly recap (user's call, 2026-11-15): it
  drafts on Sunday after that morning's batch is published, so
  it covers the whole week and nothing in it is already overtaken; the
  Sunday morning check starts it by hand right after that morning's batch
  is pushed and reviews it in the same session, under the same
  fix-and-publish rule (user's call, 2026-11-22: as early as possible,
  as long as Sunday's articles are in; GitHub's Sunday crons didn't run
  that day). The scheduled task "Sunday weekly recap review" (15:41 UTC)
  is now only a backstop for a recap that is still missing.
  A "slow day" for held follow-up pieces is counted in articles
  published, after drops -- not drafted (user's call, 2026-11-25).
  The review-acceptance streak now means the user had
  nothing significant to correct after publishing.
  The quarterly evergreen review works the same way (user's rule,
  2026-11-03): it fixes, publishes and pushes, and never removes a profile
  (players who drop off the lists keep their pages).
  Missing player pages are created MONTHLY, after each new FIDE list
  (user's rule, 2026-11-04; scheduled task "Monthly missing player pages",
  the 2nd of each month): every player in the open top 100 or the women's
  top list without a page gets one, fact-checked, with a photo, published
  and pushed. Since 2027-01-02 it covers all 12 lists (open, women, juniors
  and girls in classical, rapid and blitz; not Karjakin or players under the
  Russian flag), and it starts with `python3 scripts/refresh_player_pages.py`,
  which brings the existing pages' peaks and list places up to date. Checking
  the career facts on the existing pages stays quarterly.

- **No r/chess fan-buzz bonus** (user's call, 2026-12-10). Reddit
  blocks GitHub's and Cloudflare's addresses and no longer lets us create
  an API app, so scripts/trends.py and the fanBuzz score were removed.
  Chess.com's feed and pages go through our Cloudflare Worker
  (cloudflare/fetch-proxy, scripts/fetch_proxy.py; secrets FETCH_PROXY_URL
  and FETCH_PROXY_KEY); "Fetch proxy test" is a manual workflow to check it.

- **Fixes for clearly broken things may be pushed without asking**
  (user's rule, 2026-11-22, after failing "Pipeline tests" emails waited
  on a push go-ahead). A failing test or build, a failing workflow, a
  broken page or a pipeline step that errors: fix it, and push once the
  tests and the site build pass, then tell the user what was broken and
  what was pushed. New features, content changes and judgment calls still
  need the go-ahead.

- **An unanswered proposal is a no** (user's call, 2026-12-21, after
  the Wijk aan Zee withdrawals piece was asked about twice). When the
  user doesn't comment on something put to them (a piece to write, a
  rule change), drop it and don't ask again. Ongoing stories are
  different (user's call, 2026-12-21: the Turlov/Rosenstein dispute):
  silence drops only that day's suggestion; keep reporting new
  developments in the morning recap, since a later one may warrant a
  new piece.

- **Model calls can run on the user's Claude plan or the API** (user's
  call, 2026-12-28). The GitHub variable DRAFTER_ROUTE picks "api" (also when
  unset), "subscription" or "auto"; scripts/model_client.py does the work and
  needs the secret CLAUDE_CODE_OAUTH_TOKEN (lasts a year). The API is always
  the backup for a failed call and as soon as the plan starts charging extra
  usage; "auto" also moves the run to the API when the weekly quota is
  heading for 100% by its reset at the pace so far (variable
  WEEKLY_LIMIT_PERCENT; the user's call: the week goes by trend), is 95%
  used, or the five-hour one is 90% used. The web-search
  finder always uses the API. The PR's usage table says which route ran, how
  full the plan is and what the API billed: the morning recap reports a move
  to the API and any failed subscription calls.

- **One story of our own a day: two-week trial from 2026-12-29** (user's
  call: visitors matter, not impressions, and People articles bring 1.7
  Google clicks each against 0.3 for results reports). The morning check
  starts "Story leads" (story-leads.yml) together with the daily pipeline
  and reads its log together with data/x-posts.json from the batch: posts
  from X (the wide list in data/story-sources.json, half each day, never used
  for reactions or quotes in the drafts), r/chess (daily) and a few chess accounts on Threads (Mon, Wed, Fri)
  through Apify. Pick at
  most one story the news sites haven't covered -- people, disputes, money,
  the odd and surprising -- and none on a day without a good one. Check it
  against the person's own words or a second source, quote the original post,
  give it a searchTitle and a photo, and score it by the usual rules, never
  under the floor. A Reddit or Threads user's claim alone is never a source.
  Private lives stay out (e.g. the Gukesh relationship talk); unproven
  accusations go to the user first; the Karjakin block and the Russia rule
  apply. It is published with the morning batch; the recap names it, the
  leads passed over, and Apify's use this month (free plan, $5, shared with
  the Nordic Chess Festival: Reddit stops at $4 used, Threads at $3).
  12 January 2027: compare its clicks with the other articles and let the
  user decide.
- **Thin leads go into story files** (user's call, 2026-12-29). A lead is
  written up right away only when there is enough substance for a
  decent-length article. One too thin for that, but part of a larger story,
  is saved in docs/story-files/ (one file per story, format in its README;
  the first is the FIDE / Turlov / Freedom saga). The morning check reads
  the files, adds new notes, uses them in the next article on that story and
  suggests one when the notes add up. The recap names what was added. The
  repository is public, so notes are neutral, attributed and linked.
- **People stories get +20** (user's call, 2026-12-29): interviews and
  personal stories (selection.PEOPLE_TITLE_RE), but never lifted past 50, so
  big results stay above them. Replayed on 203 candidates since mid-November:
  eight matched, among them Gukesh's two interviews after the match (0 -> 20)
  and those with Vidonyak and Vitiugov (15 -> 35).

- **Event pages change while the event is on** (user's call, 2026-12-29):
  "On now", the current top 10 and our four newest reports come first
  (src/components/EventLive.astro). deploy.yml reads the standings from
  Chess-Results before every build (scripts/live_standings.py), always after
  the last round with every result in, never a round still being played
  (user's call, 2026-12-29). An event with
  one tournament needs only its `resultsUrl`; one with sections gets
  `nextEdition.standings` ({label, url}, main section first) from the morning
  review when it starts -- event_watch.py says when it is missing. Team
  events have no player table yet.
- **Search titles that ask for the click** (user's call, 2026-12-29: we want
  visitors, not impressions). Player pages are "<Name>: Latest News, Results
  and Career"; don't add one-line answers (rating, rank, age, who is No. 1)
  that a search engine or AI can show without a visit. Headlines lead with
  the person and the surprise when the story has both, within the facts.

## Clean-review streak tracker

The user's long-term plan: once a full week of daily batches goes by with
no edits needed during review, they'll stop reviewing before publishing.
Only serious problems reset the streak (user's rule, 2026-10-02):

- **Resets:** a wrong fact a reader would be misled by (wrong result,
  score, ranking, person, attribution, date), a duplicate or stale story,
  an unrelated source or section, a wrong-person or front-page-duplicate
  photo, or any pipeline bug that produces these.
- **Minor (log it, no reset):** wording, tone, small imprecision that
  doesn't mislead, clarifications, lens choice, lines that talk about the
  source. Flag anything borderline in the review and let the user decide.

Update this after every batch review.

### Sonnet 5.6 trial (user's call, 2026-12-22)

The main drafter (draft_one) runs on Sonnet 5.6 at low effort since the
evening of 2026-12-22 (user's call: 5.6 always thinks, and medium doubled
a draft's tokens); the fact check stays at medium. Cost and error rate are
tracked; the user decides later what to do. Suggest medium again if wrong
facts or text fixes clearly rise. After every morning batch
add a row and give the running comparison in the recap. Tokens and cost
come from the PR's "API usage this run" table (final run only). "Wrong
facts" = misleading claims in the drafted text, including a link to the
wrong game; "text fixes" = other wording or omission fixes. Photo, story
selection and pipeline faults are not the model's: leave them out.

Baseline on 5.5: about 1,740 output tokens a draft and 1,600 a fact check;
four of the six batches of 16-21 December had a misleading claim in the
text (one of them borderline), and a fifth had a wrong-game link.

| Batch | Draft effort | Drafts | Tokens/draft | Tokens/fact check | Run cost | Wrong facts | Text fixes |
|---|---|---:|---:|---:|---:|---:|---:|
| 2026-12-22 | medium | 4 | 3,494 | 3,117 | $0.57 | 0 | 4 |
| 2026-12-23 | low | 2 | 3,542 | 3,300 | $0.33 | 1 | 3 |
| 2026-12-24 | low | 4 | 2,515 | 2,102 | $0.39 | 0 | 5 |
| 2026-12-25 | low | 2 | 3,411 | 2,808 | $0.34 | 0 | 3 |
| 2026-12-26 | low | 2 | 3,870 | 3,219 | $0.30 | 0 | 5 |
| 2026-12-27 | low | 2 | 3,893 | 4,162 | $0.44 | 0 | 3 |
| 2026-12-28 | low | 2 | 4,095 | 4,622 | $0.49 | 0 | 5 |
| 2026-12-29 | low | 1 | 4,779 | 4,923 | $0.37 (on the plan) | 0 | 4 |
| 2026-12-30 | low | 4 | 4,458 | 4,598 | $0.84 (on the plan) | 0 | 5 |
| 2026-12-31 | low | 2 | 4,234 | 5,146 | $0.47 (on the plan) | 1 | 4 |
| 2027-01-01 | low | 1 | 2,687 | 3,120 | $0.18 (on the plan) | 0 | 1 |
| 2027-01-02 | low | 2 | 2,950 | 3,311 | $0.30 (on the plan) | 0 | 3 |

The other pipelines stay at medium (user's call, 2026-12-22) and get a row
here after each run, reported on their own in that day's recap: the weekly
recap (Sundays, from its own PR) and the monthly rating-list piece (1st-3rd,
the rating_list_piece.py line in the daily PR; no 5.5 baseline). Weekly
recap on 5.5, last five: 2,133-2,419 output tokens, average 2,280, $0.036.
The hand-run backfill logs no usage.

| Date | Pipeline | Output tokens | Cost | Wrong facts | Text fixes |
|---|---|---:|---:|---:|---:|
| 2026-12-27 | Weekly recap | 2,840 | $0.041 | 0 | 4 |
| 2027-01-01 | Rating-list piece | 3,135 | $0.040 | 0 | 3 |

### Review-acceptance streak (separate, user's rule 2026-10-06)

Tracks whether the user accepted Claude's review as proposed (fix list,
verdicts, reset calls) without needing to correct or overrule it. A
significant correction from the user (a missed problem, a wrong reset
call, a fix they reject) resets it to 0; minor corrections (dropping a
small flag, rewording a fix) don't count (user's rule, 2026-10-24).
Update after each batch review, once the user has responded. A
disagreement only over whether something was a reset is minor when the
user approves the fixes themselves (user's rule, 2026-11-09).
Silence counts as acceptance (user's rule, 2026-11-19): unless the user
clearly corrects the review, the streak moves on as proposed in the recap.

- **Current review-acceptance streak: 0.**
- 2027-01-02: pending.
- 2027-01-01: user found missed problems (stays 0): the rating piece didn't
  link the main rankings page and a social copy named Chess.com, which X turned
  into a link (both now automated). The ratings tag was a new request.
- 2026-12-31: user found missed problems (1 -> 0): "Mars" in a headline (now
  banned) and, in the new guide, the festival banner inside the short-answer
  box (fixed).
- 2026-12-30: accepted (no correction to the review, 0 -> 1). The Kurchatov
  complaint was judged too thin for a piece; the Learn tag was a new request.
- 2026-12-29: user found a missed problem (stays 0): no Rilton Cup round 2
  report. I counted the Chess Nerd story as the event's article and passed
  over the champion's draw with a 2388. Report added the same day.
- 2026-12-28: user found missed problems (1 -> 0): the guide's HTML showed on
  the front page and Khagan Ahmad's chin was cut off. Everything else that
  day and night (calendar, event pages, story leads, story files, font sizes,
  phone margins, player list) was new requests.
- 2026-12-27: accepted (no correction to the review, 0 -> 1); the Learn
  guides, event watch, layout, About and recaps-page work were new requests.
- 2026-12-26: user found a missed problem (2 -> 0): the hand-written FIDE
  EUR 14 million piece went out with no X posts (as on 12-18); Meyer-Dunker's
  and Golcher's added. The ban on "edged", the event-page length, the puzzle
  layout and the analytics events were new requests.
- 2026-12-25: accepted (silence, 1 -> 2). The Sitges event page and the
  "How it works" and short-history rules were a new request and its
  corrections, not part of the review.
- 2026-12-24: accepted (silence, 0 -> 1).
- 2026-12-23: user found a missed problem (3 -> 0): Erdogmus had no link in
  the Oro piece's list. His page lacked the short name (added, with three
  other players'), and names already linked in the text were left plain in
  tables (tables now link every player in them). Reviews look for missing
  player links too, not only wrong ones. The puzzle slot work was new.
- 2026-12-22: accepted (silence on the review, 2 -> 3); the Sonnet 5.6
  effort change, the trial tables and the @handle fix were new requests.
- 2026-12-21: accepted ("All good", 1 -> 2). The Wijk aan Zee
  withdrawals piece was not written: an unanswered proposal is a no.
- 2026-12-20: accepted ("All good except", 0 -> 1). The Gashimov
  piece scoring under the online Bullet Brawl was put as a scoring
  request (like the 12-17 Speelman order): live invitationals with a
  top-100 field get +20 live-event points.
- 2026-12-19: user found a missed problem (stays 0): the Carlsen-
  Abdusattorov piece went out with no board. My review edit (setting the
  PGN's round) opened the file for writing before reading it, leaving it
  empty; the viewer renders nothing on an unreadable game and the build
  passed. Restored; a test now fails on any article whose game file is
  missing or has no moves. The Rosenstein sanctions post stays out
  (user's call).
- 2026-12-18 (later): user found a missed problem (6 -> 0): I did not
  check X for any of the day's pieces. The Turlov piece lacked Olander's
  post (embedded in Chess.com's source; added) and the hand-written
  Shevchenko piece his own statement on X (added). Rosenstein's post from
  that page is about Turlov's 2022 Ukrainian sanctions, a legal-sensitive
  claim the piece doesn't cover -- left for the user. Fixed at the
  source: tweets.py fetches source pages through the fetch proxy
  (Chess.com 403'd every direct request, so no source-embedded post had
  been found since 4 December) and also takes posts the text links to;
  x_watch saves what it reads to data/x-posts.json; Rosenstein and
  Olander are followed; the "Fetch proxy test" workflow takes article
  URLs and prints their posts.
- 2026-12-18: accepted (5 -> 6). The Shevchenko apology, flagged as
  borderline, was ruled a missed story (user's call): the cheating signal
  was added and the piece written by hand from ChessBase and published
  ("Shevchenko, Sindarov's Banned Second, Apologises for Hiding a Phone";
  2022 Ekstraliga photo).
- 2026-12-17: accepted (4 -> 5). Speelman's column leading the front page
  was put as a scoring request (like the 12-12 Oro order): the feature
  band was removed, 80 -> 15.
- 2026-12-16: accepted (silence, 3 -> 4).
- 2026-12-15: accepted (2 -> 3). The continental-championship signal was
  put to the user, who left it for later; the rotating festival banner
  was a new request.
- 2026-12-14: accepted (1 -> 2). The user's calls were new scoring
  requests, not corrections of the review: rapid and blitz age-group
  worlds get 15 (the inherited 30 was "a bit sus"), and the no-board PR
  report line (the youth rapid games were nowhere online).
- 2026-12-13: accepted (silence, 0 -> 1).
- 2026-12-12: user found a missed problem (6 -> 0): the Pragg-So piece
  went out with no board (a results piece; the Speed Chess match games
  are untagged challenges our Chess.com lookup skipped). Board added
  (the final game, So-Praggnanandhaa 0-1) and a head-to-head fallback
  added. The prodigy signal (Oro last on the front page) was a new
  request.
- 2026-12-11: accepted (silence on the review, 5 -> 6); the user then asked for
  the Indian Championship piece and the national-title signal (new
  requests). Written by hand from FIDE, every result checked against
  the Lichess broadcasts; Gupta 2018 photo (Rakshitta Ravi's only
  usable one is 454px, under the 500px minimum).
- 2026-12-10: accepted (4 -> 5); the obituary bonus moved from +20 to
  +15 (user's suggestion, minor), the Worker, Reddit removal and grid
  width were new requests.
- 2026-12-09: accepted (silence, 3 -> 4).
- 2026-12-08: accepted (silence, 2 -> 3); the scoring rework, the
  Nordic Chess Festival page and the player-page links were new requests.
- 2026-12-07: accepted (1 -> 2); the Turlov follow-up and Olander's view
  were new requests.
- 2026-12-06: accepted (silence, 0 -> 1).
- 2026-12-05: user overruled the hold (9 -> 0): I held the SEC/Turlov
  piece as "allegations"; it is factual, highly relevant news of a
  regulator's filed charges, reported with both sides -- publish it. The
  allegations hold is for claims we or a source make without an official
  filing behind them, not for reporting a filed case. Published after a
  full check (Mastrokoukos's post and his "FIDE Council member" label cut:
  no such role, so not a party). The same day the user also corrected
  two more of my calls: the SEC piece belonged in the controversy lens
  (legal cases are drama now), and the London piece under-played Yip's
  final GM norm (rewritten to lead with it, Yip photo).
- 2026-12-04: accepted (silence, 8 -> 9); the X-opinion threshold change
  (first top-name opinion lower bar) was a new request.
- 2026-12-03: accepted (silence, 7 -> 8); the banner placements were new
  requests.
- 2026-12-02: accepted (silence, 6 -> 7); the all-lists player pages
  and the festival banner were new requests.
- 2026-12-01: accepted (silence, 5 -> 6); the rating-list piece and the
  late-list drop were new requests.
- 2026-11-30: accepted (silence, 4 -> 5); the cadet piece, the FIDE
  fix and the meta-description work were new requests.
- 2026-11-29: accepted (3 -> 4); the London rounds 3-4 report and the
  late-source feature were new requests.
- 2026-11-28: accepted ("All good", 2 -> 3). New request the same day:
  a Speed Chess Championship event page (added).
- 2026-11-27: accepted (silence, 1 -> 2).
- 2026-11-26: accepted ("All good", 0 -> 1).
- 2026-11-25: user corrected the review (stays 0): I counted 3 drafted
  articles against the arbiter follow-up's "fewer than 3" rule, but only
  2 were published after the World Junior drop; the published count is
  what matters. The follow-up was then written and published.
- 2026-11-24: user rejected one fix (stays 0): I cut the Carlsen-Karjakin
  2016 line from the 140-years piece; it is historical fact involving
  Carlsen, and the Karjakin block is for X posts only. Restored.
- 2026-11-23: user rejected one fix (stays 0): I cut Lagno's and
  Muzychuk's nationalities from the no-handshake line; with the war
  behind it, they are the point (Russia rule clarified). Restored. The
  follow-up piece on the arbiter dispute waits for a quieter day.
- 2026-11-22: weekly recap review corrected (stays 0): I called its photo
  a front-page duplicate and swapped it, but recaps' photos never show on
  the front page (rule added above). The Vachier-Lagrave reset stood.
  The 2026-11-22 morning batch was accepted (silence); 2026-11-23 pending.
- 2026-11-21: user overruled one fix (stays 0): I removed MVL's
  "crybaby" tweet as having no context; it belonged in the piece (rule
  added above). Restored.
- 2026-11-20: user rejected one fix (2 -> 0): I removed Russia from the
  World Junior piece's complete list of nations; a complete list keeps
  Russia, and leaving it out made the list wrong (rule clarified). The
  user also asked for the country lists to go and for scoring changes
  (new requests).
- 2026-11-19: accepted (silence/"Ok, good", 1 -> 2). The 9z Globant
  explanation the user asked for was an addition, not a correction.
- 2026-11-18: accepted ("All good otherwise", 0 -> 1); my reset call on
  the Firouzja/Caruana pronoun line was ruled not a reset (a reset
  disagreement only).
- 2026-11-17: user found a missed problem after publishing (stays 0):
  the Magnus Carlsen Sanico namesake auto-linked to Carlsen's page.
- 2026-11-16: drafts/2026-11-16 review corrected (11 -> 0): my pipeline
  guard dropped a photo retitle the body didn't support, which left the
  photographed person out of the headline -- a hard rule (user's call:
  retry with the checker's reason, never drop). The user also questioned
  the headline fix itself; it stood (he won Group D outright on 17), and
  the body's tiebreak sentence was reworded so it can't be misread.
- 2026-11-15: PR #103 + recap accepted ("Seems solid", 10 -> 11).
- 2026-11-14: accepted ("All seems good", 9 -> 10). User ruled the board a
  reset and Maghsoodloo's placing minor (a reset disagreement only), and
  asked for the board pipeline fix (done).
- 2026-11-13: accepted ("It's solid", 8 -> 9); my reset call on the
  Miles US Championship slip was ruled minor (a reset disagreement only).
- 2026-11-12: drafts/2026-11-12 accepted in full ("All good here", 7 -> 8).
- 2026-11-11: PR #99 accepted in full (6 -> 7). The held Nakamura renewal
  piece stays a draft.
- 2026-11-10: PR #98 accepted ("seems fine", 5 -> 6); minor correction:
  the Russia federation statistic I removed from the Anuj piece was put
  back (federation statistics are fine).
- 2026-11-09: PR #97 accepted (4 -> 5). User approved every fix; my two
  reset calls (Senior Worlds headline, Daakshin figures) were ruled minor,
  and disagreeing over a reset call is itself minor when the fixes stand
  (user's rule, 2026-11-09). The calendar prompt now bars describing the
  continent's month or calendar as a whole in title and social copy.
- 2026-11-08: PR #95 accepted ("everything seems solid", 3 -> 4); minor
  miss: I didn't review the weekly recap, which the morning check covers
  too (reviewed and published after the user pointed it out).
- 2026-11-07: PR #94 accepted ("mostly ok", 2 -> 3). Follow-ups were new
  rules, not corrections of my calls: headline wording variety ("Half a
  Point Back" was on two front-page headlines; the new one now "Half a
  Point Behind", and draft.py rewrites a headline sharing a 4+-word set
  phrase with a recent one), and event-weighted scoring (live
  over-the-board events +30, weekly online series -15 with no follow-up
  or elite bonus, "Esports World Cup" no longer matches "world cup", a
  later year's announcement gets no follow-up bonus, event-page aliases
  count for follow-ups). Today's pieces rescored: Al Ain 160, Bavarian
  125, Freestyle Friday 55, EWC 46. Then (user's call) the EWC piece was
  removed and a 50-point quality floor added, and the headline check
  looks back 14 days, not 3.
- 2026-11-06: PR #93 accepted (1 -> 2; "pretty good"). The photo change
  was a new rule on the 8-year limit, not a correction of a call I made.
- 2026-11-05: PR #92 accepted ("everything seems solid", 0 -> 1). User's
  follow-ups were new requests, not corrections: a Bavarian Championship
  event page, and scoring changes (an event-page bonus, a smaller
  anniversary feature bonus).
- 2026-11-04: PR #91 (first fix-and-publish morning) corrected after
  publishing (11 -> 0): I replaced the Al Ain Roebers photo with a neutral
  one and changed the pipeline to do the same for side figures, undoing
  the user's own rule (a photo of a named player, with a headline naming
  them, beats a generic photo). Both reversed.
- 2026-11-03: PR #90 review accepted in full (10 -> 11).
- 2026-11-02: PR #89 review accepted (9 -> 10). User improved one proposed
  fix: rather than a minimum-length check on Chess.com text, read the body
  to its real end (the extractor stopped at the first nested </div>).
- 2026-11-01: PR #87/#88 review accepted (8 -> 9, user's call: minor
  corrections). I called the recap's stale KazChess line a reset; user: the
  round-6 news wasn't out at draft time, so not a reset. User also pointed
  at the real photo bug (the cooldown, not only the photo date).
- 2026-10-31: PR #86 review accepted (7 -> 8). User ruled the Fischer
  photo fine (he's in the headline) and the unrelated board minor.
- 2026-10-30: PR #85 review accepted (6 -> 7). User ruled my two borderline
  flags: the Slav attribution minor, the Carlsen "Defends Both" headline the
  more serious of the two (left to the user as borderline, so not counted).
- 2026-10-29: PR #84 review accepted in full (5 -> 6).
- 2026-10-28: PR #83 review accepted in full (4 -> 5).
- 2026-10-27: PR #82 review accepted in full (3 -> 4).
- 2026-10-26: PR #81 review accepted (2 -> 3, minor correction): user kept
  the 2025 Clutch game board I proposed dropping, with a caption instead.
- 2026-10-25: PR #79/#80 review accepted in full (1 -> 2).
- 2026-10-24: PR #78 review accepted (0 -> 1, minor corrections only):
  user dropped my Carlsen "increment was his call" flag (a bold claim the
  source supports) and questioned the 2400 and "sweet turn" calls (both
  stood, reworded).
- 2026-10-23: PR #77 review overruled (stays 0): my reset call on the
  Club Cup "at most one can finish on 13" line; user ruled it minor.
- 2026-10-22: PR #76 review (stays 0): accepted, with the calendar "October's"
  link ruled minor rather than borderline. 2026-10-21 also counted a miss:
  the So photo swap put a photo from the previous day's piece back on the
  front page, then a badly framed one; user caught both.
- 2026-10-21: PR #75 review overruled (1 -> 0): I called So's "can lose
  his lead only if he loses the last round and a rival wins" a reset (a
  loss plus a rival's draw ties); user: the sentence is true, the text need
  not cover every scenario -- very minor at most, left as written. User
  also ruled Chess.com's "Abdusattorov lost in round two" (it was round
  four) minor.
- 2026-10-20: PR #74 review accepted (0 -> 1). The no-semicolon title rule
  was a new style rule, not a correction.
- 2026-10-19: PR #73 review overruled (1 -> 0): user called So's "fifth
  win" and the Murzin "rescues" headline borderline, not resets (a team
  result can shift match dynamics); and "likely Madaminov" is the hedged
  speculation wanted, not a problem. Russia rule clarified (see top).
- 2026-10-18: PR #71/#72 review accepted (0 -> 1). User challenged the So
  "four wins" call; rechecked round by round, it stood (3W 4D). The
  Finnish clubs sub-section was a new request, not a correction. User
  stopped the Fischer 1960 photo download, so the piece uses a neutral
  pool photo.
- 2026-10-17: PR #70 review overruled (2 -> 0): I proposed "Five Perfect
  Scores Lead the Youth Worlds"; user pointed out age-group sections are
  separate tournaments, so no sentence may count or group leaders across
  them. Rewritten section by section.
- 2026-10-16: PR #69 review accepted in full (1 -> 2).
- 2026-10-15: PR #68 review accepted in full (0 -> 1).
- 2026-10-14: PR #67 review called the missing round 4 board a fix, not a
  reset; user ruled it a reset and asked for the pipeline fix (stays 0).
- 2026-10-13: PR #66 review proposed keeping the accreditation notice and
  reframing the Council piece; user removed both (stays 0).
- 2026-10-12: PR #65 review's Munich headline fix ("The Unofficial
  Olympiad Hungary Won Every Match") was ungrammatical; user caught it
  (3 -> 0). Now "Munich 1936: The Chess Olympiad FIDE Never Recognised".
- 2026-10-12: PR #65 review accepted as proposed (2 -> 3).
- 2026-10-11: PR #63/#64 review accepted (1 -> 2); user asked for the
  selection scores, which exposed one more bug (fixed with the rest).
- 2026-10-10: PR #62 review accepted (0 -> 1). The missing U.S.
  Championship story was raised by the user before the review began;
  the review's fix list and reset call stood.
- 2026-10-09: PR #61 review overruled twice (1 -> 0): user called the
  calendar count error minor, not a reset; and two Adams lines I wanted
  cut as "not in the source" were sound additions (kept, one softened).
- 2026-10-08: PR #60 review's reset call on the Tokayev social copy
  stood (user first called it minor, then agreed it resets) (0 -> 1).
- 2026-10-07: PR #59 review missed that the calendar piece opened with
  "every event on this month's list was played at classical time
  controls" (social copy: "September in South America ran on classical
  chess"); the month had 514 rapid vs 123 classical events. User caught
  it after publishing (1 -> 0).
- 2026-10-07: PR #59 review accepted (0 -> 1); user noted the "longest
  event" flag wasn't explained (Tigre 9 days vs Rosario 10).
- 2026-10-06: PR #58 review missed a misplaced note in the Larsen piece
  (the remark made after 33...Kf7 sat after 38.Re1+ and the resignation);
  user caught it (1 -> 0). Fixed; drafting and fact-check prompts now keep
  move commentary at the move the source attaches it to.
- 2026-10-06: PR #58 review accepted as proposed (1).

- **Current streak: 0 consecutive clean batches.**
- 2027-01-02: drafts/2027-01-02 reset (streak 1 -> 0). Cron run at 07:37; X
  watch 0/29 (fxtwitter silent). Resets: FIDE's Kenyan championship, won by an
  11-year-old, scored 15 and was left out (two scoring faults; written by hand,
  80); and the Ramesh interview had a photo of chess pieces although he and
  four players in it have photos. Published: Ramesh on coaching Turkiye (20),
  Carlsen's second child (15). Guide: chess ratings. Dropped as covered:
  FIDE's January rating list. Our own story: Azmaiparashvili, 66, Georgia's No. 1 after one game
  (30, from FIDE's rating records). No Rilton report: 1 January was a rest day.
  Minor: "The Turks", pupils without first names, two filler lines. Kenya has
  no free photo of its champion, so the piece shows Faustino Oro, whom the
  headline names. Checked: every claim against Chess.com, ChessBase, FIDE and
  Mozzart Sport, photos, 14-day phrases, the built pages' automatic links.
  Fixed at the source: the scoring; person stories try the page photos of the
  others in the story before the neutral pool; India's GODL licence is
  accepted. The X watch's turns (above).
- 2027-01-01: drafts/2027-01-01 clean (streak 0 -> 1). Run started by the
  morning check (07:52; 8 minutes; the cron came six minutes later and was
  skipped). X watch 0/29 (the story-leads run read 33/34). Drafted: our own
  January rating-list piece (100) and Europe's December calendar. By hand:
  Rilton Cup round 5 (25). Our own story: FIDE's chief executive apologises for
  the Bodhana ruling (52, from NRK and his post). Guide: online vs FIDE
  ratings. Dropped as covered: ChessBase's Women's Blitz final. Minor: the
  rating piece got the year's story, London and ranking links, plus Lu
  Miaoyi's +246 in blitz; headline names Carlsen's 18th year; the Hastings
  leader added to the calendar. Checked: every rating, change and rank against
  the data file, every calendar entry, every Rilton result against
  Chess-Results and the Lichess moves, photos, 14-day phrases, the built pages'
  links. Fixed at the source: Chess.com's January list story, posted late on
  31 December, was dropped as December's (the month now comes from the
  headline); photos fall back to Commons' standard thumbnail when the original
  is refused.
- 2026-12-31: drafts/2026-12-31 reset (streak stays at 0). Cron run at 07:47,
  11 minutes; X watch 1/29 (fxtwitter silent). Resets: the World Blitz final
  piece said Tsolakidou would have qualified "had Zhu lost" (had Tan lost); and
  the women's day-one report was drafted next to the final result (dropped).
  Published: World Blitz final (Chess.com, FIDE and ChessBase merged, 165).
  By hand: Rilton Cup round 4 (25). Guide: first tournament. Minor: the
  headline and opening left out Carlsen's tenth title, the board was game two
  (now game three, the one with the draw claim), "converted nothing", "The
  score flatters him". Added: Bodhana was winning when game one was drawn, and FIDE's delegate
  telling Reuters the claim should not have been accepted (from the leads run,
  X 34/34). No own story: no lead was good enough.
  Event page: 2026 winners. Player pages: Carlsen, Zhu, Bodhana, Gurel,
  Assaubayeva. Checked: every claim against the three sources, the finals and
  all Rilton results against Lichess and Chess-Results, the boards, photos,
  14-day phrases, the built pages' automatic links. Fixed at the source: the
  same-batch check also drops an earlier day's report when a later one is in;
  article text is read to 30,000 characters (Chess.com's was cut at 20,000).
- 2026-12-30: drafts/2026-12-30 reset (streak 5 -> 0; user may rule it
  minor). Cron run at 07:45, 41 minutes long (rate limits); X watch 6/29
  (the story-leads run read 33/34). Reset: a scoring
  bug drafted Titled Tuesday at 90, level with the World Blitz, on a passing
  mention of that event (really 5, under the floor; dropped). Published:
  World Blitz day one (Chess.com, FIDE and ChessBase merged, 90),
  ChessBase's repetition-rule column (80, rescored 15). Our own story:
  Ivanchuk's Haaland shirt (35, from NRK). By hand: Rilton Cup round 3 (25).
  Rilton photo is Xu (Wikimedia refused Horvath's all morning).
  Guide: FIDE rating (FIDE's Assembly decided nothing on time controls).
  Dropped too: FIDE's World Schools Team final (Russia rule: Kurchatov
  School; FIDE's report never says the team is Russian, and Nielsen's
  complaint about its federation uniforms went into the story file).
  Minor: "in Game" headline, NRK's own check of the Carlsen footage and its
  request for his side added, "I like this suit" (a shirt), board captions,
  a muddled opening line. Checked: every claim against the sources, every
  Ivanchuk and Rilton result against Chess-Results, the boards, photos,
  14-day phrases, the built pages' automatic links. Fixed at the source: a
  weekly online headline takes no major-event points; a teaching series
  ("... Part 1") is a column; Lichess's search is left alone for the run
  once it refuses after the pause; the X watch stops waiting for silent
  accounts after four minutes.
- 2026-12-29: drafts/2026-12-29 clean (streak 4 -> 5). Run started by the
  morning check (07:51); X watch 27/29; first batch on the Claude plan (no API
  bill, weekly quota 5%). One piece: World Rapid final day (Chess.com, FIDE
  and ChessBase merged, 115). Our own story, the first of the trial and found
  by the user: The Chess Nerd's Rilton Cup forfeit and appeal (35), from the
  appeal, the posts and Chess-Results. Guide: tournament rules. Dropped as
  covered: FIDE's Astana report. Not considered: Torch ending Stockfish's
  run in Chess.com's engine championship (0), the World Schools Team final
  (Russia rule). Rilton round 2 was skipped at first, then written the same day
  (25; user caught it). Minor: the headline used the same formula as Monday's ("Ahmad, 15 and
  Seeded 160th"), Giri's equipment complaint sat in the middle of the
  standings, "WACA" unexplained, a clumsy odds line, photo and board
  captions. Added: Carlsen's NRK reaction with its post. Player pages:
  Pranav, Lei, Carlsen (no longer rapid champion), Caruana ("reigning U.S.
  champion", wrong since So's title in October). Event page winners wait for
  the blitz on 30 December. Checked: every claim against the three sources,
  every Pranav and Lei result against Chess-Results, the board, the photo,
  14-day phrases, the built pages' automatic links.
- 2026-12-28: drafts/2026-12-28 clean (streak 3 -> 4). Run started by the
  morning check (07:52; 13 minutes, Lichess rate limits); X watch 28/29. Two
  pieces: World Rapid day two (FIDE, Chess.com and ChessBase merged, 165)
  and the women's section (ChessBase, 90). Written by hand from
  Chess-Results: Rilton Cup round 1 (15). First daily guide published (title
  cycle). Not considered: the World Schools Team quarterfinals and
  ChessBase's Sparkassen Chess Trophy (both 0). Astana
  chosen as 2030 Olympiad host: held as a draft, then published the same day
  (user's call) with FIDE's official 113-48 result; an official decision
  reported with both sides needs no hold.
  Minor: headline "Shares Open World Rapid Lead", the women's section retold
  at length in the open piece, 41.b7 not linked to the board, Lagno "among
  four" co-leaders overnight, "representing Russia since 2014" (Russia
  rule; she plays under the FIDE flag), Lagno photo year. Added: Carlsen's
  "brain fart" remark with its post, Sarayu Velpula's unbeaten run. Checked:
  every claim against the three sources, every leader's results against both
  Lichess broadcasts, both boards, photos, 14-day phrases, the built pages'
  automatic links. Fixed at the source: when the women's section has its own
  report in the batch, the open piece gives it one short paragraph.
- 2026-12-27: weekly recap clean (streak stays at 3). Started by hand right
  after the morning push; first one on Sonnet 5.6. Minor: "Our 18 stories"
  and "at the time of our story" (lines about ourselves), "Sarin won" (now
  Nihal), today's FIDE vote added, photo caption. Checked: all 18 links
  resolve and every claim against its linked article, the photo, the
  14-day phrases.
- 2026-12-27: drafts/2026-12-27 clean (streak 2 -> 3). Cron run at 06:56;
  X watch 10/29. Two pieces, both World Rapid day one: the open (Chess.com,
  FIDE and ChessBase merged, 90) and the women's section (ChessBase, 90).
  Not considered: FIDE's World Schools Team final opening report (0),
  Nakamura's 30th Bullet Brawl (skipped as a notice by the model check).
  Minor: the women's piece had a mid-2000s Humpy Koneru photo with no year
  (now Dzagnidze, 2019, a co-leader; headline names both), our own board
  though the game is on Lichess (now the Lichess one), and guessed at round
  5 pairings that were already out; the open piece repeated the women's
  results at length (cut to one paragraph with a link). Carlsen's NRK
  remarks on Niemann added with ChessBase India's post. Checked: every
  result, rating and pairing against Chess.com, ChessBase and the Lichess
  broadcast (both sections), photos, 14-day phrases, the built pages'
  automatic links. Fixed at the source: photos with Commons' automatic "No
  machine-readable author" credit (2000s uploads) count as old; when the
  Lichess search fails, the other sections of a broadcast already found in
  the run are used.
- 2026-12-26: drafts/2026-12-26 clean (streak 1 -> 2; borderline, user to
  rule). Cron run at 07:04; X watch 11/29. Two pieces: Chess.com's 3+0
  Thursday (35), ChessBase's 2027 calendar (25). Borderline: FIDE's
  EUR 14 million memorandum with Freedom Holding (Turlov's company), signed
  three days before the budget vote, scored 0. It is a press release, so
  the rules skip it as written; a controversy piece built on it, FIDE's
  budget papers and our earlier reports was held as a draft, then
  published the same day (user's call).
  Minor: 3+0 headline, "an earlier 3+0 Thursday" (a week earlier),
  "decisive" loss count, photo and board captions, board was the round 8
  Caruana-Nakamura draw the text never mentions (now Pranav-Nakamura 1-0,
  the first event's last round); calendar photo a FIDE logo (now Vidit,
  2023 winner, headline names him), lens results, two lines about the
  list, Istanbul starts today. Checked: every claim against Chess.com and
  ChessBase, all 22 Nakamura games and both final scores against
  Chess.com's game records, every calendar date, photos, 14-day phrases,
  the built pages' automatic links. Fixed: a scoring test that depended on
  the last week's articles.
- 2026-12-25: drafts/2026-12-25 clean (streak 0 -> 1). Cron run at 07:30;
  X watch 10/29. Two pieces: FIDE's Turlov-Efendioglu meeting on Turkish
  chess (50), ChessBase's Sunway Sitges final (15). Dropped as covered:
  ChessBase's/FIDE's North American Junior report (Adewumi). Minor: the
  Turkish piece's headline and opening said "tomorrow" (now dated, headline
  names Erdogmus), Russia's 2012 women's Olympiad gold cut (Russia rule),
  "He also made a forecast" after the Ramesh line (Efendioglu), the
  December rating added (2719, 21st), the photo was the 22 December one
  (now his other one), lens people; Sitges captions and social hashtag.
  Player page: Erdogmus's peak is 2731 (October). Checked: every claim
  against FIDE and ChessBase, every Jacobson and Vetoshko result and the
  board (Moussard-Jacobson 0-1) against the Lichess broadcast, Ramesh's
  contract against the federation's post, photos, 14-day phrases, the built
  pages' automatic links. Fixed at the source: slugs turn accented letters
  into plain ones ("t-rkiye" -> "turkiye").
- 2026-12-24: drafts/2026-12-24 reset (streak stays at 0). Cron run at
  07:12; X watch 26/29. Four pieces: FIDE's Total Chess Tour opener in
  Chennai (95, rescored 65), its India school nationals (85, rescored 35),
  Chess.com's Tani Adewumi GM title (21, rescored 36), Oceania's January
  calendar. Dropped as covered: ChessBase's Gashimov and Szmetan-Giardelli
  reports. No wrong facts in the text. Reset: scoring bugs put a school
  event above the day's best story ("3.5 years old" read as a prodigy aged
  5, +50; a March 2027 event took live-event points; "Earns Grandmaster
  Title" missed the title bonus). Minor: Adewumi had a generic pawn photo
  (now him and his father in 2019), the school piece a city flag (now
  Gukesh, headline names him; lens results), Chennai's Anand photo had no
  caption and the headline didn't name him, "dated yesterday", "an FIDE
  Master", board now the Lichess game (Lee-Adewumi, round 6), Oceania's
  social copy phrase repeat. Event page: Total Chess Tour next edition
  (Chennai, March 2027). Checked: every claim against FIDE, ChessBase and
  Chess.com, all nine Adewumi results and the final table against the
  Lichess broadcast, 39.c4/39...Kg7, both X posts, the calendar entries,
  photos, 14-day phrases, the built pages' automatic and missing links.
  Fixed at the source: the three scoring bugs; the Lichess broadcast
  search waits once on a rate limit instead of giving up.
- 2026-12-23: drafts/2026-12-23 reset (streak stays at 0). Cron run at
  06:57; X watch 29/29; first batch with the drafter at low effort. Two
  pieces: Chess.com's Szmetan-Giardelli Masters (75), FIDE's Circuit
  standings (15). Dropped as covered: ChessBase's Speed Chess
  quarterfinals. Resets: the Tari piece showed a park in Lima ("Alameda
  Chabuca Granda en 29 de julio") captioned "Julio Granda", with the
  headline rewritten around it (now Oro's 2025 photo and "Tari Wins in
  Buenos Aires, Oro Stops Five Points Short of 2600"); and it dated
  Erdogmus's live 2600 to 13 years 118 days in October 2024 -- Chess.com's
  table gives the published list, the live mark was two months earlier
  (checked by the birth dates). Minor: board captions, Circuit headline
  didn't name the Circuit, "a two-year label on the standings",
  Assaubayeva "has won the world blitz title before" (she is the
  defending champion). Checked: every claim against Chess.com and FIDE,
  every Tari, Oro and Granda result and the final table against the
  Lichess broadcast, the quoted moves, both boards, photos, the 14-day
  phrase check, the built pages' automatic links. Fixed at the source: a
  name's words must stand together in a photo's file name, and park,
  avenue and plaza names in Spanish and French never count as a person
  (checked against 343 photos in use: no real match lost).
- 2026-12-22: drafts/2026-12-22 reset (streak 1 -> 0). Cron run at 07:25,
  the first on Sonnet 5.6. Reset: two of three drafts were cut off
  mid-article (the Speed Chess piece had no Sindarov-Firouzja section, the
  Gashimov piece ended after the rapid) -- 5.6 used 3,457 output tokens a
  draft against 1,740 on 5.5 and hit the 4,096 limit; and Chess.com's
  17,801-character report was itself cut at our 12,000-character cap. Both
  fixed and pushed (16,000 tokens, a cut-off draft now fails; 20,000
  characters), PR closed, pipeline rerun (3,494 tokens a draft, $0.57).
  Published: Speed Chess quarterfinals (90), Gashimov Memorial final (60),
  Africa's January calendar. Dropped: FIDE's statement on late entries for
  Istanbul (50; an administrative notice the model check had skipped on
  three earlier days). Also a reset: the Gashimov photo was from the same
  UzChess Cup shoot as the 20 December piece still on the front page (now
  Erdogmus, August 2026). Minor: Speed Chess 3+1 score missing, board and
  photo captions, social copy phrase repeats, "5 Hurghada Open", Gashimov
  continent (Azerbaijan is Asia here). Event page: Nihal added to the
  players who have beaten Nakamura, semifinal pairings. Checked: every
  claim against Chess.com and ChessBase, every Niemann result against the
  Lichess broadcasts (7.5/8 against Suleymanli and Muradli, 5.5/12 against
  the rest, 1.5-2.5 with Erdogmus), the 20...Qb6 line, both boards, both X
  posts, all calendar entries, the photos, the built pages' automatic
  links. Fixed at the source: "late entries" headlines are notices; "held
  the balance" no longer reads as a draw in the board check.
- 2026-12-21: drafts/2026-12-21 clean (streak 0 -> 1). Cron run at
  07:00; X watch 11/29. Two pieces: ChessBase's Karen Asrian Memorial
  (Sargsyan, 20) and Finek-Navara match (15). Dropped as covered: seven
  sources we already published from, including ChessBase's Gashimov
  day-one report. Skipped as press releases: the Kasparov Chess
  University Cup and, again, ChessBase's Wijk aan Zee withdrawals
  (put to the user on 20 December, no answer yet). Minor: Asrian
  piece's social copy ended on Sargissian finishing last, and a line
  called his last place "awkward" given his Turin link to Asrian (cut);
  "the game ChessBase annotated" (a line about the source); board
  captioned (round 9, Sargsyan-Andriasian draw). Finek piece "on
  Thursday" in a Monday piece (now 17 December), lens
  historical-parallel -> results, "a neat piece of staging" and an
  off-topic ratings-explainer link cut, board was game 5, Navara's only
  win (now game 4, Navara-Finek 0-1, from ChessBase's game file, linked
  from "won game four"), Navara photo year (2022 Olympiad). Checked:
  every claim against ChessBase (all ten final scores, 2640/2622, the
  day-one and round 6-9 story, Asrian's dates, titles and wins; the six
  game results, colours and move counts, 15+5, Hotel Julis, the venues,
  the visitors list, 2005/2007/2008-2010/2019, Matocha's 2027
  forecast), both photos, the built pages' automatic links. No X posts
  (only ChessBase's own relays; none embedded in either source).
- 2026-12-20: weekly recap clean (streak stays at 0). Started by hand
  right after the morning push. No fixes needed. Checked: all 21 links
  resolve to this week's published pieces and every claim against its
  linked article (Anand's peak form/flexibility/practical decisions, 21
  years and two days, fourth on the list, Shevchenko 16 December,
  13.5-8.5 and $6,555.40, Nihal four down and 6.5-1.5, 14-7, 16.5-7.5,
  12.5-10.5, Usov and Xiao, 242 and 34 games, Niemann and Tabatabaei
  after day one, Lodici and Zimina, 15 of 36 and two-thirds, 29
  countries, blitz 13-14 December, five of twelve golds, Begmuratov,
  Turlov's settlement talks, Speelman's "last refuge of a scoundrel" (in
  his column), the four calendar leads, Istanbul 26-30 December and
  over EUR 1 million); the photo (Sindarov, 2024 Olympiad); the 14-day
  phrase check.
- 2026-12-20: drafts/2026-12-20 reset (streak stays at 0). Cron run at
  05:58; X watch 29/29. Three drafts: Chess.com's Bullet Brawl (Woodward's
  34-game streak, 30), ChessBase's Gashimov Memorial preview (15), South
  America's January calendar. Dropped as covered: five sources we already
  published from. Skipped as a press release: ChessBase's "So and Erigaisi
  join Wijk aan Zee field as Sindarov and Firouzja withdraw" (the
  no-exceptions rule; put to the user). Reset: the calendar piece gave
  Monaco's European Women's and Senior Rapid & Blitz championships their
  own section (the data files them under Ecuador; cut). Minor: the
  Gashimov piece, a preview published after day one, now leads with the
  day-one standings from the Lichess broadcast (Niemann and Tabatabaei
  3.5/5; Erdogmus, Sadhwani, Suleymanli 2.5; Muradli 0.5), headline "Niemann
  and Tabatabaei Share the Gashimov Memorial Lead After Day One", board now
  Erdogmus-Niemann rapid round 2 0-1 (was Gashimov-Stellwagen 2009 with a
  "*" result), photo year 2026; calendar "a children's event" for the Baby
  Ajedrez field, two lines about the data, social copy's "chess
  tournaments in January" (14-day repeat); Bullet Brawl board caption
  (Nakamura-Woodward, their first meeting, 1-0 in 27), photo year. Checked:
  every claim against Chess.com and ChessBase (242/232/172/165, 34 games,
  15 GMs and four IMs, 7.5/11, 3662 on 27 March, 26/30, move 27,
  26.Rxe5!!, Zherebukh, 3/4, 78 and 29 wins, Woodward's 2, prizes, 228
  players, 26 December; every Gashimov rating, format, date, past winner,
  the 2025 tiebreak, the Stellwagen monument), every day-one result
  against the broadcast, all calendar entries against the data, all three
  photos, the built pages' automatic links. Fixed at the source: calendar
  pieces skip listings whose name puts them in another continent
  ("European", "Asian", "African").
- 2026-12-19: drafts/2026-12-19 reset (streak 1 -> 0, user caught it):
  my review edit emptied the Carlsen piece's game file, so it went out
  with no board (see the acceptance streak). First logged as clean
  (borderline). Cron run at 05:59; X watch 21/29, its reads saved in
  data/x-posts.json for the first time. Two pieces: Chess.com's Speed
  Chess quarterfinal Carlsen-Abdusattorov merged with ChessBase's live
  page (90), Chess.com's 3+0 Thursday (30). Dropped as covered: the
  Shevchenko and Turlov sources (already ours) and ChessBase's R16 round-up.
  Borderline: "This was a rematch of sorts after the previous day's Round
  of 16" (they hadn't met; both had doubled their opponents' scores) and
  the 3+0 piece's "The younger winners each had to get past him" (both
  lost to Nakamura and won anyway) -- both rewritten. Minor: board
  captions (5+1 game 1, Carlsen-Abdusattorov 0-1, the 31.g4 game; first
  event round 7, Nakamura-Bortnyk 1-0), photo years. Checked: every claim
  against Chess.com and ChessBase (segment scores, $11,576.09/$3,423.91,
  13%, "a bug", 31.g4?, 97 accuracy, game 4 on time, Game of the Day,
  24...f5!/24...Qc6?, Sachdev, 58...Rd8!, four knights, mate in one, the
  disconnect and 11 minutes, 26...Rxd5??/28.Nd6!, 45...Kg7??, quotes,
  trained before Total Chess, CCT, 21 December schedule, Move Cup; every
  3+0 result, round and score), both photos, the built pages' automatic
  links. Not drafted: FIDE's statement on late entries for Istanbul
  (skipped as a notice by the model check) and Chess.com's Freestyle
  qualifiers (-10, weekly online).
- 2026-12-18: drafts/2026-12-18 reset (streak stays at 0). Cron run at
  06:22. Three drafts: Chess.com's Speed Chess R16 Carlsen-Movahed and
  Abdusattorov-Keymer (90), its Turlov SEC-settlement interview (35),
  North America's January calendar. ChessBase's Keymer-Abdusattorov live
  preview dropped as stale; Chess.com's Improvement Challenge skipped as a
  promotion. Reset: "Carlsen picked Abdusattorov as only a slight
  favorite in that match" (Carlsen-Abdusattorov) -- Carlsen's pick was
  for Abdusattorov-Keymer (cut; now his eight-game streak). Borderline,
  user to rule: ChessBase's "Kirill Shevchenko apologises" (Sindarov's
  second, banned for cheating in 2024) scored 0 and was not considered.
  Minor: calendar "Copa Gambito del Otoño" (the data says Otoao, Utuado's
  Taino name), calendar social copy's "North America's chess tournaments
  in" (a 14-day phrase repeat); board caption (5+1 game 7,
  Carlsen-Movahed 1-0, the 12.h4 game; PGN dated 16 November by
  Chess.com, set to 17 December), Carlsen photo year. Checked: every
  claim against Chess.com (91 percent, 6.5-0.5, stalemate, 47.Kf2!!,
  31 moves, 12.h4!!, 4.5-2.5, zombie/Australia, 23.Nxd3!!, the rook,
  9-5, 5-2, 5+1 5-2, 93.Re7, Giri, 48.a6?, 6.5-2.5, eight in a row,
  $50 million "made up", Istanbul, London 5 February; every Turlov quote,
  date and figure, €18.9/28.4/34.2 million, CySEC 9 December, Bangkok
  25-28 December, 27 December), all 20 calendar entries against the
  data, all three photos, the built pages' automatic links.
- 2026-12-17: drafts/2026-12-17 reset (streak stays at 0). Cron run
  at 06:59. Three drafts: Speelman's column (80), ChessBase's essay on
  Sindarov's age among champions (25), Chess.com's Sindarov-Caruana Speed
  Chess R16 with Lazavik-Praggnanandhaa (20). Chess.com's Anand verdict
  dropped as covered. Resets: the Speelman piece's photo was Yahli
  Sokolovsky about 2017 (over the 8-year rule while Speelman's own photo
  exists; now JonSpeelman24); the essay's board and "7½-5½" link were
  unrelated (removed); the Speed Chess piece placed "Lazavik led by five"
  after a 6.5-0.5 section (he led by seven) and tied 31.Red1?? to Game 12
  of the title match (it is Caruana's move in the board game). Minor:
  Speelman video line, board caption (Sokolovsky-Domin, London round 6);
  Speed Chess: three Giri X posts cut (rule: two opinions; one was his own
  video plug), a muddled prediction clause, board and photo captions.
  Checked: every claim against ChessBase and Chess.com (prizes, section
  scores, 7/8, Naroditsky Memorial, Evans Gambit, f7 knight, six pawns,
  Game of the Day, 24...e5!!, 22.Nxb7?, 60-move wins, CCT 5th/13th,
  London in February, schedule), every age against ChessBase's tables,
  boards, photos, the built pages' automatic links.
- 2026-12-16: drafts/2026-12-16 reset (streak stays at 0). Run started
  by the morning check (07:52; it took about 13 minutes). Three drafts:
  ChessBase's Anand video review (45), FIDE's Cairo U7-17 blitz results
  (40), Asia's January calendar. Chess.com's Istanbul piece was dropped as
  covered by yesterday's preview; the Vitiugov interview (15) missed slot
  3 (needs 20). Reset: the Anand piece's Game 6 board was linked from the
  Game 5 sentence ("played Qd2, missed Ra5 and lost on the spot"; link
  moved to Game 6's "fell two points behind", board captioned). Russia
  rule: the Cairo piece had a "Kazakhstan, Russia and the rest" heading,
  "Russia's three golds were ...", a "(RUS)" label and Russia in the
  social copy (cut; the complete list of gold-winning countries kept).
  Minor: Cairo photo a FIDE logo next to Monday's FIDE logo (now
  Begmuratov, a double winner, from our store; headline names him);
  Anand photo year, a hedged closing line; calendar FOBISIA named as a
  schools championship, a line of advice on the two Delhi events cut.
  Checked: every claim against ChessBase's video summary (each game,
  Qd2/Ra5, Qe2, Rxd3, Qe6, Chennai Masters, 2013, the Candidates path),
  every Cairo podium against FIDE's table (36 places, the three doubles),
  all 20 calendar entries against the data, all three photos, the built
  pages' automatic links. Fixed at the source: a "#game-embed" link whose
  sentence names piece moves, none of them in the board's game, is
  removed and listed in the PR report.
- 2026-12-15: drafts/2026-12-15 reset (streak stays at 0). Run started
  by the morning check (07:52). First run: ChessBase's "Who is the best
  chess player in the world?" (a ratings analysis, 25) was dropped by
  the 12-13 rule as an overtaken Game 11 report, and the X watch crashed
  on the Nihal piece ("Extra data"). Both fixed and pushed, the first PR
  closed and the pipeline rerun. Resets: the wrongly dropped story (a
  pipeline bug); two missed stories, scored 0 -- FIDE's Turkish
  Championship (no "national" in the text; now 15, still under today's
  slot-3 bar of 20) and ChessBase's European Rapid, Blitz and Fischer
  Random titles (Lazavik, Kollars, Navara; no signal covers continental
  championships -- put to the user); the Istanbul headline "Carlsen
  Defends Two Titles as World Rapid and Blitz Opens in Istanbul" (it
  starts on 26 December; now "Carlsen Will Defend Both Fast-Chess Titles
  in Istanbul From December 26", slug renamed before publishing). Minor:
  Istanbul piece's rating-gaps aside cut, Sindarov "may skip Istanbul"
  added from Chess.com, photo caption year; Nihal piece "our Game of the
  Day" (Chess.com's), board caption (5+1 game 6, Niemann-Nihal 0-1),
  photo year (2019); ratings piece's line about ChessBase and an
  unhedged Carlsen guess. Checked: every claim against FIDE, Chess.com
  and ChessBase (dates, €1 million, formats, every name in both fields,
  Doha titles, Assaubayeva 2021/2022/2025, Erdogmus 156th to 15th and
  17th, commentators; every Nihal segment score, game and quote, prizes,
  CCT, schedule; the ratings history, 2882, Altucher's figures, 2700chess,
  Sindarov fourth on the December list), Ibarra Jerez's and So's posts,
  all three photos, the built pages' automatic links. Fixed at the
  source: X watch reads the first JSON object; extending or dropping a
  round report needs a headline naming a round, game, day or stage; the
  national signal reads "<Nationality> (Chess) Championship" headlines
  (continental names excluded; of 151 past candidates only the Italian
  Championship matched).
- 2026-12-14: drafts/2026-12-14 reset (streak stays at 0). Run started
  by the morning check (07:52). First run drafted only Europe's January
  calendar: FIDE's Italian Championship result and the World U7-17
  Rapid both scored 0 and were dropped unseen (missed stories: "second
  national title" didn't match the national signal, and the age-group
  worlds rule wanted a winner word after "World U7-17", FIDE wrote
  "dominate" before it). Fixed and pushed, the first PR closed and the
  pipeline rerun (Italian 15, U7-17 30; then 15, user's call: rapid
  age-group worlds count like a national title). Also a reset: the Italian piece
  said Zimina, with Black in the Armageddon, "had to win outright"
  because Black has draw odds (a draw was enough; fixed). Minor: a
  speculative closing line on Viti and one on Lodici's nerve cut, photo
  and board captions (final rapid game 2, Moroni-Lodici, drawn in 200
  moves); youth piece's website line cut; calendar Bošnjaci "starts the
  month" (four events start on the 2nd), the White Tower line, Nuorten
  SM named as Finland's youth championship. Checked: every claim against
  FIDE (Spilimbergo, 2-12 December, 16-player knockout, every match and
  tiebreak, 200 moves, 7/9, Sedina; all 36 medals, the table, every
  podium score) and all 20 calendar entries against the data; the board,
  the Lodici photo (2026 Olympiad), the built pages' automatic links.
  Russia kept in the youth piece's complete medal table (complete list).
- 2026-12-13: weekly recap clean (streak stays at 0). Started by hand
  right after the morning push. Minor: the opening listed last week's SEC
  complaint as this week's news (now "the fallout from"), the headline's
  "FIDE Faces a Leadership Crisis" (now "as Germany Moves Against
  Turlov"), the no-confidence vote added to the German line, social copy
  "Our weekly recap covers" (a 14-day phrase repeat). Checked: all 17
  links resolve to this week's published pieces and every claim against
  its linked article (43 and 68 and 33 and 69 moves, 6-4/6-5/7-5/7½-5½,
  Van Zyl, the Fan Zone, Spiegel and the SEC timing, Novikov on 6
  December in Thailand, 63rd/52nd, Varanasi/Hyderabad, 9/10 with no game
  between them, 12-11 from 8.5-3.5, 260/103, 95, 396 over two days,
  Vikings 20-22 November); the photo (Sindarov, 2024 Olympiad).
- 2026-12-13: drafts/2026-12-13 reset (streak stays at 0). Run started
  by the morning check (07:52; no cron yet). Four drafts: ChessBase's
  Vidonyak interview (80), Chess.com's "11 Conclusions" (55), FIDE's CERN
  closing ceremony (50), Nakamura's Bullet Brawl record (40). Resets:
  "11 Conclusions" (it named Game 11) was extended with Games 12-13 from
  the broadcast and headlined "Sindarov Draws Game 13 and Wins the World
  Championship", a second title report two days after ours (dropped);
  the Vidonyak piece linked "In the game he lost" (Game 11) to the Game
  12 board (link moved to the Game 12 queen-sacrifice win, captioned).
  Minor: CERN piece "a pleasing coincidence" (the two books are the
  players' countries), "Opening preparation decided a good deal of the
  13 games" (Vidonyak: none was decided by it), a line about the source
  on Turlov and the SEC, eventResult on a ceremony piece, caption years,
  board caption; Vidonyak "to be decided on 11 December" (past);
  Nakamura social copy "Chesscom", an unsourced "reputation for squeezing
  flags", photo and board captions. Checked: every claim against
  ChessBase, FIDE and Chess.com (eight or nine moves, Rc1 vs Nh4, h4,
  three camps of five hours, four seconds, Vitiugov, Madaminov,
  Assaubayeva, the Prime Minister's call; Globe, Palais des Nations,
  Bodmer, Berchtold, Faycal, Bodmer of Cologny, Turlov, anthem, dates;
  260/157/155/153, 19 and 31 streaks, 68 wins and four losses, Terry 38
  moves, 17.hxg6!! in 26 moves, 0.1 seconds, 78/29/32/17/15, prizes,
  Bolat, Oberoi, 19 December), all three photos (Sindarov twice, two
  different shoots; Nakamura 2026), the boards (Game 12 Gukesh-Sindarov
  0-1; Nakamura-Maghsoodloo 1-0), the built pages' automatic links.
  Fixed at the source: a round report whose newer rounds we have
  already published (a board from the same broadcast at or past the last
  finished round) is dropped, not extended. Not fixed: a "#game-embed"
  link on a sentence naming no game number or player ("the game he
  lost") isn't checked against the board.
- 2026-12-12: drafts/2026-12-12 reset (streak stays at 0). Run started
  by the morning check (07:51). Chess.com is back through the Worker (24
  candidates, a week's backlog); X watch 24/27. The cross-day duplicate
  check crashed ("Extra data": the model wrote more after its JSON) and
  kept everything; the old Game 10-12 and title reports were outscored,
  so no duplicate was drafted. Four drafts: Praggnanandhaa's 12-11
  comeback against So (Speed Chess R16), FIDE's Sindarov interview, two
  3+0 Thursday wins for Nakamura, the London Super Rapid. Resets: the
  interview was "extended" with Games 7-13 from the broadcast (it named
  Game 6) and given the 11 December headline "Sindarov Draws Game 13 and
  Wins the World Title" (rewritten back as the interview, "Sindarov on
  His Team, His Rook and the Game He Gave Back", match section and
  eventResult cut); a missed story: Chess.com's "3 0 Thursday" (no plus)
  dodged the weekly-online penalty and took event-page and live-event
  points from a passing World Championship mention (100; really 15), so
  Faustino Oro's youngest-ever Argentine title (50) missed slot 4. The
  Nakamura piece was dropped and Oro's written by hand from FIDE and
  Chess.com (every result against the Lichess broadcast; board round 4,
  Peralta-Oro 0-1; player page highlight added). Minor: Pragg piece
  "one step from the live Semifinals" (the winner reaches them), "So
  later missed with 20...g6??", Tata photo uncaptioned; Shevchenko's
  2024 cheating ban (GM title stripped, three years, one suspended) added
  to the interview from Chess.com's team piece; London Super Rapid photo
  year. Flagged: the Super Rapid (5-6 December) is six days old, late
  because Chess.com was blocked. Checked: every claim against Chess.com
  and FIDE (section scores, $6,182.07/$1,942.93, 31.Nf7+??, 20...g6??,
  12.Ng5!!, 94 moves, 30.h4?, 29...Kh8??, 24 seconds, Norway/GCT, CCT
  eighth, Lazavik; the interview's quotes, team and roles; 786 players,
  15+10, £35,000, every round named, 25.Rd3? at ply 49 of the
  Niemann-Carlsen game, 2702), all photos, the built pages' automatic
  links. Fixed at the source: the duplicate check reads the first JSON
  object only; later rounds are added to results/drama pieces only;
  "3 0 Thursday" is a weekly online series, weekly series get no
  event-page points, and the Speed Chess Championship counts as online.
- 2026-12-11: drafts/2026-12-11 reset (streak 6 -> 0). Run started by
  the morning check (07:51). Chess.com failed: the FETCH_PROXY_URL secret
  has no scheme (fixed in code: https:// is added). Three drafts: FIDE's
  title report merged with ChessBase (30), Daniel King's Game 13 video
  (100), Oceania's November calendar. Resets: two Game 13 pieces (King's
  "final game" analysis wasn't merged: FIDE's report names no game
  number, its merged ChessBase source says "game thirteen"; King piece
  dropped, its link added as a source); "Gukesh pulled himself together
  ... 45.Qd7 and 48.Nd8" (FIDE's "the challenger", Sindarov; White's
  moves); the photo was from the same 2024 Olympiad shoot as the Game 12
  piece still on the front page (now Sindarov's MiroJP portrait). Minor:
  social copy "a pawn grab on move 55 let him off" (now Gukesh missed
  56...Bf8!). Event page: 2026 note "beat Gukesh Dommaraju 7½–5½", "Only
  19 players", the body's 2026 line and photo (Sindarov, champion 2026)
  updated by hand; player page edit checked. Added under the X rule
  (pipeline): Carlsen's congratulation. Checked: every claim against
  FIDE and ChessBase (69 moves, five hours, Kosteniuk and Fernandez,
  Alapin, move 9, 18.Qe2?!, 24...c5, 25-minute edge, 28.g4 and 40
  minutes, 28...a5/28...Bc1, 42.Qe2, 55.Qxd1 line, eleven minutes,
  56...Bf8!, 59.h4, 66.f4, Müller, 2021 Dubai, Singapore 2024, ages,
  quotes, seconds, grandfather, closing ceremony), the board (Game 13),
  all calendar entries against the data, both photos, the built pages'
  automatic links. Not drafted, scored 0: FIDE's Indian National
  Championship (Gupta, Rakshitta Ravi), the WFCC Grand Prix final and
  the World U7-17 Rapid & Blitz start. Fixed at the source: the same-game
  merge reads game numbers of already-merged sources and spelled numbers
  ("game thirteen").
- 2026-12-10: no drafts; clean (streak 5 -> 6; borderline, user to
  rule). Run started by the morning check (07:51); Chess.com 403, r/chess
  403; a rest day in Geneva. Three candidates, all scored 0: FIDE EDU's
  year review, ChessBase's "Chess for an Unknown Mind (2)" and its
  obituary of GM Igor Novikov (1962-2026) -- the obituary lost the
  generic "grandmaster" keyword in the 2026-12-08 rework (obituaries had
  scored 43-52 and were published). Borderline: a missed story (cf. the
  2026-10-29 Clutch day two miss). Written by hand from ChessBase ("Igor
  Novikov, Who Coached Lenderman and Krush, Dies at 64"); every fact
  checked against ChessBase and Wikipedia (dates, Kharkiv, Thailand,
  titles, Soviet and Ukrainian results, Olympiads, US opens, 2614 in July
  1999, top 100 2000-2003, students, senior golds 2023-2026 and the 2026
  team). Photo: Commons has only a 113px photo of Novikov (and namesakes),
  so Lenderman's 2011 photo from our store (a student named in the
  headline; captioned with its year). Fixed at the source: a titled
  player's obituary (a "(YYYY-YYYY)", "dies", "in memoriam" headline with
  a title in the opening) gets +20; then +15 (user's call: slow days
  only, slots 3-4 need 20 unless other signals add up).
- 2026-12-09: drafts/2026-12-09 clean (streak 4 -> 5; borderline, user
  to rule). Run started by the morning check (07:51). Chess.com 403
  again; r/chess 403. Two pieces: FIDE's Game 12 report merged with
  ChessBase's report and Daniel King (115), Africa's November calendar.
  ChessBase's Game 11 report dropped as covered; FIDE's Staunton-pieces
  item skipped as a promotion. Borderline: "Gukesh later admitted he lost
  his sense of danger with 18.f3 and let his wish to win affect his
  judgment" -- he admitted the first; the second is FIDE's reading (now
  attributed to FIDE). Minor: photo caption year, Gukesh's "I'll come
  back again and keep trying" added, "after Wednesday's rest day"
  (today); calendar tense for the finished USSA and Botash events.
  Checked: every Game 12 claim against FIDE and ChessBase (Petrov in
  games 4/10/12, 5.Nc3, 6...Nc6, 7...Bf5, 8.Qd5 novelty, 10...a6, 20
  minutes, 13...O-O-O, 14 knight exchange, 18.f3, 23.Reg1/23.g5, 35 vs
  ~70 minutes, 25.Kc1?! 26.Kd2?, 26...Be5, 31...Bd7, 33...Qe2+, birthday
  history, the three Black-wins matches, Leko, Svidler, Game 13 time),
  every move against the Lichess game, all calendar entries against the
  data, the photo, the built pages' automatic links. No X post added
  (no party post; the opinions were not top names or were dated).
- 2026-12-08: drafts/2026-12-08 clean (streak 3 -> 4). Run started by
  the morning check (07:51). Chess.com 403 again; r/chess 403. Two
  pieces: FIDE's Game 11 report merged with Daniel King (130), FIDE's
  Freestyle Worlds postponement (15). Minor: Game 11 photo retitle "Make
  It 6-5 in Geneva" (read as a Gukesh lead; the checker had rejected it;
  now "Gukesh Dommaraju Grinds Out His First Win and Cuts Sindarov's Lead
  to 6-5"), "Game 12 on Tuesday, with a rest day to follow" (no rest day
  in FIDE's report; Game 12 is today), Tata photo captioned solo, 68
  moves added; Freestyle headline "Event Co-Launched by Carlsen" reworded,
  speculative lines and a line about the company's own figure cut,
  Carlsen photo year. Added under the X rule (pipeline): Giri's
  engine-commentary jab. Checked: every Game 11 claim against FIDE (1.Nf3,
  Ramseier and Euler 1759, 11.b3/11...g5 and 15 minutes, the doubled
  pawns, d6, 39.g4, 41.Rh2/41.Qe4, 41...Qb7, 42.Qe6 line, 54.Rc4 vs
  54.Ke2, quotes, Howie's seminar), every Freestyle claim against FIDE's
  statement, both photos, the built pages' automatic links.
- 2026-12-07: drafts/2026-12-07 clean (streak 2 -> 3; borderline, user
  to rule). Run started by the morning check (07:51). Chess.com's RSS
  answered 403 again (the other feeds carried the run); r/chess 403.
  Two pieces: FIDE's Game 10 report merged with ChessBase's report and
  Daniel King (130), South America's November calendar. Borderline: Game
  10 "After the failed 1.c4 in Game 9" -- Gukesh had Black in Game 9;
  the 1.c4 was Game 8 (fixed). Minor: "30.Bc4, 33.Rh7 and 34.Ka2 looked
  hesitant" (FIDE: 30.Bc4 hesitant; ChessBase: the others inaccurate),
  Gukesh photo uncaptioned; calendar headline "November's Biggest
  Classical Field in South America" (the list is notable events only;
  now "Mar de Ajo Open Draws 95 to Top South America's November List").
  Added under the X rule (pipeline, first top-name opinion): Giri's
  "can't fault Gukesh" post. Checked: every Game 10 claim against FIDE
  and ChessBase (43 moves, 8.Qe2 and the 8.Qd2/8.Bd3 alternatives,
  9...Rb8, 15.Qh2, 16...Bf6, 18 minutes and 17.Ng5!, 18.Rxd1, "a billion
  choices", 18...Rfe8, 23...g5!/23...Qe5, 24.Be4, 25.a4 vs 25.f4 after
  15 minutes, 27.a4?!/27.Bxc6, 2 vs 10 minutes, 39.f6! in 30 seconds,
  38...Re5, the light-square checks, quotes, Game 11 time), the board,
  the photo (Gukesh; not on the front page), all 20 calendar entries
  against the data, the built pages' automatic links.
- 2026-12-06: weekly recap clean (streak stays at 2). Started by hand
  right after the morning push. Minor: "a legal story landed on FIDE's
  doorstep on Saturday" (the SEC filed on Friday), a line about Daniel
  King's video (a line about a source), Abdusattorov's 7/9 added.
  Checked: all 19 links resolve to published pieces and every claim
  against its linked article (47 moves with White, move 31, 25 moves
  with Black, 48-move draw, 41 moves twice, 5.5-3.5, 3/4 and 4/5 in
  London, Yip's 2480, Reeves and £25,000/£100,000, 2804 and 12 points,
  the cadet titles, WSTC dates and venue, 275/388/272 fields, 23 teams);
  the photo (Sindarov, 2024 Olympiad); the 14-day phrase check.
- 2026-12-06: drafts/2026-12-06 clean (streak 1 -> 2). Run started by
  the morning check (07:51). One piece: ChessBase's Brazilian Corporate
  Team Championship (28). Dropped as already covered: ChessBase's Game 9
  and London final reports. Skipped: the Game 10 viewing notice, two
  ChessBase product items. Not considered (scored 0, weekly online
  series): Nakamura's eighth straight Titled Tuesday win. Minor: the
  photo retitle "Arte CEO Pablo Acosta Wins First Title as a Player at
  Team Event" (the checker had rejected it; now "Acosta's Arte & Lógica
  Sweep Brazil's First Corporate Team Championship"), photo caption year,
  a filler Swiss-system line cut, a sub-heading. Checked: every claim
  against ChessBase (dates, 23 teams, standings and tiebreaks, lineup,
  5½ and 4½, titles, Mecking 1977, the Kids team, the women's title),
  the photo (Commons "Xadrez 2024", used in a pt.wikipedia draft on
  Acosta), the built page's automatic links.
- 2026-12-05: drafts/2026-12-05 clean (streak 0 -> 1; borderline, user
  to rule). Run started by the morning check (07:51; drafting took about
  15 minutes). Chess.com's feed answered again; r/chess now 403s (no
  fan-buzz bonus). Five drafts: FIDE's Game 9 report merged with
  Chess.com and Daniel King (130), Chess.com's London Classic final
  (124), Chess.com's 3+0 Thursday (75), Chess.com's SEC charges against
  Turlov and Freedom Holding, North America's November calendar. Held
  (allegations), then published on the user's call (see the acceptance
  streak). Borderline: Game 9 "8.h4 and 9.g4 (7.h4 and 8.g4 in
  Chess.com's numbering)" -- FIDE's slip; the game has 7.h4 and 8.g4
  (fixed, the bracket about the source cut). Minor: London "four points
  up in the field after five" (Chess.com's garbled "led ... by four
  points"; now "led after five rounds"), an unnamed "He started with half
  a point" (Samunenkov), an analysis paragraph ("no tiebreak to lean on")
  and "a point the report does not settle" cut, the organiser's Super
  Rapid promo post removed, board caption added (Challengers round 9,
  Svane-Yip 1-0); 3+0 "the Russian" for Nepomniachtchi (Russia rule),
  Nakamura photo captioned, board caption added (second event round 8,
  Carlsen-Nakamura 1-0); calendar "main Fallsview Open" (the Challengers
  section), "several six-day events" in Cuba (two). Added under the new
  X rule by hand: Giri's Sindarov "scouting report" jab on Game 9 (the
  model listed it instead of adding it; prompt tightened). Checked: every
  Game 9 claim against FIDE and Chess.com's saved text (all moves against
  the Lichess game), every London and 3+0 claim against Chess.com's saved
  text, the London board and event/player page edits, all 20 calendar
  entries, the photos (the Game 6 piece's Sindarov photo is only in the
  front page's text-only popular box), the built pages' automatic links.
  Chess.com still refuses our fetch tool, so its articles were checked
  against the text the pipeline ingested.
- 2026-12-04: drafts/2026-12-04 reset (streak 2 -> 0). The 01:52 cron
  run failed: Chess.com's RSS answered 403 and the ingest stopped (fixed
  and pushed before the batch: each news feed may fail alone; Chess.com
  was still 403 on the morning run). Run started by the morning check
  (07:52). One piece: Game 8, Daniel King's video page (a stub) merged
  with FIDE's full report (130); the board came from the Lichess
  broadcast (the sponsor-word search fix worked). Reset: the draft said
  Gukesh was "by his own account afterwards, close to a safe draw, and he
  stepped away from it", and the headline "Passes Up a Safe Draw" -- FIDE
  says 20.Rxd8+ was an easy draw he missed (both players overlooked
  20...Bd2!); no source has him saying he stepped away. Now "Gukesh
  Misses 20.Rxd8+ but Holds Game 8 and Stays Two Points Down". Minor:
  social copy "20.Bf3 gave Sindarov the initiative" (could have), the
  Tata photo captioned solo (now "(left) against Arjun Erigaisi in
  2023"), FIDE's report now the lead source (the King page has no game
  detail). Checked: every claim against FIDE (41 moves, 1.c4 c5 2.b3,
  5...Bxf3, Na3-c2/d4, 12...d5, 14.0-0-0, 15...Qa8, the Game 3 parallel,
  20.Rxd8+ / 20.Bf3 / 20...Bd2! / 20...e6, the pawn sacrifice, Game 9 time,
  Valovaya and Stoettinger, the Fan Zone), the board, the photo, the
  built page's automatic links. Fixed at the source: a merged story is
  led by its fullest report when the lead's text is short.
- 2026-12-03: drafts/2026-12-03 clean (streak 1 -> 2; borderline, user
  to rule). Run started by the morning check (07:52). Three pieces:
  FIDE's Game 7 report merged with ChessBase's report, Daniel King and
  Chess.com (130), ChessBase's Rachel Reeves / Bodhana funding piece (24),
  Asia's November calendar. ChessBase's "Remembering Vlastimil Hort"
  (the second Hort Memorial rapid; Hort died in May 2025) was skipped as
  a press release, correctly. Borderline: Game 7 "Gukesh must still
  outscore Sindarov by two over the remaining games" (that only forces
  tiebreaks; now says so). Minor: Sindarov's Caruana comparison given as
  a paraphrase ("far more unpleasant") -- now his Chess.com quote;
  Gukesh photo uncaptioned; Reeves "a former Chancellor" (ChessBase says
  both "Former Chancellor" and "Chancellor"; now "who has served as
  Chancellor of the Exchequer"), a line about the source, the London link
  text "Aronian's lead after five rounds" (round 6 has been played);
  calendar: a Kardzhali (Bulgaria) event in the Asia list -- the calendar
  data gives its country as Turkiye -- cut, a 0-player duplicate
  President Cup listing cut, the Phu Tho schools event described as one.
  Added under the X rule (pipeline): CSC's and Reeves's own posts.
  Checked: every Game 7 claim against FIDE, ChessBase and Chess.com
  (48 moves, 7.a3 after 20 minutes, 6...Ng6 after 12, 18.f4, 27.dxc5 vs
  27.c3, 27...Rd5, 19 of 33 minutes, 28.e6 Re5 29.Nc3 30.Ka2, 17 vs 10
  minutes, 35.Rg8+ Bf8 36.Rg2, 38.Nd7, 41...f2, quotes, Game 8 time and
  venue, Forrest, Kosteniuk's 20 games), every Reeves claim against
  ChessBase, all calendar entries against the data, the photos, the built
  pages' automatic links. Fixed at the source: the Lichess broadcast
  search also tries the event name without a leading sponsor word
  ("Salesforce FIDE World Championship Match 2026" found nothing, so
  Game 7 got our own board, not the Lichess one).
- 2026-12-02: drafts/2026-12-02 clean (streak 0 -> 1). Run started by
  the morning check (07:52). Two pieces: ChessBase's Sicilian Dragon
  history (80) and FIDE's World Schools Team Championship Grand Final
  (23). FIDE's December rating-list story was dropped as already covered
  (coverage check); the rating-list step saw December covered. Minor:
  Dragon headline "Sindarov Takes a 4-2 Lead With the Hyperaccelerated
  Dragon" read as a day-old result (now "From Wyvill in 1851 to Sindarov
  in Geneva: A Short History of the Dragon"), social copy and two lines
  talked about the source, Maroczy "faced it with Black in 1904" (one of
  the first to), "his second full point" (second win in a row);
  Sindarov's "one game or two" quote added; WSTC "FIDE's own closing
  line" reworded. Checked: every Dragon claim against ChessBase (Wyvill,
  Dus-Chotimirsky, Paulsens, Pillsbury, Korchnoi-Karpov 1974, Larsen,
  Maroczy, Miles, Jones, Kasparov 1995, Carlsen, Rossolimo), every WSTC
  claim against FIDE (venue, dates, stages, format, time control,
  schedule), the board (Game 6, 2...g6), both photos, the built pages'
  automatic links.
- 2026-12-01: drafts/2026-12-01 reset (streak stays at 0). Run started
  by the morning check (07:51). Four drafts: FIDE's Game 6 report merged
  with Daniel King and Chess.com (130), Chess.com's London rounds 2-5
  (129), ChessBase's Game 6 report (110), Europe's November calendar.
  Resets: two Game 6 pieces -- ChessBase's "World Championship Game 6"
  wasn't recognised as the title match FIDE's "Salesforce FIDE World
  Championship Match 2026, Game 6" named, so the same-game merge missed
  it (dropped; its Kasparov post, Carlsen's "Neither", Leko, Nakamura's
  verdict, the 2013 parallel and the four-Whites arithmetic folded into
  the FIDE piece, ChessBase added as a source); the London piece's
  Aronian photo was from the same Tata 2023 shoot as Saturday's London
  piece, still on the front page (now Abdusattorov in 2025; the headline
  names him); and the calendar piece gave two St. Petersburg sections run
  by the Russian Chess Federation their own section (Russia rule; cut).
  Minor: London "Only Ivanchuk has also stopped Aronian" (McShane drew
  him too), Samunenkov's round-two draw left out of "then beat ... in
  consecutive rounds", "mated seven moves later", Jones "short of time"
  (under pressure on the clock and board), board caption added; Game 6
  "15.Qe2 was then a mistake" given as ours (FIDE's), 19...Na5 reasoning
  now Sindarov's own quote; calendar's Cap Negret (65+) and Heringsdorf
  shown as ordinary opens. Checked: every Game 6 claim against FIDE,
  ChessBase and Chess.com (moves, clocks, quotes, history), every London
  result and score against the Lichess broadcast (rounds 1-5), all
  calendar entries against the data, all photos, the built pages'
  automatic links. Fixed at the source: "World Championship Game N" /
  "World Chess Championship" headlines name the title match (not the
  women's); calendar pieces skip events held in Russia or run by Russian
  federations.
- 2026-11-30: drafts/2026-11-30 reset (streak stays at 0). Run started
  by the morning check (07:53). Reset: two Game 5 pieces drafted from
  ChessBase -- its Game 5 report (110) and Daniel King's video page
  (130), headlined "the first decisive game of the match" with no game
  number, so the same-game merge missed it. The King piece (thin, no
  game detail) was dropped and its link folded into the report as a
  second source. Minor: headline "Matching a Pattern Carlsen Used in
  2013" (now "Sindarov Wins Game 5 in Geneva, as Carlsen Did Against
  Anand in 2013"). Added under the X rule: Giri's verdict on the ending
  (the king march to c5 Gukesh may have missed). Checked: every claim
  against ChessBase's report (47 moves, 31...Qd2??, the four earlier
  4-draws-then-a-challenger-win matches and their results, 1.Nf3,
  10...Rd8 and 11.Nc4 after 25 minutes each, 13.e5 novelty, 15.h4,
  quotes, clocks, Mueller's notes), the board, the photo, the built
  page's automatic links. Fixed at the source: the same-game merge reads
  the game number from the opening lines (and "fifth game"-style words)
  when the headline has none.
  Then (user's calls, same day): FIDE's own World Championship game
  reports had all been discarded unseen -- the notice rule from
  2026-10-21 (a body linking tickets.fide.com) caught FIDE's standard
  ticket footer; it now reads only an article's opening 600 characters,
  and every promotion/notice skip and zero-score drop is logged. FIDE's
  World Cadet (under-8 to under-12) results had scored 0 and were dropped
  unseen; world age-group championship results now get 30 points when
  the keyword rescale left them below that. The cadet piece was written
  by hand ("India and China Win Two Each of Six World Titles for
  Under-12s in Batumi", neutral photo: Commons was rate-limited and no
  player photo is in our store). Ingest: a seen URL whose headline
  changed is new (Chess.com reuses one URL per World Championship game,
  "How to watch" first, then the report). Board lookup order changed
  (rule above).
- 2026-11-29: weekly recap clean (streak stays at 0 after the morning
  reset). Started by hand right after the morning push. Minor: "The
  match is number 44 in the title's 140-year history" (the 24 Nov reset,
  repeated from the old slug; now "follows 44 title matches"). Checked:
  all 19 links resolve to published pieces and every claim against its
  linked article (Berlin endgame repetition on 38, London 20-move
  repetition, 60 moves, 9.Qb1, Carlsen-Artemiev blitz and fast classic,
  2.5-1.5 and 16 points, round-1 colours and ages, 103 players, Kampala
  3-6 December, all 15 Oceania events in Australia, Sandler); the photo
  (Gukesh, Tata 2023; recaps exempt from the front-page check).
- 2026-11-29: drafts/2026-11-29 reset (streak 2 -> 0). Run started by
  the morning check (07:51; drafting took 15 minutes on Lichess rate
  limits). Three drafts: Daniel King's Game 4 video (130), ChessBase's
  London Classic round 3 (118), FIDE's World Junior final (100). Reset:
  the London piece ("Aronian Beats Adams to Take Sole Lead") was stale
  -- round 4 was played on Saturday (Aronian and Abdusattorov share the
  lead on 3/4) and its "Aronian has black against Ivanchuk on Saturday"
  had passed -- dropped. Minor: Game 4 piece written from a video teaser
  with no game detail -- ChessBase India's report added (5.Be2 in 26
  games, 6...a6, 9.Qb1 in seven seconds, Gukesh's quote, perpetual check
  on move 34, the post-game 24.Bxd5+ verdict); headline retitled to name
  Gukesh (the photo retitle had failed): "Gukesh's 9.Qb1 Surprise Can't
  Crack Sindarov's Petroff in Game 4"; Tata photo captioned "(left)
  against Arjun Erigaisi in 2023"; World Junior podium sentence muddled
  (now two Indian medallists in each section, plus the 2008 Gupta/Harika
  double). Checked: every claim against ChessBase, ChessBase India and
  FIDE (103 players, 32 countries, scores, Buchholz, titles, quotes,
  time control, draw rule, tiebreaks, prize fund, schedule), both
  photos, the built pages' automatic links. Fixed at the source: the
  overtaken-round check took the highest round named in the text, and
  the London piece named the coming "round four" (spelled out, which it
  didn't read either); it now uses the board's broadcast round and reads
  "round four"-style numbers.
  Then (user's call): the London piece was brought back as a rounds 3-4
  report by hand from the Lichess broadcast ("Abdusattorov and Aronian
  Share the London Classic Lead After Four Rounds"; Masters and
  Challengers round 4 results and standings), and the weekly recap got a
  line linking it. The original draft also had Aronian on "a perfect
  3/3" (he drew McShane in round 1: 2½/3) -- corrected. New pipeline
  feature the same day: overtaken round reports are extended from the
  broadcast (rule above).
- 2026-11-28: drafts/2026-11-28 clean (streak 1 -> 2; borderline, user
  to rule). Run started by the morning check (07:53); the new prompt
  cache read 15k tokens. Two pieces: ChessBase's Swiss chess history
  (110) and Chess.com's Speed Chess Championship Firouzja-Artemiev
  (95). Borderline (ChessBase's own slips, like the Miles one ruled
  minor): Zurich 1953 given as "16 players, 30 games each" (15 players,
  28 games), and Karpov and Anand "both" through the Groningen knockout
  (Karpov was seeded into the final); both corrected. Minor: Firouzja
  match "decided in the first 75 minutes" (he essentially won it in the
  75 minutes of 5+1), "He then drew a winning position" (Artemiev's
  winning position), board caption added (5+1 game 2), photo captions
  given years, Swiss headline reworded around Smyslov, Topalov match
  placed in Elista, "the venue has seen" (Geneva hasn't). Checked: every
  claim in both pieces against Chess.com and ChessBase (scores by
  section, 28...Ra2, 37.Ng6, 21...e3?, quotes, 194/101/75 moves, prize
  money, 93%, Dec 9 So-Pragg; every Swiss event, year and placing), the
  board (game 2 moves match 28...Ra2), both photos, the built pages'
  automatic links. Russia in the complete list of World Team winners
  kept (complete list).
- 2026-11-27: drafts/2026-11-27 clean (streak 0 -> 1). Run started by
  the morning check (07:52). One piece: Daniel King's Game 3 analysis
  (130), merged with ChessBase's Game 3 report -- the same-game merge
  from one outlet worked. Minor: "had to defend an uncomfortable
  position for the first time in the match" (the first time was being
  out-prepared), "slightly the more comfortable" given as our verdict
  (ChessBase's), "He spent over 15 minutes" (Gukesh; the sentence
  before was about him), an unsourced "Defending took more precision",
  headline "but Geneva Draw Holds" (now "but Sindarov Holds the Draw"),
  photo caption year added (2024 Olympiad). Added under the X rule:
  Giri's 23...g4 / 29.g4 verdict. Checked: every claim against
  ChessBase's report (8...Nf5 vs ~90% 8...Nb7, six and nine minutes,
  Ljubojevic-Spassky Belfort 1988, 14.a3 with 40 minutes behind, queens
  off by 17, 29.f4 and the 15-minute reply, six seconds at move 40,
  draw on move 60, both quotes, schedule), the board (Game 3, 60
  moves, 1/2-1/2), the photo, the built page's automatic links.
- 2026-11-26: drafts/2026-11-26 reset (streak stays at 0). Run started
  by the morning check (07:52). Four drafts: ChessBase's Game 2 report
  (130), its Daniel King analysis of Game 2 merged with Chess.com's report
  (130), London Classic round 1 (78), Chess.com's "How To Watch ... Game
  3" (55). Reset: two Game 2 pieces drafted (same outlet, so the merge
  skipped them); the King/Chess.com piece kept, ChessBase's report folded
  in as a third source, the other dropped. Dropped too: the Game 3
  viewing notice. Minor: "That reads as a champion keeping a rating gap
  in mind" (our reading stated as his motive; hedged), headline "a Worse
  London System" (now "Gukesh Takes a 20-Move Draw as Sindarov Neutralises
  His London"), Gukesh photo uncaptioned; London piece's "two youngest
  players outside Royal" (Royal and Samunenkov are both 17; cut) and the
  organiser's sponsor-credit ceremony post (removed). Added under the
  widened X rule: Vidit's and Giri's Game 2 verdicts. Checked: every
  claim in both pieces against Chess.com and ChessBase (quotes, 7...Qb6,
  8.Qb3 8...Nh5!, 11...Qd8, 14...Nd7, 15...f5!, 16.f3, clocks, Ding-match
  openings, ages, time control, dates), both boards (Game 2;
  Abdusattorov-Royal 1-0), both photos, the built pages' automatic links.
  Fixed at the source: two items naming the same game number of the same
  major event merge even from one outlet; "How to watch" headlines are
  skipped as notices.
- 2026-11-25: drafts/2026-11-25 reset (streak stays at 0). Run started
  by the morning check (07:52). Three pieces: Game 1 draw (110), the
  ChessBase press review (110), FIDE's World Junior midpoint report (90).
  Reset: the World Junior piece ("Ethan Vaz and Savitha Shri Both Hold
  6/6") was two rounds stale -- FIDE's "after round 6" report came out
  after round 8 (Vaz drew Ahmad in round 7 and beat Lopez in round 8;
  7.5/8) -- dropped. Minor: press review's closing "Sindarov has white in
  game one" (played; now links our Game 1 report); Game 1 link text "how
  the match was set up" for the 140-years piece, a line about what the
  players hadn't said. Checked: every claim in both published pieces
  against ChessBase (schedule, quotes, 13.Ne4, 21.g4, clocks, Pragg's
  post), the Game 1 board, both photos, the built pages' automatic links.
  Savitha Shri's only Commons photo is 363px (too small), so none was
  available. Fixed at the source: draft.py looks up the board's Lichess
  broadcast and lists in the PR report any piece naming round N when
  later rounds are already finished. The arbiter follow-up was added
  after the user pointed out only 2 were published ("Wesley So and the
  German Federation Back Chief Arbiter Sorokina Against FIDE": So's own
  reply and his relayed quote, Meyer-Dunker's statement via BruvsChess
  Media, Mastrokoukos's regulations argument, Praggnanandhaa's comment;
  each checked against its post).
- 2026-11-24: drafts/2026-11-24 reset (streak stays at 0). Run started
  by the morning check (07:53; no cron by then). Five pieces: Anand's
  50-50 interview (130), ChessBase's 140 years of title matches (130),
  Game 1 preview (55), Lagno's Grand Final win (46), Oceania December
  calendar. Resets: the history piece's headline and opening called
  Gukesh-Sindarov "Match No. 44" (ChessBase counts 44 matches through
  2024, so this is the 45th; now "After 44 Title Matches in 140 Years"),
  and the Game 1 piece read Chess.com's "$200,000 for a win" as a
  $200,000 gap between match winner and loser (it is per game won;
  rewritten). Minor: "Gukesh has been on both sides of this
  pattern" (he won on Ding's mistake; reworded), the Berlin sentence's
  "which" pointing at Kasparov's preparation; Anand social copy "a
  20-year-old matchup" (two 20-year-olds), Anand photo uncaptioned (now
  "(left) at Tata Steel Chess in 2023"); Gukesh Tata photo captioned solo
  (now "(left) against Arjun Erigaisi in 2023"); Lagno board caption added
  (Zhu-Yip armageddon 0-1), "Lagno's steady finishes, which came after"
  reworded; Oceania headline "Opens" (12 December; now "Heads") and "how
  the previous month played out" for the October look-back. Checked:
  every claim in all five pieces against Chess.com, ChessBase and the
  calendar data (all 15 Oceania entries), the Lagno and Ding-Gukesh
  boards, all photos, the built pages' automatic links. Not drafted: the
  arbiter follow-up (5 articles today; it waits for a day with fewer
  than 3).
- 2026-11-23: drafts/2026-11-23 reset (streak stays at 0). Run started
  by the morning check (07:52). First live run of the X watch: 28
  accounts read; it added Sorokina's letter and Niemann's format post to
  the Total Chess commentary piece, and listed opinions (Giri, Nielsen,
  So, Aronian, Firouzja) and relay leads. Resets: two wrong boards -- the
  Stuttgart blitz piece's "game two's time scramble" linked to the
  final's game 3, which Lagno won (now game 2, Muzychuk-Lagno 1-0), and
  the Total Chess commentary's "a win in the semi-classical game" to
  Carlsen's unplayed, forfeited game 14 vs Artemiev (now the Thursday
  fast classic he won, Carlsen-Artemiev 1-0). Minor: "Lagno, who is
  Russian" (Russia rule; the no-handshake line kept), "the rapid knockout
  decides the overall winner" (combined points do), "Her 16.Qd2" (the
  source doesn't say whose); commentary piece's "worth keeping the
  writer's opinions apart" line, "if the regulations allow ... nothing
  the rulebook forbids" (FIDE says they required every game; now says so,
  linking our FIDE piece), Sorokina's reply with no FIDE context, her
  quote cut mid-sentence; Gukesh piece's Lewis Hamilton "REMEMBER WHO YOU
  ARE" tweet (Chess.com's embed, no link to the story; removed), photo
  uncaptioned (Gukesh), engines "last decade" (six years), the books
  line. Checked: every claim in all three pieces against Chess.com and
  ChessBase, both boards against the Lichess broadcasts, every X post
  added, the built pages' automatic links, all photos. Fixed at the
  source: the board check compares a game number in the linked sentence
  ("game two") with the board's round and swaps on a mismatch; games
  tagged Termination "Unplayed" are never picked as a board.
- 2026-11-22: weekly recap (PR #113) reset (streak 1 -> 0). None of its
  four Sunday crons had run by 15:41, so the review started it by hand.
  Reset: "Vaishali was set to face Giri next" (Vachier-Lagrave, the
  Group D winner, played Giri). I also called the photo a front-page
  duplicate (the Carlsen Rapid & Blitz 2025 shot of the 20 November
  piece) and swapped it -- wrong (user's call): recaps show on the front
  page only as a text block, so their photo can't duplicate anything
  there; the swap was unneeded but harmless and stayed. Fixed: a
  mangled link "/articles/gukesh-admits-he-hasn-t-handled-the-pressure-
  well/" (flagged in the PR report), the docuseries "premieres on
  November 22" (today), "which we summarized as" (a line about our own
  piece). Checked: all 20 links resolve to published pieces and every
  claim against its linked article; the three December list counts;
  the built page's automatic links. Fixed at the source:
  weekly_recap.py repairs a mangled link when exactly one real slug
  shares its first four words, and lists the repair in the PR report.
- 2026-11-22: drafts/2026-11-22 clean (streak 0 -> 1). Run started by
  the morning check (07:52); the cron arrived the same minute, waited on
  the concurrency group and its guard skipped it (one batch). FIDE
  Ethics Commission piece (135) and Spanish Team Championship round 2
  (18). Minor: Oro "on board 4" (board 3 in round 1), a muddled
  Dzagnidze sentence (now Silla's 3-3 with Benalmadena); FIDE piece
  "calls Carlsen's forfeits unacceptable" (FIDE: the conduct), Caruana's
  general "you should just forfeit the match if you don't play" given as
  a claim about Carlsen (now quoted), Rosenstein "deserved to be
  informed" (he said Carlsen should have made sure she was told). Board
  caption added (round 2, Maghsoodloo-Eljanov 1-0). Checked: every claim
  in both pieces against ChessBase, FIDE and Chess.com (all 8 match
  scores, standings, board by board), the armageddon board
  (Artemiev-Carlsen 0-1), the built pages' automatic links, both photos.
  Fixed at the source: the photo-headline check read its verdict only
  from the start, so a check ending in a bare "YES" was listed in the PR
  report as failed.
- 2026-11-21: drafts/2026-11-21 reset (streak stays at 0). Run started
  by the morning check (07:53); first batch on the rescaled scoring
  (Total Chess final 150, Lazavik 50, docuseries 50). Reset: the Total
  Chess final piece said "In the fourth he hung a bishop" right after a
  sentence about Giri -- Firouzja hung it, and Giri won game four (now
  named). Pipeline bug: the event page was reported as getting Firouzja as
  2026 winner, but the page had no winners list and an unquoted
  nextEdition date, so nothing changed (added by hand, page photo now
  Firouzja, summary and body updated; player-page highlight now says
  "pilot"). Minor: "12-8 in the official count" (Chess.com says 13-8,
  FIDE 12-8; the arithmetic gives 12-8, phrase cut); MVL's "crybaby"
  tweet embedded with no context and no named target (removed); Giri's
  confidence "will carry over" (he said he takes confidence); Lazavik
  piece "the other six 5+1 games" (games two to seven), "the other result
  through so far" for Nakamura (not in the source), board caption added
  (game 14, the 1.h4 game); docuseries lens results -> people, photo now
  Gukesh at the 2024 Candidates. Checked: every claim in all three
  pieces against Chess.com and FIDE, the armageddon board (Giri-Firouzja,
  drawn on move 35), the built pages' automatic links, all photos.
  Fixed at the source: event_results.py adds a winners list when a page
  has none and clears an unquoted nextEdition date.
- 2026-11-20: drafts/2026-11-20 reset (streak stays at 0). Run started
  by the morning check (07:52). Resets: the Total Chess final piece's board
  was the rapid game 6 (Giri-Firouzja 1-0) while the linked sentence named
  the fast classic as the Game of the Day (now the fast classic,
  Firouzja-Giri draw, captioned); and it said "Firouzja missed 38.g5!!" --
  Chess.com's unplayed 38.g5!! was Giri's, with White, in the rapid game he
  won (rewritten). Minor: Gukesh headline "Defends His World Title Against
  Sindarov" (the match starts 24 November; now "Heads to Geneva to Defend
  His Title Against Sindarov"), its Tata 2023 board photo captioned as a
  solo shot (now "(left) against Arjun Erigaisi"), Vishnu Prasanna "took
  over" (brought a more systematic approach) and Friedel "helped set up"
  the Kramnik camps (he suggested them; Sagar Shah organised); World Junior
  piece listed Russia among the nations (Russia rule) and called FIDE's
  partial list of nations "federations", a "pairings" link to the
  tiebreaks guide; calendar "two state championships" (Imperatriz is a
  city championship) and "how the South American Championship turned out"
  for a calendar piece. Checked: every Gukesh claim against ChessBase,
  every Total Chess claim against Chess.com and ChessBase (scores in all
  matches, quotes, 2804/2799, move-21 clocks), every World Junior claim
  against FIDE, all 20 calendar entries; the built pages' automatic links;
  all four photos. Fixed at the source: a linked sentence naming a game
  type (fast classic, rapid, blitz, armageddon) is checked against the
  board's round, so the board swaps to the pair's game of that type; the
  fact check now ties a missed or possible move to the colour whose move it
  is (38.g5 is White's).
- 2026-11-19: drafts/2026-11-19 reset (streak 1 -> 0). First run started
  by the morning check itself (workflow_dispatch at 07:52; the cron had
  not arrived). Resets: the 9z Globant Chess Club Showdown piece showed a
  tennis photo ("Neal Skupski & Maria Jose Martinez Sanchez") captioned
  "Jose Martinez", with the headline rewritten around it (now Oro's 2025
  Tata photo, "Martinez and Oro Lead 9z Globant to a Third Straight
  Showdown Win"); the Total Chess semifinal piece's board was the
  fast-classical Caruana-Firouzja 1-0 while the linked sentence described
  the armageddon (now the armageddon, Firouzja-Caruana 1-0, captioned).
  Minor: "Caruana ran out of time" (no source says so; now "Firouzja
  converted it in 44 moves"), Rapport grouped with players who skipped
  after clinching, 9z "down 2500 points of rating" (ambiguous in the
  source, cut), and a closing line saying Carlsen's Group C exit explained
  his absence from Liquid (he is still playing in Budapest). Checked:
  every line of both pieces against Chess.com, ChessBase and FIDE (scores
  15-5, 12-8, 14.5-5.5, 12.5-7.5; 21...Bxc3, 38...Rc2 with Firouzja on 16
  seconds, 2...Qa5; Caruana 2794; colour choice from the two-day total;
  every bracket), the built pages' automatic links, both photos. Fixed at
  the source: a person's name inside a longer name ("Maria Jose Martinez
  Sanchez") no longer matches; "ran out of time"/"lost on time" sentences
  are checked against the board like "lost to", so the board swaps to the
  pair's game in the neighbouring round.
- 2026-11-18, site (user's call): new rankings -- open rapid and blitz
  top 100 (/rankings/rapid/, /rankings/blitz/) and junior and girls
  classical top 25 (/rankings/juniors/, /rankings/girls/; born in the
  list's year minus 20 or later), next to the open classical top 100 and
  women's top 25; then (user's call) women's, junior and girls top 25 for
  rapid and blitz too (/rankings/rapid/women/ etc.). Menu: Classical,
  Rapid, Blitz tabs, with Open/Women/Juniors/Girls as the submenu. scripts/fide_ratings.py builds all six from FIDE's
  standard, rapid and blitz lists each month (a failed rapid/blitz
  download keeps last month's list); all pages share
  src/components/RankingPage.astro. Players without a page show unlinked;
  the monthly player-pages task still covers only the open and women's
  lists.
- 2026-11-18: drafts/2026-11-18 clean (streak 0 -> 1, user's call: the
  source sentence is ambiguous enough that neither of us was sure, so it
  can't be a reset). Fixed: the
  Total Chess semifinal piece had "Caruana was even winning at one point,
  but he took a draw that clinched the day 12-8" -- Chess.com's "he found
  a narrow path to safety and then was even winning before taking a
  draw" is Firouzja (now "He was even winning at one point before taking
  a draw that clinched the day 12-8"). Minor: a line about our own
  sourcing ("Carlsen has not explained the decision in anything quoted
  here") cut; Gukesh photo uncaptioned (now "Gukesh Dommaraju"); calendar
  headline "...Open North America's December" (the norm invitationals are
  18-23 December; now "...Lead North America's December List") and "the
  previous month's events" for a link to the October look-back (now
  "October's events"). Checked: every Total Chess line against Chess.com
  day 7 and FIDE (scores in all 12 matches named, 34.Rg1!, scoring rules,
  dates), board Caruana-Firouzja rapid game 6 0-1 (the linked attack);
  every Gukesh quote and figure against Chess.com (28th/2710, 3.5/9, 3/10,
  2/7, 8.5/11, 2812 vs 2654, Geneva 24 November); all 20 calendar
  entries; every automatic player/event link on the built pages. Fixed
  at the source: the fact check resolves "he"/"she" to the subject of the
  source's sentence before moving facts to a name.
  Then (user's call): the semifinal piece re-angled as Controversy -- it
  now leads with Carlsen's forfeit (Assaubayeva waited 15 minutes; the
  game was rated by waiver; Carlsen told TV 2 he understood it wouldn't be
  played; Niemann's criticism, Madland's and So's replies; forfeits aren't
  rated) and keeps every result below. Drafting now gives a round report
  whose source describes a controversy the drama lens, leading with the
  controversy and still reporting the results in full.
- 2026-11-17: drafts/2026-11-17 reset after publishing (streak 1 -> 0,
  user caught it): the Sanico piece's "named the boy Magnus Carlsen
  Sanico" auto-linked "Magnus Carlsen" to Carlsen's player page -- the
  wrong person. My review missed it (I checked the written links, not the
  auto-links the build adds). Fixed at the source: a player's full name
  followed by another capitalised name is never linked or counted as a
  mention of that player (link-hubs, player coverage lists, JSON-LD,
  search). Reviews now look at the built page's player/event links too.
  First logged as clean (streak 0 -> 1; one borderline
  photo for the user to rule on). Run started by hand (the 01:03 cron
  hadn't fired by 08:30); a scheduled run now skips when today's draft
  branch exists. Borderline: the Magnus Carlsen Sanico piece (a
  7-year-old named after Carlsen) shows the world champion -- he is in the
  story, and the caption now says so ("The world champion Magnus Carlsen,
  after whom the boy was named, in 2019"), but the front-page card has no
  caption and can read as the boy. No photo of the boy is licensed. Minor:
  board caption added to the Nakamura-Erdogmus piece (5+1 game 6,
  Erdogmus-Nakamura 0-1, the rook-down win the 43...Qf4+ link points to),
  a 4-sentence paragraph trimmed. Checked: every Nakamura line against
  Chess.com (segment scores, games 2-7, 43...Ng1 mate, prize split,
  Nov 20 Lazavik-Andreikin, Movahed-Carlsen Dec 16), and every Sanico line
  (ages, dates, 4/9 with 3W 2D, ratings 1495/1755); both internal links
  resolve and say what is claimed.
- 2026-11-16: drafts/2026-11-16 reset (streak stays at 0; borderline,
  user to rule). Reset call: the photo retitle turned the Total Chess
  group-stage piece's headline into "Vachier-Lagrave Wins Group D on Blitz
  Tiebreak" -- he won outright on 17 (Niemann and Arjun 16); the body
  mentions the tiebreak only as why he alone controlled his fate (now
  "Vachier-Lagrave Takes Group D as Vaishali Beats Arjun, Faces Giri
  Next"). Minor: the photo was his player page's "(cropped)" face crop,
  which the wide hero zoomed into eyes and nose (now the uncropped 2021
  Candidates original, captioned), "Nakamura's gap" (Carlsen's 9.2-point
  lead), "Semifinals" lower case; calendar "follows on Dec. 26" for an
  event inside the classical one's dates ("overlaps it"). Checked: every
  Total Chess line against Chess.com day 6 and FIDE (standings, scores,
  quotes, 59...f4?, 26...Bd8?! 27.Rh2), board Vaishali-Arjun round 10 1-0
  (the linked win); all 20 calendar entries' dates, counts, venues and
  organisers. Fixed at the source: a photo-driven headline rewrite goes
  through a second check against the body; an unsupported one is retried
  with the checker's reason, and since naming the photographed person is a
  hard rule (user's call), the last attempt is used and listed in the PR
  report when none passes -- never dropped;
  a player-page "(cropped)" photo is swapped for its uncropped original
  from our store on articles.
- 2026-11-15, site (user's call, from the audit): footer "Follow" row (the
  profile URLs live in src/lib/social.ts; a platform with an empty URL is
  left out) and RSS link; share buttons (Facebook, X, Threads, copy link,
  the phone's share sheet) on every article; `publishedAt` stamped on
  publish by scripts/stamp_publish_times.py (run by deploy.yml before each
  build) and used by JSON-LD, RSS and the news sitemap; search ranks words
  across title, mentioned player/event names and the opening, and lists
  player and event pages; lens and continent pages paginate at 24;
  the mobile top menu wraps instead of scrolling sideways. The Total Chess
  World Championship Tour has an event page (src/content/events): the
  morning review keeps its "Next" box current (the Budapest pilot ends
  20 November; the official site says 10-20, Chess.com said 21), adds the
  pilot's winner when we publish the final result, and sets the next
  edition when dates are announced. Also: the request User-Agent headers no
  longer carry a personal email (the site's contact page instead).
- 2026-11-15, pipeline (user's call, after asking how to cut resets): the
  fact check now gets the event's Lichess broadcast record (last rounds'
  results with colours, next round's pairings; all sections of a sectioned
  event) and must correct the article where it disagrees on who played
  whom, colours, results or pairings; when the sentence carrying the
  "#game-embed" link contradicts the board's game (wrong winner, or a draw
  described as a win), the board is swapped for the pair's game in the
  same or a neighbouring round that matches the sentence (user's call:
  fix, not flag); only when none exists is the link removed and listed in
  the PR report; a model check drops
  promotions the title patterns miss (products, site features, sign-ups,
  notices, press releases, a source's own deals); weekday/date pairs and
  "today/tomorrow/yesterday, <weekday>" that don't fit the publication
  date are listed in the PR report. Plus the same-round merge without the
  model's veto and the Sunday-afternoon recap (above).
- 2026-11-15: PR #103 + weekly recap reset (streak stays at 0). Resets:
  Chess.com's Total Chess "day 5" and FIDE's "Day 4" (the same rounds 7-8)
  were both drafted (FIDE's dropped, its points folded in as a second
  source); the day 5 piece said Praggnanandhaa "missed a mate in one" (he
  blundered into one), gave the final round as "Martirosyan plays Giri"
  (Chess.com's slip; Martirosyan-Mishra, Giri-Mamedyarov -- Carlsen is
  still out, since Giri scoring nothing means Mamedyarov on 15), and its
  board for "Giri beat Mishra" was the round 8 draw (now round 7, 1-0).
  Minor: Senior Worlds "lost only a point and a half" (one point on
  10/11). Recap: Strutinskaya "6 rounds remain" (she won, 10/11; today's
  piece linked), Caruana "is now exactly 2800.0" (reached it; 2798.6 now),
  a line on ChessBase's format caveat and one on its Tal reprint, Darling
  Downs "led a month of mostly classical events" (calendar rule), "two
  weeks away" for Geneva (just over a week), front-page Caruana photo
  (now Gukesh); day 5 line added. All 20 links and claims checked. Fixed
  at the source: the merge check is told sources number days differently
  and gets both dates; a Lichess 429 on a round fetch waits and retries.
- 2026-11-14: drafts/2026-11-14 reset (streak 1 -> 0). Reset: the Total
  Chess day 4 piece linked "Carlsen lost to Haik Martirosyan" to the
  round 6 draw (the board took the game with the quoted 8.g4; now the
  round 5 loss, Martirosyan-Carlsen 1-0). Minor (user's call): the 3 0
  Thursday piece had Maghsoodloo "second in the first event" (tied for
  second, fourth on tiebreaks) and "started slowly after the first round"
  (he joined after round 1); "Saturday" for today (rounds 7-8 now with their
  pairings), board caption added (Andreikin-Oro, tournament one round
  11), calendar "in Sant Vicent del Raspeig" (the data gives a street
  address, no town). Calendar: all 20 entries' dates, counts and
  lengths checked. Fixed at the source (user's call): when a pair also
  met in the previous round (a mini-match over two rounds), both rounds'
  games are weighed together, and a decisive game beats a draw before the
  quoted-moves and last-game rules apply.
- 2026-11-13: drafts/2026-11-13 clean (streak 0 -> 1, user's call: the
  errors were minor, not a reset). Fixed: the
  Tony Miles anniversary piece said "In 1990 he won the US Championship"
  (ChessBase's slip; Lev Alburt won it, Miles won the 1990 US Masters) --
  cut. Minor: Miles photo captioned "Tony Miles" with John Nunn beside
  him (now "Tony Miles (left) with John Nunn in 1988"), "one of his last
  photographed games" (the source has a 2001 photo, nothing more); Total
  Chess day 3 "a 3-3 split beats two draws, which is why a double win
  opens a gap" (muddled), "Friday" for today. Day 3 checked against
  Chess.com, ChessBase and FIDE, board Caruana-Praggnanandhaa round 3
  (17.b3 link right). No pipeline fix: a source's own historical slip
  needs outside knowledge the fact check doesn't have.
- 2026-11-12: PR (drafts/2026-11-12) reset (streak stays at 0). Reset:
  ChessBase's "CBM 233: Aronian and Pragg shine", a review of ChessBase
  Magazine (a product review), scored 92 and was drafted (dropped). Total
  Chess day 2 checked game by game against the Lichess broadcast (clean;
  Chess.com's "outplayed with the black pieces" for Martirosyan was its
  slip, FIDE, ChessBase and the PGN give both wins to Black). Minor: a
  dangling "according to FIDE's report", "Thursday" for today, an
  awkward "45+30 games played in doubles"; Turlov piece's first-person
  "That is my reading" line. Fixed at the source: "CBM <n>" and
  "ChessBase Magazine" headlines are ChessBase product promotion.
- 2026-11-11: PR #99 reset (streak stays at 0). Resets: the predictions
  piece called Praggnanandhaa someone "who has worked with Gukesh" (the
  source: Svidler seconded Pragg at the Candidates), and credited Svidler
  and Pragg with saying Gukesh "has the more match-tested temperament"
  (neither did); the Total Chess blitz piece said Erigaisi's "only other
  notable moment" was beating Caruana (he also gave Vachier-Lagrave his
  only loss) and that the title bracket "carries the maximum 30 points"
  (Tour legs from 2027; the pilot awards none, as our 10 November piece
  says). Fixed: headlines "Kasparov Leans Gukesh..." (now "Kasparov Leans
  Toward Gukesh, Nakamura and Carlsen Back Sindarov") and "Darling Downs
  Open Opens Oceania's October" (now "Toowoomba's Darling Downs Open Heads
  Oceania's October List"); the calendar social copy said "the biggest
  classical events" with no player counts. Held (not published, user to
  decide): Chess.com's own announcement of Nakamura's renewed deal --
  Chess.com promoting its own partnership, with "Chesscom" in the social
  copy (user's call afterwards: dropped -- a source announcing its own
  deals with players is self-promotion; such headlines are now skipped).
  Tata Steel 2027 rescored 150 -> 95. Fixed at the source: a
  headline naming a later year's edition gets the preview bonus, not the
  results and live-event bonuses.
- 2026-11-10: PR #98 reset (streak 1 -> 0). Reset: the Tal 90th-birthday
  piece showed a wooden craft board of the 1960 Botvinnik-Tal match
  captioned "Mikhail Tal" (now the 1960 Leipzig photo of Tal against
  Fischer, from our store), and said the 1960 win made him "the youngest
  world champion in history" (up to that time). Fixed: Anuj headline had
  been retitled around the Anand photo ("Anand, India's First GM, Reacts as
  Anuj Becomes 100th"; now "Anuj Shrivatri Becomes India's 100th GM, 38
  Years After Anand"); Total Chess headline "Keymer Joins 24 Players" (now
  "Keymer Among 24 as Total Chess Starts Its Budapest Pilot"), its social
  copy repeated "24 players, three time controls" from September. Also
  caught after the first push: Tal's piece said "today is his 90th
  birthday" a day late (born 9 November, published the 10th). Fixed at the
  source: the drafting and fact-check prompts get the publication date and
  must make "today"/birthday claims fit it. Russia
  rule: I took Russia out of the Anuj piece's federation GM comparison;
  user restored it -- federation statistics (GM counts and the like) are
  fine to show. Anuj rescored 110 -> 70 (a false +40 rating-list bonus).
  Fixed at the source: craft objects (handicraft, chessboard, stamps,
  coins, figurines) are never person photos; the rating-list bonus needs
  "rating list" in the headline or opening, not anywhere in the text.
- 2026-11-09: PR #97 clean (streak 0 -> 1, user's call). My two reset
  calls were overruled as minor: the Senior Worlds headline "Strutinskaya
  Leads Senior Worlds" was fair (the sections are of equal standing, so a
  section leader leads the event; the new headline "Strutinskaya Perfect
  on 5/5 at Senior Worlds, Cramling Unbeaten in Women 50+" is still
  better), and Daakshin's "2589 performance and +22.6" (not in the source,
  cut). Fixed: Russia
  rule -- "Russia's Kleymenova", Iudina "of Russia", Vorobiov "(Russia)"
  cut (FIDE's labels); calendar headline "Africa's Classical Calendar
  Fills Up" described the month from the list (now "Medea Open Draws 201
  to Top Africa's October List"), social copy "three week-long festivals"
  (two festivals, three sections) and a repeated "the biggest field in our
  October" phrase. Minor: "Girls'" -> "Girls", ambiguous "let him plant a
  knight" (Daakshin). Event page: 2026 row noted "29th edition, 7½/9, on
  tiebreak", the stale "29th edition, under way" next-edition line
  replaced. Boards checked: Gschnitzer-Sasikiran (round 9), Xiao-Yu
  Armageddon (mate on 48), Pranav-Khripachenko, Gaprindashvili-Lauterbach.
  Fixed at the source: "(Russia)", "Russia's <Name>" and "of Russia"
  labels are stripped from drafted bodies and social copy.
- 2026-11-08: PR #95 reset (streak stays at 0). Resets: a FIDE press
  release (Gukesh preview, "Press release by FIDE" as an italic line at the
  top of ChessBase's story) was drafted -- dropped under the no-exceptions
  press-release rule; the Bullet Grandpa piece said "one draw or loss for
  Smith" ended the $20,000 bonus (a draw or win). Fixed: Tegernsee piece
  claimed the leaders "faced stronger opposition than anyone else" (Raja's
  2430 is higher), "penultimate round is on Saturday" (already played),
  headline "...Svane Draws Back" (now "Sasikiran Catches Gopal on 6/7 at
  Tegernsee, Svane Among 21 on 5½"). Minor: Crazyhouse social copy named
  "Chesscom" (no Chess.com in social copy), "Bxd4" invented for "grabbed
  the bishop on d4"; Bullet Grandpa "A 800-point", "the game after game
  six", Dubov's 3225 is a bullet rating. Fixed at the source: a "Press
  release by/from" credit line in the story counts as a press release; the
  game board plays Crazyhouse drops (the final's board would have been
  blank).
  Weekly recap (PR #96), missed in my first pass and caught by the user:
  all 20 links and every claim checked against the linked pieces, clean;
  opening reworded, today's Tegernsee round 7 and Bullet Grandpa lines
  added.
- 2026-11-07: PR #94 reset (streak stays at 0). Resets: the Bavarian
  round 6 piece showed the Facebook logo -- the photo search's "<event>
  logo" query matched on the word "logo" alone (now Kacper Piorun, 2021,
  the 2015 winner, a co-leader on the top board; headline "Gopal Beats
  Besou to Lead Bavarian Open, Piorun Among 12 Half a Point Back"); the
  Freestyle Friday piece said Nesterov "held" Yakubboev in round five (he
  beat him) and had Yakubboev beat Kamsky "with Black" (Kamsky had Black).
  Minor: "perfect at 6/6 after round five" (won his last six), Besou "in
  the group a half point behind the next tier" (a point behind Gopal), Al
  Ain repeated tiebreak sentence, calendar "Buenos Aires" (venue city not
  in the data) and "the one to watch" for a finished event. Carlsen/EWC
  and Al Ain checked clean against Chess.com and FIDE. Fixed at the
  source: "logo" alone never counts as a filename match.
- 2026-11-06: PR #93 reset (streak stays at 0). Reset: the Senior Worlds
  piece showed the entrance of the Nona Gaprindashvili Chess Palace
  captioned "Nona Gaprindashvili", and its headline was rewritten around
  her -- the photo was a building named after her. First kept with an
  honest caption; then (user's call) replaced by a real 2016 photo of her
  at the board, captioned "Nona Gaprindashvili (right) in 2016, with Elena
  Fatalibekova". Headline "Senior Worlds: Gaprindashvili Half a Point Back
  in the Women 65+". Fixed at the source (user's call): when no recent
  photo of anyone in the story exists, the 8-year limit gives way and the
  newest older person photo is used, captioned "<Name> in <year>". Fixed: the commentators piece showed Svidler from behind shaking
  hands with Topalov (not in the story), captioned "Peter Svidler" (now
  Leko's 2025 photo, from our store); Russia rule -- Svidler's eight
  Russian titles, Suleymenov's Russian open win and the Aeroflot Open name
  cut. Minor: an unconfirmed "WGM" for Strutinskaia, board caption added.
  Fixed at the source: places and memorials named after a person (palace,
  entrance, museum, monument, statue, grave...) are never captioned or
  matched as that person.
- 2026-11-05: PR #92 reset (streak stays at 0). Reset: the Eugenio Torre
  birthday piece said he "turns 75 today" on the 5th (his birthday is
  4 November). Fixed: the Bavarian Championship headline had been retitled
  around the Svane photo ("Top Seed Svane Draws Rithvik Raja...") and lost
  the story -- photo kept, headline now names both ("Besou, 15, Joins the
  Tegernsee Leaders, Top Seed Svane Half a Point Back"); the Chinese
  Rapid board was a drawn rapid game, not the blitz tiebreak that knocked
  Ding out. Minor: Titled Tuesday "split $400 apiece" ($400 each),
  calendar "in San Jose" (San Pedro) and a "Mexico and Texas" heading over
  a New Jersey event, Torre photo and game captions. Fixed at the source:
  a photo retitle must keep the old headline's lead name (one retry); a
  knockout or arena pair's board takes the quoted game, else the last
  decisive one, on source PGNs too; Lichess name matching drops tags like
  "(QD)".
- 2026-11-04: PR #91 reset (streak stays at 0; first fix-and-publish
  morning). Reset: the Speed Chess Championship XI piece gave Nakamura the
  2025 semi-final win over Lazavik and the 2024/2025 final wins over
  Firouzja -- Chess.com's "the world number-one, who beat..." meant Carlsen.
  Fixed: the Al Ain opening-day report's forward-looking lines ("round four
  is the next test") had passed by publication (FIDE's report came a day
  after the opening day). Minor: Dubov "from Moscow" cut (Russia rule),
  Lazavik "two classical titles", Turlov piece's "carry weight in Turlov's
  circle" guess and a line about FIDE's report. Lazavik's new player page
  got the KazChess win and his Esports World Cup final. Fixed at the
  source: the fact check resolves descriptions used in place of a name
  before assigning their facts. My swap of the Al Ain photo (Eline
  Roebers) for a neutral one, and the pipeline change behind it, were
  reversed (user's call): a named player's photo with a headline naming
  them is the requested behaviour, to avoid generic photos.
- 2026-11-03: PR #90 reset (streak stays at 0). Reset: Chess.com's
  "Challenge the Grand Chess Auto Bots" (a bot set with rewards, a site
  promotion) was drafted with the Chess.com logo (dropped). Borderline
  (not ruled), fixed: Speelman's "the column is due for the 6th" read as
  "his sixth" column (6 December). Minor: "a match twice as long" (20 vs
  14 games), no caption on the "Javoxir" photo, calendar headline case and
  a cut "Zone" name. Speelman board (Nakamura-Sindarov, 17.2) and all 20
  calendar entries checked clean. Fixed at the source: "Challenge the/our"
  headlines and headlines naming bots are skipped as promotions.
- 2026-11-02: PR #89 reset (streak stays at 0). Resets: the Panov profile
  gave the Panov Attack as "3.cxd5" (3.exd5) and had Keres flee to Finland
  when the Red Army took Estonia "in 1945" (1944, by sea) -- both
  ChessBase's slips. Borderline (not ruled): the Bullet Brawl piece was
  drafted from 544 characters -- Chess.com's body was cut at the
  standings table, missing Carlsen, Nakamura's misqueue and Firouzja's
  13.5/15 finish (rewritten from the full report). Minor: "1.e4" in the
  Panov line linked to a Ruy Lopez board, no game caption, Keres relief
  caption. Fixed at the source: Chess.com text is read to the body's own
  closing tag (tables kept as rows); a written line is linked only if
  every move is the game's; lines from move 1 are replayed with
  python-chess and illegal ones listed in the PR report.
- 2026-11-01: PR #87 reset (streak stays at 0). Reset: the KazChess round 6
  piece showed the crowded 2015 Berlin hall photo of Dubov again (Commons'
  recorded date 2019) -- his player-page photo was blocked by the photo
  cooldown, which counted a piece the batch's four drafts were about to push
  off the front page. Borderline, fixed: calendar headline "Europe's
  Classical Season Runs Long" (October was 694 rapid to 285 classical),
  Humpy's Club Cup tweet with no matching line in the ratings piece,
  "The Russian grandmaster" (Russia rule). Minor: "a event", ratings and the
  record 22-place gap added, Carlsen "will meet in a field of 24". Weekly
  recap (PR #88): the KazChess line was overtaken by round 6 (not a reset,
  user's call), "side" -> "team". Fixed at the source: the cooldown counts
  only the front-page slots this run's drafts leave; a file-name year
  earlier than the recorded date wins.
- 2026-10-31: PR #86 reset (user's call: the Chess960 board that broke the
  site build is a reset; first logged as clean, 0 -> 1 -> 0). Minor, fixed: the
  Myagmarsuren obituary's board was Papapostolou-Myagmarsuren 1960, a game
  the piece never mentions (now Fischer-Myagmarsuren, Sousse 1967) -- only
  the first game file on a ChessBase page was read, and a lone game was used
  without checking its players are named; Freestyle Friday "the source's
  Meat Loaf reference" line and a missing Carlsen line. The Fischer photo
  on "... Who Met Fischer, Dies at 88" stood (user: he's in the headline).
  Fixed at the source: every game file on a ChessBase page is read; a game
  needs both players named in the text, even when it's the only one; the
  next-person photo fallback tries people named in the headline first.
  Also caught while fixing: the Freestyle Friday draft's Chess960 board
  broke the site build ("Invalid move in PGN: O-O" -- the cleaner dropped
  the start FEN, and our board library can't play 960 anyway). Chess960
  games got no board, and the board renders nothing on an unreadable
  game instead of failing the build. Then (user's call) Chess960 boards
  work: the cleaner keeps Variant/SetUp/FEN and the board replays with
  chessops (Lichess's library) instead of chess.js; the Movahed-Yakubboev
  960 game is back on the Freestyle Friday piece.
  Follow-up (user's call): a photo of someone the headline doesn't name
  needs a headline that does. Freestyle Friday retitled "Movahed Beats
  Leader Yakubboev to Win Freestyle Friday"; after the photo pick, draft.py
  asks for a headline naming the photographed person from the body's own
  facts (kept only if it names them and fits 30-80 characters).
  Noted: Commons has a small (351px) photo of Myagmarsuren under
  "Lkhamsuren", missed on spelling and size.
- 2026-10-30: PR #85 reset (streak stays at 0). Reset: the Clutch final's
  board was the game-18 Sindarov-Nakamura draw, not the game-17 King's
  Indian win the piece links -- no moves quoted, so the pair lookup took the
  last game. Borderline (user: closer to a reset than the Slav one): the
  Istanbul headline "Carlsen Defends Both" when the sources only call him
  the defending champion. Minor: Pragg's Slav given to Caruana, no caption on
  the "Javoxir" photo, a pointed "worth keeping in mind" aside on Turlov and
  the sponsor, "a recent run of events at this time of year". Fixed at the
  source: the pair lookup takes the last decisive game; the fact check
  needs a source for any claim that a title holder will play.
- 2026-10-29: PR #84 reset (streak stays at 0). Resets: Chris Ward's
  Monthly Dragon video column (no games or players named, text all shop
  links) was drafted with a "Chris Ward Autos in Tangier Road" car-dealer
  photo (dropped); my 2026-10-28 change crashed every Lichess board lookup
  (body_markdown passed before it existed); Chess.com's Clutch Chess day-two
  report scored 40 and was never drafted (written by hand -- Chess.com's
  "1.5-point lead" was its own slip, the Lichess results give Pragg 11 to
  8.5). Borderline, fixed: KazChess "Dubov (Russia)" (Russia rule), a 2015
  crowded Berlin hall photo of Dubov (no recorded date; now neutral). Minor:
  "youngest on the leaderboard (Smirnov...)". Fixed at the source: +25 for
  a later round/day of an event named in our last 7 days' openings;
  ChessBase product columns ("Monthly Dragon", "in our ChessBase shop",
  "FritzTrainers in the shop") skipped; shop, firm and street file names
  ("Autos", "Road", "Ltd", geograph) are never person photos; a year in the
  file name counts when the photo has no recorded date.
  User follow-ups the same day: KazChess (a regular masters) outscored the
  Clutch Chess elite field, and its generic photo was a failed search.
  Fixed: "Event Name: ..." headlines aren't profiles (KazChess and Clutch
  day 1 had both taken the +40 feature bonus); +20/+40 for two/three of
  the FIDE top 20 named in the opening; the photo search tries our own
  player pages (main subject first, other subjects after Commons). KazChess
  now shows Dubov (2019, from his player page).
- 2026-10-28: PR #83 reset (streak stays at 0). Resets: ChessBase's and
  Chess.com's Clutch Chess day-one reports were both drafted (merged by hand
  into the ChessBase piece, Chess.com as second source) -- Clutch Chess isn't
  on the major list and name overlap missed, so the pair never reached the
  merge check; and the ChessBase piece linked 58...hxg5 (game 1) to the
  embedded game 2. The Chess.com draft also opened with a model's editing
  note ("unchanged below, with one link added"). Borderline: "winning queen
  endgame" (rooks; ChessBase's slip). Minor: "the one he will replay",
  "zugzwang-style control", "a 1.5-point gap"; Shogdzhiev "eight months to
  the birthday deadline" (eight to Mishra's mark, three to the birthday).
  Fixed at the source: any event name shared by two openings sends the pair
  to the merge check; a "#game-embed" link must be a move of the embedded
  game (else it moves to one that is); paragraphs that talk about the
  editing are stripped.
  Later (user's call): when a Lichess round holds several games between
  one pair, the lookup takes the one with the most of the article's quoted
  moves; the last game (the decider) only when the moves don't tell them
  apart.
  2026-10-29, after publishing (reader's comment): the Shogdzhiev piece said
  "Before Serbia, he scored 4½/7 ... at the European Club Cup" -- the Club
  Cup came after (Serbian round 4 was 26 September; ChessBase: "a second
  consecutive strong showing"). The drafter inferred the order from the
  source's sentence order. Fixed live; the fact check now lists every
  before/after claim and needs the source or dates to give that order.
- 2026-10-27: PR #82 reset (streak 2 -> 0). Resets: KCF Academy's own
  season recap and 2027 sign-up pitch ("by Kasparov Chess Foundation") was
  drafted (dropped); the Hamburg amateur-team piece showed the SK Gaming
  esports logo -- "SK Weisse Dame Hamburg" was read as an organisation with
  the acronym "SK" (now a neutral photo). Borderline, fixed: "landed on 23
  October" (the source's slip; round 3 was 19 October), Finnish section
  repeating the final's (cut to the Etela-Vantaan result). Minor: "ranked
  99th" (finished; seeded 91st). Fixed at the source: organisation bylines
  (Foundation, Academy, Federation...) count as press releases; sign-up
  pitches in the body are skipped as notices; club prefixes (SK, SC, SV...)
  don't make a logo search; the Finnish section needs a round/result
  headline.
- 2026-10-26: PR #81 clean (streak 1 -> 2). Capablanca 1939 piece:
  borderline "one reading ... the sat-out game ... gave Capablanca a symbolic
  win" (the source's symbolic win is the gold) fixed; simul group photo
  captioned as such. Clutch Chess preview: its 2025 Caruana-Nakamura board
  had no explanation -- user wants boards kept when relevant, with a caption.
  Fixed at the source: a gameCaption field shown in the game box; draft.py
  writes "From the <event>" when a current story's game is from an earlier
  year.
- 2026-10-25: PR #79/#80 clean (streak 0 -> 1; the borderline "Wednesday"
  was fixed without a reset ruling). Recap: "a reversal of Wednesday's loss
  for the Uzbek" (round 4 was Tuesday, and Abdusattorov lost to Suleymanli,
  not Giri), "Murzin's swindle rescued" (headline was softened), a line about
  our own piece, a clumsy opening; Woodward photo -> So. All 20 links and
  claims checked. Nakamura Bullet Brawl piece: generic Chess_clock pool photo
  while an unused 2026 Nakamura photo existed (swapped); "even 218 strong ...
  for seven editions" reworded. Fixed at the source (after the user asked
  why it wasn't): Commons' top 8 hits for Nakamura were all 2008-2016, all
  dropped by the 8-year recency rule; a current story's search now retries
  the newest uploads for the same query before giving up.
- 2026-10-24: PR #78 reset (streak 1 -> 0). Reset: the Bodhana Sivanandan
  IM-record piece carried a "Finnish clubs in Budva" section (unrelated,
  and a repeat of the Club Cup final's) -- the Finnish sub-section fired on
  "club cup" anywhere in the opening; now headline only. Minor: Bodhana's
  2400 tied to the WGM title (IM's), "Bodhana's record" (Polgar's), her
  run after round 1 (five wins and a draw, not "two wins"); Club Cup final
  "sweet turn for both men" (Giri and Erdogmus); the event page's new 2026
  row lacked its "Budva" note. First event-page update committed by the
  pipeline itself (Bayegan Pendik). Carlsen MOVE Cup and Oceania calendar
  clean (my "increment was his call" flag dropped, user's call).
- 2026-10-23: PR #77 clean (streak 0 -> 1, user's call). Minor, fixed: Club
  Cup round 6 "at most one of the leading trio can finish on 13" (two:
  Novy Bor play Elektroprivreda; I called it a reset, user ruled minor);
  So's title "four years after the last" (five; Chess.com's slip);
  Yakubboev "teammate" (Uzbekistan teammate, rival clubs); a line about the
  standings table; two So quotes split across paragraphs. Pipeline bug: the
  first event-page/player-page update (So, 2026 U.S. Champion) was made on
  the runner but never committed (git add only covered articles) -- applied
  by hand, the event page now leads with So. Fixed at the source: the
  workflows commit all of src/content/, and the paragraph splitter keeps a
  paragraph whole rather than break inside a quote.
- 2026-10-22: PR #76 reset (streak stays at 0). Reset: the U.S.
  Championship final-round piece called So "the defending champion" --
  Chess.com's unnamed "The American number-one and defending champion went
  over his full game" meant Caruana. Also fixed: a 2008 photo of So aged
  15 (all three recent So photos were in the front-page cooldown; now a
  2025 Caruana photo), "October's" Cairo rapid (September's; minor, user's
  call), "very likely sealed" (would have), "nearly the whole event" (the
  second half), "Thursday" playoff (today), "Russia's Zemlyanskii" (Russia
  rule), "West Rand Closed 2026all". Club Cup round 5 (merged
  ChessBase/Chess.com) and Atyrau final checked clean. Fixed at the
  source: the fact check lists every description attached to a person
  (title, role, age, nationality, rating) and checks the source gives it to
  the same person; it also gets our records of each event's latest winner
  (event pages + EXTRA_TITLE_HOLDERS) to test "defending champion" claims;
  current stories never use a dated photo older than 8 years.
- 2026-10-21: PR #75 reset (streak stays at 0). Reset (user: "unacceptable"):
  FIDE's World Championship side-events notice ("Join side activities...",
  sign-ups at tickets.fide.com) was drafted as an article, with FIDE's
  rhetorical "where else can you play against Anand" read as a programme
  item (dropped). Minor: U.S. Championship round 10 piece repeated
  Chess.com's "Abdusattorov lost in round two" (round four), put So's
  remark about Niemann's goal as our own comment, and used the So photo
  still on the front page (now Tata 2023); Club Cup round 4 piece "two
  defeats on the top boards" (board order unknown) and "1/2" scores. Fixed
  at the source: side-event/"join activities" headlines and bodies pointing
  to tickets.fide.com or "secure your place" are skipped as notices.
- 2026-10-20: PR #74 reset (streak 1 -> 0). Resets: two European Club
  Cup round 3 reports drafted (Chess.com's, headlined "Erdogmus Climbs To
  World No. 15", and ChessBase's) -- Erdogmus piece dropped, its live-list
  line folded into the ChessBase piece; and that piece called a tiebreak
  column "game points" (44/42; really 17 and 16½). Minor: So-Caruana piece
  credited our Caruana preview with a point about So it never made, "a few
  games" (two), fact-checker's clumsy "penultimate round and one more";
  Neiksans piece assumed he left "in their teens" and ran an advert-like
  courses section (cut to one line); calendar "later in the week". Fixed
  at the source: two items naming the same major event always reach the
  merge check, and the check treats same-round reports as one story.
- 2026-10-19: PR #73 clean (streak 0 -> 1, user's call). Borderline,
  fixed: round 8 gave So a "fifth win" (his fourth; ChessBase's slip
  again) and a 2008 photo of him aged 15 (now 2023); Club Cup round 2
  headline "Murzin's Swindle Rescues..." softened to "Keeps ... Clear".
  Minor: a first-person line. Total Chess and Sindarov seconds checked
  clean ("Likely Madaminov" in the headline). Bug of mine: the Finnish
  clubs section was missing -- the fact-check pass never saw the
  chess-results data and cut it; added by hand (Etela-Vantaa 4-2,
  Aatos 6-0, Gambiitti 2-4). Fixed at the source: the fact-checker gets
  the Finnish data, the run logs whether it was found, and win counts are
  checked against the score.
- 2026-10-18: PR #71 reset (streak stays at 0). Resets: the round 7
  piece gave So "four wins" (3W 4D on 5/7; ChessBase's own slip, checked
  round by round); and a ChessBase European Club Cup preview (67) was
  drafted over Chess.com's round 1 report (54), the event having started
  (replaced by the round 1 report, with a Finnish clubs sub-section).
  Borderline, fixed: Fischer headline "and Chess Missed It" (the magazine
  missed it), his gravestone captioned "Bobby Fischer" (now a neutral
  photo), "seventy years ago today" a day late. Minor: round 8 and Krush
  lines, calendar wording. World Cup spots piece clean. PR #72 (weekly
  recap) clean: all 16 links and claims checked; two lines about our own
  headline/source reworded, round 7 and Club Cup lines added. Fixed at the
  source: European Club Cup on the major-event list; a "kicks off" or
  "preview" headline gets only the preview bonus; any round report makes
  a preview stale; Club Cup pieces get a Finnish clubs sub-section from
  chess-results (teams by federation flag, results per round).
- 2026-10-17: PR #70 reset (streak stays at 0). Resets: the youth worlds
  piece ("Three Perfect Scores Lead the Youth Worlds") grouped leaders of
  separate age-group sections, and left out Under 17 again (rewritten
  section by section, headline on Sameh-Kuandykuly in the U13 Open);
  the Dortmund 2027 piece said the announcement gave no dates when the
  lede says 8-15 August, and showed an unrelated named player
  (Kim Steven Yap, Dubai 2013). No round 7 U.S. Championship report:
  Chess.com had not published it. Fixed at the source: ChessBase's lede
  is kept on top of the ingested full text; the loose "{continent} chess"
  and "chess tournament" photo tiers are gone (neutral pool instead);
  drafting and fact-check prompts keep each standing in its own section.
  After publishing, user unpublished the Dortmund piece: it was a ChessBase
  "Press release" and read as an advertisement. Press releases are now
  skipped with no exceptions ("by Press release" byline, or "press
  release" in the headline).
- 2026-10-16: PR #69 reset (streak stays at 0). Resets: the U.S.
  Championship round 6 piece repeated Chess.com's "would be the first to
  win five U.S. Championships in a row" right before linking our own piece
  saying a fifth would equal Reshevsky's five (now "equal"); and its
  Caruana photo was a frame from the same 2024 Candidates shoot as Titled
  Tuesday's, still on the front page (now Awonder Liang). Minor: Atyrau
  piece had both seeds on "a zero in the first two rounds" (each lost one
  game); Vaganian's Euwe simul is dated 1965 (13, not "15"), Dortmund was
  last year; calendar euros; Xiong and So-Woodward line added. Fixed at
  the source: the photo cooldown orders same-day articles by score like
  the front page, and "_02"/"_03" frame numbers count as one shoot.
- 2026-10-15: PR #68 reset (streak stays at 0). Resets: the U.S.
  Championship round 5 report said "four rounds left" after round 5 of an
  11-round event (six); and FIDE's World Championship ticket-sale notice
  was drafted (dropped), padded with unsourced pricing guesses. Minor:
  Woodward photo had no caption (run-together file name), Shogdzhiev piece
  gained his one loss and the record deadline, youth worlds piece gained
  the Under 17 sections. ChessBase's feed timed out this run. Fixed at the
  source: ticket and pass sale headlines skipped as notices; run-together
  names caption; drafting and fact-check prompts check rounds left.
- 2026-10-14: PR #67 reset (user's call; streak stays at 0). The U.S.
  Championship round 4 report had no game board: ChessBase (primary) has
  no PGN and the merged Chess.com source with all four games was never
  tried, and a board also needed a quoted move. Also: Lee's ending was
  rook vs bishop, not opposite-coloured bishops as ChessBase said (game
  moves checked); calendar piece presented senior events (Usedom, Cap
  Negret 65+/50+) as ordinary opens; Titled Tuesday ending read the win
  as form when it came from time-scramble wins. Fixed at the source: the
  board is looked up on every merged source and attached without quoted
  moves.
- 2026-10-13: PR #66 reset (streak 1 -> 0). Dropped (user's call): a
  media-accreditation notice ("ridiculous" to publish) and a FIDE Council
  decision list from 21 September framed as if the Samarkand Assembly were
  still to come, with an unrelated Magnus Carlsen photo. Fixes: R3 photo
  (So aged 15 -> Shankland), "Alice Lee, 16" and a passed round-4 date cut,
  Xiong-Shankland board added (Chess.com's novelty "N" had shifted move
  links); Shenzhen board moved from a drawn rapid game to the Armageddon,
  "ten games" -> seven. Added by hand: the Fagernes final (Jumabayev wins,
  Gloeckler's second GM norm), which had scored 51 and was left out.
  Fixed at the source: administrative notices skipped like promotional
  items; organisation photo searches use the logo only; the decider is
  taken when one round holds several games between a pair; novelty markers
  stripped; +25 for the final result of an event we've followed.
- 2026-10-12: PR #65 clean (streak 0 -> 1). Munich 1936 and Bundesliga
  round 1-3 pieces checked claim by claim against ChessBase; Navara-MVL
  embed and both photos fine. Minor: "Solingen's" Navara, "most
  hard-fought" (all three Baden-Baden wins were 4½-3½), "former FIDE world
  champion", Munich headline "Won 20-0" -> "Won Every Match". No U.S.
  Championship piece: Chess.com had not yet published round 3.
- 2026-10-11: PR #63 reset (streak stays at 0). Resets: the U.S.
  Championship round 2 piece showed a footballer ("Wesley moraes ferreira
  da silva") -- the photo match ignored two-letter surnames, so "Wesley So"
  matched on "Wesley"; and the round 1 report was drafted in the same batch
  as round 2 (dropped; its "round 2 is on Saturday" had passed). Also:
  Freestyle Friday (115) and an Olympiad travel diary (100) outscored both
  U.S. Championship round reports on passing "Olympiad" mentions. Minor:
  So/Titled Tuesday link and "five-time-title chaser" (R2), a line about
  qualifying places (Freestyle), unrelated Uzbek-team photo (travel piece,
  now neutral), Oceania "was classical" -> "mostly classical". Fixed at the
  source: two-letter surnames must match, the major-event bonus needs the
  event in the headline or opening 200 characters, event headlines with a
  colon aren't profiles, and an earlier round's report is dropped when a
  later round of the same event is in the batch. PR #64 (weekly recap)
  clean: all 21 links and every claim checked.
- 2026-10-10: PR #62 reset (streak 1 -> 0). Selection bug: ChessBase's
  Caruana / U.S. Championship piece (opening week of the event) scored 47
  and lost to a ChessBase product review (52, lifted by a +15 Nordic bonus
  from "Scandinavian Defence"); Dubov's bullet challenge got the +45
  major-event bonus from "former world rapid chess champion". Fixed: Nordic
  bonus removed (user's call), U.S./U.S. Women's Championships and other
  marquee events added to the major list, +40 for major-event previews,
  product and book reviews skipped as promotional, a player's title no
  longer counts as the event. Ris review dropped; Caruana piece written by
  hand from the ChessBase source. Dubov piece: "tiny" sweep odds corrected
  (about 1 in 8), group-photo caption clarified; kept (user's call).
- 2026-10-09: PR #61 clean (streak 0 -> 1, user's call: borderline, the
  pipeline did what it was told). Africa calendar piece gave two "Open"
  sections their events' summed counts (Jumuiya 190 vs 84, ABACUS 124 vs
  49) -- the 2026-10-07 section merge summed youth sections in under the
  Open's name; it now keeps the section's own count. A one-day "Swiss
  Manager Training Recap" was cut. Adams 3.Bc4 piece: "never challenges
  the centre" softened, "later rounds" dropped (the Olympiad is over).
  Fagernes round 7 and the anti-cheating explainer checked clean (the
  explainer's arbiters photo kept, user's call).
- 2026-10-08: PR #60 reset (streak stays at 0). Reset (user's call: "we
  can't make up arrogant quotes for country presidents"): the
  Tokayev-Turlov social copy had President Tokayev hold up Kazakh chess as
  a model for other federations -- Turlov's line -- and the headline
  stated it as fact ("Kazakhstan Becomes the Model"); both reworded as
  Turlov's pitch, and a line about the release cut. Minor: Svane piece
  gained his board-three gold and unbeaten 13W/7D Olympiad record.
  Chess960 explainer checked clean. Fixed at the source: drafting and
  fact-check prompts now keep every claim with its speaker and never state
  one person's claim as fact in a headline.
- 2026-10-07: PR #59 reset after publishing (streak 1 -> 0). The calendar
  piece presented our classical-weighted shortlist as the whole month
  ("ran on classical chess"); South America's September was 514 rapid, 123
  classical. Opening and social copy fixed live. Fixed at the source: the
  month's full format counts now go to the drafting model with a rule not
  to describe the month from the list's format mix.
- 2026-10-07: PR #59 first logged as clean (streak 0 -> 1). Minor only: Germany piece
  "same Olympiad board order" -> "same Olympiad team"; Titled Tuesday piece
  gained Artemiev's 9.5/11 tiebreak win (first since 2021, Nakamura 9th)
  and lost an unsourced "reputation for quick play" line; calendar piece
  called Tigre (9 days) the longest when Rosario ran 10. Pipeline: small
  fields (<10, known counts only) penalised, more youth words, sections of
  one event merged, event lengths precomputed for the drafting model.
- 2026-10-06: PR #58 reset (streak 1 -> 0). Reset: the Fagernes round-2
  piece said top seed Elham Amar "had Black against Krishnan Ritvik and
  lost"; the source caption gave the result as (0-1), i.e. Amar won. Body,
  social copy and meta rewritten; photo moved from Amar to leader Harika
  Dronavalli. Minor: the Larsen-Gheorghiu piece checked out move for move,
  but its photo was a craft board of a Botvinnik-Tal 1960 position (alt
  text named them); swapped to Bent Larsen in 1970. Fixed at the source:
  drafting and fact-check prompts now spell out 1-0 / 0-1 / draw and
  require checking the player's colour before saying who won.
- 2026-10-05: PR #57 clean (streak 0 -> 1). Every claim and link in all
  five pieces checked against the three ChessBase sources and the calendar
  data; no resets. Minor fixes only: Speelman piece invented "the name is
  borrowed from Bruegel" (cut to the column's own image caption) and got
  the Kovalenko-Mwadzura 15.Nb1! embed; Ucok piece now notes the author
  helps run the programme, and drops a "crossed 2700 at 14" the source
  itself contradicts; Sahel headline reworded ("Sousse 1967 Next" read as
  a date). Pipeline: the Olympiad game lookup only checked each bracket's
  last 3 rounds, so round-1/3 games were never found; it now checks the
  rest in a second pass.
- 2026-10-04: PR #55 reset (streak stays at 0). Reset: ChessBase's full
  Judit Polgar festival report was drafted three days after we had
  published the same festival's simul result from Chess.com (dropped).
  The Nakamura Bullet Brawl piece and the ratings explainer checked out.
  Fixed at the source: the coverage check now treats a fuller write-up of
  the same single event as already covered unless it reports something
  new. PR #56 (weekly recap) reviewed clean: all 19 links and every claim
  checked; three minor wording edits (runoff margin, a line about our own
  piece, ratings paragraph now leads with Sindarov). Also: the recap
  workflow "failed" on a GitHub API error while requesting review after
  the PR was created; the reviewer request is now a separate, retried,
  non-fatal step in both workflows.
- 2026-10-03: PR #54 reset (streak stays at 0). Resets: a stale
  Freestyle Friday preview ("returns October 2") drafted in the same batch
  as that event's result (dropped); and the Jon Speelman 70th-birthday
  profile showed Nigel Short, his rival in the story -- Speelman's own
  photo ("JonSpeelman24.jpg") was skipped because the name is run
  together. Minor (no reset): two lines talking about the source, and
  cut-off tournament names in the Asia calendar piece. Fixed at the
  source: People pieces only try their subject's photo; run-together
  names match and 3-letter first names count in strict photo matching;
  a same-batch check drops a preview when its result is also in;
  calendar names cut at 50 characters are trimmed to the last word.
- 2026-10-02: PR #53 reset (streak stays at 0). Resets: story merging
  attached Freestyle Friday and the Hanna Sayce stalking case to the U.S.
  Championship piece, and FIDE's schools report to ChessBase's rating
  piece -- which also left FIDE's own rating-list story to be drafted as
  a second, duplicate rating piece (dropped); and the FIDE Assembly piece
  reused the Turlov photo still on the front page. Minor (no reset): So
  "stays sixth" (fifth to sixth), "within 50 points" (70), "only player
  who qualified as champion", US Chess vs FIDE ratings not stated,
  Erdogmus's age line, two lines talking about the source. Fixed at the
  source: merges now need a model's yes on top of name overlap;
  "FIDE Ratings - <month>" counts toward the one-rating-list-a-day cap;
  the photo reuse window counts published articles only.
- 2026-10-01: PR #52 needed fixes in all four drafts (streak stays at 0).
  Turlov interview: an unrelated FIDE schools-tournament report was merged
  in (matched on sentence-start words "What", "They") and got its own
  section; the American Chess Magazine interview was credited to ChessBase,
  which only republished it. Kasparov: headline said "Named" where the
  source says prosecutors haven't named him, plus our own dot-connecting
  on the alleged plot. Polgar: a guess stated as fact. Calendar piece:
  wrong entry/format counts, invented event descriptors, "no city is given
  in the data", and a portrait of an unrelated arbiter as its photo.
  Fixed at the source: the fact-check pass now covers headline, social
  copy and meta, and calendar pieces (against their data, with counts
  precomputed); guesses stated as fact get flagged or removed, while
  flagged speculation and reasonable readings stay (user's call); no
  speculation on allegations; extra sources about a different story are
  ignored; sentence-start words no longer count as names when merging;
  calendar photos only match tournament names, else a neutral image.
- 2026-09-30: PR #51 needed fixes (streak stays at 0). Two of four
  drafts dropped: a ChessBase round-10 Olympiad report that went stale
  once the event ended (we'd already published the gold result), and the
  Uzbekistan winners' interview, published the day before from the same
  URL under a headline the title-based duplicate check couldn't match.
  The Wesley So Titled Tuesday piece carried an unrelated merged source
  (London Classic) and credited So's own tweet to Chess.com; fixed. The
  Bodhana Sivanandan piece checked out in full. Fixed at the source:
  coverage.py now drops any candidate whose URL is already a source of a
  published article, before the model check. Still open: no rule yet for
  stale round reports of an event we've already closed out.
- 2026-09-29: PR #50 needed fixes (streak reset). Chess.com's RSS
  teaser is cut to 250 characters, and the drafts were written from it:
  a Bullet Brawl piece shipped a cut-off name ("GM Oleksa...") plus
  reader-facing talk about "the excerpt we had", and a Total Chess piece
  duplicated FIDE's article from four days earlier while wrongly claiming
  the format was unknown. First batch on Sonnet 5.5. Fixed at the
  source: ingest.py now fetches full text for truncated teasers, and
  coverage.py drops stories already covered in the last week. Dropped
  the duplicate, rewrote the Bullet Brawl piece from the full article.
  (Adding the 68-career-wins figure, and keeping the premove line as
  original color, were not counted against the streak.)
- 2026-09-28: PR #49, the Olympiad gold/closing-ceremony batch, reviewed
  clean -- every medal, performance rating, trophy, and category prize
  checked against FIDE's and Chess.com's real coverage, including one
  name flagged for extra scrutiny (Ihor Samunenkov, board-four gold)
  confirmed genuine straight from FIDE's own article. All 5 internal
  links resolved. No fixes needed.
- 2026-09-27: PR #48, the weekly recap, reviewed clean -- all 15 internal
  links resolved to real published articles and every claim checked out
  sentence-by-sentence against its linked article's own body. No fixes
  needed.
- Last reset: 2026-11-22, weekly recap (see above).
- Earlier resets: 2026-11-16; 2026-11-15; 2026-11-14; 2026-11-12; 2026-11-11 (PR #99); 2026-11-10 (PR #98); 2026-11-08 (PR #95); 2026-11-07 (PR #94); 2026-11-06 (PR #93); 2026-11-05 (PR #92); 2026-11-04 (PR #91); 2026-11-03 (PR #90); 2026-11-02 (PR #89); 2026-11-01 (PR #87); 2026-10-31 (PR #86); 2026-10-30 (PR #85); 2026-10-29 (PR #84); 2026-10-28 (PR #83); 2026-10-27 (PR #82); 2026-10-24 (PR #78); 2026-10-22 (PR #76); 2026-10-21 (PR #75); 2026-10-20 (PR #74); 2026-10-18 (PR #71); 2026-10-17 (PR #70); 2026-10-16 (PR #69); 2026-10-15 (PR #68); 2026-10-14 (PR #67); 2026-10-13 (PR #66); 2026-10-11 (PR #63); 2026-10-10 (PR #62); 2026-10-08 (PR #60); 2026-10-07 (PR #59); 2026-10-06 (PR #58); 2026-10-04 (PR #55); 2026-10-03 (PR #54); 2026-10-02 (PR #53); 2026-10-01 (PR #52); 2026-09-30 (PR #51); 2026-09-29 (PR #50); 2026-09-27 (PR #47 -- a year range like "2024-2026" next to
  an "Olympiad" mention was misread as a match score, wrongly attaching a
  round-10 team-standings table to the FIDE Excellence Awards ceremony
  piece, an article with zero actual round results. Fixed the underlying
  scoreline regex -- see scripts/selection.py, _SCORELINE_RE -- rather than
  just editing the article. No article-content errors found this batch;
  both pieces checked out fact-for-fact against their real sources.)
