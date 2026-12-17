import { Link, useSearchParams } from 'react-router'
import { useBattingLeaders, useBowlingLeaders, useSeasons } from '../../api/hooks'
import type { BattingLeader, BowlingLeader } from '../../api/types'
import { type Column, DataTable } from '../../components/DataTable'
import { EmptyState, ErrorState, Loading } from '../../components/Feedback'
import { Select } from '../../components/Select'
import { FORMAT_OPTIONS, GENDER_OPTIONS } from '../../lib/options'
import { formatNumber } from '../../lib/format'

const BAT_SORTS = [
  { value: 'runs', label: 'Most runs' },
  { value: 'average', label: 'Best average' },
  { value: 'strike_rate', label: 'Best strike rate' },
  { value: 'sixes', label: 'Most sixes' },
  { value: 'hundreds', label: 'Most hundreds' },
]
const BOWL_SORTS = [
  { value: 'wickets', label: 'Most wickets' },
  { value: 'average', label: 'Best average' },
  { value: 'economy', label: 'Best economy' },
  { value: 'strike_rate', label: 'Best strike rate' },
  { value: 'five_wickets', label: 'Most 5-wicket hauls' },
]
const MIN_INNINGS = ['1', '5', '10', '20', '50'].map((n) => ({
  value: n,
  label: n === '1' ? 'No minimum' : `Min ${n} innings`,
}))

function playerCell(p: { id: number; name: string }) {
  return (
    <Link to={`/cricket/players/${p.id}`} className="font-medium text-emerald-700 hover:underline">
      {p.name}
    </Link>
  )
}

const battingCols: Column<BattingLeader>[] = [
  { key: 'rank', header: '#', render: (r) => r.rank },
  { key: 'p', header: 'Player', render: (r) => playerCell(r.player) },
  { key: 'i', header: 'Inns', align: 'right', render: (r) => r.innings },
  { key: 'r', header: 'Runs', align: 'right', render: (r) => <strong>{r.runs.toLocaleString()}</strong> },
  { key: 'hs', header: 'HS', align: 'right', hint: 'Highest score', render: (r) => r.highest },
  { key: 'a', header: 'Ave', align: 'right', hint: 'Runs per dismissal', render: (r) => formatNumber(r.average) },
  { key: 'sr', header: 'SR', align: 'right', hint: 'Runs per 100 balls', render: (r) => formatNumber(r.strike_rate) },
  { key: '100', header: '100', align: 'right', render: (r) => r.hundreds },
  { key: '50', header: '50', align: 'right', render: (r) => r.fifties },
  { key: '4', header: '4s', align: 'right', render: (r) => r.fours },
  { key: '6', header: '6s', align: 'right', render: (r) => r.sixes },
]

const bowlingCols: Column<BowlingLeader>[] = [
  { key: 'rank', header: '#', render: (r) => r.rank },
  { key: 'p', header: 'Player', render: (r) => playerCell(r.player) },
  { key: 'i', header: 'Inns', align: 'right', render: (r) => r.innings },
  { key: 'o', header: 'Overs', align: 'right', render: (r) => r.overs ?? `${r.balls} balls` },
  { key: 'w', header: 'Wkts', align: 'right', render: (r) => <strong>{r.wickets}</strong> },
  { key: 'r', header: 'Runs', align: 'right', render: (r) => r.runs.toLocaleString() },
  { key: 'a', header: 'Ave', align: 'right', hint: 'Runs per wicket', render: (r) => formatNumber(r.average) },
  { key: 'e', header: 'Econ', align: 'right', hint: 'Runs per over', render: (r) => formatNumber(r.economy) },
  { key: 'sr', header: 'SR', align: 'right', hint: 'Balls per wicket', render: (r) => formatNumber(r.strike_rate, 1) },
  { key: '5', header: '5w', align: 'right', render: (r) => r.five_wickets },
]

