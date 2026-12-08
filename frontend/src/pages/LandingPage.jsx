import {
  ArrowRightIcon,
  CalendarIcon,
  ClapperIcon,
  FilmScriptIcon,
  PulseIcon,
  SparklesIcon,
  UsersIcon,
} from '../components/Icons'
import ThemeToggle from '../components/ThemeToggle'

const PIPELINE_STEPS = [
  {
    icon: SparklesIcon,
    title: 'Story Generator',
    desc: 'Shape loglines, beat sheets and narrative arcs.',
    page: 'story',
  },
  {
    icon: FilmScriptIcon,
    title: 'Screenplay Editor',
    desc: 'Write industry-formatted scenes with instant element styling.',
    page: 'screenplay',
  },
  {
    icon: UsersIcon,
    title: 'Character Management',
    desc: 'Track character motivations, character arcs and relationships.',
    page: 'characters',
  },
  {
    icon: PulseIcon,
    title: 'Scene Analysis',
    desc: 'Analyse pacing, emotional tension, lighting cues and scene requirements.',
    page: 'analysis',
  },
  {
    icon: CalendarIcon,
    title: 'Production Planner',
    desc: 'Organise shooting days, call times, locations and department readiness.',
    page: 'planner',
  },
]

export default function LandingPage({ onNavigate, currentUser }) {
  return (
    <div className="min-h-screen bg-[#100B0C] text-white overflow-x-hidden">
      {/* FULL-WIDTH CINEMATIC HERO SECTION */}
      <div className="relative min-h-[82vh] flex flex-col">
        {/* Exact attached film-production studio photograph */}
        <div
          className="pointer-events-none absolute inset-0"
          style={{
            backgroundImage: "url('/images/landing-production-studio.jpg')",
            backgroundSize: 'cover',
            backgroundPosition: 'center',
            backgroundRepeat: 'no-repeat',
          }}
        />

        {/* Dark cinematic overlays for readability while preserving warm studio lights */}
        <div
          className="pointer-events-none absolute inset-0"
          style={{
            background:
              'linear-gradient(180deg, rgba(16, 11, 12, 0.78) 0%, rgba(16, 11, 12, 0.56) 46%, rgba(16, 11, 12, 0.96) 100%)',
          }}
        />
        <div
          className="pointer-events-none absolute inset-0"
          style={{
            background:
              'radial-gradient(circle at 50% 38%, rgba(148, 21, 232, 0.14) 0%, transparent 62%)',
          }}
        />

        {/* TOP NAVIGATION BAR */}
        <header className="relative z-20 border-b border-[#E9B76B]/20 bg-[#100B0C]/60 backdrop-blur-md">
          <div className="max-w-6xl mx-auto px-5 sm:px-8 py-4 flex flex-wrap items-center justify-between gap-4">
            <button
              type="button"
              onClick={() => onNavigate('landing')}
              className="inline-flex items-center gap-3 group cursor-pointer text-left"
            >
              <div className="w-10 h-10 rounded-xl bg-gradient-to-br from-[#9415E8] to-[#5E0D9E] flex items-center justify-center border border-[#C65B9D]/45 shadow-[0_0_20px_rgba(148,21,232,0.45)] group-hover:scale-105 transition-transform">
                <ClapperIcon className="w-5 h-5 text-white" />
              </div>
              <div className="h-8 w-px bg-[#E9B76B]/50" />
              <div>
                <span className="font-serif text-base sm:text-lg font-semibold tracking-[0.14em] text-white block leading-tight">
                  SCRIPTORIA
                </span>
                <span className="text-[10px] uppercase tracking-[0.22em] text-[#C9C0C0] block mt-0.5">
                  FILM PRE-PRODUCTION STUDIO
                </span>
              </div>
            </button>

            <nav className="flex flex-wrap items-center gap-2.5 sm:gap-3">
              <ThemeToggle />
              {currentUser ? (
                <>
                  <button
                    type="button"
                    onClick={() => onNavigate('dashboard')}
                    className="px-3.5 py-2 rounded-xl text-xs sm:text-sm font-medium text-[#C9C0C0] hover:text-white hover:bg-white/5 transition-colors cursor-pointer"
                  >
                    Studio Dashboard
                  </button>
                  <button
                    type="button"
                    onClick={() => onNavigate('profile')}
                    className="px-3.5 py-2 rounded-xl text-xs sm:text-sm font-medium border border-[#E9B76B]/40 bg-[#171014]/80 text-white hover:border-[#E9B76B]/80 transition-colors cursor-pointer"
                  >
                    {currentUser.fullName}
                  </button>
                  <button
                    type="button"
                    onClick={() => onNavigate('create')}
                    className="px-4 py-2 rounded-xl text-xs sm:text-sm font-semibold text-white cursor-pointer transition-all hover:brightness-110 shadow-[0_6px_20px_rgba(148,21,232,0.35)]"
                    style={{
                      background: 'linear-gradient(90deg, #9415E8 0%, #C65B9D 52%, #E9B76B 100%)',
                    }}
                  >
                    New Project
                  </button>
                </>
              ) : (
                <>
                  <button
                    type="button"
                    onClick={() => onNavigate('login')}
                    className="px-4 py-2 rounded-xl text-xs sm:text-sm font-medium text-[#C9C0C0] hover:text-[#E9B76B] border border-transparent hover:border-[#E9B76B]/30 transition-all cursor-pointer"
                  >
                    Sign In
                  </button>
                  <button
                    type="button"
                    onClick={() => onNavigate('register')}
                    className="px-4 py-2 rounded-xl text-xs sm:text-sm font-semibold text-white cursor-pointer transition-all hover:brightness-110 shadow-[0_6px_20px_rgba(148,21,232,0.35)]"
                    style={{
                      background: 'linear-gradient(90deg, #9415E8 0%, #C65B9D 52%, #E9B76B 100%)',
                    }}
                  >
                    Create Account
                  </button>
                </>
              )}
            </nav>
          </div>
        </header>

        {/* HERO CONTENT */}
        <div className="relative z-10 flex-1 flex items-center">
          <div className="max-w-5xl mx-auto px-5 sm:px-8 py-16 sm:py-24 text-center space-y-6">
            <h1 className="font-serif text-4xl sm:text-6xl lg:text-[4.25rem] font-semibold tracking-[0.03em] text-white leading-[1.08] drop-shadow-[0_6px_28px_rgba(0,0,0,0.75)]">
              FROM FIRST SPARK TO
              <span className="block bg-gradient-to-r from-[#9415E8] via-[#C65B9D] to-[#E9B76B] bg-clip-text text-transparent">
                CAMERA-READY
              </span>
              BLUEPRINT
            </h1>

            <div className="mx-auto h-[2px] w-24 rounded-full bg-gradient-to-r from-[#9415E8] via-[#C65B9D] to-[#E9B76B]" />

            <p className="text-sm sm:text-lg text-[#C9C0C0] leading-relaxed max-w-2xl mx-auto">
              Scriptoria brings story development, screenplay drafting, character architecture,
              scene breakdowns, and production planning together in one cinematic workspace.
            </p>

            <div className="flex flex-col sm:flex-row items-stretch sm:items-center justify-center gap-3.5 sm:gap-4 pt-3">
              <button
                type="button"
                onClick={() => onNavigate('dashboard')}
                className="w-full sm:w-auto inline-flex items-center justify-center gap-2.5 rounded-xl px-7 py-3.5 text-sm font-semibold text-white cursor-pointer transition-all duration-200 hover:brightness-110 shadow-[0_10px_30px_rgba(148,21,232,0.4)]"
                style={{
                  background: 'linear-gradient(90deg, #9415E8 0%, #C65B9D 52%, #E9B76B 100%)',
                }}
              >
                Explore Scriptoria
                <ArrowRightIcon className="w-4 h-4" />
              </button>

              {currentUser ? (
                <button
                  type="button"
                  onClick={() => onNavigate('create')}
                  className="w-full sm:w-auto inline-flex items-center justify-center gap-2 rounded-xl border border-[#E9B76B]/55 bg-[#171014]/80 backdrop-blur-md px-7 py-3.5 text-sm font-semibold text-white hover:border-[#E9B76B] hover:bg-[#171014] transition-all cursor-pointer"
                >
                  Start a New Film Project
                </button>
              ) : (
                <button
                  type="button"
                  onClick={() => onNavigate('register')}
                  className="w-full sm:w-auto inline-flex items-center justify-center gap-2 rounded-xl border border-[#E9B76B]/55 bg-[#171014]/80 backdrop-blur-md px-7 py-3.5 text-sm font-semibold text-white hover:border-[#E9B76B] hover:bg-[#171014] transition-all cursor-pointer"
                >
                  Create Free Account
                </button>
              )}
            </div>
          </div>
        </div>
      </div>

      {/* FEATURE CARDS SECTION */}
      <main className="relative z-10 max-w-6xl mx-auto px-5 sm:px-8 pt-10 pb-24">
        <div className="flex flex-col sm:flex-row sm:items-end justify-between gap-4 border-t border-[#E9B76B]/25 pt-10 mb-8">
          <div>
            <p className="text-[11px] font-semibold uppercase tracking-[0.22em] text-[#E9B76B]">
              Pre-Production Modules
            </p>
            <h2 className="font-serif text-2xl sm:text-3xl font-semibold text-white mt-1.5">
              Built for Every Stage of Production
            </h2>
          </div>
          <p className="text-xs sm:text-sm text-[#C9C0C0] max-w-md">
            Select any department below to enter your studio workspace.
          </p>
        </div>

        <section className="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-3 gap-5">
          {PIPELINE_STEPS.map((step) => {
            const Icon = step.icon
            return (
              <div
                key={step.title}
                onClick={() => onNavigate(step.page)}
                className="group h-full rounded-2xl border border-[#E9B76B]/35 bg-[#171014]/85 backdrop-blur-md p-6 flex flex-col justify-between transition-all duration-200 cursor-pointer hover:border-[#E9B76B]/80 hover:shadow-[0_0_28px_rgba(148,21,232,0.24)]"
              >
                <div>
                  <div className="w-11 h-11 rounded-xl bg-[#9415E8]/15 border border-[#9415E8]/40 flex items-center justify-center mb-4 group-hover:scale-105 transition-transform">
                    <Icon className="w-5 h-5 text-[#B854F7]" />
                  </div>
                  <h3 className="font-serif text-xl font-semibold text-white group-hover:text-[#E9B76B] transition-colors">
                    {step.title}
                  </h3>
                  <p className="text-sm text-[#C9C0C0] leading-relaxed mt-2">{step.desc}</p>
                </div>
                <div className="mt-5 inline-flex items-center gap-1.5 text-xs font-medium text-[#E9B76B]/85 group-hover:text-[#E9B76B]">
                  Open Module <ArrowRightIcon className="w-3.5 h-3.5" />
                </div>
              </div>
            )
          })}

          <div className="h-full rounded-2xl border border-dashed border-[#E9B76B]/45 bg-[#171014]/75 backdrop-blur-md p-6 flex flex-col justify-between shadow-[0_0_24px_rgba(148,21,232,0.14)]">
            <div>
              <p className="text-[11px] font-semibold uppercase tracking-[0.2em] text-[#E9B76B]">
                Get Started
              </p>
              <h3 className="font-serif text-xl font-semibold text-white mt-2">
                Create Your Film Project
              </h3>
              <p className="text-sm text-[#C9C0C0] mt-2 leading-relaxed">
                Start a new pre-production slate in SQLite to generate stories, screenplays,
                character profiles, and shoot schedules.
              </p>
            </div>
            <button
              type="button"
              onClick={() => onNavigate(currentUser ? 'create' : 'login')}
              className="mt-6 w-fit inline-flex items-center gap-2 rounded-xl border border-[#E9B76B]/55 bg-[#100B0C]/80 px-4 py-2 text-xs font-semibold text-white hover:border-[#E9B76B] transition-colors cursor-pointer"
            >
              {currentUser ? 'New Project' : 'Sign In to Start'}{' '}
              <ArrowRightIcon className="w-3.5 h-3.5 text-[#E9B76B]" />
            </button>
          </div>
        </section>
      </main>
    </div>
  )
}
