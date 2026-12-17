import {
  CartesianGrid,
  Line,
  LineChart,
  ReferenceLine,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from 'recharts'
import type { ShotEntry, TeamRef } from '../../../api/types'
import { ChartPanel } from '../../../components/charts/ChartPanel'
import { AXIS, SURFACE, seriesColor } from '../../../components/charts/theme'
import { type Column, DataTable } from '../../../components/DataTable'
import { displayMinute, plotMinute } from '../../../lib/football'

interface Row {
  t: number
  label: string
  home: number
  away: number
  goal?: 'home' | 'away'
  event?: string
}

/** Cumulative xG over the match, one step per shot; goals marked with dots. */
export function XgTimeline({ shots, home, away }: { shots: ShotEntry[]; home: TeamRef; away: TeamRef }) {
  const rows: Row[] = [{ t: 0, label: "1'", home: 0, away: 0 }]
  let h = 0
  let a = 0
  for (const s of shots) {
    const side = s.team.id === home.id ? 'home' : 'away'
    if (side === 'home') h += s.xg
    else a += s.xg
    rows.push({
      t: plotMinute(s.period, s.minute, s.second),
      label: displayMinute(s.period, s.minute),
      home: Math.round(h * 100) / 100,
      away: Math.round(a * 100) / 100,
      goal: s.is_goal ? side : undefined,
      event: `${s.player?.name ?? s.team.name}: ${s.is_goal ? 'GOAL' : s.outcome} (xG ${s.xg.toFixed(2)})`,
    })
  }
  const last = rows[rows.length - 1]
  const end = Math.max(90, Math.ceil(last.t))
  rows.push({ t: end, label: 'End', home: last.home, away: last.away })

  const goalDot =
    (side: 'home' | 'away', color: string) =>
    (props: { cx?: number; cy?: number; payload?: Row; index?: number }) =>
      props.payload?.goal === side && props.cx !== undefined && props.cy !== undefined ? (
        <circle key={`${side}-${props.index}`} cx={props.cx} cy={props.cy} r={5} fill={color} stroke={SURFACE} strokeWidth={2} />
      ) : (
        <g key={`${side}-${props.index}`} />
      )

  const columns: Column<Row>[] = [
    { key: 'm', header: 'Minute', render: (r) => r.label },
    { key: 'e', header: 'Shot', render: (r) => r.event ?? '–' },
    { key: 'h', header: `${home.name} xG`, align: 'right', render: (r) => r.home.toFixed(2) },
    { key: 'a', header: `${away.name} xG`, align: 'right', render: (r) => r.away.toFixed(2) },
  ]

  return (
    <ChartPanel
      title="Expected goals (xG) over the match"
      description={`Running total of shot quality. Final: ${home.name} ${last.home.toFixed(2)}, ${away.name} ${last.away.toFixed(2)}. Dots mark goals.`}
      legend={[
        { label: home.name, color: seriesColor(0) },
        { label: away.name, color: seriesColor(1) },
      ]}
      table={<DataTable caption="Cumulative xG after each shot" columns={columns} rows={rows.slice(1, -1)} rowKey={(r) => `${r.t}-${r.event}`} />}
    >
      <div className="h-64">
        <ResponsiveContainer width="100%" height="100%">
          <LineChart data={rows} margin={{ top: 8, right: 24, bottom: 12, left: 0 }}>
            <CartesianGrid stroke={AXIS.grid} vertical={false} />
            <XAxis
              dataKey="t"
              type="number"
              domain={[0, end]}
              ticks={[0, 15, 30, 45, 60, 75, 90, ...(end > 90 ? [105, 120] : [])].filter((t) => t <= end)}
              tick={AXIS.tick}
              stroke={AXIS.line}
              tickLine={false}
            />
            <YAxis tick={AXIS.tick} stroke={AXIS.line} tickLine={false} axisLine={false} width={36} />
            <ReferenceLine x={45} stroke={AXIS.line} strokeDasharray="4 4" />
            <Tooltip
              cursor={{ stroke: AXIS.line, strokeWidth: 1 }}
              labelFormatter={(_, payload) => {
                const r = payload?.[0]?.payload as Row | undefined
                return r ? `${r.label}${r.event ? `: ${r.event}` : ''}` : ''
              }}
              formatter={(v, name) => [Number(v).toFixed(2), name]}
            />
            <Line type="stepAfter" dataKey="home" name={home.name} stroke={seriesColor(0)} strokeWidth={2} dot={goalDot('home', seriesColor(0))} isAnimationActive={false} />
            <Line type="stepAfter" dataKey="away" name={away.name} stroke={seriesColor(1)} strokeWidth={2} dot={goalDot('away', seriesColor(1))} isAnimationActive={false} />
          </LineChart>
        </ResponsiveContainer>
      </div>
    </ChartPanel>
  )
}
