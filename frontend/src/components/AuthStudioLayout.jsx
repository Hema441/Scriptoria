import {
  CalendarIcon,
  ClapperIcon,
  FilmScriptIcon,
  SparklesIcon,
} from './Icons'
import ThemeToggle from './ThemeToggle'

const STUDIO_HIGHLIGHTS = [
  {
    icon: SparklesIcon,
    title: 'Story Creation',
    detail: 'Loglines, beat sheets and narrative arcs.',
  },
  {
    icon: FilmScriptIcon,
    title: 'Screenplay Development',
    detail: 'Formatted scenes, characters and breakdowns.',
  },
  {
    icon: CalendarIcon,
    title: 'Production Planning',
    detail: 'Shoot schedules, costumes, props and reports.',
  },
]

export default function AuthStudioLayout({ onNavigate, children }) {
  return (
    <div className="min-h-screen bg-[#100B0C] text-white relative overflow-x-hidden flex items-center">
      {/* Full-screen original Production House film-studio photograph */}
      <div
        className="pointer-events-none fixed inset-0"
        style={{
          backgroundImage: "url('/images/auth-production-house.jpg')",
          backgroundSize: 'cover',
          backgroundPosition: 'center',
          backgroundRepeat: 'no-repeat',
        }}
      />

      {/* Cinematic dark & warm charcoal readability overlays (no blue/cyan) */}
      <div
        className="pointer-events-none fixed inset-0"
        style={{
          background:
            'linear-gradient(95deg, rgba(16, 11, 12, 0.86) 0%, rgba(16, 11, 12, 0.58) 48%, rgba(16, 11, 12, 0.78) 100%)',
        }}
      />
      <div
        className="pointer-events-none fixed inset-0"
        style={{
          background:
            'radial-gradient(circle at 20% 50%, rgba(148, 21, 232, 0.14) 0%, transparent 55%)',
        }}
      />

      <div className="relative z-10 w-full max-w-6xl mx-auto px-5 sm:px-8 py-8 lg:py-10">
        <div className="flex justify-end mb-4 lg:mb-2">
          <ThemeToggle />
        </div>
        <div className="flex flex-col lg:flex-row lg:items-center lg:justify-between gap-8 lg:gap-10">
          {/* LEFT SECTION (~55% desktop): Scriptoria Branding & Feature Cards */}
          <div className="w-full lg:w-[55%] space-y-6">
            {/* Top-left brand lockup */}
            <button
              type="button"
              onClick={() => onNavigate('landing')}
              className="inline-flex items-center gap-3.5 group cursor-pointer text-left"
            >
              <div className="w-11 h-11 rounded-xl bg-gradient-to-br from-[#9415E8] to-[#5E0D9E] flex items-center justify-center border border-[#C65B9D]/45 shadow-[0_0_24px_rgba(148,21,232,0.5)] group-hover:scale-105 transition-transform">
                <ClapperIcon className="w-5 h-5 text-white" />
              </div>
              <div className="h-9 w-px bg-[#E9B76B]/55" />
              <div>
                <span className="font-serif text-lg sm:text-xl font-semibold tracking-[0.14em] text-white block leading-tight">
                  SCRIPTORIA
                </span>
                <span className="text-[10px] uppercase tracking-[0.24em] text-[#C9C0C0] block mt-0.5">
                  FILM PRE-PRODUCTION STUDIO
                </span>
              </div>
            </button>

            {/* Hero title, tagline, decorative line, description */}
            <div className="space-y-3 pt-1">
              <h1 className="font-serif text-4xl sm:text-5xl xl:text-[3.5rem] font-semibold tracking-[0.04em] text-white leading-none">
                SCRIPTORIA
              </h1>
              <p className="font-serif text-lg sm:text-2xl text-white/95 tracking-wide">
                Where Every Idea Becomes a{' '}
                <span className="text-[#9415E8] drop-shadow-[0_0_16px_rgba(148,21,232,0.6)]">
                  Story
                </span>
              </p>
              <div className="h-[2px] w-20 rounded-full bg-gradient-to-r from-[#9415E8] via-[#C65B9D] to-[#E9B76B]" />
              <p className="text-sm sm:text-[15px] text-[#C9C0C0] leading-relaxed max-w-lg pt-1">
                An AI-powered film pre-production workspace for creating stories, screenplays
                and cinematic productions.
              </p>
            </div>

            {/* Three compact horizontal feature cards */}
            <div className="grid grid-cols-1 sm:grid-cols-3 gap-3.5 pt-2">
              {STUDIO_HIGHLIGHTS.map((item) => {
                const Icon = item.icon
                return (
                  <div
                    key={item.title}
                    className="h-full rounded-xl border border-[#E9B76B]/45 bg-[#171014]/75 backdrop-blur-md p-4 shadow-[0_0_24px_rgba(148,21,232,0.16)] transition-all duration-200 hover:border-[#E9B76B]/80 hover:shadow-[0_0_28px_rgba(148,21,232,0.28)]"
                  >
                    <div className="w-8 h-8 rounded-lg bg-[#9415E8]/20 border border-[#9415E8]/40 flex items-center justify-center text-[#9415E8] mb-3">
                      <Icon className="w-4 h-4 text-[#B854F7]" />
                    </div>
                    <h2 className="text-xs font-semibold text-white tracking-wide leading-snug">
                      {item.title}
                    </h2>
                    <p className="text-[11px] text-[#C9C0C0] mt-1.5 leading-relaxed">
                      {item.detail}
                    </p>
                  </div>
                )
              })}
            </div>
          </div>

          {/* RIGHT SECTION (~45% desktop): Glassmorphism Auth Card */}
          <div className="w-full lg:w-[45%] flex items-center justify-center lg:justify-end">
            <div
              className="w-full max-w-[430px] rounded-2xl border border-[#E9B76B]/60 bg-[#171014]/78 backdrop-blur-xl p-6 sm:p-8"
              style={{
                boxShadow:
                  '0 0 38px rgba(233, 183, 107, 0.16), 0 24px 60px rgba(16, 11, 12, 0.85)',
              }}
            >
              {children}
            </div>
          </div>
        </div>
      </div>
    </div>
  )
}
