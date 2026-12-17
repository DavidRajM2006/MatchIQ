import type { SourceRef } from '../../api/types'
import { Attribution } from '../../components/Attribution'

/**
 * The StatsBomb Public Data User Agreement (clause 1.4) asks that published analysis credits
 * StatsBomb with its logo. Put the official logo file from StatsBomb's media pack at
 * public/statsbomb-logo.png and it is shown here; until then the credit is text only.
 */
export function StatsBombCredit({ source }: { source: SourceRef }) {
  return (
    <div className="space-y-2">
      <p className="flex items-center gap-2 text-xs text-slate-500">
        <span>Data:</span>
        <img
          src="/statsbomb-logo.png"
          alt="StatsBomb"
          className="h-5 w-auto"
          onError={(e) => {
            const img = e.currentTarget
            img.replaceWith(Object.assign(document.createElement('strong'), { textContent: 'StatsBomb' }))
          }}
        />
      </p>
      <Attribution source={source} />
    </div>
  )
}
