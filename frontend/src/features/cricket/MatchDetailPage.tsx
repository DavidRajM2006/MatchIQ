import { Fragment, type ReactNode, useState } from 'react'
import { Link, useParams } from 'react-router'
import { ApiError } from '../../api/client'
import { useMatch, useMatchPredictions, useProgression, useScorecard } from '../../api/cricketHooks'
import type { MatchDetail } from '../../api/types'
import { Attribution } from '../../components/Attribution'
import { ErrorState, Loading } from '../../components/Feedback'
import { SourceBadge } from '../../components/SourceBadge'
import { formatDateRange, GENDER_LABEL } from '../../lib/format'
import { inningsTitle, matchFormat } from './formats'
import { ManhattanCharts, WormChart } from './charts/MatchCharts'
import { ProjectionChart, WinProbabilityChart } from './charts/PredictionCharts'
import { InningsCard } from './InningsCard'

export function MatchDetailPage() {
  const { matchId } = useParams()
  const id = Number(matchId)
  if (!Number.isInteger(id) || id < 1) {
    return <ErrorState error={new ApiError(404, `There is no match with id "${matchId}".`)} />
  }
  // key={id}: a different match gets fresh state (e.g. the selected innings tab).
  return <MatchDetailView key={id} id={id} />
}

function MatchDetailView({ id }: { id: number }) {
  const match = useMatch(id)
  const scorecard = useScorecard(id)
  const [selected, setSelected] = useState(0)

  if (match.isPending) return <Loading label="Loading match…" />
  if (match.isError) return <ErrorState error={match.error} onRetry={() => void match.refetch()} />
  const m = match.data

  return (
    <div className="space-y-6">
      <Link to="/cricket" className="text-sm text-slate-600 hover:text-slate-900">
        ← All matches
      </Link>
      <MatchHeader match={m} />

      <section aria-labelledby="scorecard-heading" className="space-y-4">
        <h2 id="scorecard-heading" className="text-lg font-semibold">
          Scorecard
        </h2>
        {scorecard.isPending ? (
          <Loading label="Loading scorecard…" />
        ) : scorecard.isError ? (
          <ErrorState error={scorecard.error} onRetry={() => void scorecard.refetch()} />
        ) : scorecard.data.innings.length === 0 ? (
          <p className="text-sm text-slate-500">No ball-by-ball data recorded for this match.</p>
        ) : (
          <>
            <div role="tablist" aria-label="Innings" className="flex flex-wrap gap-2">
              {scorecard.data.innings.map((inn, i) => (
                <button
                  key={inn.number}
                  type="button"
                  role="tab"
                  aria-selected={i === selected}
                  onClick={() => setSelected(i)}
                  className={`rounded-md px-3 py-1.5 text-sm font-medium ring-1 ${
                    i === selected
                      ? 'bg-emerald-600 text-white ring-emerald-600'
                      : 'bg-white text-slate-700 ring-slate-300 hover:bg-slate-50'
                  }`}
                >
                  {inningsTitle(inn)} {inn.total}/{inn.wickets}
                </button>
              ))}
            </div>
            <InningsCard innings={scorecard.data.innings[Math.min(selected, scorecard.data.innings.length - 1)]} />
          </>
        )}
      </section>

      <MatchCharts id={id} />

      {m.match_type === 'T20' && <MatchPredictionsSection id={id} />}

      <Attribution source={m.source} />
    </div>
  )
}

function MatchCharts({ id }: { id: number }) {
  const progression = useProgression(id)
  if (progression.isPending) return <Loading label="Loading charts…" />
  if (progression.isError) return <ErrorState error={progression.error} />
  // Super overs are one-over tie-breakers; they would distort the match charts.
  const innings = progression.data.innings.filter((i) => !i.is_super_over && i.overs.length > 0)
  if (innings.length === 0) return null
  return (
    <section aria-labelledby="charts-heading" className="space-y-4">
      <h2 id="charts-heading" className="text-lg font-semibold">
        Match charts
      </h2>
      <WormChart innings={innings} />
      <ManhattanCharts innings={innings} />
    </section>
  )
}

