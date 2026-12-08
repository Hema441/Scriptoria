import { useEffect, useMemo, useRef, useState } from 'react'

export const SUPPORTED_LANGUAGES = [
  'English',
  'Telugu',
  'Hindi',
  'Tamil',
  'Kannada',
  'Malayalam',
  'Bengali',
  'Marathi',
  'Spanish',
  'French',
  'Arabic',
  'Japanese',
]

export default function LanguageSelect({
  value = 'English',
  onChange,
  disabled = false,
}) {
  const [isOpen, setIsOpen] = useState(false)
  const [searchQuery, setSearchQuery] = useState('')
  const containerRef = useRef(null)

  const selectedValue = SUPPORTED_LANGUAGES.includes(value) ? value : 'English'

  useEffect(() => {
    function handleOutsideClick(event) {
      if (containerRef.current && !containerRef.current.contains(event.target)) {
        setIsOpen(false)
      }
    }
    function handleEscape(event) {
      if (event.key === 'Escape') {
        setIsOpen(false)
      }
    }
    document.addEventListener('mousedown', handleOutsideClick)
    document.addEventListener('keydown', handleEscape)
    return () => {
      document.removeEventListener('mousedown', handleOutsideClick)
      document.removeEventListener('keydown', handleEscape)
    }
  }, [])

  const filteredLanguages = useMemo(() => {
    const q = searchQuery.trim().toLowerCase()
    if (!q) return SUPPORTED_LANGUAGES
    return SUPPORTED_LANGUAGES.filter((lang) => lang.toLowerCase().includes(q))
  }, [searchQuery])

  function handleSelect(lang) {
    if (disabled) return
    onChange(lang)
    setIsOpen(false)
    setSearchQuery('')
  }

  return (
    <div ref={containerRef} className="relative">
      <button
        type="button"
        disabled={disabled}
        aria-expanded={isOpen}
        aria-haspopup="listbox"
        onClick={() => !disabled && setIsOpen((prev) => !prev)}
        className={`w-full rounded-xl border bg-[#07060b] px-3.5 py-2.5 text-sm text-left flex items-center justify-between gap-2 transition-colors ${
          disabled ? 'opacity-60 cursor-not-allowed' : 'cursor-pointer'
        } ${
          isOpen
            ? 'border-purple-500/80 ring-1 ring-purple-500/35 text-white'
            : 'border-zinc-800 hover:border-zinc-700 text-zinc-100'
        }`}
      >
        <span className="truncate font-medium">{selectedValue}</span>
        <svg
          viewBox="0 0 20 20"
          fill="none"
          stroke="currentColor"
          strokeWidth="1.75"
          className={`w-4 h-4 shrink-0 text-zinc-400 transition-transform duration-150 ${
            isOpen ? 'rotate-180 text-purple-300' : ''
          }`}
        >
          <path d="m5 7.5 5 5 5-5" strokeLinecap="round" strokeLinejoin="round" />
        </svg>
      </button>

      {isOpen && (
        <div className="absolute left-0 right-0 z-30 mt-2 rounded-2xl border border-purple-500/35 bg-[#120f1a] shadow-2xl overflow-hidden">
          <div className="p-2.5 border-b border-zinc-800/90">
            <input
              type="text"
              value={searchQuery}
              onChange={(e) => setSearchQuery(e.target.value)}
              placeholder="Search languages..."
              className="w-full rounded-lg border border-zinc-800 bg-[#07060b] px-3 py-1.5 text-xs text-zinc-100 placeholder-zinc-500 focus:outline-none focus:border-purple-500/70"
            />
          </div>

          <div role="listbox" className="max-h-60 overflow-y-auto p-2 space-y-1">
            {filteredLanguages.length === 0 ? (
              <p className="text-xs text-zinc-500 text-center py-3">No matching language.</p>
            ) : (
              filteredLanguages.map((lang) => {
                const isSelected = lang === selectedValue
                return (
                  <button
                    key={lang}
                    type="button"
                    role="option"
                    aria-selected={isSelected}
                    onClick={() => handleSelect(lang)}
                    className={`w-full flex items-center justify-between gap-2 rounded-lg border px-3 py-2 text-xs font-medium text-left transition-colors cursor-pointer ${
                      isSelected
                        ? 'border-purple-500/75 bg-purple-600/25 text-white'
                        : 'border-transparent bg-transparent text-zinc-300 hover:bg-zinc-900 hover:text-white'
                    }`}
                  >
                    <span>{lang}</span>
                    {isSelected && (
                      <svg
                        viewBox="0 0 16 16"
                        fill="none"
                        stroke="currentColor"
                        strokeWidth="2.2"
                        className="h-3.5 w-3.5 text-purple-300 shrink-0"
                      >
                        <path
                          d="M3.5 8.5 6.5 11.5 12.5 4.5"
                          strokeLinecap="round"
                          strokeLinejoin="round"
                        />
                      </svg>
                    )}
                  </button>
                )
              })
            )}
          </div>
        </div>
      )}
    </div>
  )
}
