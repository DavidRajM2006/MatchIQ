import type { FramePlayer } from '../../../api/types'
import { AXIS, SURFACE, seriesColor } from '../../../components/charts/theme'
import { PitchLines } from './ShotMap'

// A frozen moment on the StatsBomb pitch (120 x 80, the acting team attacking to the right):
// a shot's freeze frame, or a 360 frame with the part of the pitch the camera could see.
const W = 120
const H = 80

interface Props {
  title: string
  players: FramePlayer[]
  /** The acting player's spot (shots: where the shot was taken). */
  origin?: [number, number] | null
  /** 360: the polygon the broadcast camera could see; players outside it are unknown. */
  visibleArea?: number[][]
  teamName: string
}

export function FramePitch({ title, players, origin, visibleArea, teamName }: Props) {
  const team = seriesColor(0)
  const opponents = seriesColor(1)
  const describe = (p: FramePlayer) =>
    `${p.player?.name ?? (p.actor ? 'The player on the ball' : p.teammate ? 'A teammate' : 'An opponent')}` +
    `${p.keeper ? ' (goalkeeper)' : ''} at ${p.x.toFixed(1)}, ${p.y.toFixed(1)}`
  return (
    <figure className="space-y-2">
      <figcaption className="text-sm font-medium">{title}</figcaption>
      <svg
        viewBox={`-3 -3 ${W + 6} ${H + 6}`}
        role="img"
        aria-label={`${title}: ${players.length} players shown`}
        className="w-full max-w-xl rounded border border-slate-200"
        style={{ background: SURFACE }}
      >
        {visibleArea && visibleArea.length > 2 && (
          <polygon
            points={visibleArea.map(([x, y]) => `${x},${y}`).join(' ')}
            fill="#f1f5f9"
            stroke="none"
            aria-hidden
          />
        )}
        <PitchLines />
        {origin && (
          <circle cx={origin[0]} cy={origin[1]} r={1.2} fill="none" stroke={team} strokeWidth={0.5}>
            <title>Where the event happened</title>
          </circle>
        )}
        {players.map((p, i) => (
          <g key={i}>
            <circle
              cx={p.x}
              cy={p.y}
              r={p.actor ? 1.6 : 1.3}
              fill={p.teammate || p.actor ? team : opponents}
              stroke={p.keeper ? AXIS.tick.fill : SURFACE}
              strokeWidth={p.keeper ? 0.6 : 0.3}
            >
              <title>{describe(p)}</title>
            </circle>
          </g>
        ))}
      </svg>
      <ul className="flex flex-wrap gap-4 text-xs text-slate-600">
        <li className="flex items-center gap-1">
          <span className="inline-block h-2.5 w-2.5 rounded-full" style={{ background: team }} /> {teamName}
        </li>
        <li className="flex items-center gap-1">
          <span className="inline-block h-2.5 w-2.5 rounded-full" style={{ background: opponents }} /> Opponents
        </li>
        <li>Ringed dots are goalkeepers.</li>
        {visibleArea && <li>Shaded: the area the camera could see.</li>}
      </ul>
      <details className="text-xs text-slate-600">
        <summary className="cursor-pointer">Player positions as a list</summary>
        <ul className="mt-1 space-y-0.5">
          {players.map((p, i) => (
            <li key={i}>{describe(p)}</li>
          ))}
        </ul>
      </details>
    </figure>
  )
}
