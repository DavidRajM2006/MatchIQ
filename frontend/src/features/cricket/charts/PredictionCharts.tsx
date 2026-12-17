import {
  Area,
  CartesianGrid,
  ComposedChart,
  Line,
  LineChart,
  ReferenceLine,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from 'recharts'
import type { ChasePoint, ProjectionPoint } from '../../../api/types'
import { ChartPanel } from '../../../components/charts/ChartPanel'
import { AXIS, TEXT_PRIMARY, seriesColor } from '../../../components/charts/theme'
import { type Column, DataTable } from '../../../components/DataTable'
import { formatOvers } from '../../../lib/overs'

const overTicks = [0, 5, 10, 15, 20]
const xAxis = (
  <XAxis
    dataKey="x"
    type="number"
    domain={[0, 20]}
    ticks={overTicks}
    tick={AXIS.tick}
    stroke={AXIS.line}
    tickLine={false}
    label={{ value: 'Overs', position: 'insideBottomRight', offset: -2, fill: AXIS.tick.fill, fontSize: 12 }}
  />
)

const score = (p: { runs: number; wickets: number }) => `${p.runs}/${p.wickets}`

/** Chasing side's chance of winning after each over. One series, so no legend. */
export function WinProbabilityChart({ points, team }: { points: ChasePoint[]; team: string }) {
  const color = seriesColor(1) // the chasing side batted second: innings-2 colour, as in the worm
  const data = points.map((p) => ({ ...p, x: p.balls / 6, pct: Math.round(p.win_probability * 100) }))
  const last = data.at(-1)
  const columns: Column<(typeof data)[number]>[] = [
    { key: 'o', header: 'Overs', render: (r) => formatOvers(r.balls) },
    { key: 's', header: 'Score', align: 'right', render: (r) => score(r) },
    { key: 'p', header: `${team} win chance`, align: 'right', render: (r) => <strong>{r.pct}%</strong> },
  ]
  return (
    <ChartPanel
      title={`Win probability: ${team} (chasing)`}
      description="The model's estimate after each over, from runs needed, balls and wickets left only."
      table={<DataTable caption="Win probability after each over" columns={columns} rows={data} rowKey={(r) => String(r.balls)} />}
    >
      <div className="h-64">
        <ResponsiveContainer width="100%" height="100%">
          <LineChart data={data} margin={{ top: 8, right: 56, bottom: 12, left: 0 }}>
            <CartesianGrid stroke={AXIS.grid} vertical={false} />
            {xAxis}
            <YAxis
              domain={[0, 100]}
              ticks={[0, 25, 50, 75, 100]}
              tickFormatter={(v: number) => `${v}%`}
              tick={AXIS.tick}
              stroke={AXIS.line}
              tickLine={false}
              axisLine={false}
              width={44}
            />
            <ReferenceLine y={50} stroke={AXIS.line} strokeDasharray="4 4" />
            <Tooltip
              cursor={{ stroke: AXIS.line, strokeWidth: 1 }}
              labelFormatter={(_, payload) => {
                const p = payload?.[0]?.payload as (typeof data)[number] | undefined
                return p ? `After ${formatOvers(p.balls)} overs (${score(p)})` : ''
              }}
              formatter={(v) => [`${String(v)}%`, `${team} win chance`]}
            />
            <Line
              dataKey="pct"
              name={`${team} win chance`}
              stroke={color}
              strokeWidth={2}
              dot={false}
              activeDot={{ r: 5, stroke: '#fff', strokeWidth: 2 }}
              isAnimationActive={false}
            />
          </LineChart>
        </ResponsiveContainer>
      </div>
      {last && (
        <p className="mt-1 text-xs text-slate-600">
          Final: <span style={{ color: TEXT_PRIMARY }} className="font-medium">{last.pct}%</span> ({score(last)})
        </p>
      )}
    </ChartPanel>
  )
}

/** Projected final total after each over of the first innings, with the likely range. */
export function ProjectionChart({ points, team, finalTotal }: { points: ProjectionPoint[]; team: string; finalTotal: number }) {
  const color = seriesColor(0) // first innings: innings-1 colour
  const data = points.map((p) => ({ ...p, x: p.balls / 6, range: [p.low, p.high] as [number, number] }))
  const columns: Column<(typeof data)[number]>[] = [
    { key: 'o', header: 'Overs', render: (r) => formatOvers(r.balls) },
    { key: 's', header: 'Score', align: 'right', render: (r) => score(r) },
    { key: 'm', header: 'Projected total', align: 'right', render: (r) => <strong>{r.median}</strong> },
    { key: 'r', header: 'Likely range', align: 'right', render: (r) => `${r.low}–${r.high}` },
  ]
  return (
    <ChartPanel
      title={`Projected total: ${team}`}
      description={`Middle estimate and likely range of the final total after each over. ${team} finished on ${finalTotal}.`}
      legend={[
        { label: 'Middle estimate', color },
        { label: 'Likely range', color: `${color}55` },
      ]}
      table={<DataTable caption="Projected first-innings total after each over" columns={columns} rows={data} rowKey={(r) => String(r.balls)} />}
    >
      <div className="h-64">
        <ResponsiveContainer width="100%" height="100%">
          <ComposedChart data={data} margin={{ top: 8, right: 56, bottom: 12, left: 0 }}>
            <CartesianGrid stroke={AXIS.grid} vertical={false} />
            {xAxis}
            <YAxis tick={AXIS.tick} stroke={AXIS.line} tickLine={false} axisLine={false} width={44} domain={['auto', 'auto']} />
            <ReferenceLine
              y={finalTotal}
              stroke={TEXT_PRIMARY}
              strokeDasharray="4 4"
              label={{ value: `Final ${finalTotal}`, position: 'right', fill: TEXT_PRIMARY, fontSize: 12 }}
            />
            <Tooltip
              cursor={{ stroke: AXIS.line, strokeWidth: 1 }}
              labelFormatter={(_, payload) => {
                const p = payload?.[0]?.payload as (typeof data)[number] | undefined
                return p ? `After ${formatOvers(p.balls)} overs (${score(p)})` : ''
              }}
              formatter={(v, name) => [Array.isArray(v) ? `${v[0]}–${v[1]}` : String(v), name]}
            />
            <Area dataKey="range" name="Likely range" stroke="none" fill={color} fillOpacity={0.18} isAnimationActive={false} />
            <Line
              dataKey="median"
              name="Middle estimate"
              stroke={color}
              strokeWidth={2}
              dot={false}
              activeDot={{ r: 5, stroke: '#fff', strokeWidth: 2 }}
              isAnimationActive={false}
            />
          </ComposedChart>
        </ResponsiveContainer>
      </div>
    </ChartPanel>
  )
}
