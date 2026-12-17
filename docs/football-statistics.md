# How MatchIQ calculates football statistics

Every figure is worked out from StatsBomb Open Data events and lineups when a match is
imported (`backend/app/football/player_stats.py`, `analytics.py`, `service.py`), stored as
one row per player per match (`fb_player_match`), and summed for pages. Nothing is copied
from other sites. Figures cover **only the imported matches**: StatsBomb's open data holds
some complete seasons and others with only one club's matches or a single final (see
*Coverage* below).

## What is stored
Everything in the files, nothing invented:
- **Events**: the common fields as columns (time, type, team, player, location, outcome,
  pressure, duration) and every other field **verbatim** in `fb_event.details` (JSON): the
  type-specific object (`pass`, `shot` with its freeze frame, `carry`, `duel`, `goalkeeper`,
  `tactics`, …), the player's position, timestamp, related events, counterpress, off camera, out…
- **Lineups**: every position spell with start and end times and reasons
  (`fb_position_spell`), every card with its reason and time (`fb_card`).
- **Matches**: managers (`fb_match_manager`, stored as people), starting formations (from the
  *Starting XI* events), group letter, referee and their country, stadium country, team
  countries, data and fidelity versions, and whether 360 data exists.
- **360 frames** (`fb_frame_360`): for matches StatsBomb tracks, the visible area and every
  visible player at each event, stored compactly as `[x, y, flags]` (flags: 1 teammate,
  2 actor, 4 goalkeeper).

## Checks on import
- Every file is validated (Pydantic) before anything is written.
- Each match's score is recomputed from its events (own goals credited to the benefiting
  team, shoot-out kicks kept apart) and must equal the official score, or the match is rejected.

## General rules
- **Penalty shoot-outs** (period 5) never count in match or player statistics (cards
  shown in a shoot-out do count). The shoot-out score is shown with the result.
- **Minutes played** use the scheduled clock: a full match is 90 minutes, 120 with extra
  time; stoppage time is not added. A substitute who comes on in stoppage time gets 1 minute.
  StatsBomb's clock restarts at 45:00 for the second half, so raw clock times would count
  first-half stoppage twice.
- **Appearances** are matches with minutes played (unused substitutes are not appearances).
- **Per-90 rates** = total × 90 ÷ minutes, shown from 90 minutes played; per-90
  leaderboards require 270 minutes unless another minimum is chosen.
- **Names**: players are shown by the name they are known by (StatsBomb's nickname, e.g.
  "Lionel Messi"); the full name ("Lionel Andrés Messi Cuccittini") is shown alongside and
  is searchable.

## Player figures
| Figure | Definition |
|---|---|
| Goals | shots with outcome *Goal*, penalties included (penalty goals also shown separately); own goals are not the scorer's goals |
| Shots / on target | all shots / outcomes *Goal*, *Saved*, *Saved to Post* |
| xG | StatsBomb's expected-goals value of each shot, summed |
| npxG | xG without penalties |
| Assists | passes StatsBomb marks as goal assists |
| Key passes | passes leading directly to a shot (shot assists and goal assists) |
| Passes / accuracy | all passes / those with no failure outcome, as a percentage |
| Dribbles | take-ons attempted / completed (outcome *Complete*) |
| Tackles | duels of type *Tackle* / won (outcome *Won* or a *Success* variant) |
| Interceptions | *Interception* events |
| Through balls | passes StatsBomb marks `through_ball` |
| Carries | *Carry* events (moving with the ball) |
| Pressures | *Pressure* events (closing down an opponent on the ball) |
| Ball recoveries | *Ball Recovery* events without `recovery_failure` |
| Clearances / blocks | *Clearance* / *Block* events |
| Aerial duels won | any event with `aerial_won` (clearances, passes, shots, miscontrols) |
| Fouls committed / won | *Foul Committed* / *Foul Won* events |
| Dispossessed | *Dispossessed* events |
| Saves (goalkeepers) | goalkeeper events *Shot Saved*, *Shot Saved to Post*, *Shot Saved Off Target*, *Penalty Saved*, *Penalty Saved to Post*, *Save* |
| Goals conceded (goalkeepers) | goalkeeper events *Goal Conceded*, *Penalty Conceded* |
| Cards | from the lineups; a second yellow counts as one yellow and one red |

## Team figures (match page and team page)
| Figure | Definition |
|---|---|
| Possession | each side's share of passes attempted (a common approximation; StatsBomb does not publish a possession percentage) |
| Corners | passes of type *Corner* |
| Fouls | *Foul Committed* events |
| xG for / against | sum of each side's shot xG |
| Record | a match decided on penalties is a **draw**, as in official records; shoot-outs won/lost are listed separately |

## Tournaments and leagues
- Tables: 3 points for a win, 1 for a draw; ranked by points, goal difference, then goals
  scored. Official tie-breakers beyond these (head-to-head, fair play, drawing of lots,
  points deductions) are **not** applied, so teams level on all three may appear in a
  different order from the official table.
- A stage gets a table when it is a group stage, the *Regular Season*, or any other stage in
  which every team plays at least three times (e.g. Serie A Women's *Championship Round*);
  other stages are listed as knockout rounds.
- Groups are found from who played whom. They take StatsBomb's group letter when every group
  has its own (World Cup 2022, Women's World Cup 2019; "A" and "Group A" are treated alike);
  otherwise they are numbered in order of their first match.

## Coverage (`backend/app/football/coverage.py`)
Each season is labelled complete, or *selected matches*, from the matches present:
- every match involves the same team (3+ matches): only that club's matches;
- a *Regular Season*: complete when all T × (T − 1) fixtures of a double round robin are
  there (T = teams);
- a tournament: complete with a group stage, a final and at least 24 matches;
- anything else: selected matches.

Season pages and the assistant say so whenever totals cover only part of a season.

## Checked against published results
World Cup 2022: Mbappé 8 goals, Messi 7 (4 penalties) and 3 assists, 172 goals in the
tournament, Group A Netherlands 7, Senegal 6, Ecuador 4, Qatar 0. Euro 2024: six players on
3 goals, Lamine Yamal 4 assists. Women's Euro 2025: Esther González 4 goals.
