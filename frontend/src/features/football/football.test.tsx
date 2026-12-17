import { fireEvent, screen, within } from '@testing-library/react'
import type {
  FootballEventPage,
  FootballLeader,
  FootballMatchDetail,
  FootballMatchPage,
  FootballPlayerProfile,
  Frame360,
  MatchShots,
  SeasonOverview,
} from '../../api/types'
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
  dribbles_completed: 1, tackles_won: 1, interceptions: 0, clearances: 0, pressures: 7, ball_recoveries: 0, saves: 0,
  yellow_cards: 0, red_cards: 0,
})
const detail: FootballMatchDetail = {
  ...summary,
  kick_off: '18:00:00.000',
  referee: 'A Referee',
  referee_country: 'Refland',
  venue_country: 'Homeland',
  group: null,
  teams: [
    { team: home, formation: '433', managers: [{ id: 31, name: 'Boss H', full_name: 'Boss Home Full', country: 'Homeland' }] },
    { team: away, formation: '442', managers: [] },
  ],
  timeline: [
    { period: 2, minute: 59, second: 0, kind: 'sub', team: home, player: { id: 111, name: 'H11' }, other: { id: 112, name: 'H12' }, detail: 'Tactical' },
    { period: 2, minute: 70, second: 30, kind: 'yellow_card', team: away, player: { id: 204, name: 'A4' }, other: null, detail: 'Foul Committed' },
  ],
  has_360: true,
  event_count: 2,
  event_explorer: true,
  stats: [stats(home, 2, 0.4, 2), stats(away, 1, 0.62, 2)],
  goals: [
    { period: 1, minute: 10, second: 0, team: home, scorer: { id: 109, name: 'H9' }, own_goal: false, penalty: false, xg: 0.35 },
    { period: 2, minute: 70, second: 0, team: home, scorer: { id: 204, name: 'A4' }, own_goal: true, penalty: false, xg: null },
  ],
  lineups: [
    { team: home, players: [{ player: { id: 109, name: 'H9' }, jersey_number: 9, position: 'Center Forward', started: true, minutes: 93,
      positions: [
        { position: 'Center Forward', from_clock: '00:00', to_clock: '45:00', from_period: 1, to_period: 1, start_reason: 'Starting XI', end_reason: 'Tactical Shift' },
        { position: 'Left Wing', from_clock: '45:00', to_clock: null, from_period: 2, to_period: null, start_reason: 'Tactical Shift', end_reason: null },
      ],
      cards: [] }] },
    { team: away, players: [
      { player: { id: 212, name: 'A12' }, jersey_number: 12, position: null, started: false, minutes: null, positions: [], cards: [] },
      { player: { id: 204, name: 'A4' }, jersey_number: 4, position: 'Midfield', started: true, minutes: 93, positions: [],
        cards: [{ card_type: 'Yellow Card', reason: 'Foul Committed', period: 2, clock: '70:30' }] },
    ] },
  ],
  source,
}
const shot = { period: 1, minute: 10, second: 0, team: home, player: { id: 109, name: 'H9' }, x: 108, y: 40, end_x: 120, end_y: 40, xg: 0.35, outcome: 'Goal', is_goal: true, on_target: true, body_part: 'Right Foot', shot_type: 'Open Play', idx: 6, match_id: 9 }
const shots: MatchShots = { match_id: 9, shots: [shot, { ...shot, minute: 29, team: away, player: { id: 209, name: 'A9' }, xg: 0.12, outcome: 'Saved', is_goal: false }], source }
const events: FootballEventPage = {
  items: [
    {
      idx: 6, period: 1, minute: 10, second: 0, type: 'Shot', team: home, player: { id: 109, name: 'H9' }, position: 'Center Forward',
      play_pattern: 'Regular Play', x: 108, y: 40, end_x: 120, end_y: 40, outcome: 'Goal', under_pressure: false, duration: 0.5, has_360: true,
      details: {
        timestamp: '00:10:00.000',
        shot: {
          statsbomb_xg: 0.35, body_part: { id: 40, name: 'Right Foot' }, first_time: true,
          freeze_frame: [{ location: [119, 40], player: { id: 201, name: 'A1' }, position: { id: 1, name: 'Goalkeeper' }, teammate: false }],
        },
      },
    },
    {
      idx: 7, period: 1, minute: 11, second: 2, type: 'Pressure', team: away, player: { id: 205, name: 'A5' }, position: null,
      play_pattern: 'Regular Play', x: 30, y: 50, end_x: null, end_y: null, outcome: null, under_pressure: false, duration: 1.1, has_360: false,
      details: { counterpress: true },
    },
  ],
  total: 2,
  limit: 50,
  offset: 0,
  types: { Shot: 1, Pressure: 1 },
}
const frame: Frame360 = {
  match_id: 9, idx: 6, event_type: 'Shot', team: home, visible_area: [[100, 0], [120, 0], [120, 80]],
  players: [
    { x: 108, y: 40, teammate: true, keeper: false, actor: true, player: null, position: null },
    { x: 119, y: 40, teammate: false, keeper: true, actor: false, player: null, position: null },
  ],
}
const page: FootballMatchPage = { items: [summary], total: 1, limit: 20, offset: 0 }

