import { fireEvent, screen, within } from '@testing-library/react'
import { matchDetail, matchPage, scorecard } from '../../test/fixtures'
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
    expect((await screen.findAllByRole('alert')).at(-1)).toHaveTextContent('There is no match with id "abc"')
  })
})
