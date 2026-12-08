import { Badge } from './FormElements'
import { ArrowRightIcon } from './Icons'

export default function ProjectCard({ project, isActive, onOpen }) {
  return (
    <article
      onClick={() => onOpen(project)}
      className={`group relative flex flex-col justify-between rounded-2xl border p-5 transition-all duration-200 cursor-pointer ${
        isActive
          ? 'border-purple-500/60 bg-gradient-to-b from-purple-950/30 to-[#0e0c18] shadow-lg shadow-purple-950/30'
          : 'border-zinc-800/90 bg-[#0d0b14]/90 hover:border-purple-500/40 hover:bg-[#110e1c]'
      }`}
    >
      <div>
        <div className="flex items-start justify-between gap-3 mb-3">
          <Badge tone="purple">{project.genre}</Badge>
          <span className="text-[11px] text-zinc-500">{project.updatedAt}</span>
        </div>

        <h3 className="font-display text-lg font-semibold text-white group-hover:text-purple-200 transition-colors">
          {project.title}
        </h3>
        <p className="text-xs text-zinc-400 mt-1">{project.format}</p>
        <p className="text-sm text-zinc-300/90 leading-relaxed mt-3 line-clamp-3">
          {project.logline}
        </p>
      </div>

      <div className="mt-5 pt-4 border-t border-zinc-800/80 space-y-3">
        <div>
          <div className="flex items-center justify-between text-xs mb-1.5">
            <span className="text-zinc-400">{project.stage}</span>
            <span className="text-purple-300 font-medium">{project.progress}%</span>
          </div>
          <div className="h-1.5 w-full rounded-full bg-zinc-800 overflow-hidden">
            <div
              className="h-full rounded-full bg-gradient-to-r from-purple-600 to-fuchsia-500"
              style={{ width: `${project.progress}%` }}
            />
          </div>
        </div>

        <div className="flex items-center justify-between text-xs text-zinc-400">
          <span>
            {project.scenesCount} scenes · {project.charactersCount} cast
          </span>
          <span className="inline-flex items-center gap-1 text-purple-300 font-medium group-hover:translate-x-0.5 transition-transform">
            Open <ArrowRightIcon className="w-3.5 h-3.5" />
          </span>
        </div>
      </div>
    </article>
  )
}
