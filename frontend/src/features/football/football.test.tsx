import { screen, within } from '@testing-library/react'
import type { FootballLeader, FootballMatchDetail, FootballMatchPage, FootballPlayerProfile, MatchShots, SeasonOverview } from '../../api/types'
import { mockFetch, renderRoute } from '../../test/utils'

// Invented match (same as the backend's tests/football_factory.py), not real data.
const home = { id: 1, name: 'Home FC' }
const away = { id: 2, name: 'Away FC' }
const source = { slug: 'statsbomb', name: 'StatsBomb Open Data', kind: 'historical' as const, attribution: 'Data provided by StatsBomb.' }
const summary = {
  id: 9,
  match_date: '2030-06-01',
  competition: { id: 3, name: 'Invented Cup' },
  season: { id: 4, name: '2030' },
  stage: 'Final',
  home_team: home,
  away_team: away,
  home_score: 2,
  away_score: 1,
  home_penalties: null,
  away_penalties: null,
  venue: { id: 5, name: 'Invented Arena', city: null },
  summary: 'Home FC 2-1 Away FC',
}
const stats = (team: typeof home, goals: number, xg: number, shots: number) => ({
  team, goals, xg, shots, shots_on_target: 1, passes: 2, passes_completed: 1, pass_accuracy: 50, possession: 50, corners: 0, fouls: 0,
})
const detail: FootballMatchDetail = {
  ...summary,
  kick_off: '18:00:00.000',
  referee: 'A Referee',
  stats: [stats(home, 2, 0.4, 2), stats(away, 1, 0.62, 2)],
  goals: [
    { period: 1, minute: 10, second: 0, team: home, scorer: { id: 109, name: 'H9' }, own_goal: false, penalty: false, xg: 0.35 },
    { period: 2, minute: 70, second: 0, team: home, scorer: { id: 204, name: 'A4' }, own_goal: true, penalty: false, xg: null },
  ],
  lineups: [
    { team: home, players: [{ player: { id: 109, name: 'H9' }, jersey_number: 9, position: 'Center Forward', started: true, minutes: 93 }] },
    { team: away, players: [{ player: { id: 212, name: 'A12' }, jersey_number: 12, position: null, started: false, minutes: null }] },
  ],
  source,
}
const shot = { period: 1, minute: 10, second: 0, team: home, player: { id: 109, name: 'H9' }, x: 108, y: 40, end_x: 120, end_y: 40, xg: 0.35, outcome: 'Goal', is_goal: true, on_target: true, body_part: 'Right Foot', shot_type: 'Open Play' }
const shots: MatchShots = { match_id: 9, shots: [shot, { ...shot, minute: 29, team: away, player: { id: 209, name: 'A9' }, xg: 0.12, outcome: 'Saved', is_goal: false }], source }
const page: FootballMatchPage = { items: [summary], total: 1, limit: 20, offset: 0 }

const zeroTotals = {
  appearances: 1, starts: 1, minutes: 93, goals: 1, penalty_goals: 0, own_goals: 0, assists: 0, shots: 1,
  shots_on_target: 1, xg: 0.35, npxg: 0.35, key_passes: 0, passes: 0, passes_completed: 0, pass_accuracy: null,
  crosses: 0, dribbles: 0, dribbles_completed: 0, tackles: 0, tackles_won: 0, interceptions: 0, yellow_cards: 0,
  red_cards: 0, per90: { goals: 0.97, assists: 0, xg: 0.34, npxg: 0.34, shots: 0.97, key_passes: 0, tackles_won: 0, interceptions: 0 },
}
const leader: FootballLeader = { ...zeroTotals, rank: 1, player: { id: 109, name: 'Nine' }, team: home, value: 1 }
const competition = { id: 3, name: 'Invented Cup', country: null, gender: 'male', is_international: true, seasons: [{ id: 4, name: '2030', matches: 1 }] }
const season: SeasonOverview = {
  competition,
  season: { id: 4, name: '2030' },
  matches: 1,
  goals: 3,
  goals_per_match: 3,
  groups: [
    {
      name: 'Group 1',
      standings: [
        { position: 1, team: home, played: 1, won: 1, drawn: 0, lost: 0, goals_for: 2, goals_against: 1, goal_difference: 1, points: 3 },
        { position: 2, team: away, played: 1, won: 0, drawn: 0, lost: 1, goals_for: 1, goals_against: 2, goal_difference: -1, points: 0 },
      ],
    },
  ],
  knockout: [{ stage: 'Final', matches: [summary] }],
  top_scorers: [leader],
  top_assists: [],
  top_xg: [{ ...leader, value: 0.35 }],
  source,
}
const player: FootballPlayerProfile = {
  id: 109,
  name: 'Nine',
  full_name: 'H9 Full Name',
  country: 'Homeland',
  teams: [home],
  totals: zeroTotals,
  seasons: [{ ...zeroTotals, competition: { id: 3, name: 'Invented Cup' }, season: { id: 4, name: '2030' }, team: home }],
  matches: [
    { match_id: 9, match_date: '2030-06-01', competition: { id: 3, name: 'Invented Cup' }, season: { id: 4, name: '2030' }, stage: 'Final', team: home, opponent: away, score: '2-1', started: true, minutes: 93, goals: 1, assists: 0, shots: 1, xg: 0.35 },
  ],
  source,
}

