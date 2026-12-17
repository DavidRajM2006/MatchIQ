import { Link, useSearchParams } from 'react-router'
import { useMatches, useSeasons, useTeams } from '../../api/cricketHooks'
import type { MatchSummary } from '../../api/types'
import { EmptyState, ErrorState, Loading } from '../../components/Feedback'
import { Pagination } from '../../components/Pagination'
import { formatDateRange, GENDER_LABEL } from '../../lib/format'
import { matchFormat } from './formats'
import { FORMATS, formatLabel } from './formats'

const PAGE_SIZE = 20

/** Read a positive integer from the URL, ignoring anything malformed. */
function intParam(value: string | null): number | undefined {
  const n = Number(value)
  return Number.isInteger(n) && n > 0 ? n : undefined
}

export function MatchListPage() {
  const [params, setParams] = useSearchParams()
  const matchType = params.get('format') ?? ''
  const gender = params.get('gender') ?? ''
  const season = params.get('season') ?? ''
  const teamId = intParam(params.get('team'))
  const page = intParam(params.get('page')) ?? 1

  const matches = useMatches({
    match_type: matchType || undefined,
    gender: gender || undefined,
    season: season || undefined,
    team_id: teamId,
    limit: PAGE_SIZE,
    offset: (page - 1) * PAGE_SIZE,
  })
  const teams = useTeams(gender || undefined)
  const seasons = useSeasons(matchType || undefined, gender || undefined)

  function update(key: string, value: string) {
    const next = new URLSearchParams(params)
    if (value) next.set(key, value)
    else next.delete(key)
    if (key !== 'page') next.delete('page') // a new filter starts from page 1
    setParams(next)
  }

  const select =
    'rounded-md border border-slate-300 bg-white px-3 py-2 text-sm shadow-sm focus:border-emerald-500 focus:outline-none focus:ring-1 focus:ring-emerald-500'

  return (
    <div className="space-y-6">
      <div>
        <h1 className="text-2xl font-bold tracking-tight">Cricket matches</h1>
        <p className="mt-1 text-sm text-slate-600">
          Ball-by-ball records from Cricsheet. Pick a match to see its full scorecard.
        </p>
      </div>

      <form className="flex flex-wrap gap-3" aria-label="Filter matches" onSubmit={(e) => e.preventDefault()}>
        <label className="sr-only" htmlFor="f-format">Format</label>
        <select id="f-format" className={select} value={matchType} onChange={(e) => update('format', e.target.value)}>
          <option value="">All formats</option>
          {FORMATS.map((f) => (
            <option key={f} value={f}>{formatLabel(f)}</option>
          ))}
        </select>

        <label className="sr-only" htmlFor="f-gender">Competition</label>
        <select id="f-gender" className={select} value={gender} onChange={(e) => update('gender', e.target.value)}>
          <option value="">Men's &amp; women's</option>
          <option value="male">Men's</option>
          <option value="female">Women's</option>
        </select>

        <label className="sr-only" htmlFor="f-season">Season</label>
        <select id="f-season" className={select} value={season} onChange={(e) => update('season', e.target.value)}>
          <option value="">All seasons</option>
          {seasons.data?.map((s) => (
            <option key={s} value={s}>{s}</option>
          ))}
        </select>

        <label className="sr-only" htmlFor="f-team">Team</label>
        <select
          id="f-team"
          className={select}
          value={teamId ?? ''}
          onChange={(e) => update('team', e.target.value)}
        >
          <option value="">All teams</option>
          {teams.data?.map((t) => (
            <option key={t.id} value={t.id}>
              {t.name}
              {gender ? '' : ` (${GENDER_LABEL[t.gender] ?? t.gender})`}
            </option>
          ))}
        </select>

        {params.toString() && (
          <button type="button" onClick={() => setParams({})} className="text-sm text-slate-600 underline hover:text-slate-900">
            Clear filters
          </button>
        )}
      </form>

      {matches.isPending ? (
        <Loading label="Loading matches…" />
      ) : matches.isError ? (
        <ErrorState error={matches.error} onRetry={() => void matches.refetch()} />
      ) : matches.data.items.length === 0 ? (
        <EmptyState>No matches match these filters.</EmptyState>
      ) : (
        <div className={matches.isPlaceholderData ? 'opacity-60 transition-opacity' : ''}>
          <ul className="divide-y divide-slate-200 overflow-hidden rounded-lg border border-slate-200 bg-white">
            {matches.data.items.map((m) => (
              <MatchRow key={m.id} match={m} />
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

function MatchRow({ match: m }: { match: MatchSummary }) {
  return (
    <li>
      <Link to={`/cricket/matches/${m.id}`} className="block px-4 py-3 hover:bg-slate-50">
        <div className="flex flex-wrap items-baseline justify-between gap-x-4 gap-y-1">
          <p className="font-medium">
            {m.teams.map((t) => t.name).join(' vs ')}
          </p>
          <p className="text-xs text-slate-500">
            {formatDateRange(m.start_date, m.end_date)} · {matchFormat(m)} ·{' '}
            {GENDER_LABEL[m.gender] ?? m.gender}
          </p>
        </div>
        <p className="mt-1 text-sm text-emerald-700">{m.outcome.summary}</p>
        <p className="mt-0.5 text-xs text-slate-500">
          {[m.event_name, m.venue?.name].filter(Boolean).join(' · ')}
        </p>
      </Link>
    </li>
  )
}
