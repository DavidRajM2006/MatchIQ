import { Link } from 'react-router'
import type { BattingEntry, BowlingEntry, InningsScorecard, PartnershipEntry } from '../../api/types'
import { type Column, DataTable } from '../../components/DataTable'
import { formatNumber } from '../../lib/format'
import { inningsTitle } from './formats'

function PlayerName({ id, name }: { id: number | null; name: string }) {
  if (id === null) return <span className="font-medium">{name}</span>
  return (
    <Link to={`/cricket/players/${id}`} className="font-medium text-slate-900 hover:text-emerald-700 hover:underline">
      {name}
    </Link>
  )
}

const battingColumns: Column<BattingEntry>[] = [
  {
    key: 'name',
    header: 'Batter',
    render: (b) => (
      <div>
        <PlayerName id={b.player_id} name={b.name} />
        <span className="block text-xs text-slate-500">{b.dismissal}</span>
      </div>
    ),
  },
  { key: 'r', header: 'R', align: 'right', hint: 'Runs', render: (b) => <strong>{b.runs}</strong> },
  { key: 'b', header: 'B', align: 'right', hint: 'Balls faced', render: (b) => b.balls },
  { key: '4s', header: '4s', align: 'right', hint: 'Fours', render: (b) => b.fours },
  { key: '6s', header: '6s', align: 'right', hint: 'Sixes', render: (b) => b.sixes },
  {
    key: 'sr',
    header: 'SR',
    align: 'right',
    hint: 'Strike rate: runs per 100 balls',
    render: (b) => formatNumber(b.strike_rate),
  },
]

const ORDINAL = ['', '1st', '2nd', '3rd', '4th', '5th', '6th', '7th', '8th', '9th', '10th']

const partnershipColumns: Column<PartnershipEntry>[] = [
  { key: 'w', header: 'Wkt', hint: 'The wicket this partnership was for', render: (p) => ORDINAL[p.wicket] ?? p.wicket },
  {
    key: 'p',
    header: 'Partners',
    render: (p) => (
      <span>
        <PlayerName id={p.batter1_id} name={p.batter1} /> <span className="text-slate-500">{p.batter1_runs}</span>
        {' & '}
        <PlayerName id={p.batter2_id} name={p.batter2} /> <span className="text-slate-500">{p.batter2_runs}</span>
      </span>
    ),
  },
  {
    key: 'r',
    header: 'Runs',
    align: 'right',
    hint: 'Partnership runs, including extras',
    render: (p) => (
      <strong>
        {p.runs}
        {p.unbroken ? '*' : ''}
      </strong>
    ),
  },
  { key: 'b', header: 'Balls', align: 'right', render: (p) => p.balls },
]

const bowlingColumns: Column<BowlingEntry>[] = [
  { key: 'name', header: 'Bowler', render: (b) => <PlayerName id={b.player_id} name={b.name} /> },
  { key: 'o', header: 'O', align: 'right', hint: 'Overs', render: (b) => b.overs },
  { key: 'm', header: 'M', align: 'right', hint: 'Maidens', render: (b) => b.maidens },
  { key: 'r', header: 'R', align: 'right', hint: 'Runs conceded', render: (b) => b.runs },
  { key: 'w', header: 'W', align: 'right', hint: 'Wickets', render: (b) => <strong>{b.wickets}</strong> },
  {
    key: 'econ',
    header: 'Econ',
    align: 'right',
    hint: 'Economy: runs conceded per over',
    render: (b) => formatNumber(b.economy),
  },
  { key: 'wd', header: 'WD', align: 'right', hint: 'Wides', render: (b) => b.wides },
  { key: 'nb', header: 'NB', align: 'right', hint: 'No-balls', render: (b) => b.noballs },
]

export function InningsCard({ innings: inn }: { innings: InningsScorecard }) {
  const e = inn.extras
  const status = inn.forfeited ? 'forfeited' : inn.declared ? 'declared' : null
  return (
    <section
      aria-label={`Innings ${inn.number}: ${inningsTitle(inn)}`}
      className="overflow-hidden rounded-lg border border-slate-200 bg-white"
    >
      <header className="flex flex-wrap items-baseline justify-between gap-2 border-b border-slate-200 bg-slate-50 px-4 py-3">
        <h3 className="font-semibold">{inningsTitle(inn)}</h3>
        <p className="tabular-nums">
          <span className="text-lg font-bold">
            {inn.total}/{inn.wickets}
          </span>
          <span className="ml-2 text-sm text-slate-500">
            ({inn.overs} ov{status ? `, ${status}` : ''})
          </span>
          {inn.target_runs != null && (
            <span className="ml-3 text-sm text-slate-500">Target {inn.target_runs}</span>
          )}
        </p>
      </header>

      <DataTable
        caption={`Batting, ${inningsTitle(inn)}`}
        columns={battingColumns}
        rows={inn.batting}
        rowKey={(b) => b.name}
        footer={
          <tr className="border-t border-slate-200 text-slate-600">
            <td className="px-3 py-2">
              Extras{' '}
              <span className="text-xs">
                (b {e.byes}, lb {e.legbyes}, w {e.wides}, nb {e.noballs}
                {e.penalty ? `, pen ${e.penalty}` : ''})
              </span>
            </td>
            <td className="px-3 py-2 text-right tabular-nums">{e.total}</td>
            <td colSpan={4} />
          </tr>
        }
      />
      {inn.did_not_bat.length > 0 && (
        <p className="border-t border-slate-100 px-4 py-2 text-xs text-slate-500">
          <span className="font-medium">Did not bat:</span> {inn.did_not_bat.join(', ')}
        </p>
      )}
      {(inn.penalty_runs_pre > 0 || inn.penalty_runs_post > 0) && (
        <p className="px-4 py-2 text-xs text-amber-800">
          Includes penalty runs awarded to the batting side outside the over-by-over record:{' '}
          {inn.penalty_runs_pre + inn.penalty_runs_post} (shown under extras).
        </p>
      )}

      {inn.fall_of_wickets.length > 0 && (
        <p className="border-t border-slate-100 px-4 py-2 text-xs text-slate-600">
          <span className="font-medium">Fall of wickets:</span>{' '}
          {inn.fall_of_wickets.map((w) => `${w.score}-${w.wicket} (${w.player_out}, ${w.overs} ov)`).join(', ')}
        </p>
      )}

      <div className="border-t border-slate-200">
        <DataTable
          caption={`Bowling against ${inningsTitle(inn)}`}
          columns={bowlingColumns}
          rows={inn.bowling}
          rowKey={(b) => b.name}
        />
      </div>

      {inn.partnerships.length > 0 && (
        <details className="border-t border-slate-200">
          <summary className="cursor-pointer px-4 py-2 text-sm font-medium text-slate-700 hover:bg-slate-50">
            Partnerships ({inn.partnerships.length})
          </summary>
          <DataTable
            caption={`Partnerships, ${inningsTitle(inn)}`}
            columns={partnershipColumns}
            rows={inn.partnerships}
            rowKey={(p) => `${p.wicket}-${p.batter1}-${p.batter2}`}
          />
          <p className="px-4 pb-2 text-xs text-slate-500">* unbroken. A partnership also ends when a batter retires.</p>
        </details>
      )}
    </section>
  )
}
