import { useEffect, useState } from 'react'
import Button from '../components/Button'
import { Badge, Input, Select, Textarea } from '../components/FormElements'
import { FilmScriptIcon, PlusIcon, SparklesIcon } from '../components/Icons'
import VoiceInputButton from '../components/VoiceInputButton'
import {
  fetchScreenplays,
  fetchStories,
  generateScreenplay,
  updateScreenplay,
} from '../services/api'

export default function ScreenplayEditorPage({
  activeProject,
  onNavigate,
  onProjectsUpdated,
}) {
  const [stories, setStories] = useState([])
  const [selectedStoryId, setSelectedStoryId] = useState('')
  const [screenplays, setScreenplays] = useState([])
  const [activeScreenplayId, setActiveScreenplayId] = useState(null)
  const [screenplayTitle, setScreenplayTitle] = useState('')
  const [scenes, setScenes] = useState([])
  const [selectedSceneId, setSelectedSceneId] = useState(null)
  const [modelUsed, setModelUsed] = useState('')

  const [newBlockType, setNewBlockType] = useState('action')
  const [newBlockText, setNewBlockText] = useState('')

  const [isLoading, setIsLoading] = useState(false)
  const [isGenerating, setIsGenerating] = useState(false)
  const [isSaving, setIsSaving] = useState(false)
  const [hasUnsavedChanges, setHasUnsavedChanges] = useState(false)
  const [error, setError] = useState('')
  const [successMessage, setSuccessMessage] = useState('')

  const activeScene = scenes.find((s) => s.id === selectedSceneId) || scenes[0] || null

  function applyScreenplay(sp) {
    if (!sp) {
      setActiveScreenplayId(null)
      setScreenplayTitle('')
      setScenes([])
      setSelectedSceneId(null)
      setModelUsed('')
      setHasUnsavedChanges(false)
      return
    }
    setActiveScreenplayId(sp.id)
    setScreenplayTitle(sp.title || '')
    const loadedScenes = Array.isArray(sp.scenes) ? sp.scenes : []
    setScenes(loadedScenes)
    setSelectedSceneId(loadedScenes[0]?.id || null)
    setModelUsed(sp.model || '')
    setHasUnsavedChanges(false)
  }

  useEffect(() => {
    let cancelled = false
    if (!activeProject?.id) {
      setStories([])
      setSelectedStoryId('')
      setScreenplays([])
      applyScreenplay(null)
      return
    }

    setIsLoading(true)
    setError('')
    setSuccessMessage('')

    Promise.all([
      fetchStories(activeProject.id),
      fetchScreenplays(activeProject.id),
    ])
      .then(([loadedStories, loadedScreenplays]) => {
        if (cancelled) return
        setStories(loadedStories)
        setSelectedStoryId(loadedStories[0]?.id ? String(loadedStories[0].id) : '')
        setScreenplays(loadedScreenplays)
        applyScreenplay(loadedScreenplays[0] || null)
      })
      .catch((err) => {
        if (!cancelled) {
          setError(err.message || 'Failed to load saved stories or screenplays.')
        }
      })
      .finally(() => {
        if (!cancelled) setIsLoading(false)
      })

    return () => {
      cancelled = true
    }
  }, [activeProject?.id])

  async function handleGenerateScreenplay() {
    if (!activeProject?.id) {
      setError('Please select or create a project first.')
      return
    }
    if (!selectedStoryId) {
      setError(
        'No generated story is available for this project. Generate a story first in the Story Generator.',
      )
      return
    }

    setIsGenerating(true)
    setError('')
    setSuccessMessage('')

    try {
      const result = await generateScreenplay({
        projectId: activeProject.id,
        storyId: Number(selectedStoryId),
        preferences: {
          format: activeProject.format,
          tone: activeProject.tone,
          language: activeProject.language || 'English',
        },
      })
      const created = result.screenplay
      setScreenplays((prev) => [created, ...prev])
      applyScreenplay(created)
      setSuccessMessage(
        `Screenplay "${created.title}" generated with Groq AI and saved to SQLite.`,
      )
      if (onProjectsUpdated) onProjectsUpdated()
    } catch (err) {
      setError(err.message || 'Unable to generate screenplay right now.')
    } finally {
      setIsGenerating(false)
    }
  }

  async function handleSaveChanges() {
    if (!activeScreenplayId) return
    if (!screenplayTitle.trim()) {
      setError('Screenplay title cannot be empty.')
      return
    }

    setIsSaving(true)
    setError('')
    setSuccessMessage('')

    try {
      const result = await updateScreenplay(activeScreenplayId, {
        title: screenplayTitle.trim(),
        scenes,
      })
      const saved = result.screenplay
      setScreenplays((prev) =>
        prev.map((sp) => (sp.id === saved.id ? saved : sp)),
      )
      setHasUnsavedChanges(false)
      setSuccessMessage('Screenplay changes saved to SQLite.')
      if (onProjectsUpdated) onProjectsUpdated()
    } catch (err) {
      setError(err.message || 'Failed to save screenplay changes.')
    } finally {
      setIsSaving(false)
    }
  }

  function handleSelectSavedScreenplay(idStr) {
    const found = screenplays.find((sp) => sp.id === Number(idStr))
    if (found) {
      applyScreenplay(found)
      setSuccessMessage('')
      setError('')
    }
  }

  function handleHeadingChange(value) {
    if (!activeScene) return
    setScenes((prev) =>
      prev.map((scene) =>
        scene.id === activeScene.id
          ? { ...scene, heading: value.toUpperCase() }
          : scene,
      ),
    )
    setHasUnsavedChanges(true)
  }

  function handleDescriptionChange(value) {
    if (!activeScene) return
    setScenes((prev) =>
      prev.map((scene) =>
        scene.id === activeScene.id
          ? { ...scene, summary: value, description: value }
          : scene,
      ),
    )
    setHasUnsavedChanges(true)
  }

  function handleBlockTextChange(blockIndex, value) {
    if (!activeScene) return
    setScenes((prev) =>
      prev.map((scene) => {
        if (scene.id !== activeScene.id) return scene
        const updatedBlocks = scene.blocks.map((blk, idx) => {
          if (idx !== blockIndex) return blk
          return {
            ...blk,
            text:
              blk.type === 'character' || blk.type === 'transition'
                ? value.toUpperCase()
                : value,
          }
        })
        return { ...scene, blocks: updatedBlocks }
      }),
    )
    setHasUnsavedChanges(true)
  }

  function handleAddBlock(e) {
    e.preventDefault()
    if (!activeScene || !newBlockText.trim()) return

    setScenes((prev) =>
      prev.map((scene) =>
        scene.id === activeScene.id
          ? {
              ...scene,
              blocks: [
                ...scene.blocks,
                {
                  type: newBlockType,
                  text:
                    newBlockType === 'character' || newBlockType === 'transition'
                      ? newBlockText.trim().toUpperCase()
                      : newBlockText.trim(),
                },
              ],
            }
          : scene,
      ),
    )
    setNewBlockText('')
    setHasUnsavedChanges(true)
  }

  return (
    <div className="relative">
      {/* Full-screen screenplay-writing photograph background */}
      <div
        className="pointer-events-none fixed inset-0 z-0"
        style={{
          backgroundImage: "url('/images/screenplay-editor-bg.jpg')",
          backgroundSize: 'cover',
          backgroundPosition: 'center',
          backgroundRepeat: 'no-repeat',
        }}
      />
      <div
        className="pointer-events-none fixed inset-0 z-0"
        style={{
          background:
            'linear-gradient(180deg, rgba(16, 11, 12, 0.72) 0%, rgba(16, 11, 12, 0.62) 50%, rgba(16, 11, 12, 0.80) 100%)',
        }}
      />

      <div className="relative z-10 space-y-6">
      {/* Header */}
      <div className="rounded-2xl border border-[#E9B76B]/30 bg-[#141016]/95 backdrop-blur-md p-5 sm:p-6 shadow-2xl flex flex-col sm:flex-row sm:items-end justify-between gap-4">
        <div>
          <p className="text-xs font-semibold uppercase tracking-[0.2em] text-[#E9B76B]">
            Script Formatting Studio
          </p>
          <h1 className="font-display text-2xl sm:text-3xl font-bold text-white mt-1">
            Screenplay Editor
          </h1>
          <p className="text-sm text-zinc-300 mt-1">
            Drafting{' '}
            <span className="text-purple-300 font-medium">
              {activeProject?.title || 'No Project Selected'}
            </span>{' '}
            · {scenes.length} {scenes.length === 1 ? 'scene' : 'scenes'}
          </p>
        </div>

        <div className="flex flex-wrap items-center gap-2">
          <Badge tone="purple">Courier Prime 12pt</Badge>
          {modelUsed && <Badge tone="emerald">Groq · {modelUsed}</Badge>}
          {activeScreenplayId && (
            <Button
              size="sm"
              variant={hasUnsavedChanges ? 'primary' : 'secondary'}
              onClick={handleSaveChanges}
              disabled={isSaving || !hasUnsavedChanges}
            >
              {isSaving
                ? 'Saving...'
                : hasUnsavedChanges
                  ? 'Save Changes'
                  : 'Saved in SQLite'}
            </Button>
          )}
        </div>
      </div>

      {/* Story Selection & AI Generation Bar */}
      <div className="rounded-2xl border border-[#E9B76B]/30 bg-[#141016]/95 backdrop-blur-md p-4 sm:p-5 shadow-xl flex flex-col lg:flex-row lg:items-end justify-between gap-4">
        <div className="grid grid-cols-1 sm:grid-cols-2 gap-4 flex-1">
          <div>
            <label className="block text-[11px] font-semibold uppercase tracking-wider text-zinc-300 mb-1.5">
              Source Generated Story
            </label>
            <Select
              value={selectedStoryId}
              onChange={(e) => setSelectedStoryId(e.target.value)}
              disabled={stories.length === 0 || isGenerating}
              className="!bg-[#09070B] !border-[#E9B76B]/30 !text-white"
            >
              {stories.length === 0 ? (
                <option value="">No generated stories for this project</option>
              ) : (
                stories.map((st) => (
                  <option key={st.id} value={String(st.id)}>
                    {st.title} ({st.structure || 'Story'})
                  </option>
                ))
              )}
            </Select>
          </div>

          <div>
            <label className="block text-[11px] font-semibold uppercase tracking-wider text-zinc-300 mb-1.5">
              Saved Screenplays ({screenplays.length})
            </label>
            <Select
              value={activeScreenplayId ? String(activeScreenplayId) : ''}
              onChange={(e) => handleSelectSavedScreenplay(e.target.value)}
              disabled={screenplays.length === 0 || isGenerating}
              className="!bg-[#09070B] !border-[#E9B76B]/30 !text-white"
            >
              {screenplays.length === 0 ? (
                <option value="">No saved screenplays yet</option>
              ) : (
                screenplays.map((sp) => (
                  <option key={sp.id} value={String(sp.id)}>
                    {sp.title} ({sp.scenes?.length || 0} scenes)
                  </option>
                ))
              )}
            </Select>
          </div>
        </div>

        <div className="flex flex-wrap items-center gap-2.5 shrink-0">
          {stories.length === 0 && onNavigate && (
            <Button
              variant="secondary"
              onClick={() => onNavigate('story')}
            >
              Go to Story Generator
            </Button>
          )}
          <Button
            onClick={handleGenerateScreenplay}
            disabled={isGenerating || !activeProject?.id || stories.length === 0}
          >
            <SparklesIcon className="w-4 h-4" />
            {isGenerating ? 'Generating Screenplay...' : 'Generate Screenplay'}
          </Button>
        </div>
      </div>

      {successMessage && (
        <div
          role="status"
          className="rounded-xl border border-emerald-500/45 bg-[#0d1814]/95 px-4 py-3 text-sm text-emerald-200 flex items-center justify-between gap-3 shadow-lg"
        >
          <span>{successMessage}</span>
          <button
            type="button"
            onClick={() => setSuccessMessage('')}
            className="text-xs text-emerald-300 hover:text-white cursor-pointer"
          >
            Dismiss
          </button>
        </div>
      )}

      {error && (
        <div
          role="alert"
          className="rounded-xl border border-rose-500/45 bg-[#1b0d12]/95 px-4 py-3 text-sm text-rose-200 shadow-lg"
        >
          {error}
        </div>
      )}

      {/* Main Content */}
      {isLoading ? (
        <div className="rounded-2xl border border-[#E9B76B]/25 bg-[#141016]/95 p-10 text-center text-sm text-zinc-300 shadow-xl">
          Loading saved stories and screenplays from SQLite...
        </div>
      ) : isGenerating ? (
        <div className="rounded-2xl border border-purple-500/35 bg-[#141016]/95 p-12 text-center space-y-3 shadow-xl">
          <div className="w-11 h-11 mx-auto rounded-xl bg-purple-500/15 border border-purple-500/30 flex items-center justify-center text-purple-300 animate-pulse">
            <FilmScriptIcon className="w-5 h-5" />
          </div>
          <h2 className="font-display text-lg font-semibold text-white">
            Adapting Story into Screenplay
          </h2>
          <p className="text-sm text-zinc-300 max-w-md mx-auto">
            Groq AI is formatting scenes, character actions, and dialogue while preserving your
            story’s plot and cast...
          </p>
        </div>
      ) : !activeScene ? (
        <div className="rounded-2xl border border-dashed border-[#E9B76B]/35 bg-[#141016]/95 p-12 text-center space-y-3 shadow-xl">
          <div className="w-11 h-11 mx-auto rounded-xl bg-purple-500/15 border border-purple-500/30 flex items-center justify-center text-purple-300">
            <FilmScriptIcon className="w-5 h-5" />
          </div>
          <h2 className="font-display text-lg font-semibold text-white">
            No Screenplay Generated Yet
          </h2>
          <p className="text-sm text-zinc-300 max-w-md mx-auto">
            {stories.length > 0
              ? 'Select a saved story above and click Generate Screenplay to create a scene-by-scene script with Groq AI.'
              : 'Generate a story in the Story Generator first, then return here to adapt it into a formatted screenplay.'}
          </p>
        </div>
      ) : (
        <div className="grid grid-cols-1 lg:grid-cols-12 gap-6">
          {/* Scene Navigator */}
          <div className="lg:col-span-4 rounded-2xl border border-[#E9B76B]/30 bg-[#141016]/95 backdrop-blur-md p-4 space-y-3 h-fit shadow-2xl">
            <div className="flex items-center justify-between px-1">
              <h2 className="text-xs font-semibold uppercase tracking-wider text-[#E9B76B]">
                Scene List
              </h2>
              <span className="text-xs text-zinc-300">{scenes.length} scenes</span>
            </div>

            <div className="space-y-2">
              {scenes.map((scene) => {
                const isSelected = scene.id === activeScene.id
                return (
                  <button
                    key={scene.id}
                    type="button"
                    onClick={() => setSelectedSceneId(scene.id)}
                    className={`w-full text-left rounded-xl border p-3.5 transition-all cursor-pointer ${
                      isSelected
                        ? 'border-purple-500/60 bg-purple-950/45 shadow-[0_0_16px_rgba(148,21,232,0.2)]'
                        : 'border-zinc-800 bg-[#0d0a10] hover:border-[#E9B76B]/40'
                    }`}
                  >
                    <div className="flex items-center justify-between text-[11px] text-[#E9B76B] font-semibold">
                      <span>SCENE {scene.number}</span>
                      <span className="text-zinc-400">{scene.blocks?.length || 0} blocks</span>
                    </div>
                    <div className="font-script text-xs text-white mt-1 line-clamp-1">
                      {scene.heading}
                    </div>
                    <p className="text-xs text-zinc-300 mt-1 line-clamp-2">
                      {scene.description || scene.summary}
                    </p>
                  </button>
                )
              })}
            </div>
          </div>

          {/* Screenplay Page (Solid/Nearly Opaque Dark Charcoal for High-Contrast Readability) */}
          <div className="lg:col-span-8 space-y-4">
            <div className="rounded-2xl border border-[#E9B76B]/35 bg-[#120E14]/[0.97] p-4 sm:p-8 lg:p-10 shadow-2xl space-y-6">
              <div className="grid grid-cols-1 sm:grid-cols-2 gap-4 pb-4 border-b border-zinc-800">
                <div>
                  <label className="block text-[10px] font-semibold uppercase tracking-widest text-zinc-300 mb-1.5">
                    Screenplay Title
                  </label>
                  <Input
                    value={screenplayTitle}
                    onChange={(e) => {
                      setScreenplayTitle(e.target.value)
                      setHasUnsavedChanges(true)
                    }}
                    className="!bg-[#09070B] !border-zinc-700 focus:!border-purple-500 !text-white"
                  />
                </div>
                <div>
                  <label className="block text-[10px] font-semibold uppercase tracking-widest text-zinc-300 mb-1.5">
                    Scene Heading (Slugline)
                  </label>
                  <Input
                    value={activeScene.heading}
                    onChange={(e) => handleHeadingChange(e.target.value)}
                    className="font-script font-bold tracking-wide uppercase !bg-[#09070B] !border-zinc-700 focus:!border-purple-500 !text-[#E9B76B]"
                  />
                </div>
              </div>

              <div>
                <label className="block text-[10px] font-semibold uppercase tracking-widest text-zinc-300 mb-1.5">
                  Scene Description
                </label>
                <Input
                  value={activeScene.description || activeScene.summary || ''}
                  onChange={(e) => handleDescriptionChange(e.target.value)}
                  className="text-xs !text-zinc-200 !bg-[#09070B] !border-zinc-700 focus:!border-purple-500"
                />
              </div>

              <div className="font-script text-sm sm:text-[15px] leading-relaxed space-y-3 text-zinc-100 max-w-2xl mx-auto pt-2">
                <div className="font-bold text-[#E9B76B] uppercase tracking-wide">{activeScene.heading}</div>

                {(activeScene.blocks || []).map((block, index) => {
                  const baseInput =
                    'w-full bg-transparent border border-transparent hover:border-zinc-700 focus:border-purple-500/70 focus:bg-[#09070B] rounded-md px-2 py-1 focus:outline-none transition-colors resize-none'

                  if (block.type === 'character') {
                    return (
                      <div key={index} className="pt-2 pl-10 sm:pl-28 md:pl-36">
                        <input
                          type="text"
                          value={block.text}
                          onChange={(e) => handleBlockTextChange(index, e.target.value)}
                          className={`${baseInput} font-bold text-white uppercase tracking-wide`}
                        />
                      </div>
                    )
                  }
                  if (block.type === 'parenthetical') {
                    return (
                      <div key={index} className="pl-6 sm:pl-20 md:pl-28 -mt-2">
                        <input
                          type="text"
                          value={block.text}
                          onChange={(e) => handleBlockTextChange(index, e.target.value)}
                          className={`${baseInput} italic text-zinc-300`}
                        />
                      </div>
                    )
                  }
                  if (block.type === 'dialogue') {
                    return (
                      <div key={index} className="pl-4 sm:pl-16 md:pl-20 pr-2 sm:pr-12 md:pr-16 -mt-1">
                        <textarea
                          rows={Math.max(1, Math.ceil(block.text.length / 48))}
                          value={block.text}
                          onChange={(e) => handleBlockTextChange(index, e.target.value)}
                          className={`${baseInput} text-white`}
                        />
                      </div>
                    )
                  }
                  if (block.type === 'transition') {
                    return (
                      <div key={index} className="pt-2">
                        <input
                          type="text"
                          value={block.text}
                          onChange={(e) => handleBlockTextChange(index, e.target.value)}
                          className={`${baseInput} text-right font-bold text-purple-300 uppercase`}
                        />
                      </div>
                    )
                  }
                  return (
                    <div key={index}>
                      <textarea
                        rows={Math.max(2, Math.ceil(block.text.length / 64))}
                        value={block.text}
                        onChange={(e) => handleBlockTextChange(index, e.target.value)}
                        className={`${baseInput} text-zinc-200`}
                      />
                    </div>
                  )
                })}
              </div>
            </div>

            {/* Add Script Element */}
            <form
              onSubmit={handleAddBlock}
              className="rounded-2xl border border-[#E9B76B]/30 bg-[#141016]/95 backdrop-blur-md p-4 space-y-3 shadow-xl"
            >
              <div className="flex flex-col sm:flex-row gap-3 items-stretch sm:items-end">
                <div className="sm:w-44">
                  <Select
                    value={newBlockType}
                    onChange={(e) => setNewBlockType(e.target.value)}
                    className="!bg-[#09070B] !border-zinc-700 !text-white"
                  >
                    <option value="action">Action</option>
                    <option value="character">Character</option>
                    <option value="parenthetical">Parenthetical</option>
                    <option value="dialogue">Dialogue</option>
                    <option value="transition">Transition</option>
                  </Select>
                </div>
                <div className="flex-1">
                  <Textarea
                    rows={1}
                    value={newBlockText}
                    onChange={(e) => setNewBlockText(e.target.value)}
                    placeholder="Write next screenplay element..."
                    className="!bg-[#09070B] !border-zinc-700 !text-white"
                  />
                </div>
                <Button type="submit" className="shrink-0">
                  <PlusIcon className="w-4 h-4" />
                  Append
                </Button>
              </div>
              <VoiceInputButton
                value={newBlockText}
                onChange={setNewBlockText}
                compact
              />
            </form>
          </div>
        </div>
      )}
      </div>
    </div>
  )
}
