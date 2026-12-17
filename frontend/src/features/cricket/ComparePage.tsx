import { Link, useSearchParams } from 'react-router'
import { usePlayer } from '../../api/hooks'
import type { BattingCareer, BowlingCareer, FieldingCareer, PlayerProfile } from '../../api/types'
import { ErrorState, Loading } from '../../components/Feedback'
import { Select } from '../../components/Select'
import { formatNumber } from '../../lib/format'
import { FORMAT_OPTIONS, formatLabel, sortFormats } from '../../lib/options'
import { PlayerSearch } from './PlayerSearch'

type Better = 'high' | 'low' | null

interface Metric<T> {
  label: string
  hint?: string
  value: (row: T | undefined) => number | null
  display?: (row: T | undefined) => string
  better: Better
}

const num = (n: number | null | undefined, digits = 0) =>
  n === null || n === undefined ? '–' : digits ? formatNumber(n, digits) : n.toLocaleString()

const BATTING: Metric<BattingCareer>[] = [
  { label: 'Matches', value: (r) => r?.matches ?? null, better: null },
  { label: 'Innings', value: (r) => r?.innings ?? null, better: null },
  { label: 'Runs', value: (r) => r?.runs ?? null, better: 'high' },
  { label: 'Highest score', value: (r) => (r?.highest_score ? parseInt(r.highest_score, 10) : null), display: (r) => r?.highest_score ?? '–', better: 'high' },
  { label: 'Average', hint: 'Runs per dismissal', value: (r) => r?.average ?? null, display: (r) => num(r?.average, 2), better: 'high' },
  { label: 'Strike rate', hint: 'Runs per 100 balls', value: (r) => r?.strike_rate ?? null, display: (r) => num(r?.strike_rate, 2), better: 'high' },
  { label: '100s', value: (r) => r?.hundreds ?? null, better: 'high' },
  { label: '50s', value: (r) => r?.fifties ?? null, better: 'high' },
  { label: 'Fours', value: (r) => r?.fours ?? null, better: 'high' },
  { label: 'Sixes', value: (r) => r?.sixes ?? null, better: 'high' },
  { label: 'Ducks', value: (r) => r?.ducks ?? null, better: 'low' },
]

const BOWLING: Metric<BowlingCareer>[] = [
  { label: 'Innings', value: (r) => r?.innings ?? null, better: null },
  { label: 'Wickets', value: (r) => r?.wickets ?? null, better: 'high' },
  { label: 'Best bowling', value: () => null, display: (r) => r?.best ?? '–', better: null },
  { label: 'Average', hint: 'Runs per wicket', value: (r) => r?.average ?? null, display: (r) => num(r?.average, 2), better: 'low' },
  { label: 'Economy', hint: 'Runs per over', value: (r) => r?.economy ?? null, display: (r) => num(r?.economy, 2), better: 'low' },
  { label: 'Strike rate', hint: 'Balls per wicket', value: (r) => r?.strike_rate ?? null, display: (r) => num(r?.strike_rate, 1), better: 'low' },
  { label: '5-wicket hauls', value: (r) => r?.five_wickets ?? null, better: 'high' },
  { label: 'Maidens', value: (r) => r?.maidens ?? null, better: 'high' },
]

const FIELDING: Metric<FieldingCareer>[] = [
  { label: 'Catches', value: (r) => r?.catches ?? null, better: 'high' },
  { label: 'Stumpings', value: (r) => r?.stumpings ?? null, better: 'high' },
  { label: 'Run-outs', hint: 'Every fielder involved is credited', value: (r) => r?.run_outs ?? null, better: 'high' },
]

function winner(a: number | null, b: number | null, better: Better): 'a' | 'b' | null {
  if (better === null || a === null || b === null || a === b) return null
  return (better === 'high') === a > b ? 'a' : 'b'
}

function parseId(v: string | null): number | undefined {
  const n = Number(v)
  return Number.isInteger(n) && n > 0 ? n : undefined
}

export function ComparePage() {
  const [params, setParams] = useSearchParams()
  const a = parseId(params.get('a'))
  const b = parseId(params.get('b'))
  const format = params.get('format') ?? ''
  const filters = { match_type: format || undefined }
  const pa = usePlayer(a, filters)
  const pb = usePlayer(b, filters)

  function set(key: string, value: string) {
    const next = new URLSearchParams(params)
    if (value) next.set(key, value)
    else next.delete(key)
    setParams(next)
  }

  return (
    <div className="space-y-6">
      <div>
        <h1 className="text-2xl font-bold tracking-tight">Compare players</h1>
        <p className="mt-1 text-sm text-slate-600">
          Pick two players. The better figure in each row is highlighted; pick a format for a fair
          comparison (a Test average and a T20 average measure different things).
        </p>
      </div>

      <div className="grid gap-4 sm:grid-cols-[1fr_1fr_auto]">
        <PlayerSlot label="First player" player={pa.data} onPick={(id) => set('a', String(id))} onClear={() => set('a', '')} />
        <PlayerSlot label="Second player" player={pb.data} onPick={(id) => set('b', String(id))} onClear={() => set('b', '')} />
        <Select label="Format" showLabel value={format} options={FORMAT_OPTIONS} onChange={(v) => set('format', v)} />
      </div>

      {[pa, pb].some((q) => q.isError) ? (
        <ErrorState error={pa.error ?? pb.error} />
      ) : !a || !b ? (
        <p className="text-sm text-slate-500">Choose two players to see them side by side.</p>
      ) : !pa.data || !pb.data ? (
        <Loading label="Loading players…" />
      ) : (
        <Comparison a={pa.data} b={pb.data} format={format} />
      )}
    </div>
  )
}

