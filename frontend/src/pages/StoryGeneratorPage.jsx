import { useEffect, useState } from 'react'
import Button from '../components/Button'
import { Badge, FormField, Input, Select, Textarea } from '../components/FormElements'
import { SparklesIcon } from '../components/Icons'
import LanguageSelect from '../components/LanguageSelect'
import StorySpeechPlayer from '../components/StorySpeechPlayer'
import VoiceInputButton from '../components/VoiceInputButton'
import { fetchStories, generateStory } from '../services/api'

export default function StoryGeneratorPage({ activeProject }) {
  const [premise, setPremise] = useState(activeProject?.logline || '')
  const [structure, setStructure] = useState('Classic 3-Part Story (Beginning, Middle, End)')
  const [pacing, setPacing] = useState('Slow & Suspenseful (Builds Tension Gradually)')
  const [themes, setThemes] = useState('Friendship, courage, family')
  const [language, setLanguage] = useState(activeProject?.language || 'English')
  const [storyLanguage, setStoryLanguage] = useState(activeProject?.language || 'English')
  const [story, setStory] = useState(null)
  const [englishStory, setEnglishStory] = useState(null)
  const [activeStoryView, setActiveStoryView] = useState('selected')
  const [modelUsed, setModelUsed] = useState('')
  const [isGenerating, setIsGenerating] = useState(false)
  const [error, setError] = useState('')
  const [fieldError, setFieldError] = useState('')

  useEffect(() => {
    let cancelled = false
    if (typeof window !== 'undefined' && 'speechSynthesis' in window) {
      window.speechSynthesis.cancel()
    }
    if (!activeProject?.id) {
      setStory(null)
      setEnglishStory(null)
      setActiveStoryView('selected')
      setModelUsed('')
      return
    }

    setPremise(activeProject.logline || '')
    setLanguage(activeProject.language || 'English')
    fetchStories(activeProject.id)
      .then((savedStories) => {
        if (cancelled) return
        if (savedStories.length > 0) {
          setStory(savedStories[0].story)
          setEnglishStory(savedStories[0].englishStory || savedStories[0].story?.englishStory || null)
          setActiveStoryView('selected')
          setStoryLanguage(savedStories[0].language || activeProject.language || 'English')
          setModelUsed(savedStories[0].model || '')
        } else {
          setStory(null)
          setEnglishStory(null)
          setActiveStoryView('selected')
          setStoryLanguage(activeProject.language || 'English')
          setModelUsed('')
        }
      })
      .catch(() => {
        if (!cancelled) {
          setStory(null)
          setEnglishStory(null)
        }
      })

    return () => {
      cancelled = true
    }
  }, [activeProject?.id, activeProject?.logline])

  async function handleGenerate(e) {
    e.preventDefault()
    const trimmedPremise = premise.trim()
    if (!trimmedPremise) {
      setFieldError('Core premise / seed idea is required.')
      setError('Please enter your film premise before generating a story.')
      return
    }

    setFieldError('')
    setError('')
    if (typeof window !== 'undefined' && 'speechSynthesis' in window) {
      window.speechSynthesis.cancel()
    }
    setIsGenerating(true)

    try {
      const data = await generateStory({
        projectId: activeProject?.id || null,
        premise: trimmedPremise,
        structure,
        pacing,
        themes: themes.trim(),
        genre: activeProject?.genre || 'Drama',
        format: activeProject?.format || 'Feature Film',
        tone: activeProject?.tone || 'Cinematic, Atmospheric',
        language,
        projectTitle: activeProject?.title || '',
      })
      setStory(data.story)
      setEnglishStory(data.englishStory || data.story?.englishStory || null)
      setActiveStoryView('selected')
      setStoryLanguage(data.language || language)
      setModelUsed(data.model || '')
    } catch (err) {
      if (err.fieldErrors?.premise) {
        setFieldError(err.fieldErrors.premise)
      }
      setError(err.message || 'Unable to generate story right now. Please try again.')
    } finally {
      setIsGenerating(false)
    }
  }

  return (
    <div className="space-y-6">
      <div className="flex flex-col sm:flex-row sm:items-end justify-between gap-4">
        <div>
          <p className="text-xs font-semibold uppercase tracking-[0.2em] text-purple-400">
            Narrative Architecture
          </p>
          <h1 className="font-display text-2xl sm:text-3xl font-bold text-white mt-1">
            Story Generator
          </h1>
          <p className="text-sm text-zinc-400 mt-1">
            Shape your premise into a complete story treatment for{' '}
            <span className="text-purple-300 font-medium">
              {activeProject?.title || 'your film project'}
            </span>
            .
          </p>
        </div>

        <Badge tone={story ? 'emerald' : 'purple'}>
          {story ? `Groq AI · ${modelUsed || 'Generated'}` : 'Groq Cloud AI'}
        </Badge>
      </div>

      <div className="grid grid-cols-1 lg:grid-cols-12 gap-6">
        {/* Controls */}
        <form
          noValidate
          onSubmit={handleGenerate}
          className="lg:col-span-5 rounded-2xl border border-zinc-800/90 bg-[#0d0b14] p-6 space-y-5 h-fit"
        >
          <FormField label="Core Premise / Seed Idea *">
            <Textarea
              rows={4}
              value={premise}
              onChange={(e) => {
                setPremise(e.target.value)
                if (fieldError) setFieldError('')
                if (error) setError('')
              }}
              placeholder="Describe your central conflict or what-if hook..."
              className={fieldError ? 'border-rose-500/70' : ''}
            />
            <VoiceInputButton
              value={premise}
              onChange={(nextValue) => {
                setPremise(nextValue)
                if (fieldError) setFieldError('')
                if (error) setError('')
              }}
              disabled={isGenerating}
              className="mt-2"
            />
            {fieldError && (
              <span className="block text-xs text-rose-400 mt-1">{fieldError}</span>
            )}
          </FormField>

          <FormField label="Story Structure">
            <Select value={structure} onChange={(e) => setStructure(e.target.value)}>
              <option>Classic 3-Part Story (Beginning, Middle, End)</option>
              <option>Step-by-Step Hollywood Plot (15 Key Beats)</option>
              <option>5-Part Dramatic Rise &amp; Fall</option>
              <option>Flashbacks &amp; Multiple Perspectives</option>
            </Select>
          </FormField>

          <FormField label="Story Pace / Speed">
            <Select value={pacing} onChange={(e) => setPacing(e.target.value)}>
              <option>Slow &amp; Suspenseful (Builds Tension Gradually)</option>
              <option>Fast-Paced &amp; Action-Packed</option>
              <option>Calm &amp; Character-Focused</option>
            </Select>
          </FormField>

          <FormField label="Main Themes / Message">
            <Input
              value={themes}
              onChange={(e) => setThemes(e.target.value)}
              placeholder="e.g., Friendship, courage, family, justice"
            />
          </FormField>

          {activeProject ? (
            <div className="rounded-xl border border-zinc-800/80 bg-[#120f1c]/70 px-3.5 py-2.5 text-xs text-zinc-400">
              Using project context:{' '}
              <span className="text-zinc-200 font-medium">{activeProject.genre || 'Drama'}</span> ·{' '}
              <span className="text-purple-300 font-medium">
                {activeProject.format || 'Feature Film'}
              </span>{' '}
              · <span className="text-zinc-200">{language}</span>{' '}
              · <span className="text-zinc-300">{activeProject.tone || 'Cinematic'}</span>
            </div>
          ) : (
            <div className="rounded-xl border border-amber-500/30 bg-amber-950/20 px-3.5 py-2.5 text-xs text-amber-200/90">
              No project selected. Select or create a project so Story Generator uses its saved genre and format automatically.
            </div>
          )}

          <Button type="submit" className="w-full" disabled={isGenerating}>
            <SparklesIcon className="w-4 h-4" />
            {isGenerating ? 'Generating Story...' : 'Generate Story'}
          </Button>
        </form>

        {/* Generated Story Output */}
        <div className="lg:col-span-7 space-y-4">
          {error && (
            <div
              role="alert"
              className="rounded-2xl border border-rose-500/40 bg-rose-950/40 px-5 py-4 text-sm text-rose-200"
            >
              {error}
            </div>
          )}

          {isGenerating ? (
            <div className="rounded-2xl border border-purple-500/30 bg-[#0d0b14] p-10 text-center space-y-3">
              <div className="w-10 h-10 mx-auto rounded-xl bg-purple-500/15 border border-purple-500/30 flex items-center justify-center text-purple-300 animate-pulse">
                <SparklesIcon className="w-5 h-5" />
              </div>
              <h2 className="font-display text-lg font-semibold text-white">
                Crafting Your Story Treatment
              </h2>
              <p className="text-sm text-zinc-400 max-w-md mx-auto">
                Sending your premise and creative direction to Groq AI...
              </p>
            </div>
          ) : !story ? (
            <div className="rounded-2xl border border-dashed border-zinc-800 bg-[#0d0b14]/70 p-10 text-center space-y-3">
              <div className="w-10 h-10 mx-auto rounded-xl bg-purple-500/10 border border-purple-500/25 flex items-center justify-center text-purple-300">
                <SparklesIcon className="w-5 h-5" />
              </div>
              <h2 className="font-display text-lg font-semibold text-white">
                Ready for Story Generation
              </h2>
              <p className="text-sm text-zinc-400 max-w-md mx-auto">
                Enter your film premise and creative preferences on the left, then click{' '}
                <span className="text-purple-300 font-medium">Generate Story</span> to create a
                title, synopsis, three-act arc, plot points, themes, and characters.
              </p>
            </div>
          ) : (() => {
            const hasDualView = storyLanguage !== 'English' && Boolean(englishStory)
            const displayedStory =
              hasDualView && activeStoryView === 'english' ? englishStory : story
            const displayedLanguage =
              hasDualView && activeStoryView === 'english' ? 'English' : storyLanguage

            return (
            <div
              dir={displayedLanguage === 'Arabic' ? 'rtl' : 'ltr'}
              className="rounded-2xl border border-zinc-800/90 bg-[#0d0b14] p-6 sm:p-8 space-y-6"
            >
              {hasDualView && (
                <div dir="ltr" className="flex flex-wrap items-center justify-between gap-2 border-b border-zinc-800/80 pb-3">
                  <span className="text-xs text-zinc-400">Story Version</span>
                  <div className="inline-flex rounded-xl border border-zinc-800 bg-[#07060b] p-1 gap-1">
                    <button
                      type="button"
                      onClick={() => setActiveStoryView('selected')}
                      className={`px-3 py-1 rounded-lg text-xs font-medium transition-colors cursor-pointer ${
                        activeStoryView === 'selected'
                          ? 'bg-purple-600 text-white'
                          : 'text-zinc-400 hover:text-white'
                      }`}
                    >
                      {storyLanguage} Story
                    </button>
                    <button
                      type="button"
                      onClick={() => setActiveStoryView('english')}
                      className={`px-3 py-1 rounded-lg text-xs font-medium transition-colors cursor-pointer ${
                        activeStoryView === 'english'
                          ? 'bg-purple-600 text-white'
                          : 'text-zinc-400 hover:text-white'
                      }`}
                    >
                      English Story
                    </button>
                  </div>
                </div>
              )}

              {/* Title & Premise */}
              <div className="border-b border-zinc-800 pb-5 space-y-4">
                <div className="space-y-2">
                  <span className="text-[11px] font-semibold uppercase tracking-widest text-purple-400">
                    Generated Treatment · {displayedLanguage}
                  </span>
                  <h2 className="font-display text-2xl font-bold text-white">{displayedStory.title}</h2>
                  <p className="text-sm text-purple-200/90 leading-relaxed">{displayedStory.premise}</p>
                </div>
                <StorySpeechPlayer
                  story={displayedStory}
                  language={displayedLanguage}
                  disabled={isGenerating}
                />
              </div>

              {/* Synopsis */}
              <div className="space-y-2">
                <h3 className="text-xs font-semibold uppercase tracking-wider text-zinc-400">
                  Complete Story Synopsis
                </h3>
                <p className="text-sm text-zinc-200 leading-relaxed whitespace-pre-line">
                  {story.synopsis}
                </p>
              </div>

              {/* Beginning / Middle / Ending */}
              <div className="space-y-3">
                <h3 className="text-xs font-semibold uppercase tracking-wider text-zinc-400">
                  Narrative Arc
                </h3>
                <div className="grid grid-cols-1 gap-3">
                  {[
                    ['Beginning', story.acts?.beginning],
                    ['Middle', story.acts?.middle],
                    ['Ending', story.acts?.ending],
                  ].map(([label, text]) => (
                    <div
                      key={label}
                      className="rounded-xl border border-zinc-800/80 bg-[#120f1c]/80 p-4"
                    >
                      <div className="text-[11px] font-semibold uppercase tracking-wider text-purple-400 mb-1">
                        {label}
                      </div>
                      <p className="text-sm text-zinc-200 leading-relaxed">{text}</p>
                    </div>
                  ))}
                </div>
              </div>

              {/* Central Conflict & Themes */}
              <div className="grid grid-cols-1 md:grid-cols-2 gap-4">
                <div className="rounded-xl border border-zinc-800/80 bg-[#100d19] p-4 space-y-2">
                  <h3 className="text-xs font-semibold uppercase tracking-wider text-zinc-400">
                    Central Conflict
                  </h3>
                  <p className="text-sm text-zinc-200 leading-relaxed">
                    {story.centralConflict}
                  </p>
                </div>

                <div className="rounded-xl border border-zinc-800/80 bg-[#100d19] p-4 space-y-2.5">
                  <h3 className="text-xs font-semibold uppercase tracking-wider text-zinc-400">
                    Main Themes
                  </h3>
                  <div className="flex flex-wrap gap-2">
                    {(story.themes || []).map((theme, idx) => (
                      <Badge key={`${theme}-${idx}`} tone="purple">
                        {theme}
                      </Badge>
                    ))}
                  </div>
                </div>
              </div>

              {/* Main Plot Points */}
              <div className="space-y-3">
                <h3 className="text-xs font-semibold uppercase tracking-wider text-zinc-400">
                  Main Plot Points
                </h3>
                <ol className="space-y-2">
                  {(story.plotPoints || []).map((point, idx) => (
                    <li
                      key={idx}
                      className="flex items-start gap-3 rounded-xl border border-zinc-800/70 bg-[#120f1c]/60 px-4 py-3 text-sm text-zinc-200"
                    >
                      <span className="text-xs font-semibold text-purple-400 mt-0.5 shrink-0">
                        {String(idx + 1).padStart(2, '0')}
                      </span>
                      <span className="leading-relaxed">{point}</span>
                    </li>
                  ))}
                </ol>
              </div>

              {/* Suggested Characters */}
              <div className="space-y-3">
                <h3 className="text-xs font-semibold uppercase tracking-wider text-zinc-400">
                  Suggested Characters &amp; Roles
                </h3>
                <div className="grid grid-cols-1 sm:grid-cols-2 gap-3">
                  {(story.characters || []).map((char, idx) => (
                    <div
                      key={`${char.name}-${idx}`}
                      className="rounded-xl border border-zinc-800/80 bg-[#120f1c]/80 p-4 space-y-1.5"
                    >
                      <div className="flex items-center justify-between gap-2">
                        <span className="font-display text-sm font-semibold text-white">
                          {char.name}
                        </span>
                        <Badge tone="zinc">{char.role}</Badge>
                      </div>
                      <p className="text-xs text-zinc-300 leading-relaxed">
                        {char.description}
                      </p>
                    </div>
                  ))}
                </div>
              </div>
            </div>
            )
          })()}
        </div>
      </div>
    </div>
  )
}
