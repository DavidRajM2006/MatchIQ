import { Link, useParams, useSearchParams } from 'react-router'
import { ApiError } from '../../api/client'
import { useMatches, useTeam } from '../../api/cricketHooks'
import type { OpponentRecord, TeamProfile, TeamRecord } from '../../api/types'
import { Attribution } from '../../components/Attribution'
import { type Column, DataTable } from '../../components/DataTable'
import { EmptyState, ErrorState, Loading } from '../../components/Feedback'
import { Select } from '../../components/Select'
import { SourceBadge } from '../../components/SourceBadge'
import { formatDate, formatDateRange, formatNumber, GENDER_LABEL } from '../../lib/format'
import { matchFormat } from './formats'
import { FORMAT_OPTIONS } from './formats'
import { TopPlayers } from './TopPlayers'

const recordCols: Column<TeamRecord>[] = [
  { key: 'f', header: 'Format', render: (r) => <span className="font-medium">{r.match_type}</span> },
  { key: 'p', header: 'Played', align: 'right', render: (r) => r.played },
  { key: 'w', header: 'Won', align: 'right', render: (r) => r.won },
  { key: 'l', header: 'Lost', align: 'right', render: (r) => r.lost },
  { key: 't', header: 'Tied', align: 'right', render: (r) => r.tied },
  { key: 'd', header: 'Drawn', align: 'right', render: (r) => r.drawn },
  { key: 'nr', header: 'NR', align: 'right', hint: 'No result', render: (r) => r.no_result },
  {
    key: 'pct',
    header: 'Win %',
    align: 'right',
    hint: 'Won ÷ (played − no result)',
    render: (r) => <strong>{formatNumber(r.win_pct, 1)}</strong>,
  },
  {
    key: 'span',
    header: 'Span',
    render: (r) => (
      <span className="text-xs text-slate-500">
        {r.first_match.slice(0, 4)}–{r.last_match.slice(0, 4)}
      </span>
    ),
  },
]

export function TeamPage() {
  const { teamId } = useParams()
  const id = Number(teamId)
  if (!Number.isInteger(id) || id < 1) {
    return <ErrorState error={new ApiError(404, `There is no team with id "${teamId}".`)} />
  }
  return <TeamView key={id} id={id} />
}

function TeamView({ id }: { id: number }) {
  const [params, setParams] = useSearchParams()
  const format = params.get('format') ?? ''
  const team = useTeam(id, format || undefined)
  const recent = useMatches({ team_id: id, match_type: format || undefined, limit: 8, offset: 0 })

  if (team.isPending) return <Loading label="Loading team…" />
  if (team.isError) return <ErrorState error={team.error} onRetry={() => void team.refetch()} />
  const t: TeamProfile = team.data

  const opponentCols: Column<OpponentRecord>[] = [
    { key: 'o', header: 'Opponent', render: (r) => r.opponent.name },
    { key: 'p', header: 'Played', align: 'right', render: (r) => r.played },
    { key: 'w', header: 'Won', align: 'right', render: (r) => r.won },
    { key: 'l', header: 'Lost', align: 'right', render: (r) => r.lost },
    {
      key: 'h2h',
      header: '',
      align: 'right',
      render: (r) => (
        <Link
          to={`/cricket/head-to-head?${new URLSearchParams({
            gender: t.team.gender,
            team: String(t.team.id),
            opponent: String(r.opponent.id),
            ...(format ? { format } : {}),
          })}`}
          className="text-xs text-emerald-700 hover:underline"
        >
          Head-to-head
        </Link>
      ),
    },
  ]

  return (
    <div className="space-y-6">
      <div className="flex flex-wrap items-start justify-between gap-3">
        <div>
          <p className="text-xs font-medium uppercase tracking-wide text-slate-500">
            {GENDER_LABEL[t.team.gender] ?? t.team.gender} team
          </p>
          <h1 className="mt-1 text-2xl font-bold tracking-tight">{t.team.name}</h1>
        </div>
        <div className="flex items-end gap-3">
          <Select
            label="Format"
            showLabel
            value={format}
            options={FORMAT_OPTIONS}
            onChange={(v) => setParams(v ? { format: v } : {})}
          />
          <SourceBadge kind={t.source.kind} />
        </div>
      </div>

      {t.records.length === 0 ? (
        <EmptyState>No {format} matches for this team in the imported data.</EmptyState>
      ) : (
        <>
          <section aria-labelledby="team-record" className="space-y-2">
            <h2 id="team-record" className="text-lg font-semibold">
              Results
            </h2>
            <div className="overflow-hidden rounded-lg border border-slate-200 bg-white">
              <DataTable caption="Results by format" columns={recordCols} rows={t.records} rowKey={(r) => r.match_type} />
            </div>
          </section>

          <section aria-labelledby="team-players" className="space-y-2">
            <h2 id="team-players" className="text-lg font-semibold">
              Top players for {t.team.name}
            </h2>
            <TopPlayers batters={t.top_batters} bowlers={t.top_bowlers} context={`for ${t.team.name}`} />
          </section>

          <div className="grid gap-6 lg:grid-cols-2">
            <section aria-labelledby="team-opponents" className="space-y-2">
              <h2 id="team-opponents" className="text-lg font-semibold">
                Most frequent opponents
              </h2>
              <div className="overflow-hidden rounded-lg border border-slate-200 bg-white">
                <DataTable caption="Most frequent opponents" columns={opponentCols} rows={t.opponents} rowKey={(r) => String(r.opponent.id)} />
              </div>
            </section>

            <section aria-labelledby="team-recent" className="space-y-2">
              <h2 id="team-recent" className="text-lg font-semibold">
                Recent matches
              </h2>
              {recent.isPending ? (
                <Loading />
              ) : recent.isError ? (
                <ErrorState error={recent.error} />
              ) : (
                <ul className="divide-y divide-slate-200 overflow-hidden rounded-lg border border-slate-200 bg-white">
                  {recent.data.items.map((m) => (
                    <li key={m.id}>
                      <Link to={`/cricket/matches/${m.id}`} className="block px-4 py-2.5 hover:bg-slate-50">
                        <span className="block text-sm text-emerald-700">{m.outcome.summary}</span>
                        <span className="text-xs text-slate-500">
                          {m.teams.map((x) => x.name).join(' vs ')} · {formatDateRange(m.start_date, m.end_date)} ·{' '}
                          {matchFormat(m)}
                        </span>
                      </Link>
                    </li>
                  ))}
                </ul>
              )}
            </section>
          </div>
          <p className="text-xs text-slate-500">
            Covers imported matches from {formatDate(minDate(t.records.map((r) => r.first_match)))} onwards; earlier
            history is not in the dataset.
          </p>
        </>
      )}

      <Attribution source={t.source} />
    </div>
  )
}

function minDate(dates: string[]): string {
  return dates.reduce((a, b) => (b < a ? b : a))
}
