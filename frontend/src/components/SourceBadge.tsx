import type { DataKind } from '../api/types'

// Requirement 11: always make it obvious whether data is sample, historical or live.
const STYLES: Record<DataKind, { label: string; className: string; title: string }> = {
  historical: {
    label: 'Historical data',
    className: 'bg-sky-100 text-sky-800 ring-sky-300',
    title: 'Real, completed matches from an attributed dataset',
  },
  live: {
    label: 'Live data',
    className: 'bg-rose-100 text-rose-800 ring-rose-300',
    title: 'Fetched from a live feed; may still change',
  },
  sample: {
    label: 'Sample data',
    className: 'bg-amber-100 text-amber-900 ring-amber-300',
    title: 'Synthetic demo data — not real-world statistics',
  },
}

export function SourceBadge({ kind }: { kind: DataKind }) {
  const s = STYLES[kind]
  return (
    <span
      title={s.title}
      className={`inline-flex items-center rounded-full px-2.5 py-0.5 text-xs font-medium ring-1 ring-inset ${s.className}`}
    >
      {s.label}
    </span>
  )
}
