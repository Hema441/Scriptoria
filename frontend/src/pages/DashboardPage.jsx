import Button from '../components/Button'
import ProjectCard from '../components/ProjectCard'
import {
  CalendarIcon,
  FilmScriptIcon,
  PlusIcon,
  PulseIcon,
  SparklesIcon,
} from '../components/Icons'

export default function DashboardPage({
  projects,
  activeProject,
  onSelectProject,
  onNavigate,
  isLoading,
  error,
  successMessage,
  onDismissSuccess,
  onRetry,
}) {
  const totalScenes = projects.reduce((sum, p) => sum + (p.scenesCount || 0), 0)
  const totalCharacters = projects.reduce((sum, p) => sum + (p.charactersCount || 0), 0)
  const totalShootDays = projects.reduce((sum, p) => sum + (p.shootDays || 0), 0)

  const stats = [
    { label: 'Active Productions', value: projects.length, accent: 'text-purple-300' },
    { label: 'Total Scenes Drafted', value: totalScenes, accent: 'text-violet-300' },
    { label: 'Cast & Characters', value: totalCharacters, accent: 'text-fuchsia-300' },
    { label: 'Scheduled Shoot Days', value: totalShootDays, accent: 'text-emerald-300' },
  ]

  return (
    <div className="space-y-8">
      <div className="flex flex-col sm:flex-row sm:items-end justify-between gap-4">
        <div>
          <p className="text-xs font-semibold uppercase tracking-[0.2em] text-purple-400">
            Studio Overview
          </p>
          <h1 className="font-display text-2xl sm:text-3xl font-bold text-white mt-1">
            Pre-Production Dashboard
          </h1>
          <p className="text-sm text-zinc-400 mt-1">
            Manage active slates, jump into your current screenplay, or launch a new project.
          </p>
        </div>

        <Button onClick={() => onNavigate('create')}>
          <PlusIcon className="w-4 h-4" />
          Create New Project
        </Button>
      </div>

      {successMessage && (
        <div
          role="status"
          className="rounded-xl border border-emerald-500/40 bg-emerald-950/35 px-4 py-3 text-sm text-emerald-200 flex items-center justify-between gap-3"
        >
          <span>{successMessage}</span>
          <button
            type="button"
            onClick={onDismissSuccess}
            className="text-xs text-emerald-300 hover:text-white cursor-pointer"
          >
            Dismiss
          </button>
        </div>
      )}

      {error && (
        <div
          role="alert"
          className="rounded-xl border border-rose-500/40 bg-rose-950/40 px-4 py-3 text-sm text-rose-200 flex items-center justify-between gap-3"
        >
          <span>{error}</span>
          <Button variant="secondary" size="sm" onClick={onRetry}>
            Retry
          </Button>
        </div>
      )}

      {/* Metrics */}
      <div className="grid grid-cols-2 lg:grid-cols-4 gap-4">
        {stats.map((stat) => (
          <div
            key={stat.label}
            className="rounded-2xl border border-zinc-800/80 bg-[#0d0b14] p-5"
          >
            <div className="text-xs text-zinc-400">{stat.label}</div>
            <div className={`font-display text-3xl font-bold mt-2 ${stat.accent}`}>
              {stat.value}
            </div>
          </div>
        ))}
      </div>

      {/* Quick Workspace Shortcuts */}
      <div className="rounded-2xl border border-purple-500/25 bg-gradient-to-r from-purple-950/30 via-[#0e0b18] to-[#0d0b14] p-5 flex flex-col lg:flex-row lg:items-center justify-between gap-4">
        <div>
          <span className="text-[11px] uppercase tracking-widest text-purple-400 font-semibold">
            Continue Working On
          </span>
          <h2 className="font-display text-xl font-semibold text-white mt-0.5">
            {activeProject?.title || 'No Project Selected'}
          </h2>
          <p className="text-xs text-zinc-400 mt-1">
            {activeProject
              ? `${activeProject.genre} · ${activeProject.format} · ${activeProject.stage}`
              : 'Create your first film project to begin pre-production.'}
          </p>
        </div>

        <div className="flex flex-wrap gap-2.5">
          <Button variant="secondary" size="sm" onClick={() => onNavigate('story')}>
            <SparklesIcon className="w-4 h-4 text-purple-400" />
            Story Generator
          </Button>
          <Button variant="secondary" size="sm" onClick={() => onNavigate('screenplay')}>
            <FilmScriptIcon className="w-4 h-4 text-purple-400" />
            Screenplay
          </Button>
          <Button variant="secondary" size="sm" onClick={() => onNavigate('analysis')}>
            <PulseIcon className="w-4 h-4 text-purple-400" />
            Scene Analysis
          </Button>
          <Button variant="secondary" size="sm" onClick={() => onNavigate('planner')}>
            <CalendarIcon className="w-4 h-4 text-purple-400" />
            Planner
          </Button>
        </div>
      </div>

      {/* Projects Grid */}
      <section className="space-y-4">
        <div className="flex items-center justify-between">
          <h2 className="font-display text-lg font-semibold text-white">Your Film Projects</h2>
          <span className="text-xs text-zinc-500">{projects.length} projects</span>
        </div>

        {isLoading ? (
          <div className="rounded-2xl border border-zinc-800/80 bg-[#0d0b14] p-8 text-center text-sm text-zinc-400">
            Loading projects from SQLite database...
          </div>
        ) : projects.length === 0 ? (
          <div className="rounded-2xl border border-dashed border-zinc-800 bg-[#0d0b14]/70 p-10 text-center space-y-3">
            <h3 className="font-display text-lg font-semibold text-white">
              No projects saved yet
            </h3>
            <p className="text-sm text-zinc-400 max-w-md mx-auto">
              Create your first film pre-production project to store it in SQLite and access it
              from your studio dashboard.
            </p>
            <div className="pt-2">
              <Button onClick={() => onNavigate('create')}>
                <PlusIcon className="w-4 h-4" />
                Create First Project
              </Button>
            </div>
          </div>
        ) : (
          <div className="grid grid-cols-1 md:grid-cols-2 xl:grid-cols-3 gap-5">
            {projects.map((project) => (
              <ProjectCard
                key={project.id}
                project={project}
                isActive={activeProject?.id === project.id}
                onOpen={(proj) => {
                  onSelectProject(proj.id)
                  onNavigate('screenplay')
                }}
              />
            ))}
          </div>
        )}
      </section>
    </div>
  )
}
