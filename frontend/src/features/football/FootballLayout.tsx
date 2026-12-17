import { NavLink, Outlet } from 'react-router'

const tabClass = ({ isActive }: { isActive: boolean }) =>
  `border-b-2 px-1 pb-2 text-sm font-medium ${
    isActive ? 'border-emerald-600 text-emerald-800' : 'border-transparent text-slate-600 hover:text-slate-900'
  }`

/** Sub-navigation shared by every football page. */
export function FootballLayout() {
  return (
    <div className="space-y-6">
      <nav aria-label="Football" className="flex gap-x-5 border-b border-slate-200">
        <NavLink to="/football" end className={tabClass}>
          Matches
        </NavLink>
      </nav>
      <Outlet />
    </div>
  )
}
