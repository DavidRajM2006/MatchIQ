// The live page both sports share: day and status filters, how old the scores are, and the
// matches grouped by competition. Each sport supplies its own data and match rows.
import type { UseQueryResult } from '@tanstack/react-query'
import { useState, type ReactNode } from 'react'
import type { LiveDay, LivePhase, SourceRef } from '../api/types'
import { formatAge, formatDate } from '../lib/format'
import { Attribution } from './Attribution'
import { EmptyState, ErrorState, Loading } from './Feedback'
import { SourceBadge } from './SourceBadge'

interface LiveMatch {
  id: string
  phase: LivePhase
  status: string
  starts_at: string | null
  home: { name: string }
  away: { name: string }
}

interface Board<M> {
  date: string
  updated_at: string
  notice: string | null
  source: SourceRef
  matches: M[]
}

const DAYS: [LiveDay, string][] = [
  ['yesterday', 'Yesterday'],
  ['today', 'Today'],
  ['tomorrow', 'Tomorrow'],
]
const PHASES: [LivePhase | 'all', string][] = [
  ['all', 'All'],
  ['live', 'In progress'],
  ['upcoming', 'Upcoming'],
  ['finished', 'Finished'],
  ['other', 'Other'],
]
const ORDER: LivePhase[] = ['live', 'finished', 'upcoming', 'other']

const STATUS_STYLE: Record<LivePhase, string> = {
  live: 'bg-rose-100 text-rose-800',
  finished: 'bg-slate-100 text-slate-700',
  upcoming: 'bg-sky-50 text-sky-800',
  other: 'bg-amber-50 text-amber-900',
}

export function LiveStatus({ phase, children }: { phase: LivePhase; children: ReactNode }) {
  return <span className={`rounded px-2 py-0.5 text-xs font-medium ${STATUS_STYLE[phase]}`}>{children}</span>
}

const pill = (active: boolean) =>
  `rounded-full px-3 py-1 text-sm font-medium ring-1 ring-inset ${
    active ? 'bg-emerald-600 text-white ring-emerald-600' : 'bg-white text-slate-700 ring-slate-300 hover:bg-slate-50'
  }`

interface Props<M extends LiveMatch> {
  title: string
  day: LiveDay
  onDay: (day: LiveDay) => void
  query: UseQueryResult<Board<M>>
  competitionOf: (match: M) => string
  renderMatch: (match: M) => ReactNode
}

export function LiveScores<M extends LiveMatch>({ title, day, onDay, query, competitionOf, renderMatch }: Props<M>) {
  const [phase, setPhase] = useState<LivePhase | 'all'>('all')
  const [search, setSearch] = useState('')
  const board = query.data

  const wanted = search.trim().toLowerCase()
  const found = (board?.matches ?? []).filter(
    (m) => !wanted || [m.home.name, m.away.name, competitionOf(m)].some((s) => s.toLowerCase().includes(wanted)),
  )
  const count = (p: LivePhase | 'all') => (p === 'all' ? found.length : found.filter((m) => m.phase === p).length)
  const shown = found
    .filter((m) => phase === 'all' || m.phase === phase)
    .sort(
      (a, b) =>
        ORDER.indexOf(a.phase) - ORDER.indexOf(b.phase) || (a.starts_at ?? '').localeCompare(b.starts_at ?? ''),
    )
  // Groups appear in the order of their first match, so competitions in progress lead.
  const groups = new Map<string, M[]>()
  for (const m of shown) groups.set(competitionOf(m), [...(groups.get(competitionOf(m)) ?? []), m])

  return (
    <div className="space-y-5">
      <div className="flex flex-wrap items-center gap-3">
        <h1 className="text-2xl font-bold tracking-tight">{title}</h1>
        <SourceBadge kind="live" />
      </div>

      <div role="group" aria-label="Day" className="flex flex-wrap items-center gap-2">
        {DAYS.map(([value, label]) => (
          <button key={value} type="button" aria-pressed={day === value} onClick={() => onDay(value)} className={pill(day === value)}>
            {label}
          </button>
        ))}
        {board && <span className="text-sm text-slate-500">{formatDate(board.date)} (UTC day)</span>}
      </div>

      {query.isPending ? (
        <Loading label="Loading scores…" />
      ) : !board ? (
        <ErrorState error={query.error} onRetry={() => void query.refetch()} />
      ) : (
        <>
          <p className="text-sm text-slate-600">
            Scores updated {formatAge(board.updated_at)}. Start times are in your time zone.
          </p>
          {(board.notice || query.isError) && (
            <p role="status" className="rounded-lg border border-amber-200 bg-amber-50 p-3 text-sm text-amber-900">
              {board.notice ?? 'Could not check for new scores.'} Showing the last scores received.
            </p>
          )}
          <div className="flex flex-wrap items-center gap-2">
            <div role="group" aria-label="Status" className="flex flex-wrap gap-2">
              {PHASES.map(([value, label]) => (
                <button key={value} type="button" aria-pressed={phase === value} onClick={() => setPhase(value)} className={pill(phase === value)}>
                  {label} ({count(value)})
                </button>
              ))}
            </div>
            <input
              type="search"
              aria-label="Filter by team or competition"
              placeholder="Team or competition"
              value={search}
              onChange={(e) => setSearch(e.target.value)}
              className="w-full rounded-md border border-slate-300 bg-white px-3 py-1.5 text-sm sm:ml-auto sm:w-56"
            />
          </div>

          {shown.length === 0 && (
            <EmptyState>{board.matches.length === 0 ? 'No matches listed for this day.' : 'No matches fit these filters.'}</EmptyState>
          )}
          {[...groups].map(([name, matches]) => (
            <section key={name} aria-label={name} className="overflow-hidden rounded-lg border border-slate-200 bg-white">
              <h2 className="border-b border-slate-200 bg-slate-50 px-4 py-2 text-sm font-semibold">{name}</h2>
              <ul className="divide-y divide-slate-100">
                {matches.map((m) => (
                  <li key={m.id} className="px-4 py-3">
                    {renderMatch(m)}
                  </li>
                ))}
              </ul>
            </section>
          ))}
          <p className="text-xs text-slate-500">
            Live scores are separate from MatchIQ's statistics, which use completed matches from historical datasets.
          </p>
          <Attribution source={board.source} />
        </>
      )}
    </div>
  )
}