export function LeadersPage() {
  const [params, setParams] = useSearchParams()
  const kind = params.get('kind') === 'bowling' ? 'bowling' : 'batting'
  const sorts = kind === 'batting' ? BAT_SORTS : BOWL_SORTS
  const sort = sorts.some((s) => s.value === params.get('sort')) ? params.get('sort')! : sorts[0].value
  const minInnings = MIN_INNINGS.some((m) => m.value === params.get('min'))
    ? params.get('min')!
    : sort === 'average' || sort === 'strike_rate' || sort === 'economy'
      ? '10' // rate stats need a qualification, or one lucky innings tops the list
      : '1'
  const format = params.get('format') ?? ''
  const gender = params.get('gender') ?? ''
  const season = params.get('season') ?? ''

  const query = {
    sort,
    min_innings: Number(minInnings),
    limit: 25,
    match_type: format || undefined,
    gender: gender || undefined,
    season: season || undefined,
  }
  const batting = useBattingLeaders(query, kind === 'batting')
  const bowling = useBowlingLeaders(query, kind === 'bowling')
  const seasons = useSeasons(format || undefined, gender || undefined)
  const active = kind === 'batting' ? batting : bowling

  function update(changes: Record<string, string>) {
    const next = new URLSearchParams(params)
    for (const [k, v] of Object.entries(changes)) {
      if (v) next.set(k, v)
      else next.delete(k)
    }
    setParams(next)
  }

  const tab = (k: 'batting' | 'bowling', label: string) => (
    <button
      type="button"
      role="tab"
      aria-selected={kind === k}
      onClick={() => update({ kind: k === 'batting' ? '' : k, sort: '', min: '' })}
      className={`rounded-md px-4 py-2 text-sm font-medium ${
        kind === k ? 'bg-emerald-600 text-white' : 'bg-white text-slate-700 ring-1 ring-slate-300 hover:bg-slate-50'
      }`}
    >
      {label}
    </button>
  )

  return (
    <div className="space-y-6">
      <div>
        <h1 className="text-2xl font-bold tracking-tight">Leaderboards</h1>
        <p className="mt-1 text-sm text-slate-600">
          Calculated from every imported ball. Super overs are excluded.
        </p>
      </div>

      <div role="tablist" aria-label="Discipline" className="flex gap-2">
        {tab('batting', 'Batting')}
        {tab('bowling', 'Bowling')}
      </div>

      <div className="flex flex-wrap gap-3">
        <Select label="Rank by" value={sort} options={sorts} onChange={(v) => update({ sort: v })} />
        <Select label="Qualification" value={minInnings} options={MIN_INNINGS} onChange={(v) => update({ min: v })} />
        <Select label="Format" value={format} options={FORMAT_OPTIONS} onChange={(v) => update({ format: v, season: '' })} />
        <Select label="Competition" value={gender} options={GENDER_OPTIONS} onChange={(v) => update({ gender: v, season: '' })} />
        <Select
          label="Season"
          value={season}
          options={[{ value: '', label: 'All seasons' }, ...(seasons.data ?? []).map((s) => ({ value: s, label: s }))]}
          onChange={(v) => update({ season: v })}
        />
      </div>

      {active.isPending ? (
        <Loading label="Calculating…" />
      ) : active.isError ? (
        <ErrorState error={active.error} onRetry={() => void active.refetch()} />
      ) : active.data.length === 0 ? (
        <EmptyState>No players qualify for these filters.</EmptyState>
      ) : (
        <div className={`rounded-lg border border-slate-200 bg-white ${active.isPlaceholderData ? 'opacity-60' : ''}`}>
          {kind === 'batting' ? (
            <DataTable caption="Batting leaders" columns={battingCols} rows={batting.data ?? []} rowKey={(r) => String(r.player.id)} />
          ) : (
            <DataTable caption="Bowling leaders" columns={bowlingCols} rows={bowling.data ?? []} rowKey={(r) => String(r.player.id)} />
          )}
        </div>
      )}
    </div>
  )
}
