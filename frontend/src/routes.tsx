import { QueryClient } from '@tanstack/react-query'
import type { RouteObject } from 'react-router'
import { ApiError } from './api/client'
import { Layout } from './components/Layout'
import { MatchDetailPage } from './features/cricket/MatchDetailPage'
import { MatchListPage } from './features/cricket/MatchListPage'
import { HomePage, NotFoundPage } from './pages/HomePage'
import { SourcesPage } from './pages/SourcesPage'

export const routes: RouteObject[] = [
  {
    element: <Layout />,
    children: [
      { path: '/', element: <HomePage /> },
      { path: '/cricket', element: <MatchListPage /> },
      { path: '/cricket/matches/:matchId', element: <MatchDetailPage /> },
      { path: '/sources', element: <SourcesPage /> },
      { path: '*', element: <NotFoundPage /> },
    ],
  },
]

export function makeQueryClient() {
  return new QueryClient({
    defaultOptions: {
      queries: {
        staleTime: 60_000,
        // Retry network hiccups and server errors, but not 4xx: a missing match stays missing.
        retry: (failures, error) =>
          failures < 2 && !(error instanceof ApiError && error.status >= 400 && error.status < 500),
      },
    },
  })
}