function PlayerSlot({
  label,
  player,
  onPick,
  onClear,
}: {
  label: string
  player: PlayerProfile | undefined
  onPick: (id: number) => void
  onClear: () => void
}) {
  return (
    <div className="flex flex-col gap-1">
      <span className="text-xs font-medium text-slate-600">{label}</span>
      {player ? (
        <div className="flex items-center justify-between rounded-md border border-slate-300 bg-white px-3 py-2 text-sm">
          <Link to={`/cricket/players/${player.id}`} className="font-medium text-emerald-700 hover:underline">
            {player.name}
          </Link>
          <button type="button" onClick={onClear} className="text-xs text-slate-500 hover:text-slate-900" aria-label={`Remove ${player.name}`}>
            Change
          </button>
        </div>
      ) : (
        <PlayerSearch label={label} onSelect={(p) => onPick(p.id)} />
      )}
    </div>
  )
}

function formatsOf(p: PlayerProfile): string[] {
  return [...p.batting, ...p.bowling, ...p.fielding].map((r) => r.match_type)
}

/** One block per format both players can be compared in: rates from different formats are
 * never mixed (a Test average and a T20 average measure different things). */
function Comparison({ a, b, format }: { a: PlayerProfile; b: PlayerProfile; format: string }) {
  const formats = format ? [format] : sortFormats([...new Set([...formatsOf(a), ...formatsOf(b)])])
  if (formats.length === 0) return <p className="text-sm text-slate-500">No recorded figures to compare.</p>
  const pick = <T extends { match_type: string }>(rows: T[], f: string) => rows.find((r) => r.match_type === f)
  return (
    <div className="space-y-8">
      {formats.map((f) => (
        <section key={f} aria-labelledby={`cmp-${f}`} className="space-y-3">
          <h2 id={`cmp-${f}`} className="text-lg font-semibold">
            {formatLabel(f)}
          </h2>
          <div className="grid gap-4 lg:grid-cols-2">
            <ComparisonTable title="Batting" metrics={BATTING} a={a} b={b} rowA={pick(a.batting, f)} rowB={pick(b.batting, f)} />
            <div className="space-y-4">
              <ComparisonTable title="Bowling" metrics={BOWLING} a={a} b={b} rowA={pick(a.bowling, f)} rowB={pick(b.bowling, f)} />
              <ComparisonTable title="Fielding" metrics={FIELDING} a={a} b={b} rowA={pick(a.fielding, f)} rowB={pick(b.fielding, f)} />
            </div>
          </div>
        </section>
      ))}
    </div>
  )
}

function ComparisonTable<T extends { match_type: string }>({
  title,
  metrics,
  a,
  b,
  rowA,
  rowB,
}: {
  title: string
  metrics: Metric<T>[]
  a: PlayerProfile
  b: PlayerProfile
  rowA: T | undefined
  rowB: T | undefined
}) {
  if (!rowA && !rowB) return null
  return (
    <section className="overflow-hidden rounded-lg border border-slate-200 bg-white" aria-label={`${title} comparison, ${formatLabel((rowA ?? rowB)!.match_type)}`}>
      <table className="w-full text-sm">
        <caption className="border-b border-slate-200 bg-slate-50 px-4 py-2 text-left font-semibold">
          {title}
        </caption>
        <thead>
          <tr className="text-xs uppercase tracking-wide text-slate-500">
            <th scope="col" className="px-4 py-2 text-left font-medium">Statistic</th>
            <th scope="col" className="px-4 py-2 text-right font-medium">{a.name}</th>
            <th scope="col" className="px-4 py-2 text-right font-medium">{b.name}</th>
          </tr>
        </thead>
        <tbody>
          {metrics.map((m) => {
            const va = m.value(rowA)
            const vb = m.value(rowB)
            const w = winner(va, vb, m.better)
            const cell = (row: T | undefined, v: number | null, isWinner: boolean) => (
              <td className={`px-4 py-2 text-right tabular-nums ${isWinner ? 'font-semibold text-emerald-800' : ''}`}>
                {isWinner && <span className="sr-only">Better: </span>}
                {m.display ? m.display(row) : num(v)}
                {isWinner && <span aria-hidden className="ml-1">▲</span>}
              </td>
            )
            return (
              <tr key={m.label} className="border-t border-slate-100">
                <th scope="row" title={m.hint} className="px-4 py-2 text-left font-normal text-slate-700">
                  {m.label}
                </th>
                {cell(rowA, va, w === 'a')}
                {cell(rowB, vb, w === 'b')}
              </tr>
            )
          })}
        </tbody>
      </table>
    </section>
  )
}
