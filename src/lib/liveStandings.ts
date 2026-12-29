// data/live-standings.json (scripts/live_standings.py, not committed): the
// current top 10 of every event being played. Missing in a local checkout.
export interface StandingsRow { rank: number; title: string; name: string; fed: string; rating: string; points: string }
export interface StandingsTable {
  label: string; url: string; updatedAt: string; round: number; final: boolean; rows: StandingsRow[];
}
const files = import.meta.glob<Record<string, StandingsTable[]>>('../../data/live-standings.json', { eager: true, import: 'default' });
export const LIVE_STANDINGS: Record<string, StandingsTable[]> = Object.values(files)[0] ?? {};
