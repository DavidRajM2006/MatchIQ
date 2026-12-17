// Synthetic API responses for UI tests. Invented teams and players — not real statistics.
import type {
  BattingLeader,
  BowlingLeader,
  HeadToHead,
  MatchDetail,
  MatchPredictions,
  ModelCard,
  MatchPage,
  MatchProgression,
  PlayerInnings,
  PlayerProfile,
  Scorecard,
  SourceRef,
  TeamProfile,
  VenueListItem,
  VenueProfile,
} from '../api/types'

export const source: SourceRef = {
  slug: 'cricsheet',
  name: 'Cricsheet',
  kind: 'historical',
  attribution: 'Test attribution text.',
}

const alpha = { id: 1, name: 'Alpha XI' }
const beta = { id: 2, name: 'Beta XI' }

const outcome = {
  winner: beta,
  result: null,
  win_by_runs: null,
  win_by_wickets: 10,
  win_by_innings: false,
  method: null,
  super_over_winner: null,
  summary: 'Beta XI won by 10 wickets',
}

export const matchDetail: MatchDetail = {
  id: 7,
  match_type: 'T20',
  gender: 'male',
  team_type: 'club',
  season: '2026',
  start_date: '2026-01-02',
  end_date: '2026-01-02',
  event_name: 'Synthetic Test Cup',
  event_match_number: 1,
  teams: [alpha, beta],
  venue: { id: 1, name: 'Synthetic Oval', city: 'Testville' },
  outcome,
  balls_per_over: 6,
  scheduled_overs: 20,
  toss_winner: alpha,
  toss_decision: 'bat',
  squads: [],
  source,
}

const emptyInnings = {
  is_super_over: false,
  declared: false,
  forfeited: false,
  target_runs: null,
  penalty_runs_pre: 0,
  penalty_runs_post: 0,
  did_not_bat: [],
  partnerships: [],
  fall_of_wickets: [],
}

export const scorecard: Scorecard = {
  match_id: 7,
  source,
  innings: [
    {
      ...emptyInnings,
      number: 1,
      batting_team: alpha,
      total: 20,
      wickets: 2,
      overs: '3.0',
      extras: { byes: 2, legbyes: 1, wides: 1, noballs: 1, penalty: 0, total: 5 },
      batting: [
        { player_id: 11, name: 'A1', dismissal: 'run out (B2)', runs: 4, balls: 3, fours: 1, sixes: 0, strike_rate: 133.33 },
        { player_id: 13, name: 'A3', dismissal: 'not out', runs: 7, balls: 3, fours: 0, sixes: 1, strike_rate: 233.33 },
      ],
      did_not_bat: ['A6'],
      partnerships: [
        { wicket: 1, batter1: 'A1', batter1_id: 11, batter1_runs: 4, batter2: 'A2', batter2_id: 12, batter2_runs: 0, runs: 6, balls: 4, unbroken: false },
        { wicket: 3, batter1: 'A3', batter1_id: 13, batter1_runs: 0, batter2: 'A5', batter2_id: 15, batter2_runs: 0, runs: 0, balls: 6, unbroken: true },
      ],
      fall_of_wickets: [
        { wicket: 1, score: 6, player_out: 'A2', player_out_id: 12, overs: '0.4' },
        { wicket: 2, score: 14, player_out: 'A1', player_out_id: 11, overs: '1.0' },
      ],
      bowling: [
        { player_id: 23, name: 'B3', overs: '2.0', maidens: 1, runs: 13, wickets: 1, economy: 6.5, wides: 1, noballs: 1 },
      ],
    },
    {
      ...emptyInnings,
      number: 2,
      batting_team: beta,
      total: 22,
      wickets: 0,
      overs: '0.4',
      target_runs: 21,
      extras: { byes: 0, legbyes: 0, wides: 0, noballs: 0, penalty: 0, total: 0 },
      batting: [
        { player_id: 21, name: 'B1', dismissal: 'not out', runs: 22, balls: 4, fours: 1, sixes: 3, strike_rate: 550 },
      ],
      bowling: [
        { player_id: 11, name: 'A1', overs: '0.4', maidens: 0, runs: 22, wickets: 0, economy: 33, wides: 0, noballs: 0 },
      ],
    },
  ],
}

export const matchPage: MatchPage = {
  items: [
    {
      id: 7,
      match_type: matchDetail.match_type,
      gender: matchDetail.gender,
      team_type: matchDetail.team_type,
      season: matchDetail.season,
      start_date: matchDetail.start_date,
      end_date: matchDetail.end_date,
      event_name: matchDetail.event_name,
      teams: matchDetail.teams,
      venue: matchDetail.venue,
      outcome,
    },
  ],
  total: 45,
  limit: 20,
  offset: 0,
}

// --------------------------------------------------------------- players & analytics

const battingT20 = {
  match_type: 'T20',
  matches: 10,
  innings: 9,
  not_outs: 1,
  runs: 300,
  balls: 240,
  highest_score: '88*',
  average: 37.5,
  strike_rate: 125,
  hundreds: 0,
  fifties: 3,
  ducks: 1,
  fours: 30,
  sixes: 8,
}

export function playerProfile(id: number, name: string, overrides: Partial<typeof battingT20> = {}): PlayerProfile {
  return {
    id,
    name,
    unique_name: null,
    also_known_as: [],
    gender: 'male',
    matches: 10,
    first_match: '2025-01-01',
    last_match: '2026-01-02',
    teams: [{ team: alpha, matches: 10 }],
    batting: [{ ...battingT20, ...overrides }],
    bowling: [],
    fielding: [{ match_type: 'T20', matches: 10, catches: 4, stumpings: 0, run_outs: 1 }],
    source,
  }
}

