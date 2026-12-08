import { useTheme } from '../context/ThemeContext'
import { MoonIcon, SunIcon } from './Icons'

export default function ThemeToggle({ compact = false, className = '' }) {
  const { theme, isLight, toggleTheme } = useTheme()

  return (
    <button
      type="button"
      onClick={toggleTheme}
      aria-label={`Switch to ${isLight ? 'dark' : 'light'} mode`}
      title={`Current theme: ${isLight ? 'Light' : 'Dark'} Mode (click to switch)`}
      className={`inline-flex items-center gap-1.5 rounded-xl border px-2.5 py-1.5 text-xs font-medium transition-colors cursor-pointer ${
        isLight
          ? 'border-[#E2D9EA] bg-[#FFFFFF] text-[#24152D] hover:border-[#9415E8]/60 hover:bg-[#F0EBF4]'
          : 'border-zinc-800 bg-[#120f1c] text-zinc-200 hover:border-purple-500/60 hover:text-white'
      } ${className}`}
    >
      {isLight ? (
        <SunIcon className="w-3.5 h-3.5 text-[#B8863B]" />
      ) : (
        <MoonIcon className="w-3.5 h-3.5 text-purple-300" />
      )}
      {!compact && <span>{theme === 'light' ? 'Light' : 'Dark'}</span>}
    </button>
  )
}
