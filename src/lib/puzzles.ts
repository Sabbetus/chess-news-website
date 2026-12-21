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
  return all.slice(Math.max(0, start - 1), start + days);
}

// Lichess theme keys -> readable labels (only the common ones; others are
// split from camelCase).
const LABELS: Record<string, string> = {
  mateIn1: 'Mate in 1', mateIn2: 'Mate in 2', mateIn3: 'Mate in 3', mateIn4: 'Mate in 4',
  short: '', long: '', oneMove: '', middlegame: 'Middlegame', endgame: 'Endgame', opening: 'Opening',
  crushing: '', advantage: '', equality: '', master: '', masterVsMaster: '', superGM: '',
  backRankMate: 'Back-rank mate', hangingPiece: 'Hanging piece', discoveredAttack: 'Discovered attack',
  doubleCheck: 'Double check', trappedPiece: 'Trapped piece', advancedPawn: 'Advanced pawn',
  kingsideAttack: 'Kingside attack', queensideAttack: 'Queenside attack', quietMove: 'Quiet move',
  defensiveMove: 'Defensive move', xRayAttack: 'X-ray attack', smotheredMate: 'Smothered mate',
};
export function themeLabels(themes: string[]): string[] {
  return themes
    .map((t) => (t in LABELS ? LABELS[t] : t.replace(/([A-Z])/g, ' $1').replace(/^./, (c) => c.toUpperCase()).toLowerCase().replace(/^./, (c) => c.toUpperCase())))
    .filter(Boolean);
}
