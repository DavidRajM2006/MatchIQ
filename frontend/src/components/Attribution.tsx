import type { SourceRef } from '../api/types'

/** Dataset credit shown at the bottom of every page that displays imported data. */
export function Attribution({ source }: { source: SourceRef }) {
  return (
    <p className="border-t border-slate-200 pt-4 text-xs text-slate-500">
      <span className="font-medium">Source: {source.name}.</span> {source.attribution}
    </p>
  )
}
