import { NavLink, Outlet, useNavigate } from 'react-router'
import { PlayerSearch } from './PlayerSearch'

const tabClass = ({ isActive }: { isActive: boolean }) =>
  `border-b-2 px-1 pb-2 text-sm font-medium ${
    isActive
      ? 'border-emerald-600 text-emerald-800'
      : 'border-transparent text-slate-600 hover:text-slate-900'
  }`

/** Sub-navigation shared by every cricket page. */
export function CricketLayout() {
  const navigate = useNavigate()
  return (
    <div className="space-y-6">
      <div className="flex flex-wrap items-end justify-between gap-4 border-b border-slate-200">
        <nav aria-label="Cricket" className="flex flex-wrap gap-x-5 gap-y-1">
          <NavLink to="/cricket" end className={tabClass}>
            Matches
          </NavLink>
          <NavLink to="/cricket/live" className={tabClass}>
            Live
          </NavLink>
          <NavLink to="/cricket/leaders" className={tabClass}>
            Leaderboards
          </NavLink>
          <NavLink to="/cricket/teams" className={tabClass}>
            Teams
          </NavLink>
          <NavLink to="/cricket/venues" className={tabClass}>
            Venues
          </NavLink>
          <NavLink to="/cricket/predictions" className={tabClass}>
            Predictions
          </NavLink>
          <NavLink to="/cricket/compare" className={tabClass}>
            Compare players
          </NavLink>
          <NavLink to="/cricket/head-to-head" className={tabClass}>
            Head-to-head
          </NavLink>
        </nav>
        <PlayerSearch
          label="Find a player"
          className="mb-2 w-full sm:w-64"
          onSelect={(p) => navigate(`/cricket/players/${p.id}`)}
        />
      </div>
      <Outlet />
    </div>
  )
}
