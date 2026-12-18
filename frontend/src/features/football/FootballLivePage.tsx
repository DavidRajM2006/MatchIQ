import { useState } from 'react'
import { useLiveFootball } from '../../api/footballHooks'
import type { LiveDay, LiveFootballMatch } from '../../api/types'
import { LiveScores, LiveStatus } from '../../components/LiveScores'
import { formatLocalTime } from '../../lib/format'

type Side = LiveFootballMatch['home']

function SideRow({ side }: { side: Side }) {
  return (
    <div className="flex items-baseline justify-between gap-4">
      <span className="font-medium">{side.name}</span>
      <span className="font-semibold tabular-nums">
        {side.goals ?? '–'}
        {side.penalties !== null && <span className="ml-1 text-xs text-slate-500">({side.penalties} pens)</span>}
      </span>
    </div>
  )
}

function Match({ match: m }: { match: LiveFootballMatch }) {
  return (
    <div className="space-y-1.5">
      <div className="flex flex-wrap items-center gap-x-2 gap-y-1 text-xs text-slate-500">
        <LiveStatus phase={m.phase}>
          {m.status}
          {m.minute !== null && ` ${m.minute}'`}
        </LiveStatus>
        {m.starts_at && <span>{formatLocalTime(m.starts_at)}</span>}
        {m.round && <span>{m.round}</span>}
      </div>
      <SideRow side={m.home} />
      <SideRow side={m.away} />
    </div>
  )
}

export function FootballLivePage() {
  const [day, setDay] = useState<LiveDay>('today')
  return (
    <LiveScores
      title="Live football"
      day={day}
      onDay={setDay}
      query={useLiveFootball(day)}
      competitionOf={(m) => (m.country ? `${m.country}: ${m.competition}` : m.competition)}
      renderMatch={(m) => <Match match={m} />}
    />
  )
}
