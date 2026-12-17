import { Link, useParams, useSearchParams } from 'react-router'
import { useFootballCompetitions, useFootballPlayer, useFootballPlayerShots } from '../../api/footballHooks'
import type { FootballPlayerProfile, PlayerTotals } from '../../api/types'
import { type Column, DataTable } from '../../components/DataTable'
import { ErrorState, Loading } from '../../components/Feedback'
import { Select } from '../../components/Select'
import { SourceBadge } from '../../components/SourceBadge'
import { formatDate } from '../../lib/format'
import { ShotMap } from './charts/ShotMap'
import { intParam, seasonOptions } from './seasonOptions'
import { StatsBombCredit } from './StatsBombCredit'

export function FootballPlayerPage() {
  const id = Number(useParams().playerId)
  const [params, setParams] = useSearchParams()
  const seasonId = intParam(params.get('season'))
  const filters = { season_id: seasonId }
  const player = useFootballPlayer(id, filters)
  const shots = useFootballPlayerShots(id, filters)
  const competitions = useFootballCompetitions()

  if (player.isPending) return <Loading label="Loading player…" />
  if (player.isError) return <ErrorState error={player.error} onRetry={() => void player.refetch()} />
  const p = player.data
  const playedIn = new Set(p.seasons.map((s) => s.season.id))
  const options = seasonOptions(
    competitions.data?.map((c) => ({ ...c, seasons: c.seasons.filter((s) => playedIn.has(s.id) || s.id === seasonId) })),
    'All competitions',
  )

  return (
    <div className="space-y-8">
      <Header player={p} />
      <div className="flex flex-wrap items-end justify-between gap-3">
        <h2 className="text-lg font-semibold">Overview</h2>
        <Select
          label="Competition"
          showLabel
          value={seasonId ? String(seasonId) : ''}
          options={options}
          onChange={(v) => setParams(v ? { season: v } : {})}
        />
      </div>
      <Totals t={p.totals} />

      {p.seasons.length > 0 && <SeasonTable player={p} />}

      {shots.data && shots.data.length > 0 && p.teams[0] && (
        <ShotMap shots={shots.data} home={p.teams[0]} title={`Shots (${shots.data.length})`} />
      )}

      {p.matches.length > 0 && <MatchTable player={p} />}

      <StatsBombCredit source={p.source} />
    </div>
  )
}

function Header({ player: p }: { player: FootballPlayerProfile }) {
  return (
    <div className="rounded-lg border border-slate-200 bg-white p-5">
      <div className="flex flex-wrap items-start justify-between gap-3">
        <div>
          <h1 className="text-2xl font-bold tracking-tight">{p.name}</h1>
          <p className="mt-1 text-sm text-slate-600">
            {[p.full_name, p.country].filter(Boolean).join(' · ')}
          </p>
        </div>
        <div className="flex items-center gap-3">
          <SourceBadge kind={p.source.kind} />
          <Link
            to={`/football/compare?a=${p.id}`}
            className="rounded-md px-3 py-1.5 text-sm font-medium ring-1 ring-slate-300 hover:bg-slate-50"
          >
            Compare…
          </Link>
        </div>
      </div>
      {p.teams.length > 0 && (
        <ul className="mt-4 flex flex-wrap gap-2" aria-label="Teams">
          {p.teams.map((t) => (
            <li key={t.id}>
              <Link to={`/football/teams/${t.id}`} className="rounded-full bg-slate-100 px-3 py-1 text-xs text-slate-700 hover:bg-slate-200">
                {t.name}
              </Link>
            </li>
          ))}
        </ul>
      )}
      <p className="mt-4 text-xs text-slate-500">
        Covers only the matches imported from StatsBomb Open Data (whole tournaments, not full club careers).
      </p>
    </div>
  )
}

function Tile({ label, value, hint }: { label: string; value: string | number; hint?: string }) {
  return (
    <div className="rounded-lg border border-slate-200 bg-white p-3" title={hint}>
      <dt className="text-xs text-slate-500">{label}</dt>
      <dd className="mt-0.5 text-xl font-semibold tabular-nums">{value}</dd>
    </div>
  )
}

