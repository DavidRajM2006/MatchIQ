import { Link, useParams } from 'react-router'
import { useFootballMatch, useFootballShots } from '../../api/footballHooks'
import type { FootballLineup, GoalEntry, LineupEntry, TeamManagers, TeamMatchStats, TimelineEntry } from '../../api/types'
import { ErrorState, Loading } from '../../components/Feedback'
import { SourceBadge } from '../../components/SourceBadge'
import { displayMinute } from './clock'
import { formatDate } from '../../lib/format'
import { ShotMap } from './charts/ShotMap'
import { XgTimeline } from './charts/XgTimeline'
import { EventExplorer } from './EventExplorer'
import { StatsBombCredit } from './StatsBombCredit'

export function FootballMatchPage() {
  const id = Number(useParams().matchId)
  const match = useFootballMatch(id)
  const shots = useFootballShots(id)

  if (match.isPending) return <Loading label="Loading match…" />
  if (match.isError) return <ErrorState error={match.error} onRetry={() => void match.refetch()} />
  const m = match.data

  return (
    <div className="space-y-8">
      <header className="space-y-2">
        <div className="flex flex-wrap items-center gap-2 text-sm text-slate-500">
          <span>
            <Link to={`/football/seasons/${m.season.id}`} className="hover:underline">
              {m.competition.name} {m.season.name}
            </Link>
            {m.stage ? ` · ${m.stage}` : ''}
            {m.group ? ` · ${m.group.toLowerCase().startsWith('group') ? m.group : `Group ${m.group}`}` : ''}
          </span>
          <SourceBadge kind={m.source.kind} />
        </div>
        <h1 className="text-2xl font-bold tracking-tight">
          <Link to={`/football/teams/${m.home_team.id}`} className="hover:underline">{m.home_team.name}</Link>{' '}
          <span className="tabular-nums">{m.home_score}–{m.away_score}</span>{' '}
          <Link to={`/football/teams/${m.away_team.id}`} className="hover:underline">{m.away_team.name}</Link>
        </h1>
        {m.home_penalties !== null && <p className="text-emerald-700">{m.summary}</p>}
        <p className="text-sm text-slate-500">
          {[
            formatDate(m.match_date),
            m.kick_off ? `kick-off ${m.kick_off.slice(0, 5)}` : null,
            m.venue ? `${m.venue.name}${m.venue_country ? `, ${m.venue_country}` : ''}` : null,
            m.referee ? `Referee: ${m.referee}${m.referee_country ? ` (${m.referee_country})` : ''}` : null,
          ]
            .filter(Boolean)
            .join(' · ')}
        </p>
        <Goals goals={m.goals} homeId={m.home_team.id} />
        <Managers teams={m.teams} />
      </header>

      <TeamStats stats={m.stats} />

      <Timeline entries={m.timeline} homeId={m.home_team.id} />

      {shots.isPending ? (
        <Loading label="Loading shots…" />
      ) : shots.isError ? (
        <ErrorState error={shots.error} onRetry={() => void shots.refetch()} />
      ) : shots.data.shots.length > 0 ? (
        <div className="grid gap-6 lg:grid-cols-2">
          <ShotMap shots={shots.data.shots} home={m.home_team} away={m.away_team} />
          <XgTimeline shots={shots.data.shots} home={m.home_team} away={m.away_team} />
        </div>
      ) : null}

      <section aria-labelledby="lineups-h" className="space-y-3">
        <h2 id="lineups-h" className="text-lg font-semibold">Lineups</h2>
        <div className="grid gap-6 md:grid-cols-2">
          {m.lineups.map((l) => (
            <Lineup key={l.team.id} lineup={l} />
          ))}
        </div>
      </section>

      {m.event_explorer && <EventExplorer matchId={m.id} home={m.home_team} away={m.away_team} />}
      {m.event_explorer && !m.has_360 && (
        <p className="text-xs text-slate-500">StatsBomb has no 360 player-tracking frames for this match.</p>
      )}

      <StatsBombCredit source={m.source} />
    </div>
  )
}

