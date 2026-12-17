import { useSources } from '../api/sharedHooks'
import { EmptyState, ErrorState, Loading } from '../components/Feedback'
import { SourceBadge } from '../components/SourceBadge'

export function SourcesPage() {
  const sources = useSources()
  return (
    <div className="space-y-6">
      <div>
        <h1 className="text-2xl font-bold tracking-tight">Data sources</h1>
        <p className="mt-1 max-w-2xl text-sm text-slate-600">
          MatchIQ never invents statistics. Every number comes from one of these datasets, and
          every page shows whether its data is <em>historical</em>, <em>live</em> or{' '}
          <em>sample</em> (synthetic demo data).
        </p>
      </div>
      {sources.isPending ? (
        <Loading />
      ) : sources.isError ? (
        <ErrorState error={sources.error} onRetry={() => void sources.refetch()} />
      ) : sources.data.length === 0 ? (
        <EmptyState>No datasets have been imported yet.</EmptyState>
      ) : (
        <ul className="space-y-4">
          {sources.data.map((s) => (
            <li key={s.id} className="rounded-lg border border-slate-200 bg-white p-5">
              <div className="flex flex-wrap items-center gap-3">
                <h2 className="text-lg font-semibold">{s.name}</h2>
                <SourceBadge kind={s.kind} />
              </div>
              <dl className="mt-3 space-y-1 text-sm">
                <div>
                  <dt className="inline font-medium">Licence: </dt>
                  <dd className="inline">{s.licence}</dd>
                </div>
                {s.url && (
                  <div>
                    <dt className="inline font-medium">Website: </dt>
                    <dd className="inline">
                      <a href={s.url} target="_blank" rel="noreferrer" className="text-emerald-700 underline">
                        {s.url}
                      </a>
                    </dd>
                  </div>
                )}
              </dl>
              <p className="mt-3 text-sm text-slate-600">{s.attribution}</p>
            </li>
          ))}
        </ul>
      )}
    </div>
  )
}
