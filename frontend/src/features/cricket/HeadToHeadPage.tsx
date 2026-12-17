import { Link, useSearchParams } from 'react-router'
import { useHeadToHead, useMatches, useTeams } from '../../api/cricketHooks'
import { EmptyState, ErrorState, Loading } from '../../components/Feedback'
import { Pagination } from '../../components/Pagination'
import { Select } from '../../components/Select'
import { formatDateRange } from '../../lib/format'
import { matchFormat } from './formats'
import { FORMAT_OPTIONS, GENDER_OPTIONS } from './formats'

const PAGE_SIZE = 10

function parseId(v: string | null): number | undefined {
  const n = Number(v)
  return Number.isInteger(n) && n > 0 ? n : undefined
}

export function HeadToHeadPage() {
  const [params, setParams] = useSearchParams()
  const gender = params.get('gender') ?? 'male'
  const format = params.get('format') ?? ''
  const team = parseId(params.get('team'))
  const opponent = parseId(params.get('opponent'))
  const page = parseId(params.get('page')) ?? 1

  const teams = useTeams(gender || undefined)
  const h2h = useHeadToHead(team, opponent, format || undefined)
  const ready = team !== undefined && opponent !== undefined && team !== opponent
  const matches = useMatches(
    {
      team_id: team,
      opponent_id: opponent,
      match_type: format || undefined,
      limit: PAGE_SIZE,
      offset: (page - 1) * PAGE_SIZE,
    },
    ready,
  )

  function update(changes: Record<string, string>) {
    const next = new URLSearchParams(params)
    for (const [k, v] of Object.entries(changes)) {
      if (v) next.set(k, v)
      else next.delete(k)
    }
    if (!('page' in changes)) next.delete('page')
    setParams(next)
  }

  const teamOptions = [
    { value: '', label: 'Choose a team' },
    ...(teams.data ?? []).map((t) => ({ value: String(t.id), label: t.name })),
  ]

  return (
    <div className="space-y-6">
      <div>
        <h1 className="text-2xl font-bold tracking-tight">Head-to-head</h1>
        <p className="mt-1 text-sm text-slate-600">Results between two teams across all imported matches.</p>
      </div>

      <div className="flex flex-wrap items-end gap-3">
        <Select label="Competition" showLabel value={gender} options={GENDER_OPTIONS.slice(1)} onChange={(v) => update({ gender: v, team: '', opponent: '' })} />
        <Select label="Team" showLabel value={team ? String(team) : ''} options={teamOptions} onChange={(v) => update({ team: v })} />
        <span className="pb-2 text-sm text-slate-500">vs</span>
        <Select label="Opponent" showLabel value={opponent ? String(opponent) : ''} options={teamOptions} onChange={(v) => update({ opponent: v })} />
        <Select label="Format" showLabel value={format} options={FORMAT_OPTIONS} onChange={(v) => update({ format: v })} />
      </div>

      {!ready ? (
        <p className="text-sm text-slate-500">
          {team !== undefined && team === opponent ? 'Pick two different teams.' : 'Choose two teams to compare.'}
        </p>
      ) : h2h.isPending ? (
        <Loading />
      ) : h2h.isError ? (
        <ErrorState error={h2h.error} onRetry={() => void h2h.refetch()} />
      ) : h2h.data.played === 0 ? (
        <EmptyState>These teams have not played each other in the imported matches.</EmptyState>
      ) : (
        <>
          <dl className="grid grid-cols-2 gap-3 sm:grid-cols-4">
            <Tile label="Played" value={h2h.data.played} />
            <Tile label={`${h2h.data.team.name} won`} value={h2h.data.won} />
            <Tile label={`${h2h.data.opponent.name} won`} value={h2h.data.lost} />
            <Tile
              label="Tied / drawn / no result"
              value={`${h2h.data.tied} / ${h2h.data.drawn} / ${h2h.data.no_result}`}
            />
          </dl>

          <section aria-labelledby="h2h-matches" className="space-y-2">
            <h2 id="h2h-matches" className="text-lg font-semibold">
              Matches
            </h2>
            {matches.isPending ? (
              <Loading />
            ) : matches.isError ? (
              <ErrorState error={matches.error} />
            ) : (
              <>
                <ul className="divide-y divide-slate-200 overflow-hidden rounded-lg border border-slate-200 bg-white">
                  {matches.data.items.map((m) => (
                    <li key={m.id}>
                      <Link to={`/cricket/matches/${m.id}`} className="flex flex-wrap justify-between gap-2 px-4 py-3 hover:bg-slate-50">
                        <span className="text-sm text-emerald-700">{m.outcome.summary}</span>
                        <span className="text-xs text-slate-500">
                          {formatDateRange(m.start_date, m.end_date)} · {matchFormat(m)}
                          {m.event_name ? ` · ${m.event_name}` : ''}
                        </span>
                      </Link>
                    </li>
                  ))}
                </ul>
                <Pagination
                  total={matches.data.total}
                  limit={matches.data.limit}
                  offset={matches.data.offset}
                  onChange={(offset) => update({ page: String(offset / PAGE_SIZE + 1) })}
                />
              </>
            )}
          </section>
        </>
      )}
    </div>
  )
}

function Tile({ label, value }: { label: string; value: number | string }) {
  return (
    <div className="rounded-lg border border-slate-200 bg-white p-4">
      <dt className="text-xs text-slate-500">{label}</dt>
      <dd className="mt-1 text-2xl font-bold tabular-nums">{value}</dd>
    </div>
  )
}
