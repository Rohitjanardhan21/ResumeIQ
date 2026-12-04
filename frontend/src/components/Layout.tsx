import { Outlet, NavLink } from 'react-router-dom'
import { FileText, BarChart2, Edit3, Download, Zap } from 'lucide-react'
import clsx from 'clsx'

const NAV_ITEMS = [
  { to: '/', label: 'Dashboard', icon: FileText, exact: true },
]

export default function Layout() {
  return (
    <div className="min-h-screen flex flex-col">
      {/* Top Nav */}
      <header className="border-b border-gray-800 bg-gray-950/80 backdrop-blur-sm sticky top-0 z-50">
        <div className="max-w-7xl mx-auto px-4 sm:px-6 lg:px-8 flex items-center justify-between h-16">
          {/* Logo */}
          <div className="flex items-center gap-2">
            <div className="w-8 h-8 bg-brand-600 rounded-lg flex items-center justify-center">
              <Zap className="w-4 h-4 text-white" />
            </div>
            <span className="text-lg font-bold text-white">
              Resume<span className="text-brand-400">IQ</span>
            </span>
          </div>

          {/* Nav */}
          <nav className="flex items-center gap-1">
            <NavLink
              to="/"
              end
              className={({ isActive }) =>
                clsx('btn-ghost text-sm flex items-center gap-2', isActive && 'text-brand-400 bg-brand-900/30')
              }
            >
              <FileText className="w-4 h-4" />
              Dashboard
            </NavLink>
          </nav>

          {/* Badge */}
          <div className="flex items-center gap-2">
            <span className="badge badge-blue">AI-Powered</span>
          </div>
        </div>
      </header>

      {/* Main */}
      <main className="flex-1 max-w-7xl mx-auto w-full px-4 sm:px-6 lg:px-8 py-8">
        <Outlet />
      </main>

      {/* Footer */}
      <footer className="border-t border-gray-800 py-4">
        <div className="max-w-7xl mx-auto px-4 sm:px-6 lg:px-8 flex items-center justify-between text-xs text-gray-600">
          <span>ResumeIQ — Upload → Analyze → Match → Optimize → Verify → Edit → Download</span>
          <span>No fabrication. All claims verified.</span>
        </div>
      </footer>
    </div>
  )
}
