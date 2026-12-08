import { useEffect, useMemo, useRef, useState } from 'react'

export const TONE_MOOD_CATEGORIES = [
  {
    category: 'Emotional',
    options: ['Emotional', 'Melancholic', 'Heartwarming', 'Nostalgic', 'Tragic'],
  },
  {
    category: 'Intensity',
    options: ['Atmospheric', 'Tense', 'Suspenseful', 'Intense', 'Dark', 'Mysterious'],
  },
  {
    category: 'Energy',
    options: ['Energetic', 'Fast-paced', 'Calm', 'Slow-paced', 'Action-packed'],
  },
  {
    category: 'Style',
    options: ['Romantic', 'Humorous', 'Inspirational', 'Gritty', 'Dreamlike', 'Realistic'],
  },
]

export default function ToneMoodMultiSelect({
  selected = [],
  onChange,
  placeholder = 'Choose tone and mood...',
  disabled = false,
}) {
  const [isOpen, setIsOpen] = useState(false)
  const [searchQuery, setSearchQuery] = useState('')
  const containerRef = useRef(null)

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

  const filteredCategories = useMemo(() => {
    const q = searchQuery.trim().toLowerCase()
    if (!q) return TONE_MOOD_CATEGORIES
    return TONE_MOOD_CATEGORIES.map((group) => ({
      ...group,
      options: group.options.filter((opt) => opt.toLowerCase().includes(q)),
    })).filter((group) => group.options.length > 0)
  }, [searchQuery])

  function toggleOption(option) {
    if (disabled) return
    const next = selected.includes(option)
      ? selected.filter((item) => item !== option)
      : [...selected, option]
    onChange(next)
  }

  function removeOption(event, option) {
    event.stopPropagation()
    if (disabled) return
    onChange(selected.filter((item) => item !== option))
  }

  function handleClearAll() {
    if (disabled) return
    onChange([])
  }

  return (
    <div ref={containerRef} className="relative">
      {/* Closed / Trigger Field */}
      <div
        role="button"
        tabIndex={disabled ? -1 : 0}
        aria-expanded={isOpen}
        aria-haspopup="listbox"
        onClick={() => !disabled && setIsOpen((prev) => !prev)}
        onKeyDown={(e) => {
          if (!disabled && (e.key === 'Enter' || e.key === ' ')) {
            e.preventDefault()
            setIsOpen((prev) => !prev)
          }
        }}
        className={`min-h-[44px] w-full rounded-xl border bg-[#07060b] px-3 py-2 flex items-center justify-between gap-2 transition-colors ${
          disabled ? 'opacity-60 cursor-not-allowed' : 'cursor-pointer'
        } ${
          isOpen
            ? 'border-purple-500/80 ring-1 ring-purple-500/35'
            : 'border-zinc-800 hover:border-zinc-700'
        }`}
      >
        <div className="flex flex-wrap items-center gap-1.5 flex-1 min-w-0">
          {selected.length === 0 ? (
            <span className="text-sm text-zinc-500 px-0.5">{placeholder}</span>
          ) : (
            selected.map((mood) => (
              <span
                key={mood}
                className="inline-flex items-center gap-1.5 rounded-lg border border-purple-500/50 bg-purple-600/20 px-2.5 py-0.5 text-xs font-medium text-purple-100"
              >
                <span>{mood}</span>
                <button
                  type="button"
                  aria-label={`Remove ${mood}`}
                  onClick={(e) => removeOption(e, mood)}
                  className="rounded text-purple-300 hover:text-white hover:bg-purple-500/30 px-0.5 leading-none cursor-pointer transition-colors"
                >
                  ×
                </button>
              </span>
            ))
          )}
        </div>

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
      </div>

      {/* Dropdown Popover (hidden unless isOpen) */}
      {isOpen && (
        <div className="absolute left-0 right-0 z-30 mt-2 rounded-2xl border border-purple-500/35 bg-[#120f1a] shadow-2xl overflow-hidden">
          <div className="p-3 border-b border-zinc-800/90">
            <input
              type="text"
              value={searchQuery}
              onChange={(e) => setSearchQuery(e.target.value)}
              placeholder="Search moods..."
              className="w-full rounded-lg border border-zinc-800 bg-[#07060b] px-3 py-1.5 text-xs text-zinc-100 placeholder-zinc-500 focus:outline-none focus:border-purple-500/70"
            />
          </div>

          <div className="max-h-64 overflow-y-auto p-3 space-y-3.5">
            {filteredCategories.length === 0 ? (
              <p className="text-xs text-zinc-500 text-center py-4">
                No matching moods found.
              </p>
            ) : (
              filteredCategories.map((group) => (
                <div key={group.category} className="space-y-1.5">
                  <div className="text-[10px] font-semibold uppercase tracking-[0.16em] text-purple-300/90 px-1">
                    {group.category}
                  </div>
                  <div className="grid grid-cols-1 sm:grid-cols-2 gap-1.5">
                    {group.options.map((option) => {
                      const isSelected = selected.includes(option)
                      return (
                        <button
                          key={option}
                          type="button"
                          role="option"
                          aria-selected={isSelected}
                          onClick={() => toggleOption(option)}
                          className={`flex items-center gap-2.5 rounded-lg border px-2.5 py-2 text-xs text-left transition-all cursor-pointer ${
                            isSelected
                              ? 'border-purple-500/70 bg-purple-600/20 text-white'
                              : 'border-zinc-800/80 bg-[#0a0811] text-zinc-300 hover:border-zinc-700 hover:text-white'
                          }`}
                        >
                          <span
                            className={`flex h-4 w-4 shrink-0 items-center justify-center rounded border transition-colors ${
                              isSelected
                                ? 'border-purple-400 bg-purple-600 text-white'
                                : 'border-zinc-700 bg-zinc-900 text-transparent'
                            }`}
                          >
                            <svg
                              viewBox="0 0 16 16"
                              fill="none"
                              stroke="currentColor"
                              strokeWidth="2.2"
                              className="h-2.5 w-2.5"
                            >
                              <path
                                d="M3.5 8.5 6.5 11.5 12.5 4.5"
                                strokeLinecap="round"
                                strokeLinejoin="round"
                              />
                            </svg>
                          </span>
                          <span className="truncate">{option}</span>
                        </button>
                      )
                    })}
                  </div>
                </div>
              ))
            )}
          </div>

          <div className="flex items-center justify-between gap-2 border-t border-zinc-800/90 bg-[#0d0b14] px-3 py-2.5">
            <button
              type="button"
              onClick={handleClearAll}
              disabled={selected.length === 0}
              className="text-xs font-medium text-zinc-400 hover:text-white disabled:opacity-40 cursor-pointer disabled:cursor-not-allowed transition-colors"
            >
              Clear All
            </button>
            <button
              type="button"
              onClick={() => setIsOpen(false)}
              className="rounded-lg bg-purple-600 hover:bg-purple-500 px-3.5 py-1.5 text-xs font-semibold text-white cursor-pointer transition-colors"
            >
              Done
            </button>
          </div>
        </div>
      )}
    </div>
  )
}
