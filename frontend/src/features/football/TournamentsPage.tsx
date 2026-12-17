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
          Every competition season imported from StatsBomb Open Data. Pick one for its tables,
          knockout rounds and leading players. Some seasons hold only a selection of matches (one
          club&apos;s matches, or a final); they are marked as such.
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
          {competitions.data.map((c) => (
            <li key={c.id} className="rounded-lg border border-slate-200 bg-white p-5 shadow-sm">
              <p className="text-xs font-medium uppercase tracking-wide text-slate-500">
                {GENDER_LABEL[c.gender] ?? c.gender}
                {c.is_international ? ' · International' : c.country ? ` · ${c.country}` : ''}
              </p>
              <h2 className="mt-1 text-lg font-semibold">{c.name}</h2>
              <ul className="mt-2 space-y-1 text-sm">
                {c.seasons.map((s) => (
                  <li key={s.id} className="flex items-baseline justify-between gap-2">
                    <Link to={`/football/seasons/${s.id}`} className="text-emerald-700 hover:underline">
                      {s.name}
                    </Link>
                    <span className="text-xs text-slate-500">
                      {s.matches} {s.matches === 1 ? 'match' : 'matches'}
                      {s.complete ? '' : ' · selected'}
                    </span>
                  </li>
                ))}
              </ul>
            </li>
          ))}
        </ul>
      )}
    </div>
  )
}