const zeroTotals = {
  appearances: 1, starts: 1, minutes: 93, goals: 1, penalty_goals: 0, own_goals: 0, assists: 0, shots: 1,
  shots_on_target: 1, xg: 0.35, npxg: 0.35, key_passes: 0, passes: 0, passes_completed: 0, pass_accuracy: null,
  crosses: 0, dribbles: 0, dribbles_completed: 0, tackles: 0, tackles_won: 0, interceptions: 0, yellow_cards: 0,
  red_cards: 0, through_balls: 0, carries: 12, pressures: 9, ball_recoveries: 2, clearances: 0, blocks: 0, aerials_won: 1,
  fouls_committed: 0, fouls_won: 1, dispossessed: 0, saves: 0, goals_conceded: 0,
  per90: { goals: 0.97, assists: 0, xg: 0.34, npxg: 0.34, shots: 0.97, key_passes: 0, tackles_won: 0, interceptions: 0,
    pressures: 8.71, ball_recoveries: 1.94, clearances: 0, aerials_won: 0.97 },
}
const leader: FootballLeader = { ...zeroTotals, rank: 1, player: { id: 109, name: 'Nine' }, team: home, value: 1 }
const competition = { id: 3, name: 'Invented Cup', country: null, gender: 'male', is_international: true, seasons: [{ id: 4, name: '2030', matches: 1, complete: false }] }
const season: SeasonOverview = {
  competition,
  season: { id: 4, name: '2030' },
  matches: 1,
  goals: 3,
  goals_per_match: 3,
  complete: false,
  coverage_note: 'Only 1 selected match is in StatsBomb\'s open data.',
  groups: [
    {
      name: 'Group 1',
      stage: 'Group Stage',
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
        return { body: [{ id: 3, name: 'Invented Cup', country: null, gender: 'male', is_international: true, seasons: [{ id: 4, name: '2030', matches: 1, complete: false }] }] }
      case '/api/v1/football/matches':
        return { body: page }
      case '/api/v1/football/matches/9':
        return { body: detail }
      case '/api/v1/football/matches/9/shots':
        return { body: shots }
      case '/api/v1/football/matches/9/events':
        return { body: events }
      case '/api/v1/football/matches/9/events/6/360':
        return { body: frame }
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

  it('shows formations, managers, countries, the timeline, position changes and cards', async () => {
    mockFootballApi()
    renderRoute('/football/matches/9')
    expect(await screen.findByText(/Invented Arena, Homeland/)).toHaveTextContent('Referee: A Referee (Refland)')
    const managers = screen.getByLabelText('Formations and managers')
    expect(managers).toHaveTextContent('4-3-3 · Manager: Boss H (Homeland)')
    expect(managers).toHaveTextContent('4-4-2')
    const timeline = screen.getByRole('region', { name: 'Timeline' })
    expect(within(timeline).getByText(/H12 on, H11 off \(Tactical\)/)).toBeInTheDocument()
    expect(within(timeline).getByText(/A4 \(Foul Committed\)/)).toBeInTheDocument()
    expect(screen.getByText(/Center Forward → Left Wing/)).toBeInTheDocument()
    expect(screen.getByTitle('Yellow Card: Foul Committed (70:30)')).toBeInTheDocument()
    expect(within(screen.getByRole('table', { name: /Team statistics/ })).getByRole('row', { name: /Pressures/ })).toHaveTextContent('7')
  })

  it('explores every event with all its fields, the freeze frame and the 360 frame', async () => {
    mockFootballApi()
    renderRoute('/football/matches/9')
    const explorer = await screen.findByRole('region', { name: 'Every event' })
    expect(await within(explorer).findByRole('option', { name: 'Shot (1)' })).toBeInTheDocument()
    expect(within(explorer).getByText('1–2 of 2 events')).toBeInTheDocument()
    fireEvent.click(within(explorer).getByRole('button', { name: 'Shot' }))
    const detail = within(explorer).getByRole('article', { name: 'Shot details' })
    expect(within(detail).getByText('Statsbomb xg')).toBeInTheDocument()
    expect(within(detail).getByText('Right Foot')).toBeInTheDocument()
    expect(within(detail).getByText('First time').nextSibling).toHaveTextContent('Yes')
    expect(within(detail).getByRole('img', { name: 'Freeze frame at the moment of the shot: 1 players shown' })).toBeInTheDocument()
    expect(await within(detail).findByRole('img', { name: '360: every player the camera could see: 2 players shown' })).toBeInTheDocument()
    expect(within(detail).getByText('A1 (goalkeeper) at 119.0, 40.0', { selector: 'li' })).toBeInTheDocument()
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
    expect(screen.getByText(/Only 1 selected match is in StatsBomb's open data/)).toBeInTheDocument()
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
