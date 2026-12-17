import { type FormEvent, type ReactNode, useState } from 'react'
import { type ChaseQuery, type ProjectionQuery, useChase, useModelCard, useProjection } from '../../api/hooks'
import type { ModelCard } from '../../api/types'
import { type Column, DataTable } from '../../components/DataTable'
import { ErrorState, Loading } from '../../components/Feedback'
import { Select } from '../../components/Select'
import { formatDate } from '../../lib/format'
import { parseOvers } from '../../lib/overs'

const GENDERS = [
  { value: 'male', label: "Men's T20" },
  { value: 'female', label: "Women's T20" },
]

function NumberField({ label, value, onChange, max, hint }: { label: string; value: string; onChange: (v: string) => void; max: number; hint?: string }) {
  return (
    <label className="flex flex-col gap-1 text-xs font-medium text-slate-600">
      {label}
      <input
        type="number"
        inputMode="numeric"
        min={0}
        max={max}
        required
        value={value}
        onChange={(e) => onChange(e.target.value)}
        className="w-28 rounded-md border border-slate-300 px-3 py-2 text-sm font-normal text-slate-900 shadow-sm focus:border-emerald-500 focus:outline-none focus:ring-1 focus:ring-emerald-500"
      />
      {hint && <span className="font-normal text-slate-500">{hint}</span>}
    </label>
  )
}

function OversField({ value, onChange }: { value: string; onChange: (v: string) => void }) {
  return (
    <label className="flex flex-col gap-1 text-xs font-medium text-slate-600">
      Overs bowled
      <input
        type="text"
        inputMode="decimal"
        required
        value={value}
        placeholder="e.g. 12.3"
        onChange={(e) => onChange(e.target.value)}
        className="w-28 rounded-md border border-slate-300 px-3 py-2 text-sm font-normal text-slate-900 shadow-sm focus:border-emerald-500 focus:outline-none focus:ring-1 focus:ring-emerald-500"
      />
      <span className="font-normal text-slate-500">12.3 = 12 overs, 3 balls</span>
    </label>
  )
}

function Card({ title, children }: { title: string; children: ReactNode }) {
  return (
    <section aria-label={title} className="space-y-4 rounded-lg border border-slate-200 bg-white p-5">
      <h2 className="font-semibold">{title}</h2>
      {children}
    </section>
  )
}

function Submit() {
  return (
    <button type="submit" className="self-end rounded-md bg-emerald-600 px-4 py-2 text-sm font-medium text-white hover:bg-emerald-700">
      Estimate
    </button>
  )
}

function FormError({ message }: { message: string | null }) {
  return message ? (
    <p role="alert" className="text-sm text-red-700">
      {message}
    </p>
  ) : null
}

function ProjectionCalculator() {
  const [gender, setGender] = useState('male')
  const [overs, setOvers] = useState('10')
  const [runs, setRuns] = useState('85')
  const [wickets, setWickets] = useState('2')
  const [recentRuns, setRecentRuns] = useState('45')
  const [recentWickets, setRecentWickets] = useState('1')
  const [error, setError] = useState<string | null>(null)
  const [query, setQuery] = useState<ProjectionQuery>()
  const result = useProjection(query)
  const balls = parseOvers(overs)
  const needsRecent = balls !== null && balls > 30

  function submit(e: FormEvent) {
    e.preventDefault()
    if (balls === null || balls >= 120) return setError('Enter overs bowled between 0 and 19.5, like 12.3.')
    const q: ProjectionQuery = { gender, balls, runs: Number(runs), wickets: Number(wickets) }
    if (needsRecent) {
      if (Number(recentRuns) > q.runs || Number(recentWickets) > q.wickets) {
        return setError("The last 5 overs can't have more runs or wickets than the whole innings.")
      }
      q.recent_runs = Number(recentRuns)
      q.recent_wickets = Number(recentWickets)
    }
    setError(null)
    setQuery(q)
  }

  return (
    <Card title="Projected first-innings total">
      <form onSubmit={submit} className="flex flex-wrap items-start gap-3">
        <Select label="Competition" showLabel value={gender} options={GENDERS} onChange={setGender} />
        <OversField value={overs} onChange={setOvers} />
        <NumberField label="Runs" value={runs} onChange={setRuns} max={500} />
        <NumberField label="Wickets" value={wickets} onChange={setWickets} max={9} />
        {needsRecent && (
          <>
            <NumberField label="Runs, last 5 overs" value={recentRuns} onChange={setRecentRuns} max={500} />
            <NumberField label="Wickets, last 5 overs" value={recentWickets} onChange={setRecentWickets} max={9} />
          </>
        )}
        <Submit />
      </form>
      <FormError message={error} />
      {query && (result.isPending ? <Loading /> : result.isError ? <ErrorState error={result.error} /> : (
        <div aria-live="polite" className="rounded-md bg-slate-50 p-4">
          <p className="text-sm text-slate-600">Likely final total</p>
          <p className="text-3xl font-bold tabular-nums">{result.data.median}</p>
          <p className="text-sm text-slate-700">
            Likely range <strong className="tabular-nums">{result.data.low}–{result.data.high}</strong>
            {result.data.run_rate_projection !== null && (
              <span className="text-slate-500"> · at the current run rate: {result.data.run_rate_projection}</span>
            )}
          </p>
        </div>
      ))}
    </Card>
  )
}

