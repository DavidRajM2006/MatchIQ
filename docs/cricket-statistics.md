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

## Formats
| Format | Matches included |
|---|---|
| Test, ODI | as Cricsheet labels them |
| T20I | T20 matches between international teams |
| T20 ("All T20s") | **every** T20 match: internationals and leagues (IPL) together, as on most cricket sites, so T20I figures are also inside it |

## Players and names
Cricsheet names players as scorecards do ("RG Sharma"), and different people can share a
name. Identity always comes from Cricsheet's register id, never the name. Cricsheet's
people register (`python -m app.cricket.ingest.register`) adds each person's unique name
("Rohit Sharma (2)") and the other names they are known by ("Rohit Sharma" for RG Sharma),
so searches find them; results show each player's main team to tell namesakes apart.

## Coverage
Cricsheet's archive starts around 2002 for international matches and is missing a few
matches, so careers that began earlier, or that include missing matches, total slightly
less than official records. Example: Rohit Sharma's official T20I record is 159 matches,
4,231 runs and 5 hundreds; the archive holds 153 of those matches (4,027 runs, 4 hundreds).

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

## Partnerships & fall of wickets
| Figure | Definition |
|---|---|
| Partnership | consecutive deliveries with the same two batters at the crease |
| Partnership runs | all runs scored while together, **including extras** (so they add up to the total) |
| Partnership balls | deliveries except wides |
| Wicket column | the wicket the stand was for; a retirement ends a stand without adding a wicket, so two stands can share a number |
| Unbroken (`*`) | the pair were still together when the innings ended |
| Fall of wickets | team score and overs when each team wicket fell (penalty runs awarded before the innings included) |

## Team pages
| Figure | Definition |
|---|---|
| Won / lost | matches with a winner. A tie counts only as tied, even when a super over decided it (as in official records) |
| Win % | won ÷ (played − no result) |
| Top players | runs / wickets **for** that team (bowling: when the opponent was batting) |

## Venue pages
| Figure | Definition |
|---|---|
| Avg 1st inns | average total of the first innings, in matches that produced a winner |
| Won batting 1st / 2nd | of matches with a winner, whether the side that batted first won |
| Highest total | highest innings total at the ground (super overs excluded) |
| Lowest all out | lowest total with 10 wickets down |

Venues are identified by Cricsheet registry id, so different spellings of a ground's name
count as one venue (the first-seen name is shown).

## Team records
Head-to-head counts every imported match between the two teams. Teams are separate per
gender ("India" men's and women's are different teams).

## Leaderboards
Rate-based rankings (average, strike rate, economy) default to a minimum of 10 innings so a
single short innings cannot top the list; the qualification can be changed.

## Fielding
| Figure | Definition |
|---|---|
| Catches | dismissals *caught* credited to the named fielder; a *caught and bowled* is the bowler's catch |
| Stumpings | dismissals *stumped*, credited to the wicketkeeper named |
| Run-outs | every fielder named in a run-out is credited (so one run-out can count for two fielders) |
| Substitutes | catches by substitute fielders are not credited to anyone's career |
