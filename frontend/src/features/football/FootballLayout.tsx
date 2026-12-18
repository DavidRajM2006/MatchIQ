import { NavLink, Outlet, useNavigate } from 'react-router'
import { FootballPlayerSearch } from './FootballPlayerSearch'

const tabClass = ({ isActive }: { isActive: boolean }) =>
  `border-b-2 px-1 pb-2 text-sm font-medium ${
    isActive ? 'border-emerald-600 text-emerald-800' : 'border-transparent text-slate-600 hover:text-slate-900'
  }`

/** Sub-navigation shared by every football page. */
export function FootballLayout() {
  const navigate = useNavigate()
  return (
    <div className="space-y-6">
      <div className="flex flex-wrap items-end justify-between gap-4 border-b border-slate-200">
        <nav aria-label="Football" className="flex flex-wrap gap-x-5 gap-y-1">
          <NavLink to="/football" end className={tabClass}>
            Matches
          </NavLink>
          <NavLink to="/football/live" className={tabClass}>
            Live
          </NavLink>
          <NavLink to="/football/tournaments" className={tabClass}>
            Tournaments
          </NavLink>
          <NavLink to="/football/leaders" className={tabClass}>
            Leaderboards
          </NavLink>
          <NavLink to="/football/compare" className={tabClass}>
            Compare players
          </NavLink>
        </nav>
        <FootballPlayerSearch
          label="Find a football player"
          className="mb-2 w-full sm:w-64"
          onSelect={(p) => navigate(`/football/players/${p.id}`)}
        />
      </div>
      <Outlet />
    </div>
  )
}
