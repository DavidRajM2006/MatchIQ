// Data-fetching hooks. TanStack Query handles caching, loading/error state, retries and
// cancelling requests that are no longer needed (e.g. when a filter changes quickly).
import { keepPreviousData, useQuery } from '@tanstack/react-query'
import { apiGet } from './client'
import type { DataSource, MatchDetail, MatchPage, Scorecard, Team } from './types'

export interface MatchFilters {
  match_type?: string
  gender?: string
  team_id?: number
  season?: string
  limit: number
  offset: number
}

export function useMatches(filters: MatchFilters) {
  return useQuery({
    queryKey: ['cricket', 'matches', filters],
    queryFn: ({ signal }) => apiGet<MatchPage>('/cricket/matches', { ...filters }, signal),
    placeholderData: keepPreviousData, // keep the old page visible while the next loads
  })
}

export function useMatch(id: number) {
  return useQuery({
    queryKey: ['cricket', 'match', id],
    queryFn: ({ signal }) => apiGet<MatchDetail>(`/cricket/matches/${id}`, {}, signal),
  })
}

export function useScorecard(id: number) {
  return useQuery({
    queryKey: ['cricket', 'scorecard', id],
    queryFn: ({ signal }) => apiGet<Scorecard>(`/cricket/matches/${id}/scorecard`, {}, signal),
  })
}

export function useTeams(gender?: string) {
  return useQuery({
    queryKey: ['cricket', 'teams', gender],
    queryFn: ({ signal }) => apiGet<Team[]>('/cricket/teams', { gender }, signal),
    staleTime: 10 * 60_000,
  })
}

export function useSeasons(matchType?: string, gender?: string) {
  return useQuery({
    queryKey: ['cricket', 'seasons', matchType, gender],
    queryFn: ({ signal }) =>
      apiGet<string[]>('/cricket/seasons', { match_type: matchType, gender }, signal),
    staleTime: 10 * 60_000,
  })
}

export function useSources() {
  return useQuery({
    queryKey: ['sources'],
    queryFn: ({ signal }) => apiGet<DataSource[]>('/sources', {}, signal),
    staleTime: 60 * 60_000,
  })
}
