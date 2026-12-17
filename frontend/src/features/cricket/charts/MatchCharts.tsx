import {
  Bar,
  BarChart,
  CartesianGrid,
  LabelList,
  Line,
  LineChart,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from 'recharts'
import type { InningsProgression } from '../../../api/types'
import { ChartPanel } from '../../../components/charts/ChartPanel'
import { AXIS, SURFACE, TEXT_PRIMARY, seriesColor } from '../../../components/charts/theme'
import { type Column, DataTable } from '../../../components/DataTable'

function label(inn: InningsProgression, all: InningsProgression[]): string {
  // Tests have two innings per team: add the number so the series stay distinguishable.
  const repeated = all.filter((i) => i.batting_team.id === inn.batting_team.id).length > 1
  return repeated ? `${inn.batting_team.name} (inns ${inn.number})` : inn.batting_team.name
}

interface Row {
  over: number
  [key: string]: number | undefined
}

/** Cumulative runs by over ("worm"), one line per innings, wickets marked as dots. */
export function WormChart({ innings }: { innings: InningsProgression[] }) {
  const maxOver = Math.max(0, ...innings.map((i) => i.overs.at(-1)?.over ?? 0))
  const rows: Row[] = Array.from({ length: maxOver }, (_, k) => ({ over: k + 1 }))
  innings.forEach((inn, idx) => {
    for (const p of inn.overs) {
      rows[p.over - 1][`r${idx}`] = p.cumulative_runs
      rows[p.over - 1][`w${idx}`] = p.wickets
    }
  })
  const legend = innings.map((inn, idx) => ({ label: label(inn, innings), color: seriesColor(idx) }))

  const columns: Column<Row>[] = [
    { key: 'over', header: 'Over', render: (r) => r.over },
    ...innings.map((inn, idx) => ({
      key: `r${idx}`,
      header: label(inn, innings),
      align: 'right' as const,
      render: (r: Row) =>
        r[`r${idx}`] === undefined
          ? '–'
          : `${r[`r${idx}`]}${r[`w${idx}`] ? ` (${r[`w${idx}`]}w)` : ''}`,
    })),
  ]

  return (
    <ChartPanel
      title="Run progression"
      description="Cumulative runs after each over. Dots mark overs in which wickets fell."
      legend={legend}
      table={<DataTable caption="Runs after each over" columns={columns} rows={rows} rowKey={(r) => String(r.over)} />}
    >
      <div className="h-72">
        <ResponsiveContainer width="100%" height="100%">
          <LineChart data={rows} margin={{ top: 8, right: 96, bottom: 4, left: 0 }}>
            <CartesianGrid stroke={AXIS.grid} vertical={false} />
            <XAxis dataKey="over" tick={AXIS.tick} stroke={AXIS.line} tickLine={false} />
            <YAxis tick={AXIS.tick} stroke={AXIS.line} tickLine={false} axisLine={false} width={40} />
            <Tooltip
              cursor={{ stroke: AXIS.line, strokeWidth: 1 }}
              formatter={(value, name) => [value, name]}
              labelFormatter={(over) => `After over ${over}`}
            />
            {innings.map((inn, idx) => (
              <Line
                key={inn.number}
                dataKey={`r${idx}`}
                name={label(inn, innings)}
                stroke={seriesColor(idx)}
                strokeWidth={2}
                isAnimationActive={false}
                connectNulls={false}
                dot={(props: { cx?: number; cy?: number; index?: number }) => {
                  const w = props.index === undefined ? 0 : rows[props.index]?.[`w${idx}`]
                  if (!w || props.cx === undefined || props.cy === undefined) {
                    return <g key={`d${idx}-${props.index}`} />
                  }
                  return (
                    <circle
                      key={`d${idx}-${props.index}`}
                      cx={props.cx}
                      cy={props.cy}
                      r={4}
                      fill={seriesColor(idx)}
                      stroke={SURFACE}
                      strokeWidth={2}
                    />
                  )
                }}
                activeDot={{ r: 5, stroke: SURFACE, strokeWidth: 2 }}
              >
                {/* Direct label at the end of each line, in text colour (not series colour). */}
                <LabelList
                  dataKey={`r${idx}`}
                  content={(p) => {
                    const lastOver = inn.overs.at(-1)?.over
                    const row = typeof p.index === 'number' ? rows[p.index] : undefined
                    if (!row || row.over !== lastOver) return null
                    return (
                      <text x={Number(p.x) + 8} y={Number(p.y) + 4} fontSize={12} fill={TEXT_PRIMARY}>
                        {inn.batting_team.name} {String(p.value)}
                      </text>
                    )
                  }}
                />
              </Line>
            ))}
          </LineChart>
        </ResponsiveContainer>
      </div>
    </ChartPanel>
  )
}

/** Runs per over ("Manhattan") as small multiples: one bar chart per innings. */
export function ManhattanCharts({ innings }: { innings: InningsProgression[] }) {
  return (
    <ChartPanel
      title="Runs per over"
      description="Each bar is one over. Labels mark overs in which wickets fell."
      table={
        <div className="space-y-4">
          {innings.map((inn) => (
            <DataTable
              key={inn.number}
              caption={`Runs per over, ${label(inn, innings)}`}
              columns={[
                { key: 'o', header: `${label(inn, innings)} — over`, render: (p) => p.over },
                { key: 'r', header: 'Runs', align: 'right', render: (p) => p.runs },
                { key: 'w', header: 'Wickets', align: 'right', render: (p) => p.wickets },
              ]}
              rows={inn.overs}
              rowKey={(p) => String(p.over)}
            />
          ))}
        </div>
      }
    >
      <div className="space-y-4">
        {innings.map((inn, idx) => (
          <figure key={inn.number}>
            <figcaption className="mb-1 text-xs font-medium text-slate-700">{label(inn, innings)}</figcaption>
            <div className="h-40">
              <ResponsiveContainer width="100%" height="100%">
                <BarChart data={inn.overs} margin={{ top: 16, right: 8, bottom: 0, left: 0 }} barCategoryGap={2}>
                  <CartesianGrid stroke={AXIS.grid} vertical={false} />
                  <XAxis dataKey="over" tick={AXIS.tick} stroke={AXIS.line} tickLine={false} minTickGap={8} />
                  <YAxis tick={AXIS.tick} stroke={AXIS.line} tickLine={false} axisLine={false} width={32} allowDecimals={false} />
                  <Tooltip
                    cursor={{ fill: '#f1f5f9' }}
                    labelFormatter={(over) => `Over ${over}`}
                    formatter={(value, name) => [value, name === 'runs' ? 'Runs' : name]}
                  />
                  <Bar dataKey="runs" fill={seriesColor(idx)} radius={[4, 4, 0, 0]} isAnimationActive={false}>
                    <LabelList
                      dataKey="wickets"
                      position="top"
                      content={(p) =>
                        p.value ? (
                          <text
                            x={Number(p.x) + Number(p.width) / 2}
                            y={Number(p.y) - 4}
                            textAnchor="middle"
                            fontSize={10}
                            fill={TEXT_PRIMARY}
                          >
                            {Number(p.value) > 1 ? `${String(p.value)}W` : 'W'}
                          </text>
                        ) : null
                      }
                    />
                  </Bar>
                </BarChart>
              </ResponsiveContainer>
            </div>
          </figure>
        ))}
      </div>
    </ChartPanel>
  )
}
