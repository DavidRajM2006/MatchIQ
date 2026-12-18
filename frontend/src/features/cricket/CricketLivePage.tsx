import { useState } from 'react'
import { useLiveCricket } from '../../api/cricketHooks'
import type { LiveCricketMatch, LiveDay } from '../../api/types'
import { LiveScores, LiveStatus } from '../../components/LiveScores'
import { formatLocalTime } from '../../lib/format'

type Side = LiveCricketMatch['home']

function SideRow({ side }: { side: Side }) {
  const extra = [side.overs && `${side.overs} ov`, side.target && `target ${side.target}`].filter(Boolean).join(', ')
  return (
    <div className="flex items-baseline justify-between gap-4">
      <span className="font-medium">{side.name}</span>
      <span className="text-right tabular-nums">
        {extra && <span className="mr-2 text-xs text-slate-500">({extra})</span>}
        <span className="font-semibold">{side.score ?? '–'}</span>
      </span>
    </div>
  )
}

function Match({ match: m }: { match: LiveCricketMatch }) {
  return (
    <div className="space-y-1.5">
      <div className="flex flex-wrap items-center gap-x-2 gap-y-1 text-xs text-slate-500">
        <LiveStatus phase={m.phase}>{m.status}</LiveStatus>
        {m.format && <span>{m.format}</span>}
        {m.starts_at && <span>{formatLocalTime(m.starts_at)}</span>}
        {m.venue && <span>{m.venue}</span>}
      </div>
      <SideRow side={m.home} />
      <SideRow side={m.away} />
      {m.report && <p className="text-sm text-slate-600">{m.report}</p>}
    </div>
  )
}

export function CricketLivePage() {
  const [day, setDay] = useState<LiveDay>('today')
  return (
    <LiveScores
      title="Live cricket"
      day={day}
      onDay={setDay}
      query={useLiveCricket(day)}
      competitionOf={(m) => m.competition}
      renderMatch={(m) => <Match match={m} />}
    />
  )
}
