import { QueryClientProvider } from '@tanstack/react-query'
import { render } from '@testing-library/react'
import { createMemoryRouter, RouterProvider } from 'react-router'
import { vi } from 'vitest'
import { makeQueryClient, routes } from '../routes'

/** Render the real app routes at `path`, with a fresh cache and no retries. */
export function renderRoute(path: string) {
  const client = makeQueryClient()
  client.setDefaultOptions({ queries: { retry: false } })
  const router = createMemoryRouter(routes, { initialEntries: [path] })
  render(
    <QueryClientProvider client={client}>
      <RouterProvider router={router} />
    </QueryClientProvider>,
  )
  return router
}

type Handler = (url: URL) => { status?: number; body: unknown } | undefined

/** Replace global fetch; `handler` maps a request URL to a JSON response. */
export function mockFetch(handler: Handler) {
  const fn = vi.fn(async (input: RequestInfo | URL) => {
    const url = new URL(String(input), 'http://localhost')
    const res = handler(url) ?? { status: 404, body: { title: 'Not Found', detail: 'not mocked' } }
    return new Response(JSON.stringify(res.body), {
      status: res.status ?? 200,
      headers: { 'Content-Type': 'application/json' },
    })
  })
  vi.stubGlobal('fetch', fn)
  return fn
}
