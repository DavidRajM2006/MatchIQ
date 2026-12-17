// Minimal fetch wrapper. The backend returns errors as RFC 7807 problem+json, so we turn
// those into an ApiError the UI can show, instead of letting raw responses leak through.

export class ApiError extends Error {
  readonly status: number

  constructor(status: number, message: string) {
    super(message)
    this.name = 'ApiError'
    this.status = status
  }
}

export type QueryParams = Record<string, string | number | undefined | null>

export function buildUrl(path: string, params: QueryParams = {}): string {
  const search = new URLSearchParams()
  for (const [key, value] of Object.entries(params)) {
    if (value !== undefined && value !== null && value !== '') search.set(key, String(value))
  }
  const qs = search.toString()
  return `/api/v1${path}${qs ? `?${qs}` : ''}`
}

export async function apiGet<T>(path: string, params?: QueryParams, signal?: AbortSignal): Promise<T> {
  let res: Response
  try {
    res = await fetch(buildUrl(path, params), { signal, headers: { Accept: 'application/json' } })
  } catch (err) {
    if (err instanceof DOMException && err.name === 'AbortError') throw err
    throw new ApiError(0, 'Could not reach the MatchIQ API. Is the backend running?')
  }
  if (!res.ok) {
    let message = `Request failed (${res.status})`
    try {
      const body = (await res.json()) as { detail?: unknown; title?: unknown }
      if (typeof body.detail === 'string') message = body.detail
      else if (typeof body.title === 'string') message = body.title
    } catch {
      // body was not JSON; keep the generic message
    }
    throw new ApiError(res.status, message)
  }
  return (await res.json()) as T
}
