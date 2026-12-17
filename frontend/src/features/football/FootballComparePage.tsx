import { Link, useSearchParams } from 'react-router'
import { useFootballCompetitions, useFootballPlayer } from '../../api/footballHooks'
import type { FootballPlayerProfile, PlayerTotals } from '../../api/types'
import { ErrorState, Loading } from '../../components/Feedback'
import { Select } from '../../components/Select'
import { FootballPlayerSearch } from './FootballPlayerSearch'
import { intParam, seasonOptions } from './seasonOptions'

type Better = 'high' | 'low' | null

interface Metric {
  label: string
  hint?: string
  value: (t: PlayerTotals) => number | null
  digits?: number
  better: Better
}

const METRICS: { title: string; rows: Metric[] }[] = [
  {
    title: 'Playing time',
    rows: [
      { label: 'Appearances', value: (t) => t.appearances, better: null },
      { label: 'Minutes', value: (t) => t.minutes, better: null },
    ],
  },
  {
    title: 'Attacking',
    rows: [
      { label: 'Goals', value: (t) => t.goals, better: 'high' },
      { label: 'Goals per 90', value: (t) => t.per90?.goals ?? null, digits: 2, better: 'high' },
      { label: 'Assists', value: (t) => t.assists, better: 'high' },
      { label: 'xG', hint: 'Expected goals (StatsBomb)', value: (t) => t.xg, digits: 2, better: 'high' },
      { label: 'xG per 90', value: (t) => t.per90?.xg ?? null, digits: 2, better: 'high' },
      { label: 'npxG per 90', hint: 'Without penalties', value: (t) => t.per90?.npxg ?? null, digits: 2, better: 'high' },
      { label: 'Shots per 90', value: (t) => t.per90?.shots ?? null, digits: 2, better: 'high' },
      { label: 'Shots on target %', value: (t) => (t.shots ? Math.round((t.shots_on_target * 1000) / t.shots) / 10 : null), digits: 1, better: 'high' },
    ],
  },
  {
    title: 'Passing and dribbling',
    rows: [
      { label: 'Key passes per 90', hint: 'Passes leading to a shot', value: (t) => t.per90?.key_passes ?? null, digits: 2, better: 'high' },
      { label: 'Pass accuracy %', value: (t) => t.pass_accuracy, digits: 1, better: 'high' },
      { label: 'Dribbles completed', value: (t) => t.dribbles_completed, better: 'high' },
    ],
  },
  {
    title: 'Defending and discipline',
    rows: [
      { label: 'Tackles won per 90', value: (t) => t.per90?.tackles_won ?? null, digits: 2, better: 'high' },
      { label: 'Interceptions per 90', value: (t) => t.per90?.interceptions ?? null, digits: 2, better: 'high' },
      { label: 'Yellow cards', value: (t) => t.yellow_cards, better: 'low' },
      { label: 'Red cards', value: (t) => t.red_cards, better: 'low' },
    ],
  },
]

function winner(a: number | null, b: number | null, better: Better): 'a' | 'b' | null {
  if (better === null || a === null || b === null || a === b) return null
  return (better === 'high') === a > b ? 'a' : 'b'
}

export function FootballComparePage() {
  const [params, setParams] = useSearchParams()
  const a = intParam(params.get('a'))
  const b = intParam(params.get('b'))
  const seasonId = intParam(params.get('season'))
  const filters = { season_id: seasonId }
  const pa = useFootballPlayer(a, filters)
  const pb = useFootballPlayer(b, filters)
  const competitions = useFootballCompetitions()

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
          Pick two players. The better figure in each row is highlighted. Per-90 rates are fairer
          than totals when playing time differs.
        </p>
      </div>
      <div className="grid gap-4 sm:grid-cols-[1fr_1fr_auto]">
        <Slot label="First player" player={pa.data} onPick={(id) => set('a', String(id))} onClear={() => set('a', '')} />
        <Slot label="Second player" player={pb.data} onPick={(id) => set('b', String(id))} onClear={() => set('b', '')} />
        <Select
          label="Competition"
          showLabel
          value={seasonId ? String(seasonId) : ''}
          options={seasonOptions(competitions.data, 'All competitions')}
          onChange={(v) => set('season', v)}
        />
      </div>
      {pa.isError || pb.isError ? (
        <ErrorState error={pa.error ?? pb.error} />
      ) : !a || !b ? (
        <p className="text-sm text-slate-500">Choose two players to see them side by side.</p>
      ) : !pa.data || !pb.data ? (
        <Loading label="Loading players…" />
      ) : (
        <div className="grid gap-4 lg:grid-cols-2">
          {METRICS.map((group) => (
            <Table key={group.title} title={group.title} metrics={group.rows} a={pa.data} b={pb.data} />
          ))}
        </div>
      )}
    </div>
  )
}

function Slot({
  label,
  player,
  onPick,
  onClear,
}: {
  label: string
  player: FootballPlayerProfile | undefined
  onPick: (id: number) => void
  onClear: () => void
}) {
  return (
    <div className="flex flex-col gap-1">
      <span className="text-xs font-medium text-slate-600">{label}</span>
      {player ? (
        <div className="flex items-center justify-between rounded-md border border-slate-300 bg-white px-3 py-2 text-sm">
          <Link to={`/football/players/${player.id}`} className="font-medium text-emerald-700 hover:underline">
            {player.name}
          </Link>
          <button type="button" onClick={onClear} className="text-xs text-slate-500 hover:text-slate-900" aria-label={`Remove ${player.name}`}>
            Change
          </button>
        </div>
      ) : (
        <FootballPlayerSearch label={label} onSelect={(p) => onPick(p.id)} />
      )}
    </div>
  )
}

function Table({ title, metrics, a, b }: { title: string; metrics: Metric[]; a: FootballPlayerProfile; b: FootballPlayerProfile }) {
  const show = (v: number | null, digits = 0) => (v === null ? '–' : digits ? v.toFixed(digits) : v.toLocaleString())
  return (
    <section className="overflow-hidden rounded-lg border border-slate-200 bg-white" aria-label={`${title} comparison`}>
      <table className="w-full text-sm">
        <caption className="border-b border-slate-200 bg-slate-50 px-4 py-2 text-left font-semibold">{title}</caption>
        <thead>
          <tr className="text-xs uppercase tracking-wide text-slate-500">
            <th scope="col" className="px-4 py-2 text-left font-medium">Statistic</th>
            <th scope="col" className="px-4 py-2 text-right font-medium">{a.name}</th>
            <th scope="col" className="px-4 py-2 text-right font-medium">{b.name}</th>
          </tr>
        </thead>
        <tbody>
          {metrics.map((m) => {
            const va = m.value(a.totals)
            const vb = m.value(b.totals)
            const w = winner(va, vb, m.better)
            const cell = (v: number | null, isWinner: boolean) => (
              <td className={`px-4 py-2 text-right tabular-nums ${isWinner ? 'font-semibold text-emerald-800' : ''}`}>
                {isWinner && <span className="sr-only">Better: </span>}
                {show(v, m.digits)}
                {isWinner && <span aria-hidden className="ml-1">▲</span>}
              </td>
            )
            return (
              <tr key={m.label} className="border-t border-slate-100">
                <th scope="row" title={m.hint} className="px-4 py-2 text-left font-normal text-slate-700">
                  {m.label}
                </th>
                {cell(va, w === 'a')}
                {cell(vb, w === 'b')}
              </tr>
            )
          })}
        </tbody>
      </table>
    </section>
  )
}
