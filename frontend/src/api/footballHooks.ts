// Football data-fetching hooks (kept apart from cricket, like the backend modules).
import { keepPreviousData, useQuery } from '@tanstack/react-query'
import { apiGet } from './client'
import type {
  FootballCompetition,
  FootballEventPage,
  FootballLeader,
  FootballMatchDetail,
  FootballMatchPage,
  FootballPlayerProfile,
  FootballPlayerSearchResult,
  FootballTeamProfile,
  Frame360,
  MatchShots,
  SeasonOverview,
  ShotEntry,
  LiveFootballBoard,
  LiveDay,
} from './types'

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

export interface FootballPlayerFilters {
  competition_id?: number
  season_id?: number
  team_id?: number
}

export function useFootballPlayerSearch(q: string) {
  const term = q.trim()
  return useQuery({
    queryKey: ['football', 'player-search', term],
    queryFn: ({ signal }) => apiGet<FootballPlayerSearchResult[]>('/football/players', { q: term, limit: 10 }, signal),
    enabled: term.length >= 2,
    staleTime: 5 * 60_000,
  })
}

export function useFootballPlayer(id: number | undefined, filters: FootballPlayerFilters = {}) {
  return useQuery({
    queryKey: ['football', 'player', id, filters],
    queryFn: ({ signal }) => apiGet<FootballPlayerProfile>(`/football/players/${id}`, { ...filters }, signal),
    enabled: id !== undefined,
    placeholderData: keepPreviousData,
  })
}

export function useFootballPlayerShots(id: number, filters: FootballPlayerFilters = {}) {
  return useQuery({
    queryKey: ['football', 'player-shots', id, filters],
    queryFn: ({ signal }) => apiGet<ShotEntry[]>(`/football/players/${id}/shots`, { ...filters }, signal),
  })
}

export interface LeaderParams extends FootballPlayerFilters {
  sort: string
  min_minutes?: number
  limit?: number
}

export function useFootballLeaders(params: LeaderParams) {
  return useQuery({
    queryKey: ['football', 'leaders', params],
    queryFn: ({ signal }) => apiGet<FootballLeader[]>('/football/leaders', { ...params }, signal),
    placeholderData: keepPreviousData,
  })
}

export function useFootballTeam(id: number, seasonId?: number) {
  return useQuery({
    queryKey: ['football', 'team', id, seasonId],
    queryFn: ({ signal }) => apiGet<FootballTeamProfile>(`/football/teams/${id}`, { season_id: seasonId }, signal),
    placeholderData: keepPreviousData,
  })
}

export function useSeasonOverview(id: number) {
  return useQuery({
    queryKey: ['football', 'season', id],
    queryFn: ({ signal }) => apiGet<SeasonOverview>(`/football/seasons/${id}`, {}, signal),
  })
}

export interface FootballEventFilters {
  type?: string
  team_id?: number
  period?: number
  limit: number
  offset: number
}

export function useFootballEvents(matchId: number, filters: FootballEventFilters) {
  return useQuery({
    queryKey: ['football', 'events', matchId, filters],
    queryFn: ({ signal }) =>
      apiGet<FootballEventPage>(`/football/matches/${matchId}/events`, { ...filters }, signal),
    placeholderData: keepPreviousData,
  })
}

export function useFootball360(matchId: number, idx: number | undefined) {
  return useQuery({
    queryKey: ['football', '360', matchId, idx],
    queryFn: ({ signal }) => apiGet<Frame360>(`/football/matches/${matchId}/events/${idx}/360`, {}, signal),
    enabled: idx !== undefined,
    staleTime: Infinity, // frames never change
  })
}

/** Asks MatchIQ's own server every minute; the server decides when to ask the provider. */
export function useLiveFootball(day: LiveDay) {
  return useQuery({
    queryKey: ['football', 'live', day],
    queryFn: ({ signal }) => apiGet<LiveFootballBoard>('/football/live', { day }, signal),
    refetchInterval: 60_000,
    staleTime: 30_000,
  })
}
