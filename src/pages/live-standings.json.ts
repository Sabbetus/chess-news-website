// The standings this build shows, for scripts/live_standings.py to fall back
// on when Chess-Results can't be read at the next build.
import { LIVE_STANDINGS } from '../lib/liveStandings';

export const GET = () =>
  new Response(JSON.stringify(LIVE_STANDINGS), { headers: { 'Content-Type': 'application/json' } });
