import type { FieldingCareer, BattingCareer, BowlingCareer } from '../../api/types'
import { type Column, DataTable } from '../../components/DataTable'
import { formatNumber } from '../../lib/format'
import { shortFormatLabel } from '../../lib/options'

const battingColumns: Column<BattingCareer>[] = [
  { key: 'f', header: 'Format', render: (r) => <span className="font-medium">{shortFormatLabel(r.match_type)}</span> },
  { key: 'm', header: 'M', align: 'right', hint: 'Matches', render: (r) => r.matches },
  { key: 'i', header: 'Inns', align: 'right', hint: 'Innings batted', render: (r) => r.innings },
  { key: 'no', header: 'NO', align: 'right', hint: 'Not outs', render: (r) => r.not_outs },
  { key: 'r', header: 'Runs', align: 'right', render: (r) => <strong>{r.runs.toLocaleString()}</strong> },
  { key: 'hs', header: 'HS', align: 'right', hint: 'Highest score (* = not out)', render: (r) => r.highest_score ?? '–' },
  { key: 'ave', header: 'Ave', align: 'right', hint: 'Average: runs per dismissal', render: (r) => formatNumber(r.average) },
  { key: 'bf', header: 'BF', align: 'right', hint: 'Balls faced', render: (r) => r.balls.toLocaleString() },
  { key: 'sr', header: 'SR', align: 'right', hint: 'Strike rate: runs per 100 balls', render: (r) => formatNumber(r.strike_rate) },
  { key: '100', header: '100', align: 'right', hint: 'Hundreds', render: (r) => r.hundreds },
  { key: '50', header: '50', align: 'right', hint: 'Fifties (50–99)', render: (r) => r.fifties },
  { key: '0', header: '0', align: 'right', hint: 'Ducks (out for 0)', render: (r) => r.ducks },
  { key: '4s', header: '4s', align: 'right', render: (r) => r.fours },
  { key: '6s', header: '6s', align: 'right', render: (r) => r.sixes },
]

const bowlingColumns: Column<BowlingCareer>[] = [
  { key: 'f', header: 'Format', render: (r) => <span className="font-medium">{shortFormatLabel(r.match_type)}</span> },
  { key: 'm', header: 'M', align: 'right', hint: 'Matches', render: (r) => r.matches },
  { key: 'i', header: 'Inns', align: 'right', hint: 'Innings bowled in', render: (r) => r.innings },
  {
    key: 'o',
    header: 'Overs',
    align: 'right',
    hint: 'Overs bowled (balls shown when over lengths differed)',
    render: (r) => r.overs ?? `${r.balls} balls`,
  },
  { key: 'md', header: 'Mdns', align: 'right', hint: 'Maidens', render: (r) => r.maidens },
  { key: 'r', header: 'Runs', align: 'right', hint: 'Runs conceded', render: (r) => r.runs.toLocaleString() },
  { key: 'w', header: 'Wkts', align: 'right', render: (r) => <strong>{r.wickets}</strong> },
  { key: 'bb', header: 'BBI', align: 'right', hint: 'Best bowling in an innings', render: (r) => r.best ?? '–' },
  { key: 'ave', header: 'Ave', align: 'right', hint: 'Average: runs per wicket', render: (r) => formatNumber(r.average) },
  { key: 'e', header: 'Econ', align: 'right', hint: 'Economy: runs per over', render: (r) => formatNumber(r.economy) },
  { key: 'sr', header: 'SR', align: 'right', hint: 'Strike rate: balls per wicket', render: (r) => formatNumber(r.strike_rate, 1) },
  { key: '4w', header: '4w', align: 'right', hint: 'Four wickets in an innings', render: (r) => r.four_wickets },
  { key: '5w', header: '5w', align: 'right', hint: 'Five or more wickets in an innings', render: (r) => r.five_wickets },
]

export function BattingCareerTable({ rows }: { rows: BattingCareer[] }) {
  return <DataTable caption="Batting career by format" columns={battingColumns} rows={rows} rowKey={(r) => r.match_type} />
}

export function BowlingCareerTable({ rows }: { rows: BowlingCareer[] }) {
  return <DataTable caption="Bowling career by format" columns={bowlingColumns} rows={rows} rowKey={(r) => r.match_type} />
}

const fieldingColumns: Column<FieldingCareer>[] = [
  { key: 'f', header: 'Format', render: (r) => <span className="font-medium">{shortFormatLabel(r.match_type)}</span> },
  { key: 'm', header: 'Mat', align: 'right', hint: 'Matches', render: (r) => r.matches },
  { key: 'ct', header: 'Ct', align: 'right', hint: 'Catches (a caught-and-bowled counts as the bowler\'s catch)', render: (r) => r.catches },
  { key: 'st', header: 'St', align: 'right', hint: 'Stumpings', render: (r) => r.stumpings },
  { key: 'ro', header: 'RO', align: 'right', hint: 'Run-outs (every fielder involved is credited)', render: (r) => r.run_outs },
]

export function FieldingCareerTable({ rows }: { rows: FieldingCareer[] }) {
  return <DataTable caption="Fielding career by format" columns={fieldingColumns} rows={rows} rowKey={(r) => r.match_type} />
}
