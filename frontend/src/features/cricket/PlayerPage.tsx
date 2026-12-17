import { Link, useParams } from 'react-router'
import { ApiError } from '../../api/client'
import { usePlayer, usePlayerInnings } from '../../api/cricketHooks'
import type { PlayerProfile } from '../../api/types'
import { Attribution } from '../../components/Attribution'
import { DataTable } from '../../components/DataTable'
import { EmptyState, ErrorState, Loading } from '../../components/Feedback'
import { SourceBadge } from '../../components/SourceBadge'
import { formatDate, GENDER_LABEL } from '../../lib/format'
import { BattingCareerTable, BowlingCareerTable, FieldingCareerTable } from './CareerTables'
import { FormChart } from './charts/FormChart'

export function PlayerPage() {
  const { playerId } = useParams()
  const id = Number(playerId)
  if (!Number.isInteger(id) || id < 1) {
    return <ErrorState error={new ApiError(404, `There is no player with id "${playerId}".`)} />
  }
  return <PlayerView key={id} id={id} />
}

function PlayerView({ id }: { id: number }) {
  const player = usePlayer(id)
  const innings = usePlayerInnings(id)

  if (player.isPending) return <Loading label="Loading player…" />
  if (player.isError) return <ErrorState error={player.error} onRetry={() => void player.refetch()} />
  const p = player.data

  return (
    <div className="space-y-6">
      <PlayerHeader player={p} />

      <section className="space-y-2" aria-labelledby="batting-h">
        <h2 id="batting-h" className="text-lg font-semibold">
          Batting
        </h2>
        {p.batting.length ? (
          <div className="rounded-lg border border-slate-200 bg-white">
            <BattingCareerTable rows={p.batting} />
          </div>
        ) : (
          <EmptyState>No batting innings recorded.</EmptyState>
        )}
      </section>

      <section className="space-y-2" aria-labelledby="bowling-h">
        <h2 id="bowling-h" className="text-lg font-semibold">
          Bowling
        </h2>
        {p.bowling.length ? (
          <div className="rounded-lg border border-slate-200 bg-white">
            <BowlingCareerTable rows={p.bowling} />
          </div>
        ) : (
          <EmptyState>Did not bowl in any recorded match.</EmptyState>
        )}
      </section>

      {p.fielding.length > 0 && (
        <section className="space-y-2" aria-labelledby="fielding-h">
          <h2 id="fielding-h" className="text-lg font-semibold">
            Fielding
          </h2>
          <div className="rounded-lg border border-slate-200 bg-white">
            <FieldingCareerTable rows={p.fielding} />
          </div>
        </section>
      )}

      {innings.isPending ? (
        <Loading label="Loading recent innings…" />
      ) : innings.isError ? (
        <ErrorState error={innings.error} onRetry={() => void innings.refetch()} />
      ) : (
        <>
          {innings.data.batting.length > 0 && <FormChart innings={innings.data.batting} />}
          {innings.data.bowling.length > 0 && (
            <section className="space-y-2" aria-labelledby="recent-bowl-h">
              <h2 id="recent-bowl-h" className="text-lg font-semibold">
                Recent bowling
              </h2>
              <div className="rounded-lg border border-slate-200 bg-white">
                <DataTable
                  caption="Recent bowling innings"
                  rows={innings.data.bowling}
                  rowKey={(r) => `${r.match_id}-${r.date}-${r.opponent.id}`}
                  columns={[
                    { key: 'd', header: 'Date', render: (r) => formatDate(r.date) },
                    {
                      key: 'v',
                      header: 'Opponent',
                      render: (r) => (
                        <Link to={`/cricket/matches/${r.match_id}`} className="text-emerald-700 hover:underline">
                          {r.opponent.name}
                        </Link>
                      ),
                    },
                    { key: 'f', header: 'Format', render: (r) => r.match_type },
                    { key: 'o', header: 'O', align: 'right', render: (r) => r.overs },
                    { key: 'm', header: 'M', align: 'right', render: (r) => r.maidens },
                    { key: 'r', header: 'R', align: 'right', render: (r) => r.runs },
                    { key: 'w', header: 'W', align: 'right', render: (r) => <strong>{r.wickets}</strong> },
                  ]}
                />
              </div>
            </section>
          )}
        </>
      )}

      <Attribution source={p.source} />
    </div>
  )
}

function PlayerHeader({ player: p }: { player: PlayerProfile }) {
  return (
    <div className="rounded-lg border border-slate-200 bg-white p-5">
      <div className="flex flex-wrap items-start justify-between gap-3">
        <div>
          <h1 className="text-2xl font-bold tracking-tight">{p.name}</h1>
          {(p.also_known_as.length > 0 || p.unique_name) && (
            <p className="mt-0.5 text-sm text-slate-600">
              {p.also_known_as.length > 0 && <>Also known as {p.also_known_as.join(', ')}</>}
              {p.unique_name && (
                <span className="text-slate-500">
                  {p.also_known_as.length > 0 ? ' · ' : ''}Listed as “{p.unique_name}” to tell apart from others with the same name
                </span>
              )}
            </p>
          )}
          <p className="mt-1 text-sm text-slate-600">
            {p.gender ? `${GENDER_LABEL[p.gender] ?? p.gender} cricket · ` : ''}
            {p.matches} {p.matches === 1 ? 'match' : 'matches'}
            {p.first_match && p.last_match
              ? ` · ${formatDate(p.first_match)} – ${formatDate(p.last_match)}`
              : ''}
          </p>
        </div>
        <div className="flex items-center gap-3">
          <SourceBadge kind={p.source.kind} />
          <Link
            to={`/cricket/compare?a=${p.id}`}
            className="rounded-md px-3 py-1.5 text-sm font-medium ring-1 ring-slate-300 hover:bg-slate-50"
          >
            Compare…
          </Link>
        </div>
      </div>
      {p.teams.length > 0 && (
        <ul className="mt-4 flex flex-wrap gap-2" aria-label="Teams">
          {p.teams.map((t) => (
            <li key={t.team.id} className="rounded-full bg-slate-100 px-3 py-1 text-xs text-slate-700">
              {t.team.name} <span className="text-slate-500">· {t.matches}</span>
            </li>
          ))}
        </ul>
      )}
      <p className="mt-4 text-xs text-slate-500">
        Figures cover the matches in Cricsheet's archive that MatchIQ has imported: international
        matches from about 2002 onwards and the IPL. A few matches are missing from the archive, and
        earlier careers are only partly covered, so totals can be slightly below official records.
        “All T20s” includes T20 internationals and league matches together.
      </p>
    </div>
  )
}
