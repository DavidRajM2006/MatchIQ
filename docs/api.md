# API reference

Base URL in development: `http://localhost:8000`. Interactive documentation: http://localhost:8000/docs
(not served when `APP_ENV=production`).

- `GET /api/v1/health` — process is up
- `GET /api/v1/health/db` — database reachable (503 otherwise)
- `GET /api/v1/sources[?kind=sample|historical|live]` — datasets used, with licence & attribution
- `GET /api/v1/sources/{slug}`
- `GET /api/v1/cricket/matches` — filters: `match_type`, `gender`, `team_id`, `season`, `date_from`, `date_to`; paginated (`limit` ≤ 100, `offset`)
- `GET /api/v1/cricket/matches/{id}` — teams, toss, result, squads, data source
- `GET /api/v1/cricket/matches/{id}/scorecard` — batting & bowling cards derived from ball-by-ball data
- `GET /api/v1/cricket/teams?gender=&q=`
- `GET /api/v1/cricket/seasons?match_type=&gender=`
- `GET /api/v1/cricket/players?q=` — player search
- `GET /api/v1/cricket/players/{id}` — career batting & bowling per format (filters: `match_type`, `gender`, `season`, `team_id`)
- `GET /api/v1/cricket/players/{id}/innings` — most recent innings (form)
- `GET /api/v1/cricket/leaders/batting|bowling` — `sort`, `min_innings`, `limit` + the same filters
- `GET /api/v1/cricket/teams/{id}/head-to-head?opponent_id=&match_type=`
- `GET /api/v1/cricket/matches/{id}/progression` — runs & wickets per over (charts)
- `GET /api/v1/cricket/teams/{id}?match_type=` — results per format, frequent opponents, top players
- `GET /api/v1/cricket/venues?q=` and `GET /api/v1/cricket/venues/{id}?match_type=` — ground scoring & results
- Scorecards include `partnerships` and `fall_of_wickets`; leaderboards also accept `venue_id`
- `GET /api/v1/cricket/predictions/model` — model card: training data, hold-out accuracy, limitations
- `GET /api/v1/cricket/predictions/first-innings?balls=&runs=&wickets=&recent_runs=&recent_wickets=&gender=`
- `GET /api/v1/cricket/predictions/chase?target=&runs=&balls=&wickets=&gender=`
- `GET /api/v1/cricket/matches/{id}/predictions` — over-by-over replay for eligible T20 matches

- `GET /api/v1/football/competitions` — competitions and seasons with match counts and whether each season is complete
- `GET /api/v1/football/matches` — filters: `competition_id`, `season_id`, `team_id`, `gender`; paginated
- `GET /api/v1/football/matches/{id}` — result, managers, formations, referee, team stats, timeline (goals, cards, substitutions), lineups with every position change and card
- `GET /api/v1/football/matches/{id}/shots` — shots with location, xG and freeze frame (shot map, xG timeline)
- `GET /api/v1/football/matches/{id}/events?type=&team_id=&period=` — every event with all its StatsBomb fields; paginated (event explorer, can be turned off)
- `GET /api/v1/football/matches/{id}/events/{idx}/360` — StatsBomb 360 frame: visible area and player positions
- `GET /api/v1/football/teams?gender=&q=` and `GET /api/v1/football/teams/{id}?season_id=` — record, xG for/against, matches, top players
- `GET /api/v1/football/players?q=` — search by known or full name
- `GET /api/v1/football/players/{id}` and `/players/{id}/shots` — totals, per-90, by competition, matches; shot map (filters: `competition_id`, `season_id`, `team_id`)
- `GET /api/v1/football/leaders?sort=&min_minutes=` — goals, assists, xG, per-90 rates… (same filters)
- `GET /api/v1/football/seasons/{id}` — tournament or league: tables, knockout rounds, top players, whether the season is complete
- `GET /api/v1/cricket/live?day=yesterday|today|tomorrow` and `GET /api/v1/football/live?day=` — live scores for one UTC day, for MatchIQ's own website only (503 without a key)
- `POST /api/v1/assistant/chat` — AI assistant; body `{"messages": [{"role": "user", "content": "..."}]}`, answer streamed as server-sent events; `GET /api/v1/assistant/status`
- Cricket: `match_type=T20I` for T20 internationals (`T20` = all T20s); player profiles include `fielding`; search matches other names

All errors use `application/problem+json` (RFC 7807).
