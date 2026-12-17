import type { ShotEntry, TeamRef } from '../../../api/types'
import { ChartPanel } from '../../../components/charts/ChartPanel'
import { AXIS, SURFACE, seriesColor } from '../../../components/charts/theme'
import { type Column, DataTable } from '../../../components/DataTable'
import { displayMinute } from '../../../lib/football'

// StatsBomb pitch: 120 x 80, each team attacking towards x = 120 in its own events.
const W = 120
const H = 80

interface Props {
  shots: ShotEntry[]
  home: TeamRef
  /** Leave out for one player's or one team's shots: all drawn attacking left to right. */
  away?: TeamRef
  title?: string
}

/** Area proportional to xG (radius ∝ √xG), with a floor so tiny chances stay visible. */
function radius(xg: number): number {
  return 0.8 + Math.sqrt(xg) * 3.2
}

function PitchLines() {
  const line = { fill: 'none', stroke: AXIS.line, strokeWidth: 0.4 }
  return (
    <g aria-hidden>
      <rect x={0} y={0} width={W} height={H} {...line} />
      <line x1={W / 2} y1={0} x2={W / 2} y2={H} {...line} />
      <circle cx={W / 2} cy={H / 2} r={10} {...line} />
      {/* penalty and six-yard boxes, both ends */}
      <rect x={0} y={18} width={18} height={44} {...line} />
      <rect x={W - 18} y={18} width={18} height={44} {...line} />
      <rect x={0} y={30} width={6} height={20} {...line} />
      <rect x={W - 6} y={30} width={6} height={20} {...line} />
      <rect x={-2} y={36} width={2} height={8} {...line} />
      <rect x={W} y={36} width={2} height={8} {...line} />
    </g>
  )
}

export function ShotMap({ shots, home, away, title = 'Shot map' }: Props) {
  const color = (s: ShotEntry) => seriesColor(!away || s.team.id === home.id ? 0 : 1)
  // Home attacks right as recorded; away shots are rotated to attack left.
  const position = (s: ShotEntry) =>
    !away || s.team.id === home.id ? { cx: s.x, cy: s.y } : { cx: W - s.x, cy: H - s.y }
  // Stable keys even when two shots share a minute and spot (possible across matches).
  const keyOf = new Map(shots.map((s, i) => [s, i]))
  // Draw big chances first so small dots stay on top and hoverable.
  const ordered = [...shots].sort((a, b) => b.xg - a.xg)
  const label = (s: ShotEntry) =>
    `${s.player?.name ?? 'Unknown'} (${s.team.name}), ${displayMinute(s.period, s.minute)}: ${s.outcome}, xG ${s.xg.toFixed(2)}`

  const columns: Column<ShotEntry>[] = [
    { key: 'm', header: 'Minute', render: (s) => displayMinute(s.period, s.minute) },
    { key: 't', header: 'Team', render: (s) => s.team.name },
    { key: 'p', header: 'Player', render: (s) => s.player?.name ?? '–' },
    { key: 'x', header: 'xG', align: 'right', hint: 'Expected goals (StatsBomb)', render: (s) => s.xg.toFixed(2) },
    { key: 'o', header: 'Outcome', render: (s) => (s.is_goal ? <strong>Goal</strong> : s.outcome) },
    { key: 'ty', header: 'Type', render: (s) => s.shot_type ?? '–' },
  ]

  return (
    <ChartPanel
      title={title}
      description={
        away
          ? `${home.name} attack left to right, ${away.name} right to left. Dot size shows xG; filled dots are goals.`
          : `All shots drawn attacking left to right. Dot size shows xG; filled dots are goals.`
      }
      legend={
        away
          ? [
              { label: home.name, color: seriesColor(0) },
              { label: away.name, color: seriesColor(1) },
            ]
          : undefined
      }
      table={<DataTable caption="Every shot" columns={columns} rows={shots} rowKey={(s) => String(keyOf.get(s))} />}
    >
      <svg viewBox={`-3 -3 ${W + 6} ${H + 6}`} className="w-full" role="img" aria-label={`Shot map: ${shots.length} shots`}>
        <rect x={-3} y={-3} width={W + 6} height={H + 6} fill={SURFACE} />
        <PitchLines />
        {ordered.map((s) => {
          const { cx, cy } = position(s)
          return (
            <circle
              key={keyOf.get(s)}
              cx={cx}
              cy={cy}
              r={radius(s.xg)}
              fill={s.is_goal ? color(s) : SURFACE}
              fillOpacity={s.is_goal ? 1 : 0.9}
              stroke={s.is_goal ? SURFACE : color(s)}
              strokeWidth={s.is_goal ? 0.5 : 0.45}
              tabIndex={0}
              aria-label={label(s)}
              className="cursor-pointer outline-none focus:stroke-slate-900"
            >
              <title>{label(s)}</title>
            </circle>
          )
        })}
      </svg>
      <p className="mt-1 flex flex-wrap gap-x-4 text-xs text-slate-600">
        <span>● filled = goal</span>
        <span>○ hollow = no goal</span>
        <span>bigger = better chance (higher xG)</span>
      </p>
    </ChartPanel>
  )
}
