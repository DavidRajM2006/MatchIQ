import { fireEvent, screen, within } from '@testing-library/react'
import {
  battingLeaders,
  bowlingLeaders,
  headToHead,
  matchDetail,
  matchPage,
  playerInnings,
  playerProfile,
  progression,
  scorecard,
} from '../../test/fixtures'
import { mockFetch, renderRoute } from '../../test/utils'

function mockCricketApi() {
  return mockFetch((url) => {
    switch (url.pathname) {
      case '/api/v1/cricket/matches':
        return { body: matchPage }
      case '/api/v1/cricket/matches/7':
        return { body: matchDetail }
      case '/api/v1/cricket/matches/7/scorecard':
        return { body: scorecard }
      case '/api/v1/cricket/teams':
        return { body: [{ id: 1, name: 'Alpha XI', gender: 'male' }] }
      case '/api/v1/cricket/seasons':
        return { body: ['2026', '2025'] }
      case '/api/v1/cricket/matches/7/progression':
        return { body: progression }
      case '/api/v1/cricket/players/11':
        return { body: playerProfile(11, 'A1') }
      case '/api/v1/cricket/players/21':
        return { body: playerProfile(21, 'B1', { runs: 250, average: 41.67, ducks: 0 }) }
      case '/api/v1/cricket/players/11/innings':
        return { body: playerInnings }
      case '/api/v1/cricket/players':
        return { body: [{ id: 21, name: 'B1', matches: 10, last_match: '2026-01-02' }] }
      case '/api/v1/cricket/leaders/batting':
        return { body: battingLeaders }
      case '/api/v1/cricket/leaders/bowling':
        return { body: bowlingLeaders }
      case '/api/v1/cricket/teams/1/head-to-head':
        return { body: headToHead }
      default:
        return undefined
    }
  })
}

describe('match list page', () => {
  it('lists matches with their result and links to the detail page', async () => {
    mockCricketApi()
    renderRoute('/cricket')
    const link = await screen.findByRole('link', { name: /Alpha XI vs Beta XI/ })
    expect(link).toHaveAttribute('href', '/cricket/matches/7')
    expect(within(link).getByText('Beta XI won by 10 wickets')).toBeInTheDocument()
    expect(screen.getByText(/Page 1 of 3/)).toBeInTheDocument()
  })

  it('sends filters to the API and keeps them in the URL', async () => {
    const fetch = mockCricketApi()
    const router = renderRoute('/cricket')
    const season = await screen.findByLabelText('Season')
    await screen.findByRole('option', { name: '2025' })
    fireEvent.change(season, { target: { value: '2025' } })

    expect(router.state.location.search).toBe('?season=2025')
    await vi.waitFor(() =>
      expect(fetch.mock.calls.some(([u]) => String(u).includes('/cricket/matches?') && String(u).includes('season=2025'))).toBe(true),
    )
  })

  it('reads the page number from the URL', async () => {
    const fetch = mockCricketApi()
    renderRoute('/cricket?page=2')
    await screen.findByRole('link', { name: /Alpha XI vs Beta XI/ })
    expect(fetch.mock.calls.some(([u]) => String(u).includes('offset=20'))).toBe(true)
  })
})

describe('match detail page', () => {
  it('shows header, provenance badge, scorecard and attribution', async () => {
    mockCricketApi()
    renderRoute('/cricket/matches/7')

    expect(await screen.findByRole('heading', { name: 'Alpha XI vs Beta XI' })).toBeInTheDocument()
    expect(screen.getByText('Historical data')).toBeInTheDocument()
    expect(screen.getByText('Alpha XI won the toss and chose to bat')).toBeInTheDocument()
    expect(screen.getByText(/Test attribution text/)).toBeInTheDocument()

    const innings = await screen.findByRole('region', { name: /Innings 1: Alpha XI/ })
    expect(within(innings).getByText('20/2')).toBeInTheDocument()
    expect(within(innings).getByText('run out (B2)')).toBeInTheDocument()
    expect(within(innings).getByText(/Did not bat:/).parentElement).toHaveTextContent('Did not bat: A6')
  })

  it('switches innings with the tabs', async () => {
    mockCricketApi()
    renderRoute('/cricket/matches/7')
    fireEvent.click(await screen.findByRole('tab', { name: /Beta XI 22\/0/ }))
    const innings = screen.getByRole('region', { name: /Innings 2: Beta XI/ })
    expect(within(innings).getByText('Target 21')).toBeInTheDocument()
    expect(screen.getByRole('tab', { name: /Beta XI/ })).toHaveAttribute('aria-selected', 'true')
  })

  it('shows a not-found message for unknown or invalid ids', async () => {
    mockCricketApi()
    renderRoute('/cricket/matches/999')
    expect(await screen.findByRole('alert')).toHaveTextContent('Not found')

    renderRoute('/cricket/matches/abc')
    expect(await screen.findByText('There is no match with id "abc".')).toBeInTheDocument()
  })
})

