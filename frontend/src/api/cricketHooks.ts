// Cricket data-fetching hooks (kept apart from football, like the backend modules).
// TanStack Query handles caching, loading/error state, retries and
// cancelling requests that are no longer needed (e.g. when a filter changes quickly).
import { keepPreviousData, useQuery } from '@tanstack/react-query'
import { apiGet } from './client'
import type {
  BattingLeader,
  BowlingLeader,
  ChaseResult,
  HeadToHead,
  MatchDetail,
  MatchPredictions,
  ModelCard,
  MatchPage,
  MatchProgression,
  PlayerInnings,
  PlayerProfile,
  PlayerSearchResult,
  ProjectionResult,
  Scorecard,
  Team,
  TeamProfile,
  VenueListItem,
  VenueProfile,
  LiveCricketBoard,
  LiveDay,
} from './types'

export interface MatchFilters {
  match_type?: string
  gender?: string
  team_id?: number
  opponent_id?: number
  season?: string
  limit: number
  offset: number
}

export function useMatches(filters: MatchFilters, enabled = true) {
  return useQuery({
    enabled,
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

export function useTeams(gender?: string, q?: string) {
  return useQuery({
    queryKey: ['cricket', 'teams', gender, q],
    queryFn: ({ signal }) => apiGet<Team[]>('/cricket/teams', { gender, q }, signal),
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

// ------------------------------------------------------------------ players & analytics

export interface StatsFilters {
  match_type?: string
  gender?: string
  season?: string
  team_id?: number
}

export function usePlayerSearch(q: string) {
  const term = q.trim()
  return useQuery({
    queryKey: ['cricket', 'player-search', term],
    queryFn: ({ signal }) =>
      apiGet<PlayerSearchResult[]>('/cricket/players', { q: term, limit: 10 }, signal),
    enabled: term.length >= 2,
    staleTime: 5 * 60_000,
    placeholderData: keepPreviousData,
  })
}

export function usePlayer(id: number | undefined, filters: StatsFilters = {}) {
  return useQuery({
    queryKey: ['cricket', 'player', id, filters],
    queryFn: ({ signal }) => apiGet<PlayerProfile>(`/cricket/players/${id}`, { ...filters }, signal),
    enabled: id !== undefined,
  })
}

export function usePlayerInnings(id: number, filters: StatsFilters = {}, limit = 20) {
  return useQuery({
    queryKey: ['cricket', 'player-innings', id, filters, limit],
    queryFn: ({ signal }) =>
      apiGet<PlayerInnings>(`/cricket/players/${id}/innings`, { ...filters, limit }, signal),
  })
}

export interface LeaderQuery extends StatsFilters {
  sort: string
  min_innings: number
  limit: number
}

export function useBattingLeaders(q: LeaderQuery, enabled = true) {
  return useQuery({
    enabled,
    queryKey: ['cricket', 'leaders', 'batting', q],
    queryFn: ({ signal }) => apiGet<BattingLeader[]>('/cricket/leaders/batting', { ...q }, signal),
    placeholderData: keepPreviousData,
    staleTime: 10 * 60_000,
  })
}

export function useBowlingLeaders(q: LeaderQuery, enabled = true) {
  return useQuery({
    enabled,
    queryKey: ['cricket', 'leaders', 'bowling', q],
    queryFn: ({ signal }) => apiGet<BowlingLeader[]>('/cricket/leaders/bowling', { ...q }, signal),
    placeholderData: keepPreviousData,
    staleTime: 10 * 60_000,
  })
}

export function useHeadToHead(teamId?: number, opponentId?: number, matchType?: string) {
  return useQuery({
    queryKey: ['cricket', 'h2h', teamId, opponentId, matchType],
    queryFn: ({ signal }) =>
      apiGet<HeadToHead>(
        `/cricket/teams/${teamId}/head-to-head`,
        { opponent_id: opponentId, match_type: matchType },
        signal,
      ),
    enabled: teamId !== undefined && opponentId !== undefined && teamId !== opponentId,
  })
}

export function useProgression(matchId: number) {
  return useQuery({
    queryKey: ['cricket', 'progression', matchId],
    queryFn: ({ signal }) =>
      apiGet<MatchProgression>(`/cricket/matches/${matchId}/progression`, {}, signal),
  })
}

export function useTeam(id: number | undefined, matchType?: string) {
  return useQuery({
    queryKey: ['cricket', 'team', id, matchType],
    queryFn: ({ signal }) =>
      apiGet<TeamProfile>(`/cricket/teams/${id}`, { match_type: matchType }, signal),
    enabled: id !== undefined,
  })
}

export function useVenues(q?: string) {
  return useQuery({
    queryKey: ['cricket', 'venues', q],
    queryFn: ({ signal }) => apiGet<VenueListItem[]>('/cricket/venues', { q, limit: 100 }, signal),
    placeholderData: keepPreviousData,
    staleTime: 10 * 60_000,
  })
}

export function useVenue(id: number | undefined, matchType?: string) {
  return useQuery({
    queryKey: ['cricket', 'venue', id, matchType],
    queryFn: ({ signal }) =>
      apiGet<VenueProfile>(`/cricket/venues/${id}`, { match_type: matchType }, signal),
    enabled: id !== undefined,
  })
}

// ----------------------------------------------------------------- predictions (T20)

export interface ProjectionQuery {
  gender: string
  balls: number
  runs: number
  wickets: number
  recent_runs?: number
  recent_wickets?: number
}

export interface ChaseQuery {
  gender: string
  target: number
  runs: number
  balls: number
  wickets: number
}

export function useModelCard() {
  return useQuery({
    queryKey: ['cricket', 'model-card'],
    queryFn: ({ signal }) => apiGet<ModelCard>('/cricket/predictions/model', {}, signal),
    staleTime: 60 * 60_000,
  })
}

/** Runs only once the form has been submitted (q defined). */
export function useProjection(q: ProjectionQuery | undefined) {
  return useQuery({
    queryKey: ['cricket', 'projection', q],
    queryFn: ({ signal }) => apiGet<ProjectionResult>('/cricket/predictions/first-innings', { ...q }, signal),
    enabled: q !== undefined,
  })
}

export function useChase(q: ChaseQuery | undefined) {
  return useQuery({
    queryKey: ['cricket', 'chase', q],
    queryFn: ({ signal }) => apiGet<ChaseResult>('/cricket/predictions/chase', { ...q }, signal),
    enabled: q !== undefined,
  })
}

export function useMatchPredictions(id: number) {
  return useQuery({
    queryKey: ['cricket', 'match-predictions', id],
    queryFn: ({ signal }) => apiGet<MatchPredictions>(`/cricket/matches/${id}/predictions`, {}, signal),
  })
}

/** Asks MatchIQ's own server every minute; the server decides when to ask the provider. */
export function useLiveCricket(day: LiveDay) {
  return useQuery({
    queryKey: ['cricket', 'live', day],
    queryFn: ({ signal }) => apiGet<LiveCricketBoard>('/cricket/live', { day }, signal),
    refetchInterval: 60_000,
    staleTime: 30_000,
  })
}
