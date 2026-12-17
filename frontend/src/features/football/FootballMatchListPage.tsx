import { Link, useSearchParams } from 'react-router'
import { useFootballCompetitions, useFootballMatches } from '../../api/footballHooks'
import type { FootballMatchSummary } from '../../api/types'
import { EmptyState, ErrorState, Loading } from '../../components/Feedback'
import { Pagination } from '../../components/Pagination'
import { Select } from '../../components/Select'
import { formatDate, GENDER_LABEL } from '../../lib/format'

const PAGE_SIZE = 20

function intParam(value: string | null): number | undefined {
  const n = Number(value)
  return Number.isInteger(n) && n > 0 ? n : undefined
}

export function FootballMatchListPage() {
  const [params, setParams] = useSearchParams()
  const seasonId = intParam(params.get('season'))
  const page = intParam(params.get('page')) ?? 1
  const competitions = useFootballCompetitions()
  const matches = useFootballMatches({ season_id: seasonId, limit: PAGE_SIZE, offset: (page - 1) * PAGE_SIZE })

  function update(key: string, value: string) {
    const next = new URLSearchParams(params)
    if (value) next.set(key, value)
    else next.delete(key)
    if (key !== 'page') next.delete('page')
    setParams(next)
  }

  const seasonOptions = [
    { value: '', label: 'All competitions' },
    ...(competitions.data ?? []).flatMap((c) =>
      c.seasons.map((s) => ({
        value: String(s.id),
        label: `${c.name} ${s.name} (${s.matches})`,
      })),
    ),
  ]

  return (
    <div className="space-y-6">
      <div>
        <h1 className="text-2xl font-bold tracking-tight">Football matches</h1>
        <p className="mt-1 text-sm text-slate-600">
          Event data from StatsBomb Open Data. Pick a match for team statistics, a shot map and expected goals.
        </p>
      </div>

      <form className="flex flex-wrap gap-3" aria-label="Filter matches" onSubmit={(e) => e.preventDefault()}>
        <Select label="Competition" value={seasonId ? String(seasonId) : ''} options={seasonOptions} onChange={(v) => update('season', v)} />
      </form>

      {matches.isPending ? (
        <Loading label="Loading matches…" />
      ) : matches.isError ? (
        <ErrorState error={matches.error} onRetry={() => void matches.refetch()} />
      ) : matches.data.items.length === 0 ? (
        <EmptyState>
          No football matches yet. Import a tournament with <code>python -m app.football.ingest</code> (see the README).
        </EmptyState>
      ) : (
        <div className={matches.isPlaceholderData ? 'opacity-60 transition-opacity' : ''}>
          <ul className="divide-y divide-slate-200 overflow-hidden rounded-lg border border-slate-200 bg-white">
            {matches.data.items.map((m) => (
              <MatchRow key={m.id} match={m} gender={competitions.data?.find((c) => c.id === m.competition.id)?.gender} />
            ))}
          </ul>
          <Pagination
            total={matches.data.total}
            limit={matches.data.limit}
            offset={matches.data.offset}
            onChange={(offset) => update('page', String(offset / PAGE_SIZE + 1))}
          />
        </div>
      )}
    </div>
  )
}

function MatchRow({ match: m, gender }: { match: FootballMatchSummary; gender?: string }) {
  return (
    <li>
      <Link to={`/football/matches/${m.id}`} className="block px-4 py-3 hover:bg-slate-50">
        <div className="flex flex-wrap items-baseline justify-between gap-x-4 gap-y-1">
          <p className="font-medium">
            {m.home_team.name} <span className="tabular-nums">{m.home_score}–{m.away_score}</span> {m.away_team.name}
          </p>
          <p className="text-xs text-slate-500">
            {formatDate(m.match_date)}
            {gender ? ` · ${GENDER_LABEL[gender] ?? gender}` : ''}
          </p>
        </div>
        {m.home_penalties !== null && <p className="mt-1 text-sm text-emerald-700">{m.summary}</p>}
        <p className="mt-0.5 text-xs text-slate-500">
          {[`${m.competition.name} ${m.season.name}`, m.stage, m.venue?.name].filter(Boolean).join(' · ')}
        </p>
      </Link>
    </li>
  )
}
