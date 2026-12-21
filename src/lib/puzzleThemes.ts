// Lichess puzzle theme keys -> readable labels. Kept apart from
// puzzles.ts so the board's script can import it without pulling the
// whole daily schedule into the page's JavaScript.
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
