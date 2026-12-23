// Daily puzzle schedule (user's call, 2026-12-21): tactics from the
// Lichess puzzle database (CC0), one per date, easiest on Monday and
// hardest on Sunday. data/puzzles.json is built by
// scripts/build_puzzle_pool.py.
import data from '../../data/puzzles.json';

export interface Puzzle {
  date: string;
  id: string;
  fen: string;
  moves: string[];
  rating: number;
  themes: string[];
}

const all = (data as { puzzles: Puzzle[] }).puzzles;

const iso = (d: Date) => d.toISOString().slice(0, 10);

/** The puzzle for a date: that day's, else the latest one before it. */
export function puzzleFor(day: string = iso(new Date())): Puzzle {
  let pick = all[0];
  for (const p of all) {
    if (p.date <= day) pick = p;
    else break;
  }
  return pick;
}

/** Today's puzzle and the next few days', so the page can pick by the
 *  reader's own date even when no deploy has happened since. */
export function upcoming(days = 10, from: string = iso(new Date())): Puzzle[] {
  const today = puzzleFor(from);
  const start = all.indexOf(today);
  // Back a full week, so every day since Monday can be opened from the
  // week chart whatever the reader's time zone or the last deploy.
  return all.slice(Math.max(0, start - 7), start + days);
}

export { themeLabels } from './puzzleThemes';
