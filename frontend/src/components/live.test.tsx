import { fireEvent, screen } from '@testing-library/react'
import type { LiveCricketBoard, LiveFootballBoard } from '../api/types'
import { formatAge } from '../lib/format'
import { mockFetch, renderRoute } from '../test/utils'

// Invented matches, not real scores.
const source = { slug: 'highlightly', name: 'Highlightly', kind: 'live' as const, attribution: 'Live scores from Highlightly.' }
const base = { day: 'today' as const, date: '2030-06-01', updated_at: new Date(Date.now() - 5 * 60_000).toISOString(), notice: null, source }
const cricket: LiveCricketBoard = {
  ...base,
  matches: [
    {
      id: '1', competition: 'Invented Cup', format: 'T20', starts_at: '2030-06-01T09:00:00Z', venue: 'Invented Oval',
      phase: 'live', status: 'In play', report: 'Beta chose to field.',
      home: { name: 'Alpha', score: '131/9', overs: null, target: null },
      away: { name: 'Beta', score: '97/8', overs: '17.2/20', target: 132 },
    },
  ],
}
const football: LiveFootballBoard = {
  ...base,
  matches: [
    {
      id: '1', country: 'Inventia', competition: 'League', round: 'Round 1', starts_at: '2030-06-01T18:00:00Z',
      phase: 'upcoming', status: 'Not started', minute: null,
      home: { name: 'Later FC', goals: null, penalties: null }, away: { name: 'Evening FC', goals: null, penalties: null },
    },
    {
      id: '2', country: 'Inventia', competition: 'Cup', round: null, starts_at: '2030-06-01T12:00:00Z',
      phase: 'live', status: 'Second half', minute: 67,
      home: { name: 'Now FC', goals: 2, penalties: null }, away: { name: 'Here FC', goals: 0, penalties: null },
    },
  ],
}

describe('live pages', () => {
  it('shows cricket scores, their age and where they came from', async () => {
    mockFetch((url) => (url.pathname === '/api/v1/cricket/live' ? { body: cricket } : undefined))
    renderRoute('/cricket/live')
    expect(await screen.findByText('131/9')).toBeInTheDocument()
    expect(screen.getByText('(17.2/20 ov, target 132)')).toBeInTheDocument()
    expect(screen.getByText(/updated 5 minutes ago/)).toBeInTheDocument()
    expect(screen.getByText('Live data')).toBeInTheDocument()
    expect(screen.getByText(/Live scores from Highlightly/)).toBeInTheDocument()
  })

  it('puts football in progress first and filters by status and team', async () => {
    mockFetch((url) => (url.pathname === '/api/v1/football/live' ? { body: football } : undefined))
    renderRoute('/football/live')
    expect(await screen.findByText("Second half 67'")).toBeInTheDocument()
    expect(screen.getAllByRole('heading', { level: 2 }).map((h) => h.textContent)).toEqual(['Inventia: Cup', 'Inventia: League'])

    fireEvent.click(screen.getByRole('button', { name: 'Upcoming (1)' }))
    expect(screen.queryByText('Now FC')).not.toBeInTheDocument()
    fireEvent.change(screen.getByRole('searchbox', { name: /Filter by team/ }), { target: { value: 'here' } })
    expect(screen.getByText('No matches fit these filters.')).toBeInTheDocument()
  })

  it('asks for another day', async () => {
    const fetch = mockFetch(() => ({ body: football }))
    renderRoute('/football/live')
    fireEvent.click(await screen.findByRole('button', { name: 'Yesterday' }))
    await vi.waitFor(() => expect(fetch.mock.calls.some(([u]) => String(u).includes('day=yesterday'))).toBe(true))
  })

  it('says when scores are old instead of passing them off as current', async () => {
    mockFetch(() => ({ body: { ...cricket, notice: "Today's live score allowance has been used up." } }))
    renderRoute('/cricket/live')
    expect(await screen.findByText(/allowance has been used up.*last scores received/)).toBeInTheDocument()
  })

  it('explains when live scores are not set up', async () => {
    mockFetch(() => ({ status: 503, body: { detail: 'Live scores are not set up on this server.' } }))
    renderRoute('/cricket/live')
    expect(await screen.findByRole('alert')).toHaveTextContent('not set up')
  })

  it('words ages', () => {
    const now = Date.parse('2030-06-01T12:00:00Z')
    expect(formatAge('2030-06-01T11:59:40Z', now)).toBe('just now')
    expect(formatAge('2030-06-01T11:59:00Z', now)).toBe('1 minute ago')
    expect(formatAge('2030-06-01T09:30:00Z', now)).toBe('2 hours ago')
  })
})