function Goals({ goals, homeId }: { goals: GoalEntry[]; homeId: number }) {
  if (goals.length === 0) return null
  const line = (g: GoalEntry) =>
    `${g.scorer?.name ?? 'Unknown'} ${displayMinute(g.period, g.minute)}${g.penalty ? ' (pen)' : ''}${g.own_goal ? ' (og)' : ''}`
  const side = (home: boolean) => goals.filter((g) => (g.team.id === homeId) === home)
  return (
    <div className="grid grid-cols-2 gap-4 text-sm text-slate-600" aria-label="Goals">
      <ul>{side(true).map((g) => <li key={`${g.period}-${g.minute}-${g.second}`}>⚽ {line(g)}</li>)}</ul>
      <ul className="text-right">{side(false).map((g) => <li key={`${g.period}-${g.minute}-${g.second}`}>{line(g)} ⚽</li>)}</ul>
    </div>
  )
}

const STAT_ROWS: { label: string; hint?: string; value: (s: TeamMatchStats) => string }[] = [
  { label: 'Expected goals (xG)', hint: 'Sum of StatsBomb xG over all shots', value: (s) => s.xg.toFixed(2) },
  { label: 'Shots', value: (s) => String(s.shots) },
  { label: 'Shots on target', value: (s) => String(s.shots_on_target) },
  { label: 'Possession', hint: 'Share of passes attempted', value: (s) => (s.possession === null ? '–' : `${s.possession}%`) },
  { label: 'Passes', value: (s) => String(s.passes) },
  { label: 'Pass accuracy', value: (s) => (s.pass_accuracy === null ? '–' : `${s.pass_accuracy}%`) },
  { label: 'Corners', value: (s) => String(s.corners) },
  { label: 'Fouls', value: (s) => String(s.fouls) },
  { label: 'Dribbles completed', value: (s) => String(s.dribbles_completed) },
  { label: 'Tackles won', value: (s) => String(s.tackles_won) },
  { label: 'Interceptions', value: (s) => String(s.interceptions) },
  { label: 'Clearances', value: (s) => String(s.clearances) },
  { label: 'Pressures', hint: 'Times a player closed down an opponent on the ball', value: (s) => String(s.pressures) },
  { label: 'Ball recoveries', value: (s) => String(s.ball_recoveries) },
  { label: 'Goalkeeper saves', value: (s) => String(s.saves) },
  { label: 'Yellow cards', value: (s) => String(s.yellow_cards) },
  { label: 'Red cards', value: (s) => String(s.red_cards) },
]

/** "433" -> "4-3-3" */
function formation(f: string | null): string | null {
  return f ? f.split('').join('-') : null
}

function Managers({ teams }: { teams: TeamManagers[] }) {
  if (teams.every((t) => t.managers.length === 0 && !t.formation)) return null
  const line = (t: TeamManagers) =>
    [formation(t.formation), t.managers.length ? `Manager: ${t.managers.map((m) => m.name + (m.country ? ` (${m.country})` : '')).join(', ')}` : null]
      .filter(Boolean)
      .join(' · ')
  return (
    <div className="grid grid-cols-2 gap-4 text-sm text-slate-600" aria-label="Formations and managers">
      {teams.map((t, i) => (
        <p key={t.team.id} className={i === 1 ? 'text-right' : undefined}>{line(t)}</p>
      ))}
    </div>
  )
}

const KIND_LABEL: Record<string, string> = {
  goal: '⚽ Goal',
  penalty_goal: '⚽ Penalty',
  own_goal: '⚽ Own goal',
  yellow_card: '🟨 Yellow card',
  second_yellow: '🟨🟥 Second yellow',
  red_card: '🟥 Red card',
  sub: '🔁 Substitution',
}

