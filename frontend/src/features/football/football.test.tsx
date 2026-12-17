import { screen, within } from '@testing-library/react'
import type { FootballMatchDetail, FootballMatchPage, MatchShots } from '../../api/types'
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
})
