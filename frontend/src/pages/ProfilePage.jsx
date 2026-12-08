import Button from '../components/Button'
import { Badge } from '../components/FormElements'
import { ArrowRightIcon, MoonIcon, SunIcon, UsersIcon } from '../components/Icons'
import { useTheme } from '../context/ThemeContext'

export default function ProfilePage({ user, projectsCount = 0, onNavigate, onLogout }) {
  const { theme, setTheme } = useTheme()
  return (
    <div className="max-w-3xl mx-auto space-y-6">
      <div className="flex flex-col sm:flex-row sm:items-end justify-between gap-4">
        <div>
          <p className="text-xs font-semibold uppercase tracking-[0.2em] text-purple-400">
            Account Settings
          </p>
          <h1 className="font-display text-2xl sm:text-3xl font-bold text-white mt-1">
            User Profile
          </h1>
          <p className="text-sm text-zinc-400 mt-1">
            Your authenticated Scriptoria studio account information.
          </p>
        </div>

        <Button variant="secondary" onClick={() => onNavigate('dashboard')}>
          Back to Dashboard
          <ArrowRightIcon className="w-4 h-4" />
        </Button>
      </div>

      <div className="rounded-2xl border border-zinc-800/90 bg-[#0d0b14] p-6 sm:p-8 space-y-6">
        <div className="flex items-center gap-4 border-b border-zinc-800 pb-6">
          <div className="w-14 h-14 rounded-2xl bg-gradient-to-br from-purple-600 to-violet-800 flex items-center justify-center border border-purple-400/30 text-white">
            <UsersIcon className="w-7 h-7" />
          </div>
          <div>
            <h2 className="font-display text-xl font-bold text-white">
              {user?.fullName || 'Studio User'}
            </h2>
            <p className="text-sm text-zinc-400">{user?.email}</p>
            <Badge tone="emerald" className="mt-2">
              Authenticated Session
            </Badge>
          </div>
        </div>

        <div className="rounded-xl border border-zinc-800/80 bg-[#120f1c]/70 p-4 flex flex-wrap items-center justify-between gap-3">
          <div>
            <h3 className="text-sm font-semibold text-white">Appearance</h3>
            <p className="text-xs text-zinc-400">
              Choose between Dark Mode and Light Mode. Saved automatically in your browser.
            </p>
          </div>
          <div className="inline-flex rounded-xl border border-zinc-800 bg-[#07060b] p-1 gap-1">
            <button
              type="button"
              onClick={() => setTheme('dark')}
              className={`inline-flex items-center gap-1.5 rounded-lg px-3 py-1.5 text-xs font-medium cursor-pointer transition-colors ${
                theme === 'dark' ? 'bg-purple-600 text-white' : 'text-zinc-400 hover:text-white'
              }`}
            >
              <MoonIcon className="w-3.5 h-3.5" />
              Dark
            </button>
            <button
              type="button"
              onClick={() => setTheme('light')}
              className={`inline-flex items-center gap-1.5 rounded-lg px-3 py-1.5 text-xs font-medium cursor-pointer transition-colors ${
                theme === 'light' ? 'bg-purple-600 text-white' : 'text-zinc-400 hover:text-white'
              }`}
            >
              <SunIcon className="w-3.5 h-3.5" />
              Light
            </button>
          </div>
        </div>

        <div className="grid grid-cols-1 sm:grid-cols-2 gap-4 text-sm">
          <div className="rounded-xl border border-zinc-800/80 bg-[#120f1c]/70 p-4">
            <div className="text-xs text-zinc-400">Full Name</div>
            <div className="text-zinc-100 font-medium mt-1">{user?.fullName || '—'}</div>
          </div>

          <div className="rounded-xl border border-zinc-800/80 bg-[#120f1c]/70 p-4">
            <div className="text-xs text-zinc-400">Email Address</div>
            <div className="text-zinc-100 font-medium mt-1">{user?.email || '—'}</div>
          </div>

          <div className="rounded-xl border border-zinc-800/80 bg-[#120f1c]/70 p-4">
            <div className="text-xs text-zinc-400">Account Created</div>
            <div className="text-zinc-100 font-medium mt-1">
              {user?.createdAt || '—'}
            </div>
          </div>

          <div className="rounded-xl border border-zinc-800/80 bg-[#120f1c]/70 p-4">
            <div className="text-xs text-zinc-400">Owned Projects</div>
            <div className="text-purple-300 font-semibold mt-1">
              {projectsCount} {projectsCount === 1 ? 'Project' : 'Projects'}
            </div>
          </div>
        </div>

        <div className="pt-4 border-t border-zinc-800/80 flex items-center justify-between gap-3">
          <Button variant="ghost" onClick={() => onNavigate('dashboard')}>
            ← Return to Dashboard
          </Button>
          <Button variant="danger" onClick={onLogout}>
            Sign Out
          </Button>
        </div>
      </div>
    </div>
  )
}
