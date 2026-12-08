import {
  CalendarIcon,
  CameraDirectorIcon,
  CostumeIcon,
  DocumentReportIcon,
  EmotionIcon,
  FilmScriptIcon,
  GridIcon,
  PlusIcon,
  PropBoxIcon,
  PulseIcon,
  RelationshipGraphIcon,
  SparklesIcon,
  UsersIcon,
  WandVfxIcon,
} from './Icons'

const NAV_ITEMS = [
  { id: 'dashboard', label: 'Dashboard', icon: GridIcon },
  { id: 'create', label: 'Create Project', icon: PlusIcon },
  { id: 'story', label: 'Story Generator', icon: SparklesIcon },
  { id: 'screenplay', label: 'Screenplay Editor', icon: FilmScriptIcon },
  { id: 'characters', label: 'Characters', icon: UsersIcon },
  { id: 'relationships', label: 'Character Relationship Map', icon: RelationshipGraphIcon },
  { id: 'analysis', label: 'Scene Analysis', icon: PulseIcon },
  { id: 'emotion', label: 'Emotion Detector', icon: EmotionIcon },
  { id: 'director', label: 'AI Director Assistant', icon: CameraDirectorIcon },
  { id: 'vfx', label: 'VFX Analyzer', icon: WandVfxIcon },
  { id: 'costumes', label: 'Costume Planner', icon: CostumeIcon },
  { id: 'props', label: 'Prop Manager', icon: PropBoxIcon },
  { id: 'planner', label: 'Production Planner', icon: CalendarIcon },
  { id: 'report', label: 'Production Report', icon: DocumentReportIcon },
]

export default function Sidebar({
  activePage,
  onNavigate,
  isOpen,
  onClose,
  activeProject,
  currentUser,
  onLogout,
}) {
  return (
    <>
      {isOpen && (
        <div
          onClick={onClose}
          className="fixed inset-0 z-30 bg-black/70 backdrop-blur-sm lg:hidden"
        />
      )}

      <aside
        className={`fixed lg:static inset-y-0 left-0 z-40 w-64 shrink-0 border-r border-zinc-800/80 bg-[#090710] flex flex-col justify-between overflow-y-auto transition-transform duration-200 ${
          isOpen ? 'translate-x-0' : '-translate-x-full lg:translate-x-0'
        }`}
      >
        <div className="p-4 space-y-6">
          <div className="px-2 pt-1">
            <p className="text-[11px] font-semibold uppercase tracking-[0.18em] text-zinc-500">
              Studio Workspace
            </p>
          </div>

          <nav className="space-y-1">
            {NAV_ITEMS.map((item) => {
              const Icon = item.icon
              const isActive = activePage === item.id
              return (
                <button
                  key={item.id}
                  type="button"
                  onClick={() => {
                    onNavigate(item.id)
                    onClose()
                  }}
                  className={`w-full flex items-center gap-3 rounded-xl px-3.5 py-2.5 text-sm font-medium transition-all cursor-pointer ${
                    isActive
                      ? 'bg-purple-600/20 text-purple-200 border border-purple-500/40 shadow-sm shadow-purple-950/40'
                      : 'text-zinc-400 hover:text-zinc-100 hover:bg-zinc-900/70 border border-transparent'
                  }`}
                >
                  <Icon
                    className={`w-4 h-4 ${isActive ? 'text-purple-400' : 'text-zinc-500'}`}
                  />
                  {item.label}
                </button>
              )
            })}
          </nav>
        </div>

        <div className="p-4 border-t border-zinc-800/80 space-y-2.5">
          {activeProject && (
            <div className="rounded-xl border border-zinc-800/90 bg-[#0f0c19] p-3">
              <div className="text-[10px] uppercase tracking-wider text-purple-400 font-semibold">
                Active Production
              </div>
              <div className="text-sm font-medium text-white truncate mt-0.5">
                {activeProject.title}
              </div>
              <div className="text-xs text-zinc-400 mt-0.5">{activeProject.stage}</div>
            </div>
          )}

          {currentUser && (
            <button
              type="button"
              onClick={() => {
                onNavigate('profile')
                onClose()
              }}
              className={`w-full flex items-center justify-between px-3 py-2 rounded-lg text-xs transition-colors cursor-pointer ${
                activePage === 'profile'
                  ? 'bg-purple-600/20 text-purple-200 border border-purple-500/40'
                  : 'text-zinc-300 hover:text-white hover:bg-zinc-900/60'
              }`}
            >
              <span className="truncate font-medium">{currentUser.fullName}</span>
              <span className="text-[10px] text-purple-400 shrink-0 ml-2">Profile</span>
            </button>
          )}

          <div className="flex items-center justify-between gap-2">
            <button
              type="button"
              onClick={() => {
                onNavigate('landing')
                onClose()
              }}
              className="px-3 py-2 rounded-lg text-xs text-zinc-500 hover:text-zinc-300 hover:bg-zinc-900/60 transition-colors cursor-pointer"
            >
              ← Landing
            </button>

            {currentUser && (
              <button
                type="button"
                onClick={() => {
                  onClose()
                  onLogout()
                }}
                className="px-3 py-2 rounded-lg text-xs text-rose-400 hover:text-rose-300 hover:bg-rose-950/30 transition-colors cursor-pointer"
              >
                Sign Out
              </button>
            )}
          </div>
        </div>
      </aside>
    </>
  )
}
