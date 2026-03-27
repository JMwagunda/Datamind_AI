import { NavLink, Outlet, useNavigate } from 'react-router-dom'
import { LayoutDashboard, Upload, FlaskConical, BarChart3, Shield, LogOut, Brain, ChevronRight } from 'lucide-react'
import { useAuthStore } from '../../store/authStore'
import clsx from 'clsx'

const navItems = [
  { to: '/',         label: 'Dashboard',  icon: LayoutDashboard, end: true },
  { to: '/upload',   label: 'New Analysis', icon: Upload },
  { to: '/analysis', label: 'Jobs',        icon: FlaskConical },
  { to: '/reports',  label: 'Reports',     icon: BarChart3 },
]

export function Layout() {
  const { user, logout } = useAuthStore()
  const navigate = useNavigate()

  const handleLogout = async () => {
    await logout()
    navigate('/login')
  }

  return (
    <div className="flex h-screen bg-gray-950 text-white overflow-hidden">
      {/* ── Sidebar ─────────────────────────────────────────── */}
      <aside className="w-60 flex-shrink-0 flex flex-col bg-gray-950 border-r border-gray-800/60">
        {/* Logo */}
        <div className="px-5 pt-6 pb-5 border-b border-gray-800/60">
          <div className="flex items-center gap-3">
            <div className="w-8 h-8 bg-blue-500 rounded-lg flex items-center justify-center shadow-lg shadow-blue-500/30">
              <Brain className="w-4.5 h-4.5 text-white" strokeWidth={2.5} />
            </div>
            <div>
              <span className="text-sm font-bold text-white tracking-tight">DataMind</span>
              <span className="block text-[10px] text-gray-500 font-medium tracking-widest uppercase">AI Platform</span>
            </div>
          </div>
        </div>

        {/* Nav */}
        <nav className="flex-1 px-3 py-4 space-y-0.5 overflow-y-auto">
          {navItems.map(({ to, label, icon: Icon, end }) => (
            <NavLink
              key={to}
              to={to}
              end={end}
              className={({ isActive }) => clsx(
                'flex items-center gap-3 px-3 py-2.5 rounded-xl text-sm font-medium transition-all duration-150 group',
                isActive
                  ? 'bg-blue-500/10 text-blue-400 border border-blue-500/20'
                  : 'text-gray-500 hover:text-gray-300 hover:bg-gray-800/60'
              )}
            >
              {({ isActive }) => (
                <>
                  <Icon className={clsx('w-4 h-4 flex-shrink-0 transition-colors', isActive ? 'text-blue-400' : 'text-gray-600 group-hover:text-gray-400')} />
                  <span className="flex-1">{label}</span>
                  {isActive && <ChevronRight className="w-3 h-3 text-blue-500/60" />}
                </>
              )}
            </NavLink>
          ))}

          {user?.role === 'admin' && (
            <NavLink
              to="/admin"
              className={({ isActive }) => clsx(
                'flex items-center gap-3 px-3 py-2.5 rounded-xl text-sm font-medium transition-all duration-150 group',
                isActive
                  ? 'bg-purple-500/10 text-purple-400 border border-purple-500/20'
                  : 'text-gray-500 hover:text-gray-300 hover:bg-gray-800/60'
              )}
            >
              {({ isActive }) => (
                <>
                  <Shield className={clsx('w-4 h-4 flex-shrink-0', isActive ? 'text-purple-400' : 'text-gray-600 group-hover:text-gray-400')} />
                  <span className="flex-1">Admin</span>
                </>
              )}
            </NavLink>
          )}
        </nav>

        {/* User footer */}
        <div className="px-3 pb-4 border-t border-gray-800/60 pt-3">
          <div className="px-3 py-2 rounded-xl bg-gray-800/40">
            <div className="flex items-center gap-3">
              <div className="w-7 h-7 rounded-lg bg-gradient-to-br from-blue-500 to-purple-600 flex items-center justify-center text-xs font-bold text-white flex-shrink-0">
                {user?.full_name?.[0]?.toUpperCase() ?? '?'}
              </div>
              <div className="flex-1 min-w-0">
                <p className="text-xs font-semibold text-gray-300 truncate">{user?.full_name}</p>
                <p className="text-[10px] text-gray-600 truncate capitalize">{user?.role}</p>
              </div>
              <button onClick={handleLogout} title="Sign out"
                className="text-gray-600 hover:text-red-400 transition-colors">
                <LogOut className="w-3.5 h-3.5" />
              </button>
            </div>
          </div>
        </div>
      </aside>

      {/* ── Main content ─────────────────────────────────────── */}
      <main className="flex-1 overflow-y-auto">
        <Outlet />
      </main>
    </div>
  )
}
