import { Link, useParams } from 'react-router'
import { useSeasonOverview } from '../../api/footballHooks'
import type { FootballMatchSummary, SeasonOverview, Standing } from '../../api/types'
import { ErrorState, Loading } from '../../components/Feedback'
import { SourceBadge } from '../../components/SourceBadge'
import { formatDate, GENDER_LABEL } from '../../lib/format'
import { LeaderList } from './LeaderList'
import { StatsBombCredit } from './StatsBombCredit'

export function SeasonPage() {
  const id = Number(useParams().seasonId)
  const season = useSeasonOverview(id)
  if (season.isPending) return <Loading label="Loading tournament…" />
  if (season.isError) return <ErrorState error={season.error} onRetry={() => void season.refetch()} />
  const s = season.data
  const isGroup = (t: SeasonOverview['groups'][number]) => t.stage.toLowerCase().includes('group')
  const groupTables = s.groups.filter(isGroup)
  const leagueTables = s.groups.filter((t) => !isGroup(t))
  return (
    <div className="space-y-8">
      <header className="space-y-2">
        <div className="flex flex-wrap items-center gap-2 text-sm text-slate-500">
          <span>
            {GENDER_LABEL[s.competition.gender] ?? s.competition.gender}
            {s.competition.is_international ? ' · International' : ''}
          </span>
          <SourceBadge kind={s.source.kind} />
        </div>
        <h1 className="text-2xl font-bold tracking-tight">
          {s.competition.name} {s.season.name}
        </h1>
        <dl className="flex flex-wrap gap-x-8 gap-y-2 text-sm">
          <Stat label="Matches" value={s.matches} />
          <Stat label="Goals" value={s.goals} />
          <Stat label="Goals per match" value={s.goals_per_match ?? '–'} />
        </dl>
        {!s.complete && s.coverage_note && (
          <p role="note" className="rounded border border-amber-200 bg-amber-50 px-3 py-2 text-sm text-amber-900">
            {s.coverage_note} Totals, tables and leaders below cover only these matches.
          </p>
        )}
      </header>

      <div className="grid gap-4 md:grid-cols-3">
        <LeaderList title="Top scorers" leaders={s.top_scorers.slice(0, 5)} />
        <LeaderList title="Most assists" leaders={s.top_assists.slice(0, 5)} />
        <LeaderList title="Highest xG" leaders={s.top_xg.slice(0, 5)} format={(v) => v.toFixed(2)} />
      </div>
      <p className="-mt-4 text-sm">
        <Link to={`/football/leaders?season=${s.season.id}`} className="text-emerald-700 hover:underline">
          Full leaderboards →
        </Link>
      </p>

      {leagueTables.length > 0 && <Tables title="League table" tables={leagueTables} />}
      {s.knockout.length > 0 && <Knockout rounds={s.knockout} />}
      {groupTables.length > 0 && <Tables title="Group stage" tables={groupTables} />}

      <StatsBombCredit source={s.source} />
    </div>
  )
}

function Stat({ label, value }: { label: string; value: number | string }) {
  return (
    <div>
      <dt className="text-xs text-slate-500">{label}</dt>
      <dd className="text-xl font-semibold tabular-nums">{value}</dd>
    </div>
  )
}

function Knockout({ rounds }: { rounds: SeasonOverview['knockout'] }) {
  return (
    <section aria-labelledby="ko-h" className="space-y-3">
      <h2 id="ko-h" className="text-lg font-semibold">Knockout rounds</h2>
      <div className="grid gap-4 md:grid-cols-2 lg:grid-cols-3">
        {[...rounds].reverse().map((r) => (
          <div key={r.stage} className="rounded-lg border border-slate-200 bg-white">
            <h3 className="border-b border-slate-200 bg-slate-50 px-4 py-2 text-sm font-semibold">{r.stage}</h3>
            <ul className="divide-y divide-slate-100">
              {r.matches.map((m) => (
                <MatchLine key={m.id} match={m} />
              ))}
            </ul>
          </div>
        ))}
      </div>
    </section>
  )
}

