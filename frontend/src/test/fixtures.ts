// Synthetic API responses for UI tests. Invented teams and players — not real statistics.
import type {
  BattingLeader,
  BowlingLeader,
  HeadToHead,
  MatchDetail,
  MatchPage,
  MatchProgression,
  PlayerInnings,
  PlayerProfile,
  Scorecard,
  SourceRef,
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
    gender: 'male',
    matches: 10,
    first_match: '2025-01-01',
    last_match: '2026-01-02',
    teams: [{ team: alpha, matches: 10 }],
    batting: [{ ...battingT20, ...overrides }],
    bowling: [],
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
