import { Link } from 'react-router'
import { Bar, BarChart, CartesianGrid, ResponsiveContainer, Tooltip, XAxis, YAxis } from 'recharts'
import type { BattingInningsEntry } from '../../../api/types'
import { ChartPanel } from '../../../components/charts/ChartPanel'
import { AXIS, seriesColor } from '../../../components/charts/theme'
import { DataTable } from '../../../components/DataTable'
import { formatDate } from '../../../lib/format'

interface Point extends BattingInningsEntry {
  n: number
  score: string
}

/** Runs in each of the most recent innings, oldest on the left. One series, so no legend. */
export function FormChart({ innings }: { innings: BattingInningsEntry[] }) {
  const points: Point[] = [...innings]
    .reverse()
    .map((i, n) => ({ ...i, n: n + 1, score: `${i.runs}${i.not_out ? '*' : ''}` }))

  return (
    <ChartPanel
      title={`Recent form — last ${points.length} innings`}
      description="Runs per innings, oldest to newest. * = not out."
      table={
        <DataTable
          caption="Recent batting innings"
          rows={[...points].reverse()}
          rowKey={(p) => `${p.match_id}-${p.n}`}
          columns={[
            { key: 'd', header: 'Date', render: (p) => formatDate(p.date) },
            {
              key: 'v',
              header: 'Opponent',
              render: (p) => (
                <Link to={`/cricket/matches/${p.match_id}`} className="text-emerald-700 hover:underline">
                  {p.opponent.name}
                </Link>
              ),
            },
            { key: 'f', header: 'Format', render: (p) => p.match_type },
            { key: 'r', header: 'Runs', align: 'right', render: (p) => <strong>{p.score}</strong> },
            { key: 'b', header: 'Balls', align: 'right', render: (p) => p.balls },
            { key: '4', header: '4s', align: 'right', render: (p) => p.fours },
            { key: '6', header: '6s', align: 'right', render: (p) => p.sixes },
          ]}
        />
      }
    >
      <div className="h-56">
        <ResponsiveContainer width="100%" height="100%">
          <BarChart data={points} margin={{ top: 8, right: 8, bottom: 0, left: 0 }} barCategoryGap={2}>
            <CartesianGrid stroke={AXIS.grid} vertical={false} />
            <XAxis dataKey="n" tick={false} stroke={AXIS.line} height={8} />
            <YAxis tick={AXIS.tick} stroke={AXIS.line} tickLine={false} axisLine={false} width={36} allowDecimals={false} />
            <Tooltip
              cursor={{ fill: '#f1f5f9' }}
              content={({ active, payload }) => {
                const p = active ? (payload?.[0]?.payload as Point | undefined) : undefined
                if (!p) return null
                return (
                  <div className="rounded-md border border-slate-200 bg-white px-3 py-2 text-xs shadow-sm">
                    <p className="font-semibold">
                      {p.score} ({p.balls} balls)
                    </p>
                    <p className="text-slate-600">
                      vs {p.opponent.name} · {formatDate(p.date)}
                    </p>
                  </div>
                )
              }}
            />
            <Bar dataKey="runs" fill={seriesColor(0)} radius={[4, 4, 0, 0]} isAnimationActive={false} />
          </BarChart>
        </ResponsiveContainer>
      </div>
    </ChartPanel>
  )
}