function Totals({ t }: { t: PlayerTotals }) {
  const p90 = t.per90
  return (
    <div className="space-y-3">
      <dl className="grid grid-cols-2 gap-3 sm:grid-cols-4 lg:grid-cols-6">
        <Tile label="Appearances" value={`${t.appearances} (${t.starts} starts)`} />
        <Tile label="Minutes" value={t.minutes.toLocaleString()} />
        <Tile label="Goals" value={t.penalty_goals ? `${t.goals} (${t.penalty_goals} pen)` : t.goals} />
        <Tile label="Assists" value={t.assists} />
        <Tile label="xG" hint="Expected goals: the quality of chances taken (StatsBomb)" value={t.xg.toFixed(2)} />
        <Tile label="npxG" hint="Expected goals without penalties" value={t.npxg.toFixed(2)} />
        <Tile label="Shots (on target)" value={`${t.shots} (${t.shots_on_target})`} />
        <Tile label="Key passes" hint="Passes that led to a shot" value={t.key_passes} />
        <Tile label="Pass accuracy" value={t.pass_accuracy === null ? '–' : `${t.pass_accuracy}%`} />
        <Tile label="Dribbles" hint="Completed / attempted" value={`${t.dribbles_completed}/${t.dribbles}`} />
        <Tile label="Tackles won" value={`${t.tackles_won}/${t.tackles}`} />
        <Tile label="Cards" hint="Yellow / red" value={`${t.yellow_cards} / ${t.red_cards}`} />
        <Tile label="Interceptions" value={t.interceptions} />
        <Tile label="Through balls" value={t.through_balls} />
        <Tile label="Crosses" value={t.crosses} />
        <Tile label="Carries" hint="Moving with the ball at the feet" value={t.carries} />
        <Tile label="Pressures" hint="Closing down an opponent on the ball" value={t.pressures} />
        <Tile label="Ball recoveries" value={t.ball_recoveries} />
        <Tile label="Clearances" value={t.clearances} />
        <Tile label="Blocks" value={t.blocks} />
        <Tile label="Aerial duels won" value={t.aerials_won} />
        <Tile label="Fouls" hint="Committed / won" value={`${t.fouls_committed} / ${t.fouls_won}`} />
        <Tile label="Dispossessed" value={t.dispossessed} />
        {(t.saves > 0 || t.goals_conceded > 0) && (
          <Tile label="Saves / conceded" hint="As goalkeeper (StatsBomb goalkeeper events)" value={`${t.saves} / ${t.goals_conceded}`} />
        )}
      </dl>
      {p90 ? (
        <p className="text-sm text-slate-600">
          <span className="font-medium text-slate-800">Per 90 minutes:</span> {p90.goals} goals · {p90.assists} assists ·{' '}
          {p90.xg} xG · {p90.npxg} npxG · {p90.shots} shots · {p90.key_passes} key passes · {p90.pressures} pressures ·{' '}
          {p90.ball_recoveries} ball recoveries · {p90.tackles_won} tackles won · {p90.interceptions} interceptions
        </p>
      ) : (
        <p className="text-sm text-slate-500">Per-90 rates appear after 90 minutes played.</p>
      )}
    </div>
  )
}

function SeasonTable({ player: p }: { player: FootballPlayerProfile }) {
  type Row = FootballPlayerProfile['seasons'][number]
  const cols: Column<Row>[] = [
    {
      key: 'c',
      header: 'Competition',
      render: (r) => (
        <Link to={`/football/seasons/${r.season.id}`} className="text-emerald-700 hover:underline">
          {r.competition.name} {r.season.name}
        </Link>
      ),
    },
    { key: 't', header: 'Team', render: (r) => r.team.name },
    { key: 'a', header: 'Apps', align: 'right', render: (r) => r.appearances },
    { key: 'm', header: 'Min', align: 'right', render: (r) => r.minutes },
    { key: 'g', header: 'G', align: 'right', hint: 'Goals', render: (r) => r.goals },
    { key: 'as', header: 'A', align: 'right', hint: 'Assists', render: (r) => r.assists },
    { key: 'xg', header: 'xG', align: 'right', render: (r) => r.xg.toFixed(2) },
    { key: 'sh', header: 'Sh', align: 'right', hint: 'Shots', render: (r) => r.shots },
    { key: 'kp', header: 'KP', align: 'right', hint: 'Key passes', render: (r) => r.key_passes },
    { key: 'pa', header: 'Pass %', align: 'right', render: (r) => (r.pass_accuracy === null ? '–' : r.pass_accuracy) },
  ]
  return (
    <section className="space-y-2" aria-labelledby="seasons-h">
      <h2 id="seasons-h" className="text-lg font-semibold">By competition</h2>
      <div className="rounded-lg border border-slate-200 bg-white">
        <DataTable caption="Statistics by competition" columns={cols} rows={p.seasons} rowKey={(r) => `${r.season.id}-${r.team.id}`} />
      </div>
    </section>
  )
}

function MatchTable({ player: p }: { player: FootballPlayerProfile }) {
  type Row = FootballPlayerProfile['matches'][number]
  const cols: Column<Row>[] = [
    { key: 'd', header: 'Date', render: (r) => formatDate(r.match_date) },
    {
      key: 'o',
      header: 'Match',
      render: (r) => (
        <Link to={`/football/matches/${r.match_id}`} className="text-emerald-700 hover:underline">
          vs {r.opponent.name}
        </Link>
      ),
    },
    { key: 's', header: 'Result', render: (r) => r.score },
    { key: 'st', header: 'Stage', render: (r) => r.stage ?? '–' },
    { key: 'm', header: 'Min', align: 'right', render: (r) => (r.minutes === null ? 'unused' : `${r.minutes}${r.started ? '' : ' (sub)'}`) },
    { key: 'g', header: 'G', align: 'right', render: (r) => r.goals },
    { key: 'a', header: 'A', align: 'right', render: (r) => r.assists },
    { key: 'xg', header: 'xG', align: 'right', render: (r) => r.xg.toFixed(2) },
  ]
  return (
    <section className="space-y-2" aria-labelledby="matches-h">
      <h2 id="matches-h" className="text-lg font-semibold">Matches</h2>
      <div className="rounded-lg border border-slate-200 bg-white">
        <DataTable caption="Matches, most recent first" columns={cols} rows={p.matches} rowKey={(r) => String(r.match_id)} />
      </div>
    </section>
  )
}
