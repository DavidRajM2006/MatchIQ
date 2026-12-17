import { useState } from 'react'
import { Link } from 'react-router'
import { useFootball360, useFootballEvents } from '../../api/footballHooks'
import type { FootballEvent, FramePlayer, TeamRef } from '../../api/types'
import { ErrorState, Loading } from '../../components/Feedback'
import { FramePitch } from './charts/FramePitch'
import { displayMinute } from './clock'

// Every event of a match, with every field StatsBomb records for it: pick one to see its
// full details, and where the players stood (shot freeze frame, or the 360 frame).

const PAGE = 50
const PERIODS: Record<number, string> = { 1: '1st half', 2: '2nd half', 3: 'Extra time 1', 4: 'Extra time 2', 5: 'Shoot-out' }

interface Props {
  matchId: number
  home: TeamRef
  away: TeamRef
}

export function EventExplorer({ matchId, home, away }: Props) {
  const [type, setType] = useState('')
  const [teamId, setTeamId] = useState<number | undefined>()
  const [period, setPeriod] = useState<number | undefined>()
  const [offset, setOffset] = useState(0)
  const [selected, setSelected] = useState<FootballEvent | undefined>()
  const events = useFootballEvents(matchId, { type: type || undefined, team_id: teamId, period, limit: PAGE, offset })

  const reset = () => {
    setOffset(0)
    setSelected(undefined)
  }
  const select = 'rounded border border-slate-300 bg-white px-2 py-1 text-sm'

  return (
    <section aria-labelledby="events-h" className="space-y-3">
      <h2 id="events-h" className="text-lg font-semibold">Every event</h2>
      <p className="text-sm text-slate-600">
        Each pass, carry, pressure, duel, shot and more, with all of the details StatsBomb records. Pick an event to see them.
      </p>
      <div className="flex flex-wrap gap-2" role="group" aria-label="Filter events">
        <label className="text-sm">
          <span className="sr-only">Event type</span>
          <select className={select} value={type} onChange={(e) => { setType(e.target.value); reset() }}>
            <option value="">All event types</option>
            {Object.entries(events.data?.types ?? {})
              .sort((a, b) => b[1] - a[1])
              .map(([t, n]) => (
                <option key={t} value={t}>{t} ({n})</option>
              ))}
          </select>
        </label>
        <label className="text-sm">
          <span className="sr-only">Team</span>
          <select
            className={select}
            value={teamId ?? ''}
            onChange={(e) => { setTeamId(e.target.value ? Number(e.target.value) : undefined); reset() }}
          >
            <option value="">Both teams</option>
            <option value={home.id}>{home.name}</option>
            <option value={away.id}>{away.name}</option>
          </select>
        </label>
        <label className="text-sm">
          <span className="sr-only">Period</span>
          <select
            className={select}
            value={period ?? ''}
            onChange={(e) => { setPeriod(e.target.value ? Number(e.target.value) : undefined); reset() }}
          >
            <option value="">Whole match</option>
            {Object.entries(PERIODS).map(([p, label]) => (
              <option key={p} value={p}>{label}</option>
            ))}
          </select>
        </label>
      </div>

      {events.isPending ? (
        <Loading label="Loading events…" />
      ) : events.isError ? (
        <ErrorState error={events.error} onRetry={() => void events.refetch()} />
      ) : (
        <div className="grid gap-6 lg:grid-cols-2">
          <div className="space-y-2">
            <div className="max-h-[32rem] overflow-y-auto rounded border border-slate-200">
              <table className="w-full text-sm">
                <caption className="sr-only">Match events in order</caption>
                <thead className="sticky top-0 bg-slate-50 text-left text-slate-500">
                  <tr>
                    <th scope="col" className="px-2 py-1 font-medium">Time</th>
                    <th scope="col" className="px-2 py-1 font-medium">Event</th>
                    <th scope="col" className="px-2 py-1 font-medium">Player</th>
                    <th scope="col" className="px-2 py-1 font-medium">Outcome</th>
                  </tr>
                </thead>
                <tbody className="divide-y divide-slate-100">
                  {events.data.items.map((e) => (
                    <tr key={e.idx} className={selected?.idx === e.idx ? 'bg-emerald-50' : undefined}>
                      <td className="px-2 py-1 tabular-nums text-slate-500">
                        {displayMinute(e.period, e.minute)}:{String(e.second).padStart(2, '0')}
                      </td>
                      <td className="px-2 py-1">
                        <button
                          type="button"
                          className="text-left text-emerald-700 hover:underline"
                          aria-pressed={selected?.idx === e.idx}
                          onClick={() => setSelected(e)}
                        >
                          {e.type}
                        </button>
                        {e.has_360 && <span className="ml-1 text-xs text-slate-400" title="Has a 360 frame">360</span>}
                      </td>
                      <td className="px-2 py-1">{e.player?.name ?? <span className="text-slate-400">{e.team.name}</span>}</td>
                      <td className="px-2 py-1 text-slate-600">{e.outcome ?? ''}</td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
            <Pager total={events.data.total} offset={offset} onChange={(o) => { setOffset(o); setSelected(undefined) }} />
          </div>
          <div>{selected ? <EventDetail matchId={matchId} event={selected} /> : <p className="text-sm text-slate-500">Pick an event to see everything recorded about it.</p>}</div>
        </div>
      )}
    </section>
  )
}

function Pager({ total, offset, onChange }: { total: number; offset: number; onChange: (o: number) => void }) {
  const button = 'rounded border border-slate-300 px-2 py-1 text-sm disabled:opacity-40'
  return (
    <div className="flex items-center justify-between text-sm text-slate-600">
      <span>
        {total === 0 ? 'No events' : `${offset + 1}–${Math.min(offset + PAGE, total)} of ${total.toLocaleString()} events`}
      </span>
      <span className="flex gap-2">
        <button type="button" className={button} disabled={offset === 0} onClick={() => onChange(Math.max(0, offset - PAGE))}>
          Previous
        </button>
        <button type="button" className={button} disabled={offset + PAGE >= total} onClick={() => onChange(offset + PAGE)}>
          Next
        </button>
      </span>
    </div>
  )
}

interface RawFreezePlayer {
  location?: number[]
  teammate?: boolean
  player?: { id: number; name: string }
  position?: { name?: string }
}

/** A shot's freeze frame, as StatsBomb gives it inside the event. */
function shotFrame(event: FootballEvent): FramePlayer[] | null {
  const shot = event.details.shot as { freeze_frame?: RawFreezePlayer[] } | undefined
  if (!shot?.freeze_frame) return null
  return shot.freeze_frame
    .filter((f) => Array.isArray(f.location) && f.location.length >= 2)
    .map((f) => ({
      x: f.location![0],
      y: f.location![1],
      teammate: Boolean(f.teammate),
      keeper: f.position?.name === 'Goalkeeper',
      actor: false,
      player: f.player ? { id: f.player.id, name: f.player.name } : null,
      position: f.position?.name ?? null,
    }))
}

function EventDetail({ matchId, event }: { matchId: number; event: FootballEvent }) {
  const frame360 = useFootball360(matchId, event.has_360 ? event.idx : undefined)
  const freeze = shotFrame(event)
  const origin = event.x !== null && event.y !== null ? ([event.x, event.y] as [number, number]) : null
  const core: [string, string | null][] = [
    ['Time', `${PERIODS[event.period] ?? `Period ${event.period}`}, ${event.minute}:${String(event.second).padStart(2, '0')}`],
    ['Team', event.team.name],
    ['Position', event.position],
    ['Play pattern', event.play_pattern],
    ['Location', origin ? `${origin[0]}, ${origin[1]}` : null],
    ['End location', event.end_x !== null && event.end_y !== null ? `${event.end_x}, ${event.end_y}` : null],
    ['Outcome', event.outcome],
    ['Under pressure', event.under_pressure ? 'Yes' : null],
    ['Duration', event.duration !== null ? `${event.duration.toFixed(2)} s` : null],
  ]
  return (
    <article className="space-y-4 rounded-lg border border-slate-200 bg-white p-4" aria-label={`${event.type} details`}>
      <h3 className="font-semibold">
        {event.type}
        {event.player && (
          <>
            {' · '}
            <Link to={`/football/players/${event.player.id}`} className="text-emerald-700 hover:underline">{event.player.name}</Link>
          </>
        )}
      </h3>
      <dl className="grid grid-cols-[auto_1fr] gap-x-4 gap-y-1 text-sm">
        {core.filter(([, v]) => v).map(([k, v]) => (
          <div key={k} className="contents">
            <dt className="text-slate-500">{k}</dt>
            <dd>{v}</dd>
          </div>
        ))}
      </dl>
      <div>
        <h4 className="text-xs font-medium uppercase tracking-wide text-slate-500">All StatsBomb fields</h4>
        <DetailValue value={withoutFreezeFrame(event.details)} />
      </div>
      {freeze && freeze.length > 0 && (
        <FramePitch title="Freeze frame at the moment of the shot" players={freeze} origin={origin} teamName={event.team.name} />
      )}
      {event.has_360 &&
        (frame360.isPending ? (
          <Loading label="Loading 360 frame…" />
        ) : frame360.isError ? (
          <ErrorState error={frame360.error} onRetry={() => void frame360.refetch()} />
        ) : (
          <FramePitch
            title="360: every player the camera could see"
            players={frame360.data.players}
            visibleArea={frame360.data.visible_area}
            teamName={frame360.data.team.name}
          />
        ))}
    </article>
  )
}

/** The freeze frame is drawn as a pitch, so the field list leaves it out. */
function withoutFreezeFrame(details: Record<string, unknown>): Record<string, unknown> {
  const shot = details.shot as Record<string, unknown> | undefined
  if (!shot || !('freeze_frame' in shot)) return details
  const { freeze_frame: _omitted, ...rest } = shot
  return { ...details, shot: rest }
}

const label = (key: string) => key.replace(/_/g, ' ').replace(/^./, (c) => c.toUpperCase())

function isNamed(v: unknown): v is { name: string } {
  return typeof v === 'object' && v !== null && !Array.isArray(v) && typeof (v as { name?: unknown }).name === 'string' &&
    Object.keys(v).every((k) => k === 'id' || k === 'name')
}

function DetailValue({ value }: { value: unknown }) {
  if (value === null || value === undefined) return <span className="text-slate-400">–</span>
  if (typeof value === 'boolean') return <span>{value ? 'Yes' : 'No'}</span>
  if (typeof value === 'number' || typeof value === 'string') return <span className="break-all">{String(value)}</span>
  if (isNamed(value)) return <span>{value.name}</span>
  if (Array.isArray(value)) {
    if (value.every((v) => typeof v === 'number' || typeof v === 'string')) return <span className="break-all">{value.join(', ')}</span>
    return (
      <details>
        <summary className="cursor-pointer text-slate-600">{value.length} items</summary>
        <ol className="ml-4 list-decimal space-y-1">
          {value.map((v, i) => (
            <li key={i}><DetailValue value={v} /></li>
          ))}
        </ol>
      </details>
    )
  }
  const entries = Object.entries(value as Record<string, unknown>)
  return (
    <dl className="grid grid-cols-[auto_1fr] gap-x-4 gap-y-1 text-sm">
      {entries.map(([k, v]) => (
        <div key={k} className="contents">
          <dt className="text-slate-500">{label(k)}</dt>
          <dd className="min-w-0"><DetailValue value={v} /></dd>
        </div>
      ))}
    </dl>
  )
}
