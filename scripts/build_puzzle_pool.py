"""Build data/puzzles.json, the daily puzzle schedule (user's call,
2026-12-21: a daily tactics puzzle under the Learn menu and on the front
page, from the Lichess puzzle database).

The database (database.lichess.org, CC0) is ~300 MB compressed, so it is
streamed once and only a small pool is kept: well-tested, popular puzzles,
two to four solver moves long, sorted into seven rating bands -- one per
weekday, easiest on Monday, hardest on Sunday. The schedule assigns one
puzzle per date from START; the site picks today's at build time and the
page's script picks again by the reader's date, so a day without a deploy
still shows the right puzzle.

Run by hand (rarely): python scripts/build_puzzle_pool.py [local .csv.zst]
(streaming straight from the URL can stall; downloading the file first
with curl and passing its path is the reliable way)
Needs: pip install zstandard requests
"""
from __future__ import annotations

import csv
import io
import json
import random
import sys
from datetime import date, timedelta
from pathlib import Path

import requests
import zstandard

URL = "https://database.lichess.org/lichess_db_puzzle.csv.zst"
OUT = Path(__file__).resolve().parent.parent / "data" / "puzzles.json"
START = date(2026, 12, 21)  # a Monday: day 0 is the easiest band
WEEKS = 104  # two years of puzzles
# Monday .. Sunday
BANDS = [(1000, 1300), (1200, 1500), (1400, 1700), (1500, 1800), (1700, 2000), (1900, 2200), (2100, 2500)]
MIN_POPULARITY = 95
MIN_PLAYS = 2000  # hard puzzles are played less; 5000 left too few above 2100
MAX_DEVIATION = 80
SKIP_THEMES = {"veryLong"}
# The trainer behind "Next puzzle" (user's call, 2026-12-21: readers who
# get hooked should keep solving here, not hop to Lichess): PRACTICE_SIZE
# puzzles per 100-point band, one small file per band in public/, fetched
# only when a reader asks for more. Never a scheduled daily puzzle.
PRACTICE_DIR = Path(__file__).resolve().parent.parent / "public" / "learn" / "practice"
PRACTICE_LO, PRACTICE_HI, PRACTICE_STEP = 600, 2800, 100
PRACTICE_SIZE = 400


def band_of(rating: int) -> list[int]:
    return [i for i, (lo, hi) in enumerate(BANDS) if lo <= rating < hi]


def main() -> None:
    rng = random.Random(20261221)
    pools: list[list[dict]] = [[] for _ in BANDS]
    seen = [0] * len(BANDS)
    practice_bands = list(range(PRACTICE_LO, PRACTICE_HI, PRACTICE_STEP))
    practice: dict[int, list[dict]] = {b: [] for b in practice_bands}
    practice_seen: dict[int, int] = {b: 0 for b in practice_bands}
    if len(sys.argv) > 1:
        raw = open(sys.argv[1], "rb")
    else:
        resp = requests.get(URL, stream=True, timeout=60)
        resp.raise_for_status()
        raw = resp.raw
    with raw:
        reader = zstandard.ZstdDecompressor().stream_reader(raw)
        rows = csv.reader(io.TextIOWrapper(reader, encoding="utf-8"))
        header = next(rows)
        col = {name: i for i, name in enumerate(header)}
        for row in rows:
            moves = row[col["Moves"]].split()
            if not 3 <= len(moves) <= 8:
                continue
            if int(row[col["Popularity"]]) < MIN_POPULARITY or int(row[col["NbPlays"]]) < MIN_PLAYS:
                continue
            if int(row[col["RatingDeviation"]]) > MAX_DEVIATION:
                continue
            themes = row[col["Themes"]].split()
            if SKIP_THEMES & set(themes):
                continue
            rating = int(row[col["Rating"]])
            puzzle = {
                "id": row[col["PuzzleId"]],
                "fen": row[col["FEN"]],
                "moves": moves,
                "rating": rating,
                "themes": themes,
            }
            pb = rating - rating % PRACTICE_STEP
            if pb in practice:
                practice_seen[pb] += 1
                cap = PRACTICE_SIZE + 40  # room to drop daily puzzles later
                if len(practice[pb]) < cap:
                    practice[pb].append(puzzle)
                else:
                    j = rng.randrange(practice_seen[pb])
                    if j < cap:
                        practice[pb][j] = puzzle
            # Reservoir sampling, so the whole file is read once and every
            # eligible puzzle has the same chance.
            for b in band_of(rating):
                seen[b] += 1
                if len(pools[b]) < WEEKS:
                    pools[b].append(puzzle)
                else:
                    j = rng.randrange(seen[b])
                    if j < WEEKS:
                        pools[b][j] = puzzle
    used: set[str] = set()
    schedule = []
    for week in range(WEEKS):
        for day, pool in enumerate(pools):
            # Bands overlap; never schedule the same puzzle twice.
            pick = next((p for p in pool[week:] + pool[:week] if p["id"] not in used), None)
            if pick is None:
                continue
            used.add(pick["id"])
            schedule.append({"date": (START + timedelta(days=week * 7 + day)).isoformat(), **pick})
    OUT.write_text(json.dumps({"source": "Lichess puzzle database (CC0)", "start": START.isoformat(), "puzzles": schedule}, indent=0) + "\n")
    print(f"eligible per band: {seen}; scheduled {len(schedule)} puzzles from {START}")
    PRACTICE_DIR.mkdir(parents=True, exist_ok=True)
    for old in PRACTICE_DIR.glob("*.json"):
        old.unlink()
    total = 0
    for band, pool in practice.items():
        rows = [[p["id"], p["fen"], " ".join(p["moves"]), p["rating"], " ".join(p["themes"])] for p in pool if p["id"] not in used][:PRACTICE_SIZE]
        if not rows:
            continue
        (PRACTICE_DIR / f"{band}.json").write_text(json.dumps(rows, separators=(",", ":")) + "\n")
        total += len(rows)
    print(f"practice: {total} puzzles in {len(practice)} bands")


if __name__ == "__main__":
    main()
