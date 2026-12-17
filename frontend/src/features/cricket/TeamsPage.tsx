import { useState } from 'react'
import { Link, useSearchParams } from 'react-router'
import { useTeams, useVenues } from '../../api/hooks'
import { EmptyState, ErrorState, Loading } from '../../components/Feedback'
import { Select } from '../../components/Select'
import { GENDER_LABEL } from '../../lib/format'
import { GENDER_OPTIONS } from '../../lib/options'
import { useDebouncedValue } from '../../lib/useDebouncedValue'

function SearchBox({ label, value, onChange }: { label: string; value: string; onChange: (v: string) => void }) {
  return (
    <label className="flex flex-col gap-1 text-xs font-medium text-slate-600">
      {label}
      <input
        type="search"
        value={value}
        maxLength={60}
        onChange={(e) => onChange(e.target.value)}
        placeholder="Type at least 2 letters"
        className="w-64 rounded-md border border-slate-300 px-3 py-2 text-sm font-normal text-slate-900 shadow-sm focus:border-emerald-500 focus:outline-none focus:ring-1 focus:ring-emerald-500"
      />
    </label>
  )
}

/** Searches shorter than 2 characters are not sent (the API requires at least 2). */
function searchTerm(text: string): string | undefined {
  const t = text.trim()
  return t.length >= 2 ? t : undefined
}

export function TeamsPage() {
  const [params, setParams] = useSearchParams()
  const gender = params.get('gender') ?? 'male'
  const [text, setText] = useState('')
  const q = searchTerm(useDebouncedValue(text))
  const teams = useTeams(gender || undefined, q)

  return (
    <div className="space-y-6">
      <div>
        <h1 className="text-2xl font-bold tracking-tight">Teams</h1>
        <p className="mt-1 text-sm text-slate-600">International sides and franchises in the imported matches.</p>
      </div>
      <div className="flex flex-wrap items-end gap-3">
        <Select
          label="Competition"
          showLabel
          value={gender}
          options={GENDER_OPTIONS}
          onChange={(v) => setParams(v ? { gender: v } : { gender: '' })}
        />
        <SearchBox label="Team name" value={text} onChange={setText} />
      </div>
      {teams.isPending ? (
        <Loading />
      ) : teams.isError ? (
        <ErrorState error={teams.error} onRetry={() => void teams.refetch()} />
      ) : teams.data.length === 0 ? (
        <EmptyState>No teams match.</EmptyState>
      ) : (
        <ul className="grid gap-2 sm:grid-cols-2 lg:grid-cols-3">
          {teams.data.map((t) => (
            <li key={t.id}>
              <Link
                to={`/cricket/teams/${t.id}`}
                className="flex justify-between rounded-md border border-slate-200 bg-white px-4 py-2 text-sm hover:border-emerald-400"
              >
                <span className="font-medium">{t.name}</span>
                <span className="text-xs text-slate-500">{GENDER_LABEL[t.gender] ?? t.gender}</span>
              </Link>
            </li>
          ))}
        </ul>
      )}
    </div>
  )
}

export function VenuesPage() {
  const [text, setText] = useState('')
  const q = searchTerm(useDebouncedValue(text))
  const venues = useVenues(q)

  return (
    <div className="space-y-6">
      <div>
        <h1 className="text-2xl font-bold tracking-tight">Venues</h1>
        <p className="mt-1 text-sm text-slate-600">Grounds with imported matches, busiest first.</p>
      </div>
      <SearchBox label="Ground or city" value={text} onChange={setText} />
      {venues.isPending ? (
        <Loading />
      ) : venues.isError ? (
        <ErrorState error={venues.error} onRetry={() => void venues.refetch()} />
      ) : venues.data.length === 0 ? (
        <EmptyState>No venues match.</EmptyState>
      ) : (
        <ul className="divide-y divide-slate-200 overflow-hidden rounded-lg border border-slate-200 bg-white">
          {venues.data.map((v) => (
            <li key={v.id}>
              <Link to={`/cricket/venues/${v.id}`} className="flex flex-wrap justify-between gap-2 px-4 py-2.5 hover:bg-slate-50">
                <span>
                  <span className="font-medium">{v.name}</span>
                  {v.city && <span className="ml-2 text-sm text-slate-500">{v.city}</span>}
                </span>
                <span className="text-sm tabular-nums text-slate-600">{v.matches.toLocaleString()} matches</span>
              </Link>
            </li>
          ))}
        </ul>
      )}
    </div>
  )
}
