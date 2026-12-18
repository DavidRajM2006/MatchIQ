import { QueryClient } from '@tanstack/react-query'
import type { RouteObject } from 'react-router'
import { ApiError } from './api/client'
import { Layout } from './components/Layout'
import { ComparePage } from './features/cricket/ComparePage'
import { CricketLayout } from './features/cricket/CricketLayout'
import { HeadToHeadPage } from './features/cricket/HeadToHeadPage'
import { CricketLivePage } from './features/cricket/CricketLivePage'
import { LeadersPage } from './features/cricket/LeadersPage'
import { MatchListPage } from './features/cricket/MatchListPage'
import { TeamPage } from './features/cricket/TeamPage'
import { TeamsPage, VenuesPage } from './features/cricket/TeamsPage'
import { VenuePage } from './features/cricket/VenuePage'
import { FootballLayout } from './features/football/FootballLayout'
import { FootballComparePage } from './features/football/FootballComparePage'
import { FootballLeadersPage } from './features/football/FootballLeadersPage'
import { FootballLivePage } from './features/football/FootballLivePage'
import { FootballMatchListPage } from './features/football/FootballMatchListPage'
import { FootballTeamPage } from './features/football/FootballTeamPage'
import { SeasonPage } from './features/football/SeasonPage'
import { TournamentsPage } from './features/football/TournamentsPage'
import { HomePage, NotFoundPage } from './pages/HomePage'
import { SourcesPage } from './pages/SourcesPage'

export const routes: RouteObject[] = [
  {
    element: <Layout />,
    children: [
      { path: '/', element: <HomePage /> },
      {
        path: '/cricket',
        element: <CricketLayout />,
        children: [
          { index: true, element: <MatchListPage /> },
          { path: 'live', element: <CricketLivePage /> },
          // Pages with charts are code-split: the charting library loads only when needed.
          {
            path: 'matches/:matchId',
            lazy: () => import('./features/cricket/MatchDetailPage').then((m) => ({ Component: m.MatchDetailPage })),
          },
          {
            path: 'players/:playerId',
            lazy: () => import('./features/cricket/PlayerPage').then((m) => ({ Component: m.PlayerPage })),
          },
          { path: 'leaders', element: <LeadersPage /> },
          { path: 'compare', element: <ComparePage /> },
          { path: 'head-to-head', element: <HeadToHeadPage /> },
          { path: 'teams', element: <TeamsPage /> },
          { path: 'teams/:teamId', element: <TeamPage /> },
          { path: 'venues', element: <VenuesPage /> },
          { path: 'venues/:venueId', element: <VenuePage /> },
          {
            path: 'predictions',
            lazy: () => import('./features/cricket/PredictionsPage').then((m) => ({ Component: m.PredictionsPage })),
          },
        ],
      },
      {
        path: '/football',
        element: <FootballLayout />,
        children: [
          { index: true, element: <FootballMatchListPage /> },
          { path: 'live', element: <FootballLivePage /> },
          {
            path: 'matches/:matchId',
            lazy: () => import('./features/football/FootballMatchPage').then((m) => ({ Component: m.FootballMatchPage })),
          },
          { path: 'tournaments', element: <TournamentsPage /> },
          { path: 'seasons/:seasonId', element: <SeasonPage /> },
          { path: 'leaders', element: <FootballLeadersPage /> },
          { path: 'compare', element: <FootballComparePage /> },
          { path: 'teams/:teamId', element: <FootballTeamPage /> },
          {
            path: 'players/:playerId',
            lazy: () => import('./features/football/FootballPlayerPage').then((m) => ({ Component: m.FootballPlayerPage })),
          },
        ],
      },
      {
        path: '/assistant',
        lazy: () => import('./features/assistant/AssistantPage').then((m) => ({ Component: m.AssistantPage })),
      },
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
