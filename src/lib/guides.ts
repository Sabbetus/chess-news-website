// The Learn section's evergreen guides, in the groups and order that
// /learn/how-chess-works/ lists them. A guide has no lens, so its page
// belongs to Learn instead.
export const GUIDE_GROUPS = [
  { label: 'Playing in tournaments', slugs: ['first-chess-tournament', 'over-the-board-rules', 'choosing-a-chess-tournament', 'fide-rating', 'chess-notation'] },
  { label: 'Ratings, titles and formats', slugs: ['chess-ratings', 'online-vs-fide-ratings', 'chess-titles', 'time-controls', 'swiss-system-tiebreaks', 'chess960-freestyle'] },
  { label: 'The chess world', slugs: ['world-championship-cycle', 'how-chess-players-make-money', 'anti-cheating'] },
];
export const GUIDES = GUIDE_GROUPS.flatMap((g) => g.slugs);