function mockFootballApi() {
  return mockFetch((url) => {
    switch (url.pathname) {
      case '/api/v1/football/competitions':
        return { body: [{ id: 3, name: 'Invented Cup', country: null, gender: 'male', is_international: true, seasons: [{ id: 4, name: '2030', matches: 1 }] }] }
      case '/api/v1/football/matches':
        return { body: page }
      case '/api/v1/football/matches/9':
        return { body: detail }
      case '/api/v1/football/matches/9/shots':
        return { body: shots }
      case '/api/v1/football/seasons/4':
        return { body: season }
      case '/api/v1/football/leaders':
        return { body: url.searchParams.get('sort') === 'goals_per90' ? [] : [leader] }
      case '/api/v1/football/players/109':
        return { body: player }
      case '/api/v1/football/players/109/shots':
        return { body: [shot] }
      default:
        return { status: 404, body: { title: 'Not found', detail: 'Not found' } }
    }
  })
}

describe('football pages', () => {
  it('lists matches with competition filter', async () => {
    mockFootballApi()
    renderRoute('/football')
    const link = await screen.findByRole('link', { name: /Home FC 2–1 Away FC/ })
    expect(link).toHaveAttribute('href', '/football/matches/9')
    expect(await screen.findByRole('option', { name: 'Invented Cup 2030 (1)' })).toBeInTheDocument()
  })

  it('shows result, goals, statistics, shots and lineups with a StatsBomb credit', async () => {
    mockFootballApi()
    renderRoute('/football/matches/9')
    expect(await screen.findByRole('heading', { level: 1, name: 'Home FC 2–1 Away FC' })).toBeInTheDocument()
    const goals = screen.getByLabelText('Goals')
    expect(within(goals).getByText(/H9 11'/)).toBeInTheDocument()
    expect(within(goals).getByText(/A4 71' \(og\)/)).toBeInTheDocument()

    const table = screen.getByRole('table', { name: /Team statistics/ })
    const xgRow = within(table).getByRole('row', { name: /Expected goals/ })
    expect(xgRow).toHaveTextContent('0.40')
    expect(xgRow).toHaveTextContent('0.62')

    expect(await screen.findByRole('img', { name: 'Shot map: 2 shots' })).toBeInTheDocument()
    expect(screen.getByLabelText("H9 (Home FC), 11': Goal, xG 0.35")).toBeInTheDocument()
    expect(screen.getByText('unused')).toBeInTheDocument()
    expect(screen.getByText(/Data provided by StatsBomb/)).toBeInTheDocument()
  })

  it('shows a tournament with group table, knockout rounds and top scorers', async () => {
    mockFootballApi()
    renderRoute('/football/seasons/4')
    expect(await screen.findByRole('heading', { level: 1, name: 'Invented Cup 2030' })).toBeInTheDocument()
    const table = screen.getByRole('table', { name: 'Group 1' })
    const rows = within(table).getAllByRole('row')
    expect(rows[1]).toHaveTextContent('1Home FC110021+13')
    expect(screen.getByRole('link', { name: /Home FC 2–1 Away FC/ })).toHaveAttribute('href', '/football/matches/9')
    expect(within(screen.getByRole('region', { name: 'Top scorers' })).getByRole('link', { name: 'Nine' })).toBeInTheDocument()
  })

  it('shows leaderboards and explains empty per-90 lists', async () => {
    mockFootballApi()
    renderRoute('/football/leaders')
    expect(await screen.findByRole('link', { name: 'Nine' })).toHaveAttribute('href', '/football/players/109')
    renderRoute('/football/leaders?sort=goals_per90')
    expect(await screen.findByText('No player has enough minutes for this list.')).toBeInTheDocument()
  })

  it('shows a player page with totals, per-90 rates, competitions and matches', async () => {
    mockFootballApi()
    renderRoute('/football/players/109')
    expect(await screen.findByRole('heading', { level: 1, name: 'Nine' })).toBeInTheDocument()
    expect(screen.getByText('H9 Full Name · Homeland')).toBeInTheDocument()
    expect(screen.getByText(/0.97 goals/)).toBeInTheDocument()
    expect(screen.getByRole('table', { name: 'Statistics by competition' })).toHaveTextContent('Invented Cup 2030')
    expect(screen.getByRole('link', { name: 'vs Away FC' })).toHaveAttribute('href', '/football/matches/9')
    expect(await screen.findByRole('img', { name: 'Shot map: 1 shots' })).toBeInTheDocument()
  })
})
