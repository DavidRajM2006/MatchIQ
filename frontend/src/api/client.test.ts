import { ApiError, apiGet, buildUrl } from './client'
import { mockFetch } from '../test/utils'

describe('buildUrl', () => {
  it('prefixes the API version and drops empty params', () => {
    expect(buildUrl('/cricket/matches', { season: '2024', team_id: undefined, gender: '' })).toBe(
      '/api/v1/cricket/matches?season=2024',
    )
  })

  it('encodes values safely', () => {
    expect(buildUrl('/x', { season: '2023/24', q: 'a&b' })).toBe('/api/v1/x?season=2023%2F24&q=a%26b')
  })
})

describe('apiGet', () => {
  it('returns parsed JSON on success', async () => {
    mockFetch(() => ({ body: { ok: true } }))
    await expect(apiGet('/health')).resolves.toEqual({ ok: true })
  })

  it('turns problem+json errors into ApiError with the server detail', async () => {
    mockFetch(() => ({ status: 404, body: { title: 'Not Found', detail: 'Cricket match 9 not found' } }))
    const err = await apiGet('/cricket/matches/9').catch((e: unknown) => e)
    expect(err).toBeInstanceOf(ApiError)
    expect(err).toMatchObject({ status: 404, message: 'Cricket match 9 not found' })
  })

  it('explains network failures in plain language', async () => {
    vi.stubGlobal('fetch', vi.fn(() => Promise.reject(new TypeError('Failed to fetch'))))
    await expect(apiGet('/health')).rejects.toMatchObject({ status: 0, message: expect.stringMatching(/backend running/) })
  })
})
