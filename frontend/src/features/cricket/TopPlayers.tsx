import { Link } from 'react-router'
import type { BattingLeader, BowlingLeader } from '../../api/types'
import { type Column, DataTable } from '../../components/DataTable'
import { formatNumber } from '../../lib/format'

function player(p: { id: number; name: string }) {
  return (
    <Link to={`/cricket/players/${p.id}`} className="font-medium text-emerald-700 hover:underline">
      {p.name}
    </Link>
  )
}

const batCols: Column<BattingLeader>[] = [
  { key: 'p', header: 'Batter', render: (r) => player(r.player) },
  { key: 'i', header: 'Inns', align: 'right', render: (r) => r.innings },
  { key: 'r', header: 'Runs', align: 'right', render: (r) => <strong>{r.runs.toLocaleString()}</strong> },
  { key: 'a', header: 'Ave', align: 'right', hint: 'Runs per dismissal', render: (r) => formatNumber(r.average) },
  { key: 'sr', header: 'SR', align: 'right', hint: 'Runs per 100 balls', render: (r) => formatNumber(r.strike_rate) },
]

const bowlCols: Column<BowlingLeader>[] = [
  { key: 'p', header: 'Bowler', render: (r) => player(r.player) },
  { key: 'i', header: 'Inns', align: 'right', render: (r) => r.innings },
  { key: 'w', header: 'Wkts', align: 'right', render: (r) => <strong>{r.wickets}</strong> },
  { key: 'a', header: 'Ave', align: 'right', hint: 'Runs per wicket', render: (r) => formatNumber(r.average) },
  { key: 'e', header: 'Econ', align: 'right', hint: 'Runs per over', render: (r) => formatNumber(r.economy) },
]

/** Top run-scorers and wicket-takers side by side (team and venue pages). */
export function TopPlayers({
  batters,
  bowlers,
  context,
}: {
  batters: BattingLeader[]
  bowlers: BowlingLeader[]
  context: string
}) {
  return (
    <div className="grid gap-4 lg:grid-cols-2">
      <section aria-label={`Top run-scorers ${context}`} className="overflow-hidden rounded-lg border border-slate-200 bg-white">
        <h3 className="border-b border-slate-200 bg-slate-50 px-4 py-2 text-sm font-semibold">Most runs</h3>
        {batters.length ? (
          <DataTable columns={batCols} rows={batters} rowKey={(r) => String(r.player.id)} />
        ) : (
          <p className="px-4 py-3 text-sm text-slate-500">No batting recorded.</p>
        )}
      </section>
      <section aria-label={`Top wicket-takers ${context}`} className="overflow-hidden rounded-lg border border-slate-200 bg-white">
        <h3 className="border-b border-slate-200 bg-slate-50 px-4 py-2 text-sm font-semibold">Most wickets</h3>
        {bowlers.length ? (
          <DataTable columns={bowlCols} rows={bowlers} rowKey={(r) => String(r.player.id)} />
        ) : (
          <p className="px-4 py-3 text-sm text-slate-500">No bowling recorded.</p>
        )}
      </section>
    </div>
  )
}