function Timeline({ entries, homeId }: { entries: TimelineEntry[]; homeId: number }) {
  if (entries.length === 0) return null
  const text = (t: TimelineEntry) => {
    if (t.kind === 'sub') return `${t.other?.name ?? 'Unknown'} on, ${t.player?.name ?? 'unknown'} off${t.detail ? ` (${t.detail})` : ''}`
    return `${t.player?.name ?? 'Unknown'}${t.detail ? ` (${t.detail})` : ''}`
  }
  return (
    <section aria-labelledby="timeline-h" className="space-y-3">
      <h2 id="timeline-h" className="text-lg font-semibold">Timeline</h2>
      <ol className="divide-y divide-slate-100 rounded-lg border border-slate-200 bg-white text-sm">
        {entries.map((t, i) => (
          <li key={i} className={`flex gap-3 px-3 py-1.5 ${t.team.id === homeId ? '' : 'flex-row-reverse text-right'}`}>
            <span className="w-12 shrink-0 tabular-nums text-slate-500">{displayMinute(t.period, t.minute)}</span>
            <span className="w-36 shrink-0">{KIND_LABEL[t.kind] ?? t.kind}</span>
            <span className="min-w-0 flex-1">{text(t)} <span className="text-slate-400">· {t.team.name}</span></span>
          </li>
        ))}
      </ol>
    </section>
  )
}

function TeamStats({ stats }: { stats: TeamMatchStats[] }) {
  const [home, away] = stats
  return (
    <section aria-labelledby="stats-h" className="space-y-3">
      <h2 id="stats-h" className="text-lg font-semibold">Team statistics</h2>
      <table className="w-full max-w-xl text-sm">
        <caption className="sr-only">Team statistics, penalty shoot-outs excluded</caption>
        <thead>
          <tr className="text-slate-500">
            <th scope="col" className="py-1 text-left font-medium">{home.team.name}</th>
            <th scope="col" className="py-1 text-center font-medium"><span className="sr-only">Statistic</span></th>
            <th scope="col" className="py-1 text-right font-medium">{away.team.name}</th>
          </tr>
        </thead>
        <tbody className="divide-y divide-slate-100">
          {STAT_ROWS.map((r) => (
            <tr key={r.label}>
              <td className="py-1.5 tabular-nums">{r.value(home)}</td>
              <th scope="row" className="py-1.5 text-center font-normal text-slate-600" title={r.hint}>{r.label}</th>
              <td className="py-1.5 text-right tabular-nums">{r.value(away)}</td>
            </tr>
          ))}
        </tbody>
      </table>
      <p className="text-xs text-slate-500">Penalty shoot-outs are not included in match statistics.</p>
    </section>
  )
}

function Lineup({ lineup }: { lineup: FootballLineup }) {
  const starters = lineup.players.filter((p) => p.started)
  const subs = lineup.players.filter((p) => !p.started)
  const row = (p: FootballLineup['players'][number]) => (
    <li key={p.player.id} className="flex justify-between gap-2 py-1">
      <span>
        <span className="inline-block w-7 text-right tabular-nums text-slate-500">{p.jersey_number ?? ''}</span>{' '}
        <Link to={`/football/players/${p.player.id}`} className="text-emerald-700 hover:underline">
          {p.player.name}
        </Link>
        {p.position && <span className="text-xs text-slate-500"> · {positions(p)}</span>}
        {p.cards.map((c, i) => (
          <span key={i} className="ml-1" title={`${c.card_type}${c.reason ? `: ${c.reason}` : ''}${c.clock ? ` (${c.clock})` : ''}`}>
            {c.card_type === 'Yellow Card' ? '🟨' : c.card_type === 'Second Yellow' ? '🟨🟥' : '🟥'}
            <span className="sr-only">{c.card_type}</span>
          </span>
        ))}
      </span>
      <span className="text-xs tabular-nums text-slate-500">{p.minutes === null ? 'unused' : `${p.minutes}′`}</span>
    </li>
  )
  return (
    <div className="rounded-lg border border-slate-200 bg-white p-4">
      <h3 className="font-semibold">{lineup.team.name}</h3>
      <ul className="mt-2 divide-y divide-slate-100 text-sm">{starters.map(row)}</ul>
      {subs.length > 0 && (
        <>
          <h4 className="mt-3 text-xs font-medium uppercase tracking-wide text-slate-500">Substitutes</h4>
          <ul className="divide-y divide-slate-100 text-sm">{subs.map(row)}</ul>
        </>
      )}
    </div>
  )
}

/** "Left Back → Left Wing" when the player moved during the match. */
function positions(p: LineupEntry): string {
  const names = p.positions.map((s) => s.position).filter((n, i, all) => i === 0 || n !== all[i - 1])
  return names.length > 1 ? names.join(' → ') : (p.position ?? '')
}
