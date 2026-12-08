import { useEffect, useState } from 'react'
import Button from '../components/Button'
import { Badge, Select } from '../components/FormElements'
import { FilmScriptIcon, PulseIcon, SparklesIcon } from '../components/Icons'
import {
  fetchSceneAnalyses,
  fetchScreenplays,
  generateSceneAnalysis,
} from '../services/api'

function TagList({ items, tone = 'zinc', emptyText = 'None identified' }) {
  if (!items || items.length === 0) {
    return <span className="text-xs text-zinc-500 italic">{emptyText}</span>
  }
  return (
    <div className="flex flex-wrap gap-2">
      {items.map((item, idx) => (
        <Badge key={`${item}-${idx}`} tone={tone}>
          {item}
        </Badge>
      ))}
    </div>
  )
}

export default function SceneAnalysisPage({
  activeProject,
  projects = [],
  onSelectProject,
  onNavigate,
}) {
  const [screenplays, setScreenplays] = useState([])
  const [selectedScreenplayId, setSelectedScreenplayId] = useState('')
  const [selectedSceneId, setSelectedSceneId] = useState('')
  const [analysesByScene, setAnalysesByScene] = useState({})

  const [isLoadingScreenplays, setIsLoadingScreenplays] = useState(false)
  const [isLoadingAnalyses, setIsLoadingAnalyses] = useState(false)
  const [analyzingSceneId, setAnalyzingSceneId] = useState('')
  const [error, setError] = useState('')
  const [successMessage, setSuccessMessage] = useState('')

  const selectedScreenplay =
    screenplays.find((sp) => String(sp.id) === String(selectedScreenplayId)) || null
  const scenes = Array.isArray(selectedScreenplay?.scenes)
    ? selectedScreenplay.scenes
    : []
  const selectedScene =
    scenes.find((sc) => String(sc.id) === String(selectedSceneId)) || scenes[0] || null
  const currentAnalysisRecord = selectedScene
    ? analysesByScene[String(selectedScene.id)] || null
    : null
  const analysis = currentAnalysisRecord?.analysis || null

  useEffect(() => {
    let cancelled = false
    if (!activeProject?.id) {
      setScreenplays([])
      setSelectedScreenplayId('')
      setSelectedSceneId('')
      setAnalysesByScene({})
      return
    }

    setIsLoadingScreenplays(true)
    setError('')
    setSuccessMessage('')

    fetchScreenplays(activeProject.id)
      .then((loaded) => {
        if (cancelled) return
        setScreenplays(loaded)
        const firstSp = loaded[0] || null
        setSelectedScreenplayId(firstSp ? String(firstSp.id) : '')
        setSelectedSceneId(firstSp?.scenes?.[0]?.id ? String(firstSp.scenes[0].id) : '')
      })
      .catch((err) => {
        if (!cancelled) setError(err.message || 'Failed to load screenplays.')
      })
      .finally(() => {
        if (!cancelled) setIsLoadingScreenplays(false)
      })

    return () => {
      cancelled = true
    }
  }, [activeProject?.id])

  useEffect(() => {
    let cancelled = false
    if (!selectedScreenplayId) {
      setAnalysesByScene({})
      return
    }

    setIsLoadingAnalyses(true)
    fetchSceneAnalyses(selectedScreenplayId)
      .then((list) => {
        if (cancelled) return
        const map = {}
        for (const item of list) {
          map[String(item.sceneId)] = item
        }
        setAnalysesByScene(map)
      })
      .catch((err) => {
        if (!cancelled) setError(err.message || 'Failed to load saved scene analyses.')
      })
      .finally(() => {
        if (!cancelled) setIsLoadingAnalyses(false)
      })

    return () => {
      cancelled = true
    }
  }, [selectedScreenplayId])

  function handleScreenplayChange(newId) {
    setSelectedScreenplayId(newId)
    const found = screenplays.find((sp) => String(sp.id) === String(newId))
    setSelectedSceneId(found?.scenes?.[0]?.id ? String(found.scenes[0].id) : '')
    setSuccessMessage('')
    setError('')
  }

  async function handleAnalyzeScene(sceneId) {
    if (!selectedScreenplayId || !sceneId) return
    setAnalyzingSceneId(String(sceneId))
    setSelectedSceneId(String(sceneId))
    setError('')
    setSuccessMessage('')

    try {
      const res = await generateSceneAnalysis({
        screenplayId: Number(selectedScreenplayId),
        sceneId: String(sceneId),
      })
      const saved = res.analysis
      setAnalysesByScene((prev) => ({
        ...prev,
        [String(saved.sceneId)]: saved,
      }))
      setSuccessMessage(
        `Scene ${saved.sceneNumber} analyzed with Groq AI (${saved.model}) and saved to SQLite.`,
      )
    } catch (err) {
      setError(err.message || 'Unable to analyze scene right now.')
    } finally {
      setAnalyzingSceneId('')
    }
  }

  return (
    <div className="space-y-6">
      {/* Header */}
      <div className="flex flex-col sm:flex-row sm:items-end justify-between gap-4">
        <div>
          <p className="text-xs font-semibold uppercase tracking-[0.2em] text-purple-400">
            Script Breakdown &amp; Diagnostics
          </p>
          <h1 className="font-display text-2xl sm:text-3xl font-bold text-white mt-1">
            Scene Analysis
          </h1>
          <p className="text-sm text-zinc-400 mt-1">
            AI production breakdown for{' '}
            <span className="text-purple-300 font-medium">
              {activeProject?.title || 'No Project Selected'}
            </span>
            .
          </p>
        </div>

        <Badge tone={analysis ? 'emerald' : 'purple'}>
          {analysis
            ? `Groq AI · ${currentAnalysisRecord?.model || 'Saved'}`
            : 'Groq Scene Breakdown'}
        </Badge>
      </div>

      {/* Project & Screenplay Selection Bar */}
      <div className="rounded-2xl border border-purple-500/25 bg-[#0d0b14] p-4 sm:p-5 grid grid-cols-1 md:grid-cols-2 gap-4">
        <div>
          <label className="block text-[11px] font-semibold uppercase tracking-wider text-zinc-400 mb-1.5">
            Project
          </label>
          <Select
            value={activeProject?.id ? String(activeProject.id) : ''}
            onChange={(e) => onSelectProject && onSelectProject(Number(e.target.value))}
            disabled={projects.length === 0 || Boolean(analyzingSceneId)}
          >
            {projects.length === 0 ? (
              <option value="">No projects available</option>
            ) : (
              projects.map((p) => (
                <option key={p.id} value={String(p.id)}>
                  {p.title} ({p.genre})
                </option>
              ))
            )}
          </Select>
        </div>

        <div>
          <label className="block text-[11px] font-semibold uppercase tracking-wider text-zinc-400 mb-1.5">
            Screenplay ({screenplays.length})
          </label>
          <Select
            value={selectedScreenplayId}
            onChange={(e) => handleScreenplayChange(e.target.value)}
            disabled={screenplays.length === 0 || Boolean(analyzingSceneId)}
          >
            {screenplays.length === 0 ? (
              <option value="">No saved screenplays for this project</option>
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

      {successMessage && (
        <div
          role="status"
          className="rounded-xl border border-emerald-500/40 bg-emerald-950/35 px-4 py-3 text-sm text-emerald-200 flex items-center justify-between gap-3"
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
          className="rounded-xl border border-rose-500/40 bg-rose-950/40 px-4 py-3 text-sm text-rose-200"
        >
          {error}
        </div>
      )}

      {/* Content */}
      {isLoadingScreenplays ? (
        <div className="rounded-2xl border border-zinc-800/90 bg-[#0d0b14] p-10 text-center text-sm text-zinc-400">
          Loading saved screenplays from SQLite...
        </div>
      ) : !selectedScreenplay || scenes.length === 0 ? (
        <div className="rounded-2xl border border-dashed border-zinc-800 bg-[#0d0b14]/70 p-12 text-center space-y-3">
          <div className="w-11 h-11 mx-auto rounded-xl bg-purple-500/10 border border-purple-500/25 flex items-center justify-center text-purple-300">
            <FilmScriptIcon className="w-5 h-5" />
          </div>
          <h2 className="font-display text-lg font-semibold text-white">
            No Screenplay Scenes Available
          </h2>
          <p className="text-sm text-zinc-400 max-w-md mx-auto">
            Generate a screenplay in the Screenplay Editor first, then return here to run AI
            scene-by-scene breakdowns.
          </p>
          {onNavigate && (
            <div className="pt-2">
              <Button variant="secondary" onClick={() => onNavigate('screenplay')}>
                Go to Screenplay Editor
              </Button>
            </div>
          )}
        </div>
      ) : (
        <>
          {/* Scene Cards */}
          <div className="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-3 gap-4">
            {scenes.map((sc) => {
              const scId = String(sc.id)
              const isSelected = selectedScene && String(selectedScene.id) === scId
              const hasSaved = Boolean(analysesByScene[scId])
              const isAnalyzingThis = analyzingSceneId === scId

              return (
                <div
                  key={scId}
                  onClick={() => setSelectedSceneId(scId)}
                  className={`rounded-2xl border p-4 flex flex-col justify-between gap-3 transition-all cursor-pointer ${
                    isSelected
                      ? 'border-purple-500/60 bg-purple-950/30 shadow-md shadow-purple-950/30'
                      : 'border-zinc-800/80 bg-[#0d0b14] hover:border-zinc-700'
                  }`}
                >
                  <div>
                    <div className="flex items-center justify-between gap-2 text-xs mb-1.5">
                      <span className="font-semibold text-purple-400">
                        SCENE {sc.number}
                      </span>
                      <Badge tone={hasSaved ? 'emerald' : 'zinc'}>
                        {hasSaved ? 'Analyzed' : 'Pending'}
                      </Badge>
                    </div>
                    <div className="font-script text-xs text-zinc-100 line-clamp-1">
                      {sc.heading}
                    </div>
                    <p className="text-xs text-zinc-400 mt-1.5 line-clamp-2">
                      {sc.description || sc.summary || 'No description'}
                    </p>
                  </div>

                  <Button
                    size="sm"
                    variant={hasSaved ? 'secondary' : 'primary'}
                    disabled={Boolean(analyzingSceneId)}
                    onClick={(e) => {
                      e.stopPropagation()
                      handleAnalyzeScene(scId)
                    }}
                    className="w-full"
                  >
                    <SparklesIcon className="w-3.5 h-3.5" />
                    {isAnalyzingThis
                      ? 'Analyzing Scene...'
                      : hasSaved
                        ? 'Regenerate Analysis'
                        : 'Analyze Scene'}
                  </Button>
                </div>
              )
            })}
          </div>

          {/* Detailed Analysis Panel */}
          {analyzingSceneId ? (
            <div className="rounded-2xl border border-purple-500/30 bg-[#0d0b14] p-12 text-center space-y-3">
              <div className="w-11 h-11 mx-auto rounded-xl bg-purple-500/15 border border-purple-500/30 flex items-center justify-center text-purple-300 animate-pulse">
                <PulseIcon className="w-5 h-5" />
              </div>
              <h2 className="font-display text-lg font-semibold text-white">
                Analyzing Scene with Groq AI
              </h2>
              <p className="text-sm text-zinc-400 max-w-md mx-auto">
                Extracting characters, props, costumes, set requirements, continuity notes, and
                production cues...
              </p>
            </div>
          ) : isLoadingAnalyses ? (
            <div className="rounded-2xl border border-zinc-800/90 bg-[#0d0b14] p-10 text-center text-sm text-zinc-400">
              Loading saved scene analyses...
            </div>
          ) : !analysis ? (
            <div className="rounded-2xl border border-dashed border-zinc-800 bg-[#0d0b14]/70 p-10 text-center space-y-3">
              <h2 className="font-display text-lg font-semibold text-white">
                Scene {selectedScene?.number} Not Analyzed Yet
              </h2>
              <p className="text-sm text-zinc-400 max-w-md mx-auto">
                Click <span className="text-purple-300 font-medium">Analyze Scene</span> on the
                card above to generate and save a full production breakdown for this scene.
              </p>
              <div className="pt-1">
                <Button onClick={() => handleAnalyzeScene(selectedScene.id)}>
                  <SparklesIcon className="w-4 h-4" />
                  Analyze Scene
                </Button>
              </div>
            </div>
          ) : (
            <div className="rounded-2xl border border-zinc-800/90 bg-[#0d0b14] p-6 sm:p-8 space-y-6">
              {/* 1. Scene Overview */}
              <div className="flex flex-col lg:flex-row lg:items-center justify-between gap-4 border-b border-zinc-800 pb-5">
                <div className="space-y-1">
                  <span className="text-xs font-semibold uppercase tracking-widest text-purple-400">
                    Scene Overview · Scene {analysis.sceneNumber}
                  </span>
                  <h2 className="font-script text-base sm:text-lg font-bold text-white">
                    {analysis.sceneHeading}
                  </h2>
                  <p className="text-sm text-zinc-300 leading-relaxed pt-1">
                    {analysis.summary}
                  </p>
                </div>

                <Button
                  size="sm"
                  variant="secondary"
                  onClick={() => handleAnalyzeScene(selectedScene.id)}
                  className="shrink-0"
                >
                  <SparklesIcon className="w-3.5 h-3.5" />
                  Regenerate Analysis
                </Button>
              </div>

              {/* 2. Location and Time + 6. Emotional Tone */}
              <div className="grid grid-cols-1 md:grid-cols-2 gap-5">
                <div className="rounded-xl border border-zinc-800/80 bg-[#100d19] p-4 space-y-2">
                  <h3 className="text-xs font-semibold uppercase tracking-wider text-zinc-400">
                    Location and Time
                  </h3>
                  <div className="flex flex-wrap gap-2 pt-1">
                    {analysis.interiorExterior && (
                      <Badge tone="purple">{analysis.interiorExterior}</Badge>
                    )}
                    {analysis.location && <Badge tone="zinc">{analysis.location}</Badge>}
                    {analysis.timeOfDay && <Badge tone="amber">{analysis.timeOfDay}</Badge>}
                  </div>
                </div>

                <div className="rounded-xl border border-zinc-800/80 bg-[#100d19] p-4 space-y-2">
                  <h3 className="text-xs font-semibold uppercase tracking-wider text-zinc-400">
                    Emotional Tone &amp; Atmosphere
                  </h3>
                  <p className="text-sm text-zinc-200">
                    {analysis.emotionalTone || 'Not specified'}
                  </p>
                </div>
              </div>

              {/* 3. Characters + 4. Props and Costumes */}
              <div className="grid grid-cols-1 md:grid-cols-2 gap-5">
                <div className="rounded-xl border border-zinc-800/80 bg-[#100d19] p-4 space-y-2.5">
                  <h3 className="text-xs font-semibold uppercase tracking-wider text-zinc-400">
                    Characters
                  </h3>
                  <TagList items={analysis.characters} tone="purple" />
                </div>

                <div className="rounded-xl border border-zinc-800/80 bg-[#100d19] p-4 space-y-3">
                  <h3 className="text-xs font-semibold uppercase tracking-wider text-zinc-400">
                    Props and Costumes
                  </h3>
                  <div className="space-y-2">
                    <div>
                      <div className="text-[11px] text-zinc-500 mb-1">Props</div>
                      <TagList items={analysis.props} tone="zinc" />
                    </div>
                    <div>
                      <div className="text-[11px] text-zinc-500 mb-1">Costumes</div>
                      <TagList items={analysis.costumes} tone="zinc" />
                    </div>
                  </div>
                </div>
              </div>

              {/* 5. Set Requirements + Important Actions */}
              <div className="grid grid-cols-1 md:grid-cols-2 gap-5">
                <div className="rounded-xl border border-zinc-800/80 bg-[#100d19] p-4 space-y-2.5">
                  <h3 className="text-xs font-semibold uppercase tracking-wider text-zinc-400">
                    Set Requirements
                  </h3>
                  <ul className="space-y-1.5 text-sm text-zinc-200 list-disc list-inside">
                    {(analysis.setRequirements || []).length > 0 ? (
                      analysis.setRequirements.map((req, idx) => <li key={idx}>{req}</li>)
                    ) : (
                      <li className="text-zinc-500 list-none">None identified</li>
                    )}
                  </ul>
                </div>

                <div className="rounded-xl border border-zinc-800/80 bg-[#100d19] p-4 space-y-2.5">
                  <h3 className="text-xs font-semibold uppercase tracking-wider text-zinc-400">
                    Important Actions
                  </h3>
                  <ul className="space-y-1.5 text-sm text-zinc-200 list-disc list-inside">
                    {(analysis.importantActions || []).length > 0 ? (
                      analysis.importantActions.map((act, idx) => <li key={idx}>{act}</li>)
                    ) : (
                      <li className="text-zinc-500 list-none">None identified</li>
                    )}
                  </ul>
                </div>
              </div>

              {/* 7. Continuity Notes + 8. Production Requirements */}
              <div className="grid grid-cols-1 md:grid-cols-2 gap-5">
                <div className="rounded-xl border border-zinc-800/80 bg-[#100d19] p-4 space-y-2.5">
                  <h3 className="text-xs font-semibold uppercase tracking-wider text-zinc-400">
                    Continuity Notes
                  </h3>
                  <ul className="space-y-1.5 text-sm text-zinc-200 list-disc list-inside">
                    {(analysis.continuityNotes || []).length > 0 ? (
                      analysis.continuityNotes.map((note, idx) => <li key={idx}>{note}</li>)
                    ) : (
                      <li className="text-zinc-500 list-none">None identified</li>
                    )}
                  </ul>
                </div>

                <div className="rounded-xl border border-zinc-800/80 bg-[#100d19] p-4 space-y-2.5">
                  <h3 className="text-xs font-semibold uppercase tracking-wider text-zinc-400">
                    Production Requirements
                  </h3>
                  <TagList
                    items={analysis.productionRequirements}
                    tone="amber"
                    emptyText="Standard unit setup"
                  />
                </div>
              </div>
            </div>
          )}
        </>
      )}
    </div>
  )
}
