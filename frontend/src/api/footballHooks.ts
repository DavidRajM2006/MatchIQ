// Football data-fetching hooks (kept apart from cricket, like the backend modules).
import { keepPreviousData, useQuery } from '@tanstack/react-query'
import { apiGet } from './client'
import type { FootballCompetition, FootballMatchDetail, FootballMatchPage, MatchShots } from './types'

export interface FootballMatchFilters {
  competition_id?: number
  season_id?: number
  team_id?: number
  limit: number
  offset: number
}

export function useFootballCompetitions() {
  return useQuery({
    queryKey: ['football', 'competitions'],
    queryFn: ({ signal }) => apiGet<FootballCompetition[]>('/football/competitions', {}, signal),
    staleTime: 10 * 60_000,
  })
}

export function useFootballMatches(filters: FootballMatchFilters) {
  return useQuery({
    queryKey: ['football', 'matches', filters],
    queryFn: ({ signal }) => apiGet<FootballMatchPage>('/football/matches', { ...filters }, signal),
    placeholderData: keepPreviousData,
  })
}

export function useFootballMatch(id: number) {
  return useQuery({
    queryKey: ['football', 'match', id],
    queryFn: ({ signal }) => apiGet<FootballMatchDetail>(`/football/matches/${id}`, {}, signal),
  })
}

export function useFootballShots(id: number) {
  return useQuery({
    queryKey: ['football', 'shots', id],
    queryFn: ({ signal }) => apiGet<MatchShots>(`/football/matches/${id}/shots`, {}, signal),
  })
}
