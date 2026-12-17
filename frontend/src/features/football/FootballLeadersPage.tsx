import { Link, useSearchParams } from 'react-router'
import { useFootballCompetitions, useFootballLeaders } from '../../api/footballHooks'
import type { FootballLeader } from '../../api/types'
import { type Column, DataTable } from '../../components/DataTable'
import { EmptyState, ErrorState, Loading } from '../../components/Feedback'
import { Select } from '../../components/Select'
import { intParam, seasonOptions } from './seasonOptions'

// value = the figure the list is sorted by; per-90 lists need a minimum of minutes.
const SORTS = [
  { value: 'goals', label: 'Goals', digits: 0 },
  { value: 'assists', label: 'Assists', digits: 0 },
  { value: 'goals_assists', label: 'Goals + assists', digits: 0 },
  { value: 'xg', label: 'Expected goals (xG)', digits: 2 },
  { value: 'npxg', label: 'Non-penalty xG', digits: 2 },
  { value: 'shots', label: 'Shots', digits: 0 },
  { value: 'key_passes', label: 'Key passes', digits: 0 },
  { value: 'dribbles_completed', label: 'Dribbles completed', digits: 0 },
  { value: 'tackles_won', label: 'Tackles won', digits: 0 },
  { value: 'interceptions', label: 'Interceptions', digits: 0 },
  { value: 'passes_completed', label: 'Passes completed', digits: 0 },
  { value: 'through_balls', label: 'Through balls', digits: 0 },
  { value: 'carries', label: 'Carries', digits: 0 },
  { value: 'pressures', label: 'Pressures', digits: 0 },
  { value: 'ball_recoveries', label: 'Ball recoveries', digits: 0 },
  { value: 'clearances', label: 'Clearances', digits: 0 },
  { value: 'blocks', label: 'Blocks', digits: 0 },
  { value: 'aerials_won', label: 'Aerial duels won', digits: 0 },
  { value: 'fouls_won', label: 'Fouls won', digits: 0 },
  { value: 'saves', label: 'Goalkeeper saves', digits: 0 },
  { value: 'goals_per90', label: 'Goals per 90', digits: 2 },
  { value: 'assists_per90', label: 'Assists per 90', digits: 2 },
  { value: 'xg_per90', label: 'xG per 90', digits: 2 },
  { value: 'npxg_per90', label: 'Non-penalty xG per 90', digits: 2 },
  { value: 'key_passes_per90', label: 'Key passes per 90', digits: 2 },
  { value: 'pressures_per90', label: 'Pressures per 90', digits: 2 },
  { value: 'ball_recoveries_per90', label: 'Ball recoveries per 90', digits: 2 },
]

const MINUTES = [
  { value: '', label: 'Default minimum' },
  { value: '90', label: 'At least 90 minutes' },
  { value: '270', label: 'At least 270 minutes' },
  { value: '450', label: 'At least 450 minutes' },
]

export function FootballLeadersPage() {
  const [params, setParams] = useSearchParams()
  const sort = SORTS.some((s) => s.value === params.get('sort')) ? params.get('sort')! : 'goals'
  const seasonId = intParam(params.get('season'))
  const minMinutes = intParam(params.get('min'))
  const competitions = useFootballCompetitions()
  const leaders = useFootballLeaders({ sort, season_id: seasonId, min_minutes: minMinutes, limit: 50 })
  const spec = SORTS.find((s) => s.value === sort)!
  const isRate = sort.endsWith('_per90')

  function set(key: string, value: string) {
    const next = new URLSearchParams(params)
    if (value) next.set(key, value)
    else next.delete(key)
    setParams(next)
  }

  const columns: Column<FootballLeader>[] = [
    { key: 'r', header: '#', align: 'right', render: (r) => r.rank },
    {
      key: 'p',
      header: 'Player',
      render: (r) => (
        <Link to={`/football/players/${r.player.id}`} className="font-medium text-emerald-700 hover:underline">
          {r.player.name}
        </Link>
      ),
    },
    { key: 't', header: 'Team', render: (r) => r.team.name },
    { key: 'v', header: spec.label, align: 'right', render: (r) => <strong>{r.value.toFixed(spec.digits)}</strong> },
    { key: 'a', header: 'Apps', align: 'right', hint: 'Appearances', render: (r) => r.appearances },
    { key: 'm', header: 'Min', align: 'right', hint: 'Minutes played', render: (r) => r.minutes.toLocaleString() },
    { key: 'g', header: 'G', align: 'right', hint: 'Goals', render: (r) => r.goals },
    { key: 'as', header: 'A', align: 'right', hint: 'Assists', render: (r) => r.assists },
    { key: 'xg', header: 'xG', align: 'right', hint: 'Expected goals (StatsBomb)', render: (r) => r.xg.toFixed(2) },
    { key: 'sh', header: 'Sh', align: 'right', hint: 'Shots', render: (r) => r.shots },
  ]

  return (
    <div className="space-y-6">
      <div>
        <h1 className="text-2xl font-bold tracking-tight">Leaderboards</h1>
        <p className="mt-1 text-sm text-slate-600">
          Penalty shoot-outs are left out. Per-90 lists only include players with at least 270
          minutes unless you choose otherwise, so a goal in a ten-minute cameo does not top the table.
        </p>
      </div>
      <form className="flex flex-wrap gap-3" aria-label="Leaderboard options" onSubmit={(e) => e.preventDefault()}>
        <Select label="Statistic" showLabel value={sort} options={SORTS} onChange={(v) => set('sort', v)} />
        <Select
          label="Competition"
          showLabel
          value={seasonId ? String(seasonId) : ''}
          options={seasonOptions(competitions.data, 'All competitions')}
          onChange={(v) => set('season', v)}
        />
        <Select label="Minutes" showLabel value={minMinutes ? String(minMinutes) : ''} options={MINUTES} onChange={(v) => set('min', v)} />
      </form>
      {leaders.isPending ? (
        <Loading label="Loading leaderboard…" />
      ) : leaders.isError ? (
        <ErrorState error={leaders.error} onRetry={() => void leaders.refetch()} />
      ) : leaders.data.length === 0 ? (
        <EmptyState>{isRate ? 'No player has enough minutes for this list.' : 'Nobody has recorded this yet.'}</EmptyState>
      ) : (
        <div className={`rounded-lg border border-slate-200 bg-white ${leaders.isPlaceholderData ? 'opacity-60' : ''}`}>
          <DataTable caption={`${spec.label} leaderboard`} columns={columns} rows={leaders.data} rowKey={(r) => String(r.player.id)} />
        </div>
      )}
    </div>
  )
}
