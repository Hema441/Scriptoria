import Button from './Button'
import { Badge } from './FormElements'
import { ClapperIcon, MenuIcon, PlusIcon } from './Icons'
import ThemeToggle from './ThemeToggle'

export default function Navbar({
  activeProject,
  projects,
  onSelectProject,
  onNavigate,
  onToggleSidebar,
  backendStatus,
  currentUser,
  onLogout,
}) {
  return (
    <header className="sticky top-0 z-30 h-16 border-b border-zinc-800/80 bg-[#090710]/85 backdrop-blur-xl px-4 lg:px-6 flex items-center justify-between gap-4">
      <div className="flex items-center gap-3">
        <ThemeToggle />
        <button
          type="button"
          onClick={onToggleSidebar}
          aria-label="Toggle navigation"
          className="lg:hidden p-2 rounded-lg text-zinc-300 hover:bg-zinc-800/80 cursor-pointer"
        >
          <MenuIcon className="w-5 h-5" />
        </button>

        <button
          type="button"
          onClick={() => onNavigate('landing')}
          className="flex items-center gap-2.5 text-left cursor-pointer"
        >
          <div className="w-9 h-9 rounded-xl bg-gradient-to-br from-purple-600 to-violet-800 flex items-center justify-center shadow-md shadow-purple-950/60 border border-purple-400/30">
            <ClapperIcon className="w-5 h-5 text-white" />
          </div>
          <div className="hidden sm:block">
            <span className="font-display text-base font-bold tracking-wide text-white block leading-none">
              SCRIPTORIA
            </span>
            <span className="text-[11px] tracking-wide text-purple-300">
              Where Every Idea Becomes a Story
            </span>
          </div>
        </button>
      </div>

      <div className="flex items-center gap-3">
        <ThemeToggle />
        {activeProject && (
          <div className="hidden md:flex items-center gap-2 rounded-xl border border-zinc-800 bg-[#100d1a] px-3 py-1.5">
            <span className="text-[11px] uppercase tracking-wider text-zinc-500">Project</span>
            <select
              value={activeProject.id}
              onChange={(e) => onSelectProject(e.target.value)}
              className="bg-transparent text-xs font-medium text-zinc-100 focus:outline-none cursor-pointer"
            >
              {projects.map((p) => (
                <option key={p.id} value={p.id} className="bg-[#0e0c16] text-zinc-100">
                  {p.title}
                </option>
              ))}
            </select>
          </div>
        )}

        <Badge tone={backendStatus === 'ok' ? 'emerald' : 'amber'} className="hidden sm:inline-flex">
          <span
            className={`w-1.5 h-1.5 rounded-full ${
              backendStatus === 'ok' ? 'bg-emerald-400' : 'bg-amber-400'
            }`}
          />
          {backendStatus === 'ok' ? 'API Connected' : 'Sample Mode'}
        </Badge>

        <Button size="sm" onClick={() => onNavigate('create')}>
          <PlusIcon className="w-4 h-4" />
          <span className="hidden sm:inline">New Project</span>
        </Button>

        {currentUser && (
          <div className="hidden sm:flex items-center gap-2 pl-2 border-l border-zinc-800">
            <button
              type="button"
              onClick={() => onNavigate('profile')}
              className="text-xs font-medium text-zinc-200 hover:text-purple-300 px-2.5 py-1.5 rounded-lg hover:bg-zinc-900 transition-colors cursor-pointer"
            >
              {currentUser.fullName}
            </button>
            <Button size="sm" variant="ghost" onClick={onLogout}>
              Sign Out
            </Button>
          </div>
        )}
      </div>
    </header>
  )
}