function ChaseCalculator() {
  const [gender, setGender] = useState('male')
  const [target, setTarget] = useState('180')
  const [runs, setRuns] = useState('120')
  const [overs, setOvers] = useState('15')
  const [wickets, setWickets] = useState('4')
  const [error, setError] = useState<string | null>(null)
  const [query, setQuery] = useState<ChaseQuery>()
  const result = useChase(query)

  function submit(e: FormEvent) {
    e.preventDefault()
    const balls = parseOvers(overs)
    if (balls === null) return setError('Enter overs bowled between 0 and 20, like 15.2.')
    if (Number(target) < 1) return setError('The target must be at least 1.')
    setError(null)
    setQuery({ gender, target: Number(target), runs: Number(runs), balls, wickets: Number(wickets) })
  }

  return (
    <Card title="Chase: chance of winning">
      <form onSubmit={submit} className="flex flex-wrap items-start gap-3">
        <Select label="Competition" showLabel value={gender} options={GENDERS} onChange={setGender} />
        <NumberField label="Target" value={target} onChange={setTarget} max={500} hint="runs needed to win" />
        <NumberField label="Runs" value={runs} onChange={setRuns} max={500} />
        <OversField value={overs} onChange={setOvers} />
        <NumberField label="Wickets" value={wickets} onChange={setWickets} max={10} />
        <Submit />
      </form>
      <FormError message={error} />
      {query && (result.isPending ? <Loading /> : result.isError ? <ErrorState error={result.error} /> : (
        <div aria-live="polite" className="rounded-md bg-slate-50 p-4">
          <p className="text-sm text-slate-600">Chasing side's chance of winning</p>
          <p className="text-3xl font-bold tabular-nums">{Math.round(result.data.win_probability * 100)}%</p>
          <p className="text-sm text-slate-700">
            Needs {result.data.runs_needed} off {result.data.balls_left} balls
            {result.data.required_run_rate !== null && ` (${result.data.required_run_rate} an over)`}
          </p>
        </div>
      ))}
    </Card>
  )
}

type Phase = { phase: string; model_mae: number; baseline_mae: number }
type Bin = ModelCard['chase']['metrics']['calibration'][number]

