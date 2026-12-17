import { Link } from 'react-router'
import type { FootballLeader } from '../../api/types'

/** A compact "top 5" list: rank, player (linked), team and the figure. */
export function LeaderList({
  title,
  leaders,
  format = (v) => String(v),
}: {
  title: string
  leaders: FootballLeader[]
  format?: (v: number) => string
}) {
  return (
    <section className="rounded-lg border border-slate-200 bg-white p-4" aria-label={title}>
      <h3 className="text-sm font-semibold text-slate-700">{title}</h3>
      {leaders.length === 0 ? (
        <p className="mt-2 text-sm text-slate-500">None recorded.</p>
      ) : (
        <ol className="mt-2 space-y-1.5 text-sm">
          {leaders.map((r) => (
            <li key={r.player.id} className="flex items-baseline justify-between gap-2">
              <span className="min-w-0 truncate">
                <span className="inline-block w-5 tabular-nums text-slate-500">{r.rank}</span>
                <Link to={`/football/players/${r.player.id}`} className="text-emerald-700 hover:underline">
                  {r.player.name}
                </Link>
                <span className="text-xs text-slate-500"> · {r.team.name}</span>
              </span>
              <span className="font-semibold tabular-nums">{format(r.value)}</span>
            </li>
          ))}
        </ol>
      )}
    </section>
  )
}