export const playerInnings: PlayerInnings = {
  batting: [
    { match_id: 7, date: '2026-01-02', match_type: 'T20', opponent: beta, runs: 88, balls: 50, fours: 9, sixes: 3, not_out: true },
    { match_id: 6, date: '2025-12-20', match_type: 'T20', opponent: beta, runs: 0, balls: 2, fours: 0, sixes: 0, not_out: false },
  ],
  bowling: [],
}

export const battingLeaders: BattingLeader[] = [
  { rank: 1, player: { id: 11, name: 'A1' }, innings: 9, runs: 300, balls: 240, not_outs: 1, highest: 88, average: 37.5, strike_rate: 125, hundreds: 0, fifties: 3, fours: 30, sixes: 8 },
]

export const bowlingLeaders: BowlingLeader[] = [
  { rank: 1, player: { id: 23, name: 'B3' }, innings: 8, balls: 180, overs: '30.0', runs: 210, wickets: 12, average: 17.5, economy: 7, strike_rate: 15, five_wickets: 0 },
]

export const headToHead: HeadToHead = {
  team: alpha,
  opponent: beta,
  played: 5,
  won: 2,
  lost: 2,
  tied: 1,
  drawn: 0,
  no_result: 0,
}

export const progression: MatchProgression = {
  match_id: 7,
  innings: [
    {
      number: 1,
      batting_team: alpha,
      is_super_over: false,
      overs: [
        { over: 1, runs: 14, wickets: 2, cumulative_runs: 14, cumulative_wickets: 2 },
        { over: 2, runs: 6, wickets: 0, cumulative_runs: 20, cumulative_wickets: 2 },
      ],
    },
    {
      number: 2,
      batting_team: beta,
      is_super_over: false,
      overs: [{ over: 1, runs: 22, wickets: 0, cumulative_runs: 22, cumulative_wickets: 0 }],
    },
  ],
}

export const teamProfile: TeamProfile = {
  team: { id: 1, name: 'Alpha XI', gender: 'male' },
  records: [
    { match_type: 'T20', played: 4, won: 1, lost: 2, tied: 0, drawn: 0, no_result: 1, win_pct: 33.3, first_match: '2025-01-02', last_match: '2026-01-02' },
  ],
  opponents: [{ opponent: { id: 2, name: 'Beta XI' }, played: 4, won: 1, lost: 2 }],
  top_batters: battingLeaders,
  top_bowlers: bowlingLeaders,
  source,
}

export const venues: VenueListItem[] = [{ id: 5, name: 'Synthetic Oval', city: 'Testville', matches: 1234 }]

export const venueProfile: VenueProfile = {
  venue: { id: 5, name: 'Synthetic Oval', city: 'Testville' },
  records: [
    {
      match_type: 'T20',
      matches: 10,
      results: 8,
      won_batting_first: 3,
      won_batting_second: 5,
      avg_first_innings: 151.4,
      highest_total: { match_id: 7, date: '2026-01-02', team: { id: 2, name: 'Beta XI' }, opponent: { id: 1, name: 'Alpha XI' }, total: 210, wickets: 4 },
      lowest_all_out: null,
    },
  ],
  top_batters: battingLeaders,
  top_bowlers: bowlingLeaders,
  source,
}

const period = (matches: number, first: string, last: string) => ({ matches, rows: matches * 100, first, last })

export const modelCard: ModelCard = {
  version: 't20-test',
  trained_at: '2026-12-17T00:00:00+00:00',
  test_from: '2025-09-03',
  data_to: '2026-01-01',
  eligible_matches: 500,
  limitations: ['Uses only the match state.', 'A statistical estimate, not a guarantee.'],
  projection: {
    description: 'Final first-innings total.',
    inputs: ['balls', 'runs', 'wickets'],
    algorithm: 'test',
    metrics: {
      train: period(400, '2010-01-01', '2025-09-02'),
      test: period(100, '2025-09-03', '2026-01-01'),
      mae_runs: 18.4,
      baseline_mae_runs: 24.3,
      baseline: 'current run rate',
      by_phase: {
        'after 6 overs': { model_mae: 13.1, baseline_mae: 14.6 },
        'after 18 overs': { model_mae: 4.2, baseline_mae: 4.1 },
      },
      range_coverage: 0.821,
      range_avg_width_runs: 61.3,
    },
  },
  chase: {
    description: 'Chasing side wins.',
    inputs: ['runs_needed', 'balls_left', 'wickets_left'],
    algorithm: 'test',
    metrics: {
      train: period(400, '2010-01-01', '2025-09-02'),
      test: period(100, '2025-09-03', '2026-01-01'),
      log_loss: 0.3355,
      brier: 0.1096,
      accuracy: 0.839,
      baseline: 'logistic',
      baseline_log_loss: 0.3691,
      baseline_brier: 0.1197,
      chasing_win_rate: 0.438,
      calibration: [{ lower: 0.5, upper: 0.6, predicted: 0.55, observed: 0.55, count: 6166 }],
    },
  },
}

export const matchPredictions: MatchPredictions = {
  match_id: 7,
  eligible: true,
  reason: null,
  model_version: 't20-test',
  in_training_data: true,
  first_innings_team: alpha,
  chasing_team: beta,
  first_innings_total: 20,
  target: 21,
  first_innings: [
    { over: 0, balls: 0, runs: 0, wickets: 0, low: 120, median: 160, high: 200 },
    { over: 1, balls: 6, runs: 14, wickets: 2, low: 110, median: 140, high: 180 },
  ],
  chase: [
    { over: 0, balls: 0, runs: 0, wickets: 0, win_probability: 0.42 },
    { over: 0, balls: 4, runs: 22, wickets: 0, win_probability: 1 },
  ],
}