function MatchLine({ match: m }: { match: FootballMatchSummary }) {
  const penalties = m.home_penalties !== null && m.away_penalties !== null
  return (
    <li>
      <Link to={`/football/matches/${m.id}`} className="block px-4 py-2 text-sm hover:bg-slate-50">
        <span className="font-medium">
          {m.home_team.name} <span className="tabular-nums">{m.home_score}–{m.away_score}</span> {m.away_team.name}
        </span>
        <span className="block text-xs text-slate-500">
          {formatDate(m.match_date)}
          {penalties ? ` · pens ${m.home_penalties}–${m.away_penalties}` : ''}
        </span>
      </Link>
    </li>
  )
}

function Tables({ title, tables }: { title: string; tables: SeasonOverview['groups'] }) {
  const id = title.toLowerCase().replace(/\W+/g, '-')
  const numbered = tables.some((t) => /^Group \d+$/.test(t.name))
  return (
    <section aria-labelledby={id} className="space-y-3">
      <h2 id={id} className="text-lg font-semibold">{title}</h2>
      <p className="text-xs text-slate-500">
        3 points for a win, 1 for a draw; ranked by points, goal difference, then goals scored.
        Official tie-breakers beyond that (head-to-head, fair play, deductions) are not applied.
        {numbered && ' StatsBomb does not name every group here, so they are numbered in order of their first match.'}
      </p>
      <div className={tables.length > 1 ? 'grid gap-4 lg:grid-cols-2' : undefined}>
        {tables.map((g) => (
          <GroupTableView key={g.name} name={g.name} rows={g.standings} />
        ))}
      </div>
    </section>
  )
}

function GroupTableView({ name, rows }: { name: string; rows: Standing[] }) {
  const th = 'px-2 py-1.5 text-right font-medium'
  return (
    <div className="overflow-x-auto rounded-lg border border-slate-200 bg-white">
      <table className="w-full text-sm">
        <caption className="border-b border-slate-200 bg-slate-50 px-3 py-2 text-left font-semibold">{name}</caption>
        <thead className="text-xs text-slate-500">
          <tr>
            <th scope="col" className="px-3 py-1.5 text-left font-medium">Team</th>
            <th scope="col" className={th} title="Played">P</th>
            <th scope="col" className={th} title="Won">W</th>
            <th scope="col" className={th} title="Drawn">D</th>
            <th scope="col" className={th} title="Lost">L</th>
            <th scope="col" className={th} title="Goals for">GF</th>
            <th scope="col" className={th} title="Goals against">GA</th>
            <th scope="col" className={th} title="Goal difference">GD</th>
            <th scope="col" className={th} title="Points">Pts</th>
          </tr>
        </thead>
        <tbody className="divide-y divide-slate-100 tabular-nums">
          {rows.map((r) => (
            <tr key={r.team.id}>
              <th scope="row" className="px-3 py-1.5 text-left font-normal">
                <span className="inline-block w-5 text-slate-500">{r.position}</span>
                <Link to={`/football/teams/${r.team.id}`} className="text-emerald-700 hover:underline">
                  {r.team.name}
                </Link>
              </th>
              <td className="px-2 py-1.5 text-right">{r.played}</td>
              <td className="px-2 py-1.5 text-right">{r.won}</td>
              <td className="px-2 py-1.5 text-right">{r.drawn}</td>
              <td className="px-2 py-1.5 text-right">{r.lost}</td>
              <td className="px-2 py-1.5 text-right">{r.goals_for}</td>
              <td className="px-2 py-1.5 text-right">{r.goals_against}</td>
              <td className="px-2 py-1.5 text-right">{r.goal_difference > 0 ? `+${r.goal_difference}` : r.goal_difference}</td>
              <td className="px-2 py-1.5 text-right font-semibold">{r.points}</td>
            </tr>
          ))}
        </tbody>
      </table>
    </div>
  )
}
