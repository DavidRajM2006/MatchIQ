import { NavLink, Outlet } from 'react-router'

const navClass = ({ isActive }: { isActive: boolean }) =>
  `rounded-md px-3 py-2 text-sm font-medium ${
    isActive ? 'bg-emerald-50 text-emerald-800' : 'text-slate-600 hover:text-slate-900'
  }`

export function Layout() {
  return (
    <div className="flex min-h-screen flex-col">
      <header className="border-b border-slate-200 bg-white">
        <div className="mx-auto flex max-w-6xl items-center gap-6 px-4 py-3">
          <NavLink to="/" className="text-lg font-bold tracking-tight">
            Match<span className="text-emerald-600">IQ</span>
          </NavLink>
          <nav className="flex gap-1" aria-label="Main">
            <NavLink to="/cricket" className={navClass}>
              Cricket
            </NavLink>
            <span
              className="cursor-not-allowed px-3 py-2 text-sm font-medium text-slate-400"
              title="Coming in a later milestone"
            >
              Football
            </span>
            <NavLink to="/sources" className={navClass}>
              Data sources
            </NavLink>
          </nav>
        </div>
      </header>
      <main className="mx-auto w-full max-w-6xl flex-1 px-4 py-8">
        <Outlet />
      </main>
      <footer className="border-t border-slate-200 bg-white">
        <div className="mx-auto max-w-6xl px-4 py-4 text-xs text-slate-500">
          MatchIQ shows statistics derived from openly licensed datasets. See{' '}
          <NavLink to="/sources" className="underline hover:text-slate-700">
            Data sources
          </NavLink>{' '}
          for licences and attribution.
        </div>
      </footer>
    </div>
  )
}
