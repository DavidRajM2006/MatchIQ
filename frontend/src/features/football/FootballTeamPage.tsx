import { Link, useParams, useSearchParams } from 'react-router'
import { useFootballTeam } from '../../api/footballHooks'
import type { FootballTeamProfile } from '../../api/types'
import { type Column, DataTable } from '../../components/DataTable'
import { ErrorState, Loading } from '../../components/Feedback'
import { SourceBadge } from '../../components/SourceBadge'
import { formatDate, GENDER_LABEL } from '../../lib/format'
import { LeaderList } from './LeaderList'
import { intParam } from './seasonOptions'
import { StatsBombCredit } from './StatsBombCredit'

type Record = FootballTeamProfile['records'][number]

const recordCols: Column<Record>[] = [
  {
    key: 'c',
    header: 'Competition',
    render: (r) => (
      <Link to={`/football/seasons/${r.season.id}`} className="font-medium text-emerald-700 hover:underline">
        {r.competition.name} {r.season.name}
      </Link>
    ),
  },
  { key: 'p', header: 'P', align: 'right', hint: 'Played', render: (r) => r.played },
  { key: 'w', header: 'W', align: 'right', hint: 'Won', render: (r) => r.won },
  { key: 'd', header: 'D', align: 'right', hint: 'Drawn (includes matches decided on penalties)', render: (r) => r.drawn },
  { key: 'l', header: 'L', align: 'right', hint: 'Lost', render: (r) => r.lost },
  { key: 'gf', header: 'GF', align: 'right', hint: 'Goals for', render: (r) => r.goals_for },
  { key: 'ga', header: 'GA', align: 'right', hint: 'Goals against', render: (r) => r.goals_against },
  { key: 'xf', header: 'xG for', align: 'right', render: (r) => r.xg_for.toFixed(2) },
  { key: 'xa', header: 'xG against', align: 'right', render: (r) => r.xg_against.toFixed(2) },
  {
    key: 'so',
    header: 'Shoot-outs',
    align: 'right',
    hint: 'Penalty shoot-outs won–lost',
    render: (r) => (r.shootouts_won + r.shootouts_lost ? `${r.shootouts_won}–${r.shootouts_lost}` : '–'),
  },
]

export function FootballTeamPage() {
  const id = Number(useParams().teamId)
  const [params] = useSearchParams()
  const team = useFootballTeam(id, intParam(params.get('season')))
  if (team.isPending) return <Loading label="Loading team…" />
  if (team.isError) return <ErrorState error={team.error} onRetry={() => void team.refetch()} />
  const t = team.data
  return (
    <div className="space-y-8">
      <header className="space-y-1">
        <div className="flex flex-wrap items-center gap-2 text-sm text-slate-500">
          <span>{GENDER_LABEL[t.gender] ?? t.gender} football</span>
          <SourceBadge kind={t.source.kind} />
        </div>
        <h1 className="text-2xl font-bold tracking-tight">{t.team.name}</h1>
      </header>

      <section className="space-y-2" aria-labelledby="record-h">
        <h2 id="record-h" className="text-lg font-semibold">Record</h2>
        <div className="rounded-lg border border-slate-200 bg-white">
          <DataTable caption="Record by competition" columns={recordCols} rows={t.records} rowKey={(r) => String(r.season.id)} />
        </div>
        <p className="text-xs text-slate-500">A match decided on penalties counts as a draw, as in official records.</p>
      </section>

      <div className="grid gap-4 md:grid-cols-2">
        <LeaderList title="Top scorers" leaders={t.top_scorers} />
        <LeaderList title="Most key passes" leaders={t.top_creators} />
      </div>

      <section className="space-y-2" aria-labelledby="tm-h">
        <h2 id="tm-h" className="text-lg font-semibold">Matches</h2>
        <ul className="divide-y divide-slate-200 overflow-hidden rounded-lg border border-slate-200 bg-white">
          {t.matches.map((m) => (
            <li key={m.id}>
              <Link to={`/football/matches/${m.id}`} className="block px-4 py-2.5 hover:bg-slate-50">
                <span className="block text-sm font-medium">{m.summary}</span>
                <span className="text-xs text-slate-500">
                  {formatDate(m.match_date)} · {m.competition.name} {m.season.name}
                  {m.stage ? ` · ${m.stage}` : ''}
                </span>
              </Link>
            </li>
          ))}
        </ul>
      </section>

      <StatsBombCredit source={t.source} />
    </div>
  )
}
