import { type ReactNode, useId, useState } from 'react'

export interface LegendItem {
  label: string
  color: string
}

interface Props {
  title: string
  description?: string
  legend?: LegendItem[]
  /** Accessible alternative: the same data as a table (also helps low-contrast colours). */
  table: ReactNode
  children: ReactNode
}

/** Frame for every chart: title, legend, and a Chart / Table toggle. */
export function ChartPanel({ title, description, legend, table, children }: Props) {
  const [view, setView] = useState<'chart' | 'table'>('chart')
  const headingId = useId()
  const tab = (v: 'chart' | 'table', label: string) => (
    <button
      type="button"
      aria-pressed={view === v}
      onClick={() => setView(v)}
      className={`px-2.5 py-1 text-xs font-medium ${
        view === v ? 'bg-slate-800 text-white' : 'bg-white text-slate-600 hover:bg-slate-50'
      }`}
    >
      {label}
    </button>
  )
  return (
    <section aria-labelledby={headingId} className="rounded-lg border border-slate-200 bg-white p-4">
      <div className="flex flex-wrap items-start justify-between gap-3">
        <div>
          <h3 id={headingId} className="font-semibold">
            {title}
          </h3>
          {description && <p className="mt-0.5 text-xs text-slate-500">{description}</p>}
        </div>
        <div className="flex overflow-hidden rounded-md ring-1 ring-slate-300">
          {tab('chart', 'Chart')}
          {tab('table', 'Table')}
        </div>
      </div>
      {legend && legend.length > 1 && view === 'chart' && (
        <ul className="mt-3 flex flex-wrap gap-x-4 gap-y-1 text-xs text-slate-700" aria-label="Legend">
          {legend.map((l) => (
            <li key={l.label} className="flex items-center gap-1.5">
              <span className="h-0.5 w-4 rounded" style={{ backgroundColor: l.color }} aria-hidden />
              {l.label}
            </li>
          ))}
        </ul>
      )}
      <div className="mt-3">{view === 'chart' ? children : table}</div>
    </section>
  )
}