function ModelCardSection({ card }: { card: ModelCard }) {
  const pm = card.projection.metrics
  const cm = card.chase.metrics
  const phases: Phase[] = Object.entries(pm.by_phase).map(([phase, v]) => ({ phase, ...v }))
  const better = (a: number, b: number) => (a < b ? 'font-semibold text-emerald-800' : '')
  const phaseCols: Column<Phase>[] = [
    { key: 'p', header: 'Point in innings', render: (r) => r.phase },
    { key: 'm', header: 'Model', align: 'right', render: (r) => <span className={better(r.model_mae, r.baseline_mae)}>{r.model_mae}</span> },
    { key: 'b', header: 'Run-rate rule', align: 'right', render: (r) => <span className={better(r.baseline_mae, r.model_mae)}>{r.baseline_mae}</span> },
  ]
  const binCols: Column<Bin>[] = [
    { key: 'r', header: 'Model said', render: (b) => `${Math.round(b.lower * 100)}–${Math.round(b.upper * 100)}%` },
    { key: 'p', header: 'Average said', align: 'right', render: (b) => `${Math.round(b.predicted * 100)}%` },
    { key: 'o', header: 'Actually won', align: 'right', render: (b) => <strong>{Math.round(b.observed * 100)}%</strong> },
    { key: 'n', header: 'Situations', align: 'right', render: (b) => b.count.toLocaleString() },
  ]
  return (
    <section aria-labelledby="model-card" className="space-y-4">
      <div>
        <h2 id="model-card" className="text-lg font-semibold">
          How accurate are these? <span className="text-sm font-normal text-slate-500">(model {card.version})</span>
        </h2>
        <p className="mt-1 text-sm text-slate-600">
          Trained on {card.eligible_matches.toLocaleString()} real 20-over T20 matches (Cricsheet). Accuracy is measured on the{' '}
          {pm.test.matches.toLocaleString()} most recent matches ({formatDate(pm.test.first)} – {formatDate(pm.test.last)}), which
          the models had not seen; each is compared with a simple rule. The models were then retrained on all matches.
        </p>
      </div>
      <div className="grid gap-4 lg:grid-cols-2">
        <div className="space-y-2 rounded-lg border border-slate-200 bg-white p-4">
          <h3 className="font-semibold">Projected total</h3>
          <p className="text-sm text-slate-700">
            Average error <strong>{pm.mae_runs} runs</strong> (run-rate rule: {pm.baseline_mae_runs}). The likely range contained the
            real total <strong>{Math.round(pm.range_coverage * 100)}%</strong> of the time (average width {Math.round(pm.range_avg_width_runs)} runs).
          </p>
          <DataTable caption="Average error in runs by point in the innings" columns={phaseCols} rows={phases} rowKey={(r) => r.phase} />
          <p className="text-xs text-slate-500">Lower is better; the better figure is highlighted. Late in an innings the simple rule is about as good.</p>
        </div>
        <div className="space-y-2 rounded-lg border border-slate-200 bg-white p-4">
          <h3 className="font-semibold">Chase win probability</h3>
          <p className="text-sm text-slate-700">
            Picked the winner <strong>{Math.round(cm.accuracy * 100)}%</strong> of the time. Log loss {cm.log_loss} (simple logistic model:{' '}
            {cm.baseline_log_loss}; lower is better). Chasing sides won {Math.round(cm.chasing_win_rate * 100)}% of these matches.
          </p>
          <DataTable caption="Calibration: predicted chance against how often the chasing side actually won" columns={binCols} rows={cm.calibration} rowKey={(b) => String(b.lower)} />
          <p className="text-xs text-slate-500">Well calibrated means the last two columns are close.</p>
        </div>
      </div>
      <div className="rounded-lg border border-amber-200 bg-amber-50 p-4">
        <h3 className="text-sm font-semibold text-amber-900">Limitations</h3>
        <ul className="mt-1 list-disc space-y-1 pl-5 text-sm text-amber-900">
          {card.limitations.map((l) => (
            <li key={l}>{l}</li>
          ))}
        </ul>
      </div>
    </section>
  )
}

export function PredictionsPage() {
  const card = useModelCard()
  return (
    <div className="space-y-6">
      <div>
        <h1 className="text-2xl font-bold tracking-tight">
          T20 predictions <span className="ml-1 align-middle rounded bg-amber-100 px-1.5 py-0.5 text-xs font-medium text-amber-900">Statistical estimate</span>
        </h1>
        <p className="mt-1 text-sm text-slate-600">
          Estimates from the match situation alone: they don't know who is playing, the pitch or the weather.
        </p>
      </div>
      {card.isPending ? (
        <Loading />
      ) : card.isError ? (
        <ErrorState error={card.error} />
      ) : (
        <>
          <div className="grid gap-4 xl:grid-cols-2">
            <ProjectionCalculator />
            <ChaseCalculator />
          </div>
          <ModelCardSection card={card.data} />
        </>
      )}
    </div>
  )
}
