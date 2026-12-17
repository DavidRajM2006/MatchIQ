# How MatchIQ calculates cricket statistics

Every figure is derived from Cricsheet ball-by-ball data at request time
(`backend/app/cricket/stats.py`, `scorecard.py`). Nothing is copied from other
statistics sites, so figures cover **only imported matches** and can differ from
official career records (e.g. matches Cricsheet does not have).

## Scope
- Innings totals include penalty runs awarded outside the over-by-over record (shown under extras).
- Super-over innings are excluded from careers and leaderboards (shown on scorecards).
- A player "batted" in an innings if they faced a ball, stood at the non-striker's end,
  or were dismissed (e.g. run out without facing).

## Batting
| Figure | Definition |
|---|---|
| Balls faced | every delivery to the batter except wides (no-balls count) |
| Fours / sixes | 4 or 6 off the bat that reached the boundary (all-run fours excluded) |
| Not out | batted and not dismissed; *retired hurt* and *retired not out* are not dismissals |
| Average | runs ÷ dismissals (blank when never dismissed) |
| Strike rate | runs per 100 balls faced |
| 50 / 100 | innings of 50–99 / 100+ |
| Duck | dismissed for 0 (0 not out is not a duck) |
| Highest score | `*` when that score was not out |

## Bowling
| Figure | Definition |
|---|---|
| Balls | legal deliveries (not wides or no-balls) |
| Runs conceded | runs off the bat + wides + no-balls (byes, leg-byes and penalties are not charged) |
| Wickets | bowled, caught, caught & bowled, lbw, stumped, hit wicket |
| Maiden | a complete over bowled by one bowler conceding nothing |
| Economy | runs ÷ overs, using each match's own balls per over (handles historic 8-ball overs) |
| Average / strike rate | runs ÷ wickets / balls ÷ wickets |
| Best bowling | most wickets in an innings, then fewest runs |
| Overs column | shown as balls when a career mixes 6- and 8-ball overs |

## Team records
Head-to-head counts every imported match between the two teams. Teams are separate per
gender ("India" men's and women's are different teams).

## Leaderboards
Rate-based rankings (average, strike rate, economy) default to a minimum of 10 innings so a
single short innings cannot top the list; the qualification can be changed.
