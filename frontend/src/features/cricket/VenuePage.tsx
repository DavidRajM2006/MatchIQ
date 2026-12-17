import { Link, useParams, useSearchParams } from 'react-router'
import { ApiError } from '../../api/client'
import { useVenue } from '../../api/hooks'
import type { InningsTotal, VenueRecord } from '../../api/types'
import { Attribution } from '../../components/Attribution'
import { type Column, DataTable } from '../../components/DataTable'
import { EmptyState, ErrorState, Loading } from '../../components/Feedback'
import { Select } from '../../components/Select'
import { SourceBadge } from '../../components/SourceBadge'
import { formatNumber } from '../../lib/format'
import { FORMAT_OPTIONS } from '../../lib/options'
import { TopPlayers } from './TopPlayers'
import { shortFormatLabel } from '../../lib/options'

function TotalLink({ total: t }: { total: InningsTotal | null }) {
  if (!t) return <span className="text-slate-400">–</span>
  return (
    <Link to={`/cricket/matches/${t.match_id}`} className="hover:underline" title={`v ${t.opponent.name}, ${t.date}`}>
      <strong className="tabular-nums">
        {t.total}
        {t.wickets < 10 ? `/${t.wickets}` : ''}
      </strong>{' '}
      <span className="text-xs text-slate-500">{t.team.name}</span>
    </Link>
  )
}

function pct(part: number, whole: number): string {
  return whole ? `${Math.round((part * 100) / whole)}%` : '–'
}

const cols: Column<VenueRecord>[] = [
  { key: 'f', header: 'Format', render: (r) => <span className="font-medium">{shortFormatLabel(r.match_type)}</span> },
  { key: 'm', header: 'Matches', align: 'right', render: (r) => r.matches },
  {
    key: 'avg',
    header: 'Avg 1st inns',
    align: 'right',
    hint: 'Average first-innings total, in matches that produced a winner',
    render: (r) => formatNumber(r.avg_first_innings, 0),
  },
  {
    key: 'bf',
    header: 'Won batting 1st',
    align: 'right',
    render: (r) => `${r.won_batting_first} (${pct(r.won_batting_first, r.results)})`,
  },
  {
    key: 'bs',
    header: 'Won batting 2nd',
    align: 'right',
    render: (r) => `${r.won_batting_second} (${pct(r.won_batting_second, r.results)})`,
  },
  { key: 'hi', header: 'Highest total', render: (r) => <TotalLink total={r.highest_total} /> },
  {
    key: 'lo',
    header: 'Lowest all out',
    hint: 'Lowest total with 10 wickets down',
    render: (r) => <TotalLink total={r.lowest_all_out} />,
  },
]

export function VenuePage() {
  const { venueId } = useParams()
  const id = Number(venueId)
  if (!Number.isInteger(id) || id < 1) {
    return <ErrorState error={new ApiError(404, `There is no venue with id "${venueId}".`)} />
  }
  return <VenueView key={id} id={id} />
}

function VenueView({ id }: { id: number }) {
  const [params, setParams] = useSearchParams()
  const format = params.get('format') ?? ''
  const venue = useVenue(id, format || undefined)

  if (venue.isPending) return <Loading label="Loading venue…" />
  if (venue.isError) return <ErrorState error={venue.error} onRetry={() => void venue.refetch()} />
  const v = venue.data

  return (
    <div className="space-y-6">
      <Link to="/cricket/venues" className="text-sm text-slate-600 hover:text-slate-900">
        ← All venues
      </Link>
      <div className="flex flex-wrap items-start justify-between gap-3">
        <div>
          <h1 className="text-2xl font-bold tracking-tight">{v.venue.name}</h1>
          {v.venue.city && <p className="text-sm text-slate-600">{v.venue.city}</p>}
        </div>
        <div className="flex items-end gap-3">
          <Select
            label="Format"
            showLabel
            value={format}
            options={FORMAT_OPTIONS}
            onChange={(val) => setParams(val ? { format: val } : {})}
          />
          <SourceBadge kind={v.source.kind} />
        </div>
      </div>

      {v.records.length === 0 ? (
        <EmptyState>No {format} matches at this venue in the imported data.</EmptyState>
      ) : (
        <>
          <section aria-labelledby="venue-record" className="space-y-2">
            <h2 id="venue-record" className="text-lg font-semibold">
              Scoring and results
            </h2>
            <div className="overflow-hidden rounded-lg border border-slate-200 bg-white">
              <DataTable caption="Scoring and results by format" columns={cols} rows={v.records} rowKey={(r) => r.match_type} />
            </div>
            <p className="text-xs text-slate-500">
              Win splits count only matches with a winner. Rain-affected matches are included as recorded.
            </p>
          </section>
          <section aria-labelledby="venue-players" className="space-y-2">
            <h2 id="venue-players" className="text-lg font-semibold">
              Top players at this ground
            </h2>
            <TopPlayers batters={v.top_batters} bowlers={v.top_bowlers} context={`at ${v.venue.name}`} />
          </section>
        </>
      )}

      <Attribution source={v.source} />
    </div>
  )
}
