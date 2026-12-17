import { Link } from 'react-router'

export function HomePage() {
  return (
    <div className="space-y-10">
      <section className="max-w-2xl">
        <h1 className="text-3xl font-bold tracking-tight sm:text-4xl">
          Football &amp; cricket analytics, built on open data.
        </h1>
        <p className="mt-4 text-slate-600">
          Explore matches, scorecards and player performances. Every number is derived from an
          attributed dataset, and every page tells you where its data came from.
        </p>
      </section>

      <section className="grid gap-4 sm:grid-cols-2">
        <Link
          to="/cricket"
          className="rounded-lg border border-slate-200 bg-white p-6 shadow-sm transition hover:border-emerald-400 hover:shadow"
        >
          <h2 className="text-lg font-semibold">Cricket →</h2>
          <p className="mt-2 text-sm text-slate-600">
            Men's and women's matches from Cricsheet: scorecards, player careers,
            leaderboards, teams, venues, head-to-heads and T20 predictions.
          </p>
        </Link>
        <Link
          to="/football"
          className="rounded-lg border border-slate-200 bg-white p-6 shadow-sm transition hover:border-emerald-400 hover:shadow"
        
        >
          <h2 className="text-lg font-semibold">Football →</h2>
          <p className="mt-2 text-sm text-slate-600">
            Tournaments from StatsBomb Open Data: group tables, results, shot maps, expected
            goals (xG), player statistics, leaderboards and comparisons.
          </p>
        </Link>
      </section>

      <Link
        to="/assistant"
        className="block rounded-lg border border-slate-200 bg-white p-6 shadow-sm transition hover:border-emerald-400 hover:shadow"
      >
        <h2 className="text-lg font-semibold">Ask MatchIQ →</h2>
        <p className="mt-2 text-sm text-slate-600">
          Ask in plain words (“Who scored most at Euro 2024?”) and an AI assistant answers
          from MatchIQ's own statistics, showing which data it used.
        </p>
      </Link>
    </div>
  )
}

export function NotFoundPage() {
  return (
    <div className="py-16 text-center">
      <h1 className="text-2xl font-bold">Page not found</h1>
      <p className="mt-2 text-slate-600">That page doesn't exist.</p>
      <Link to="/" className="mt-6 inline-block text-emerald-700 underline">
        Go home
      </Link>
    </div>
  )
}