describe('player pages', () => {
  it('shows career tables, form and provenance', async () => {
    mockCricketApi()
    renderRoute('/cricket/players/11')
    expect(await screen.findByRole('heading', { name: 'A1' })).toBeInTheDocument()
    expect(screen.getByText('Historical data')).toBeInTheDocument()
    const batting = screen.getByRole('table', { name: 'Batting career by format' })
    expect(within(batting).getByText('88*')).toBeInTheDocument()
    expect(within(batting).getByText('37.50')).toBeInTheDocument()
    expect(await screen.findByText(/Recent form — last 2 innings/)).toBeInTheDocument()
    expect(screen.getByText('Did not bowl in any recorded match.')).toBeInTheDocument()
  })

  it('offers the form data as a table', async () => {
    mockCricketApi()
    renderRoute('/cricket/players/11')
    fireEvent.click(await screen.findByRole('button', { name: 'Table' }))
    const table = screen.getByRole('table', { name: 'Recent batting innings' })
    expect(within(table).getByText('88*')).toBeInTheDocument()
    expect(within(table).getAllByRole('link', { name: 'Beta XI' })[0]).toHaveAttribute('href', '/cricket/matches/7')
  })

  it('links scorecard names to player pages', async () => {
    mockCricketApi()
    renderRoute('/cricket/matches/7')
    const link = await screen.findByRole('link', { name: 'A1' })
    expect(link).toHaveAttribute('href', '/cricket/players/11')
  })

  it('finds a player with the search box and opens their page', async () => {
    mockCricketApi()
    const router = renderRoute('/cricket')
    fireEvent.change(screen.getByRole('combobox', { name: 'Find a player' }), { target: { value: 'B1' } })
    fireEvent.mouseDown(await screen.findByRole('option', { name: /B1/ }))
    await vi.waitFor(() => expect(router.state.location.pathname).toBe('/cricket/players/21'))
  })
})

describe('compare, leaders, head-to-head', () => {
  it('highlights the better figure in each row', async () => {
    mockCricketApi()
    renderRoute('/cricket/compare?a=11&b=21')
    const table = await screen.findByRole('region', { name: 'Batting comparison' })
    const runs = within(table).getByRole('row', { name: /^Runs/ })
    expect(within(runs).getAllByRole('cell')[0]).toHaveTextContent('Better: 300')
    const ducks = within(table).getByRole('row', { name: /^Ducks/ })
    expect(within(ducks).getAllByRole('cell')[1]).toHaveTextContent('Better: 0') // fewer ducks wins
  })

  it('shows the batting leaderboard and switches to bowling', async () => {
    const fetch = mockCricketApi()
    renderRoute('/cricket/leaders')
    expect(await screen.findByRole('link', { name: 'A1' })).toHaveAttribute('href', '/cricket/players/11')
    fireEvent.click(screen.getByRole('tab', { name: 'Bowling' }))
    expect(await screen.findByRole('link', { name: 'B3' })).toBeInTheDocument()
    const calls = fetch.mock.calls.map(([u]) => String(u))
    expect(calls.some((u) => u.includes('/leaders/bowling') && u.includes('sort=wickets'))).toBe(true)
  })

  it('applies a qualification by default for rate-based rankings', async () => {
    const fetch = mockCricketApi()
    renderRoute('/cricket/leaders?sort=average')
    await screen.findByRole('link', { name: 'A1' })
    expect(fetch.mock.calls.some(([u]) => String(u).includes('min_innings=10'))).toBe(true)
  })

  it('summarises a head-to-head record', async () => {
    mockCricketApi()
    renderRoute('/cricket/head-to-head?team=1&opponent=2')
    expect(await screen.findByText('Alpha XI won')).toBeInTheDocument()
    expect(screen.getByText('Tied / drawn / no result').nextSibling).toHaveTextContent('1 / 0 / 0')
    expect(await screen.findByRole('link', { name: /Beta XI won by 10 wickets/ })).toBeInTheDocument()
  })

  it('does not fetch matches until both teams are chosen', async () => {
    const fetch = mockCricketApi()
    renderRoute('/cricket/head-to-head?team=1')
    await screen.findByText('Choose two teams to compare.')
    expect(fetch.mock.calls.some(([u]) => String(u).includes('/cricket/matches'))).toBe(false)
  })
})

describe('match charts', () => {
  it('renders run progression and runs-per-over with table views', async () => {
    mockCricketApi()
    renderRoute('/cricket/matches/7')
    expect(await screen.findByRole('heading', { name: 'Run progression' })).toBeInTheDocument()
    expect(screen.getByRole('heading', { name: 'Runs per over' })).toBeInTheDocument()
    fireEvent.click(screen.getAllByRole('button', { name: 'Table' })[0])
    const table = screen.getByRole('table', { name: 'Runs after each over' })
    expect(within(table).getByText('14 (2w)')).toBeInTheDocument()
  })
})