function MatchPredictionsSection({ id }: { id: number }) {
  const p = useMatchPredictions(id)
  // Predictions are an extra: if they are unavailable (e.g. models not trained), say so quietly.
  if (p.isPending) return null
  if (p.isError) {
    return <p className="text-xs text-slate-500">Predictions unavailable: {p.error.message}</p>
  }
  const d = p.data
  if (!d.eligible) return <p className="text-xs text-slate-500">No predictions for this match. {d.reason}</p>
  return (
    <section aria-labelledby="predictions-heading" className="space-y-4">
      <div>
        <h2 id="predictions-heading" className="text-lg font-semibold">
          Predictions <span className="ml-1 rounded bg-amber-100 px-1.5 py-0.5 text-xs font-medium text-amber-900">Statistical estimate</span>
        </h2>
        <p className="mt-1 text-sm text-slate-600">
          {d.in_training_data
            ? 'A replay: the model learned from this match, so the lines look more certain than a live forecast would. '
            : 'This match was not in the training data. '}
          <Link to="/cricket/predictions" className="text-emerald-700 hover:underline">
            How accurate are these?
          </Link>
        </p>
      </div>
      {d.first_innings.length > 0 && d.first_innings_team && d.first_innings_total !== null && (
        <ProjectionChart points={d.first_innings} team={d.first_innings_team.name} finalTotal={d.first_innings_total} />
      )}
      {d.chase.length > 0 && d.chasing_team && <WinProbabilityChart points={d.chase} team={d.chasing_team.name} />}
    </section>
  )
}

function MatchHeader({ match: m }: { match: MatchDetail }) {
  const toss = `${m.toss_winner.name} won the toss and chose to ${m.toss_decision}`
  return (
    <div className="rounded-lg border border-slate-200 bg-white p-5">
      <div className="flex flex-wrap items-start justify-between gap-3">
        <div>
          <p className="text-xs font-medium uppercase tracking-wide text-slate-500">
            {[m.event_name, m.event_match_number ? `Match ${m.event_match_number}` : null]
              .filter(Boolean)
              .join(' · ')}
          </p>
          <h1 className="mt-1 text-2xl font-bold tracking-tight">
            {m.teams.map((t, i) => (
              <Fragment key={t.id}>
                {i > 0 && ' vs '}
                <Link to={`/cricket/teams/${t.id}`} className="hover:text-emerald-700 hover:underline">
                  {t.name}
                </Link>
              </Fragment>
            ))}
          </h1>
        </div>
        <SourceBadge kind={m.source.kind} />
      </div>
      <p className="mt-3 font-medium text-emerald-700">{m.outcome.summary}</p>
      <dl className="mt-4 grid gap-x-6 gap-y-2 text-sm sm:grid-cols-2">
        <Fact label="Date">{formatDateRange(m.start_date, m.end_date)}</Fact>
        <Fact label="Format">
          {matchFormat(m)} · {GENDER_LABEL[m.gender] ?? m.gender}
          {m.scheduled_overs ? ` · ${m.scheduled_overs} overs` : ''}
        </Fact>
        <Fact label="Venue">
          {m.venue ? (
            <Link to={`/cricket/venues/${m.venue.id}`} className="text-emerald-700 hover:underline">
              {[m.venue.name, m.venue.city].filter(Boolean).join(', ')}
            </Link>
          ) : (
            '–'
          )}
        </Fact>
        <Fact label="Toss">{toss}</Fact>
        <Fact label="Season">{m.season}</Fact>
      </dl>
    </div>
  )
}

function Fact({ label, children }: { label: string; children: ReactNode }) {
  return (
    <div className="flex gap-2">
      <dt className="w-16 shrink-0 text-slate-500">{label}</dt>
      <dd>{children}</dd>
    </div>
  )
}
