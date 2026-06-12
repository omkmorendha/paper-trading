import { NavLink, Outlet } from 'react-router-dom'

import Toaster from './Toaster'

const navItem = ({ isActive }: { isActive: boolean }) =>
  `microlabel px-4 py-4 border-b-2 transition-colors ${
    isActive
      ? 'border-accent !text-paper'
      : 'border-transparent hover:!text-ink-300'
  }`

export default function Layout() {
  return (
    <div className="min-h-screen">
      <header className="border-b border-ink-700 bg-ink-900/80 backdrop-blur sticky top-0 z-20">
        <div className="mx-auto flex max-w-6xl items-stretch gap-6 px-4">
          <NavLink to="/" className="flex items-center gap-2 py-3 pr-4">
            <span className="h-2 w-2 bg-accent live-dot" />
            <span className="font-display text-base font-extrabold tracking-tight">
              PAPER<span className="text-ink-400">/</span>TRADE
            </span>
          </NavLink>
          <nav className="flex items-stretch">
            <NavLink to="/" end className={navItem}>
              Dashboard
            </NavLink>
            <NavLink to="/trade" className={navItem}>
              Trade
            </NavLink>
            <NavLink to="/history" className={navItem}>
              History
            </NavLink>
          </nav>
          <div className="ml-auto hidden items-center sm:flex">
            <span className="microlabel">Simulated · no real money</span>
          </div>
        </div>
      </header>
      <main className="mx-auto max-w-6xl px-4 py-8">
        <Outlet />
      </main>
      <Toaster />
    </div>
  )
}
