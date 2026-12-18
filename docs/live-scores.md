# Live scores

Pages: `/cricket/live` and `/football/live`. Provider and licence: [data-sources.md](data-sources.md).

## Setup
Create an account at https://highlightly.net, copy the key from the dashboard and add
`HIGHLIGHTLY_API_KEY=...` to `backend/.env`. Run `alembic upgrade head`, then restart the backend.
Without a key the pages say live scores are not set up, and nothing else changes.

## How often scores update
The free plan gives 100 requests a day per sport, and a request returns at most 100 matches. A busy
football Saturday (about 440 matches) needs five requests just to load once. So:

1. **Only on demand.** Nothing is requested unless somebody opens a live page. The page asks
   MatchIQ's server every minute; the server usually answers from what it has saved.
2. **Saved in the database.** Visitors share results, and a restart costs nothing.
3. **Only pages that can have changed.** If no match on a page of 100 is under way, it is not
   requested again.
4. **Paced.** The gap between updates grows as the day's allowance shrinks, with a 2-minute minimum.
   Watching one page of matches all day means roughly 8 minutes between updates at first, 15 to 20
   by the afternoon, and a pause late in the evening. A day with several pages under way is slower.
5. **A reserve** of 6 requests is kept so that other days can still be opened.

The page always shows how old its scores are, and says so when updates are paused or failing.
We assume the allowance renews at midnight UTC; if the provider says otherwise, its answer wins.

## Code
- `app/live/`: provider client, saved pages and the update rules. Knows nothing about either sport.
- `app/cricket/live.py`, `app/football/live.py`: how to read each sport's matches.
- To change provider, replace `client.py` and those two readers.

## Limits
- Scores only: no live scorecards, line-ups or ball-by-ball yet (each would cost a request per match).
- The lock that stops duplicate requests works within one server process.
