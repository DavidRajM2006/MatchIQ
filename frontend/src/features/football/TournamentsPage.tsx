import { Link } from 'react-router'
import { useFootballCompetitions } from '../../api/footballHooks'
import { EmptyState, ErrorState, Loading } from '../../components/Feedback'
import { GENDER_LABEL } from '../../lib/format'

export function TournamentsPage() {
  const competitions = useFootballCompetitions()
  return (
    <div className="space-y-6">
      <div>
        <h1 className="text-2xl font-bold tracking-tight">Tournaments</h1>
        <p className="mt-1 text-sm text-slate-600">
          Every competition season imported from StatsBomb Open Data. Pick one for its group tables,
          knockout rounds and leading players.
        </p>
      </div>
      {competitions.isPending ? (
        <Loading label="Loading tournaments…" />
      ) : competitions.isError ? (
        <ErrorState error={competitions.error} onRetry={() => void competitions.refetch()} />
      ) : competitions.data.length === 0 ? (
        <EmptyState>No football data imported yet.</EmptyState>
      ) : (
        <ul className="grid gap-4 sm:grid-cols-2 lg:grid-cols-3">
          {competitions.data.flatMap((c) =>
            c.seasons.map((s) => (
              <li key={s.id}>
                <Link
                  to={`/football/seasons/${s.id}`}
                  className="block rounded-lg border border-slate-200 bg-white p-5 shadow-sm transition hover:border-emerald-400 hover:shadow"
                >
                  <p className="text-xs font-medium uppercase tracking-wide text-slate-500">
                    {GENDER_LABEL[c.gender] ?? c.gender}
                    {c.is_international ? ' · International' : ''}
                  </p>
                  <h2 className="mt-1 text-lg font-semibold">
                    {c.name} {s.name}
                  </h2>
                  <p className="mt-1 text-sm text-slate-600">{s.matches} matches</p>
                </Link>
              </li>
            )),
          )}
        </ul>
      )}
    </div>
  )
}
