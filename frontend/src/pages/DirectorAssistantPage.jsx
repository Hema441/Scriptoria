import { useEffect, useMemo, useState } from 'react'
import Button from '../components/Button'
import { Badge, FormField, Select } from '../components/FormElements'
import {
  CameraDirectorIcon,
  DownloadIcon,
  FilmScriptIcon,
  SparklesIcon,
} from '../components/Icons'
import {
  analyzeDirector,
  deleteDirectorAnalysis,
  downloadDirectorReportPdf,
  fetchDirectorAnalyses,
  fetchDirectorAnalysisById,
  fetchScreenplays,
} from '../services/api'

const ANALYSIS_MODES = [
  {
    id: 'scene',
    label: 'Individual Scene',
    description: 'Detailed camera, lighting, framing, sound, and directorial notes for one scene.',
  },
  {
    id: 'screenplay',
    label: 'Complete Screenplay',
    description: 'Unified visual consistency guide plus a scene-by-scene director plan.',
  },
]

const SCENE_SECTIONS = [
  { key: 'camera_angles', label: 'Camera Angles' },
  { key: 'camera_movements', label: 'Camera Movements' },
  { key: 'shot_types_and_sizes', label: 'Shot Types & Sizes' },
  { key: 'lighting_setup', label: 'Lighting Setup' },
  { key: 'lighting_mood', label: 'Lighting Mood' },
  { key: 'composition_and_framing', label: 'Composition & Framing' },
  { key: 'background_music', label: 'Background Music' },
  { key: 'sound_design', label: 'Sound Design & Ambience' },
  { key: 'visual_storytelling', label: 'Visual Storytelling' },
  { key: 'directors_notes', label: "Director's Notes" },
]

const VISION_SECTIONS = [
  { key: 'overall_directorial_vision', label: 'Overall Directorial Vision' },
  { key: 'visual_consistency_guide', label: 'Visual Consistency Guide' },
  { key: 'color_palette', label: 'Color Palette' },
  { key: 'cinematography_style', label: 'Cinematography Style' },
  { key: 'lighting_continuity', label: 'Lighting Continuity' },
  { key: 'music_and_sound_direction', label: 'Music & Sound Direction' },
]

function formatValue(val, fallback = 'Not specified') {
  if (Array.isArray(val)) {
    const cleaned = val.map((item) => String(item || '').trim()).filter(Boolean)
    return cleaned.length > 0 ? cleaned.join(', ') : fallback
  }
  if (val && typeof val === 'object') {
    const parts = Object.entries(val)
      .filter(([, v]) => String(v || '').trim())
      .map(([k, v]) => `${k}: ${v}`)
    return parts.length > 0 ? parts.join(' · ') : fallback
  }
  const text = String(val || '').trim()
  return text || fallback
}

function SceneDirectionCard({ scene, index = 0 }) {
  if (!scene || typeof scene !== 'object') return null

  return (
    <div className="rounded-2xl border border-zinc-800/80 bg-[#12101a] p-5 space-y-4">
      <div className="flex flex-wrap items-center justify-between gap-2 border-b border-zinc-800/80 pb-3">
        <div>
          <span className="text-xs font-semibold uppercase tracking-wider text-purple-300">
            Scene {scene.scene_number || index + 1}
          </span>
          <h4 className="mt-0.5 text-base font-semibold text-zinc-100">
            {formatValue(scene.scene_heading, 'Untitled Scene')}
          </h4>
        </div>
        {scene.scene_mood && <Badge tone="purple">{formatValue(scene.scene_mood)}</Badge>}
      </div>

      {scene.scene_summary && (
        <div className="rounded-xl border border-zinc-800 bg-[#0d0b14] p-3.5">
          <span className="block text-[11px] font-semibold uppercase tracking-wider text-zinc-400">
            Scene Summary
          </span>
          <p className="mt-1 text-sm leading-relaxed text-zinc-200">
            {formatValue(scene.scene_summary)}
          </p>
        </div>
      )}

      <div className="grid grid-cols-1 gap-3 md:grid-cols-2">
        {SCENE_SECTIONS.map((sec) => (
          <div
            key={sec.key}
            className="rounded-xl border border-zinc-800/80 bg-[#0d0b14] p-3.5 space-y-1"
          >
            <span className="block text-[11px] font-semibold uppercase tracking-wider text-purple-300">
              {sec.label}
            </span>
            <p className="text-xs leading-relaxed text-zinc-300">
              {formatValue(scene[sec.key])}
            </p>
          </div>
        ))}
      </div>
    </div>
  )
}

export default function DirectorAssistantPage({
  activeProject,
  projects = [],
  onSelectProject,
  onNavigate,
}) {
  const [screenplays, setScreenplays] = useState([])
  const [selectedScreenplayId, setSelectedScreenplayId] = useState('')
  const [selectedSceneId, setSelectedSceneId] = useState('')
  const [analysisMode, setAnalysisMode] = useState('scene')

  const [analyses, setAnalyses] = useState([])
  const [activeAnalysis, setActiveAnalysis] = useState(null)

  const [isLoadingProjectData, setIsLoadingProjectData] = useState(false)
  const [isGenerating, setIsGenerating] = useState(false)
  const [isLoadingDetail, setIsLoadingDetail] = useState(false)
  const [isDownloadingPdf, setIsDownloadingPdf] = useState(false)
  const [deletingId, setDeletingId] = useState(null)

  const [error, setError] = useState('')
  const [successMessage, setSuccessMessage] = useState('')

  const selectedScreenplay = useMemo(
    () => screenplays.find((sp) => String(sp.id) === String(selectedScreenplayId)) || null,
    [screenplays, selectedScreenplayId]
  )

  const scenes = useMemo(
    () => (Array.isArray(selectedScreenplay?.scenes) ? selectedScreenplay.scenes : []),
    [selectedScreenplay]
  )

  useEffect(() => {
    let cancelled = false

    // Reset screenplay, scene, and active result whenever project changes
    setScreenplays([])
    setSelectedScreenplayId('')
    setSelectedSceneId('')
    setAnalyses([])
    setActiveAnalysis(null)
    setError('')
    setSuccessMessage('')

    if (!activeProject?.id) {
      return
    }

    setIsLoadingProjectData(true)
    Promise.all([
      fetchScreenplays(activeProject.id),
      fetchDirectorAnalyses(activeProject.id),
    ])
      .then(([loadedScreenplays, loadedAnalysesResp]) => {
        if (cancelled) return
        const spList = Array.isArray(loadedScreenplays) ? loadedScreenplays : []
        const anaList = Array.isArray(loadedAnalysesResp?.analyses)
          ? loadedAnalysesResp.analyses
          : []

        setScreenplays(spList)
        const firstSp = spList[0] || null
        setSelectedScreenplayId(firstSp?.id ? String(firstSp.id) : '')
        setSelectedSceneId(
          firstSp?.scenes?.[0]?.id ? String(firstSp.scenes[0].id) : ''
        )
        setAnalyses(anaList)
        setActiveAnalysis(anaList[0] || null)
      })
      .catch((err) => {
        if (!cancelled) {
          setError(err.message || 'Failed to load AI Director workspace.')
        }
      })
      .finally(() => {
        if (!cancelled) setIsLoadingProjectData(false)
      })

    return () => {
      cancelled = true
    }
  }, [activeProject?.id])

  const handleScreenplayChange = (nextSpId) => {
    setSelectedScreenplayId(nextSpId)
    const sp = screenplays.find((item) => String(item.id) === String(nextSpId))
    const firstSceneId = sp?.scenes?.[0]?.id ? String(sp.scenes[0].id) : ''
    setSelectedSceneId(firstSceneId)
    setError('')
  }

  const canGenerate = useMemo(() => {
    if (!activeProject?.id || !selectedScreenplayId || isGenerating || isLoadingProjectData) {
      return false
    }
    if (analysisMode === 'scene') {
      return Boolean(selectedSceneId)
    }
    return scenes.length > 0
  }, [
    activeProject?.id,
    selectedScreenplayId,
    analysisMode,
    selectedSceneId,
    scenes.length,
    isGenerating,
    isLoadingProjectData,
  ])

  const runAnalysis = async ({
    mode = analysisMode,
    screenplayId = selectedScreenplayId,
    sceneId = selectedSceneId,
  } = {}) => {
    if (!activeProject?.id) {
      setError('Please select a project first.')
      return
    }
    if (!screenplayId) {
      setError('Please select a screenplay first.')
      return
    }
    if (mode === 'scene' && !sceneId) {
      setError('Please select a scene for Individual Scene analysis.')
      return
    }
    if (isGenerating) return

    setIsGenerating(true)
    setError('')
    setSuccessMessage('')

    try {
      const resp = await analyzeDirector({
        projectId: activeProject.id,
        screenplayId,
        analysisMode: mode,
        sceneId: mode === 'scene' ? sceneId : null,
      })
      const created = resp?.analysis
      if (created) {
        setAnalyses((prev) => [created, ...prev])
        setActiveAnalysis(created)
      }
      setSuccessMessage(resp?.message || 'AI Director plan generated.')
    } catch (err) {
      setError(err.message || 'Unable to generate AI Director plan.')
    } finally {
      setIsGenerating(false)
    }
  }

  const handleRegenerate = () => {
    if (!activeAnalysis) {
      runAnalysis()
      return
    }
    const mode = activeAnalysis.analysisMode || analysisMode
    const spId = activeAnalysis.screenplayId
      ? String(activeAnalysis.screenplayId)
      : selectedScreenplayId
    const scId = activeAnalysis.sceneId
      ? String(activeAnalysis.sceneId)
      : selectedSceneId
    runAnalysis({ mode, screenplayId: spId, sceneId: scId })
  }

  const handleOpenHistory = async (item) => {
    if (!item?.id) return
    setIsLoadingDetail(true)
    setError('')
    try {
      const resp = await fetchDirectorAnalysisById(item.id)
      if (resp?.analysis) {
        setActiveAnalysis(resp.analysis)
      }
    } catch (err) {
      setError(err.message || 'Failed to load director analysis.')
    } finally {
      setIsLoadingDetail(false)
    }
  }

  const handleDelete = async (analysisId) => {
    if (!analysisId) return
    if (!window.confirm('Delete this saved AI Director plan?')) {
      return
    }
    setDeletingId(analysisId)
    setError('')
    setSuccessMessage('')
    try {
      await deleteDirectorAnalysis(analysisId)
      const remaining = analyses.filter((item) => item.id !== analysisId)
      setAnalyses(remaining)
      if (activeAnalysis?.id === analysisId) {
        setActiveAnalysis(remaining[0] || null)
      }
      setSuccessMessage('Director analysis deleted.')
    } catch (err) {
      setError(err.message || 'Failed to delete director analysis.')
    } finally {
      setDeletingId(null)
    }
  }

  const handleDownloadPdf = async () => {
    if (!activeAnalysis?.id) return
    setIsDownloadingPdf(true)
    setError('')
    try {
      const filename = await downloadDirectorReportPdf(activeAnalysis.id)
      setSuccessMessage(`Downloaded ${filename}`)
    } catch (err) {
      setError(err.message || 'Failed to download Director PDF report.')
    } finally {
      setIsDownloadingPdf(false)
    }
  }

  if (projects.length === 0) {
    return (
      <div className="rounded-2xl border border-zinc-800/80 bg-[#12101a] p-10 text-center">
        <div className="mx-auto mb-4 flex h-12 w-12 items-center justify-center rounded-2xl bg-purple-500/15 text-purple-300">
          <CameraDirectorIcon className="h-6 w-6" />
        </div>
        <h2 className="text-lg font-semibold text-zinc-100">No Projects Found</h2>
        <p className="mt-2 text-sm text-zinc-400">
          Create a film project and screenplay first to generate directorial breakdowns.
        </p>
        <div className="mt-6">
          <Button onClick={() => onNavigate?.('create')}>Create Project</Button>
        </div>
      </div>
    )
  }

  const analysisData = activeAnalysis?.analysis || null
  const activeMode =
    activeAnalysis?.analysisMode || analysisData?.analysis_mode || 'scene'

  return (
    <div className="space-y-6">
      {/* Header */}
      <div className="flex flex-col gap-4 rounded-2xl border border-zinc-800/80 bg-[#12101a] p-6 lg:flex-row lg:items-center lg:justify-between">
        <div>
          <div className="flex items-center gap-2.5">
            <span className="flex h-9 w-9 items-center justify-center rounded-xl bg-purple-500/15 text-purple-300">
              <CameraDirectorIcon className="h-5 w-5" />
            </span>
            <h1 className="text-xl font-semibold tracking-tight text-zinc-100">
              AI Director Assistant
            </h1>
            <Badge tone="purple">Directorial Breakdown</Badge>
          </div>
          <p className="mt-2 text-sm text-zinc-400">
            Generate camera angles, movements, shot sizes, lighting setups, music, sound
            design, and visual storytelling notes for individual scenes or complete screenplays.
          </p>
        </div>

        <div className="w-full lg:w-72">
          <FormField label="Active Project">
            <Select
              value={activeProject?.id ? String(activeProject.id) : ''}
              onChange={(e) => onSelectProject?.(Number(e.target.value))}
            >
              {projects.map((proj) => (
                <option key={proj.id} value={proj.id}>
                  {proj.title}
                </option>
              ))}
            </Select>
          </FormField>
        </div>
      </div>

      {/* Alerts */}
      {error && (
        <div
          role="alert"
          className="rounded-xl border border-rose-500/40 bg-rose-950/40 px-4 py-3 text-sm text-rose-200"
        >
          {error}
        </div>
      )}
      {successMessage && (
        <div className="rounded-xl border border-emerald-500/40 bg-emerald-950/40 px-4 py-3 text-sm text-emerald-200">
          {successMessage}
        </div>
      )}

      {/* Main Grid */}
      <div className="grid grid-cols-1 gap-6 xl:grid-cols-12">
        {/* Left Controls & History */}
        <div className="space-y-6 xl:col-span-4">
          <div className="rounded-2xl border border-zinc-800/80 bg-[#12101a] p-5 space-y-5">
            <h2 className="text-sm font-semibold uppercase tracking-wider text-zinc-300">
              1. Screenplay &amp; Mode
            </h2>

            <FormField label="Screenplay">
              {screenplays.length === 0 && !isLoadingProjectData ? (
                <div className="flex items-center justify-between rounded-xl border border-zinc-800 bg-[#0d0b14] px-3.5 py-2.5 text-xs text-zinc-400">
                  <span>Generate a screenplay first to use AI Director.</span>
                  <Button
                    size="sm"
                    variant="secondary"
                    onClick={() => onNavigate?.('screenplay')}
                  >
                    <FilmScriptIcon className="h-3.5 w-3.5" />
                    Open Editor
                  </Button>
                </div>
              ) : (
                <Select
                  value={selectedScreenplayId}
                  onChange={(e) => handleScreenplayChange(e.target.value)}
                  disabled={isLoadingProjectData}
                >
                  {screenplays.map((sp) => (
                    <option key={sp.id} value={sp.id}>
                      {sp.title || `Screenplay #${sp.id}`} (
                      {Array.isArray(sp.scenes) ? sp.scenes.length : 0} scenes)
                    </option>
                  ))}
                </Select>
              )}
            </FormField>

            <div className="space-y-2.5">
              <span className="block text-xs font-medium uppercase tracking-wider text-zinc-400">
                Analysis Mode
              </span>
              {ANALYSIS_MODES.map((mode) => {
                const isSelected = analysisMode === mode.id
                return (
                  <button
                    key={mode.id}
                    type="button"
                    onClick={() => {
                      setAnalysisMode(mode.id)
                      setError('')
                    }}
                    className={`w-full rounded-xl border p-3.5 text-left transition-all cursor-pointer ${
                      isSelected
                        ? 'border-purple-500/60 bg-purple-600/15 text-zinc-100'
                        : 'border-zinc-800 bg-[#0d0b14] text-zinc-300 hover:border-zinc-700'
                    }`}
                  >
                    <div className="flex items-center justify-between">
                      <span className="text-sm font-medium">{mode.label}</span>
                      {isSelected && <Badge tone="purple">Selected</Badge>}
                    </div>
                    <p className="mt-1 text-xs text-zinc-400">{mode.description}</p>
                  </button>
                )
              })}
            </div>

            {analysisMode === 'scene' && (
              <FormField label="Select Scene">
                <Select
                  value={selectedSceneId}
                  onChange={(e) => setSelectedSceneId(e.target.value)}
                  disabled={isLoadingProjectData || scenes.length === 0}
                >
                  {scenes.length === 0 ? (
                    <option value="">No scenes in selected screenplay</option>
                  ) : (
                    scenes.map((sc, idx) => (
                      <option key={sc.id || idx} value={sc.id}>
                        Scene {sc.number || idx + 1}: {sc.heading || 'Untitled'}
                      </option>
                    ))
                  )}
                </Select>
              </FormField>
            )}

            <Button
              className="w-full"
              size="lg"
              onClick={() => runAnalysis()}
              disabled={!canGenerate}
            >
              <SparklesIcon className="h-4 w-4" />
              {isGenerating ? 'Generating Director Plan...' : 'Generate Director Plan'}
            </Button>
          </div>

          {/* Saved History */}
          <div className="rounded-2xl border border-zinc-800/80 bg-[#12101a] p-5 space-y-4">
            <div className="flex items-center justify-between">
              <h2 className="text-sm font-semibold uppercase tracking-wider text-zinc-300">
                2. Saved Director Plans
              </h2>
              <Badge tone="zinc">{analyses.length}</Badge>
            </div>

            {isLoadingProjectData ? (
              <p className="text-xs text-zinc-500">Loading saved director plans...</p>
            ) : analyses.length === 0 ? (
              <p className="text-xs text-zinc-500">
                No director plans saved for this project yet.
              </p>
            ) : (
              <div className="space-y-2.5 max-h-80 overflow-y-auto pr-1">
                {analyses.map((item) => {
                  const isCurrent = activeAnalysis?.id === item.id
                  const titleText =
                    item.analysisMode === 'screenplay'
                      ? item?.analysis?.overall_directorial_vision || 'Complete Screenplay Plan'
                      : item?.analysis?.scene_heading || 'Individual Scene Plan'
                  return (
                    <div
                      key={item.id}
                      className={`rounded-xl border p-3 transition-colors ${
                        isCurrent
                          ? 'border-purple-500/60 bg-purple-600/10'
                          : 'border-zinc-800 bg-[#0d0b14] hover:border-zinc-700'
                      }`}
                    >
                      <div className="flex items-start justify-between gap-2">
                        <button
                          type="button"
                          onClick={() => handleOpenHistory(item)}
                          className="flex-1 text-left cursor-pointer"
                        >
                          <div className="flex flex-wrap items-center gap-2">
                            <Badge tone="purple">
                              {item.analysisMode === 'screenplay'
                                ? 'Complete Screenplay'
                                : 'Individual Scene'}
                            </Badge>
                          </div>
                          <p className="mt-1.5 text-xs text-zinc-300 line-clamp-2">
                            {titleText}
                          </p>
                          <p className="mt-1 text-[11px] text-zinc-500">
                            {item.createdAt
                              ? new Date(item.createdAt).toLocaleString()
                              : ''}
                          </p>
                        </button>
                        <button
                          type="button"
                          onClick={() => handleDelete(item.id)}
                          disabled={deletingId === item.id}
                          className="rounded-lg px-2 py-1 text-xs text-zinc-500 hover:bg-rose-950/50 hover:text-rose-300 cursor-pointer disabled:opacity-40"
                        >
                          {deletingId === item.id ? '...' : 'Delete'}
                        </button>
                      </div>
                    </div>
                  )
                })}
              </div>
            )}
          </div>
        </div>

        {/* Right Output Area */}
        <div className="space-y-6 xl:col-span-8">
          {isLoadingDetail ? (
            <div className="rounded-2xl border border-zinc-800/80 bg-[#12101a] p-10 text-center text-sm text-zinc-400">
              Loading director analysis...
            </div>
          ) : isGenerating ? (
            <div className="rounded-2xl border border-purple-500/30 bg-[#12101a] p-10 text-center space-y-3">
              <div className="mx-auto flex h-11 w-11 items-center justify-center rounded-2xl bg-purple-500/15 text-purple-300 animate-pulse">
                <CameraDirectorIcon className="h-5 w-5" />
              </div>
              <h2 className="text-base font-semibold text-zinc-100">
                Crafting Directorial Breakdown
              </h2>
              <p className="text-sm text-zinc-400">
                Designing camera coverage, lighting, framing, and soundscape with Groq AI...
              </p>
            </div>
          ) : !activeAnalysis || !analysisData ? (
            <div className="rounded-2xl border border-zinc-800/80 bg-[#12101a] p-10 text-center">
              <div className="mx-auto mb-3 flex h-12 w-12 items-center justify-center rounded-2xl bg-purple-500/15 text-purple-300">
                <CameraDirectorIcon className="h-6 w-6" />
              </div>
              <h2 className="text-base font-semibold text-zinc-100">
                No Director Plan Selected
              </h2>
              <p className="mt-2 text-sm text-zinc-400">
                Select a screenplay and mode on the left, then click{' '}
                <span className="text-purple-300 font-medium">Generate Director Plan</span>.
              </p>
            </div>
          ) : (
            <>
              {/* Action Toolbar */}
              <div className="flex flex-col gap-4 rounded-2xl border border-zinc-800/80 bg-[#12101a] p-5 sm:flex-row sm:items-center sm:justify-between">
                <div className="space-y-1">
                  <div className="flex flex-wrap items-center gap-2">
                    <Badge tone="purple">
                      {activeMode === 'screenplay'
                        ? 'Complete Screenplay Plan'
                        : 'Individual Scene Plan'}
                    </Badge>
                    {activeAnalysis.model && (
                      <Badge tone="zinc">{activeAnalysis.model}</Badge>
                    )}
                  </div>
                  <h2 className="text-lg font-semibold text-zinc-100">
                    {activeMode === 'screenplay'
                      ? 'Directorial Vision & Scene-by-Scene Plan'
                      : `Scene ${analysisData.scene_number || ''}: ${
                          analysisData.scene_heading || 'Scene Direction'
                        }`}
                  </h2>
                </div>

                <div className="flex flex-wrap items-center gap-2">
                  <Button
                    size="sm"
                    variant="secondary"
                    onClick={handleRegenerate}
                    disabled={isGenerating}
                  >
                    <SparklesIcon className="h-3.5 w-3.5" />
                    Regenerate
                  </Button>
                  <Button
                    size="sm"
                    variant="primary"
                    onClick={handleDownloadPdf}
                    disabled={isDownloadingPdf}
                  >
                    <DownloadIcon className="h-3.5 w-3.5" />
                    {isDownloadingPdf ? 'Preparing PDF...' : 'Download PDF'}
                  </Button>
                </div>
              </div>

              {activeMode === 'screenplay' ? (
                <>
                  {/* Global Continuity & Vision */}
                  <div className="rounded-2xl border border-zinc-800/80 bg-[#12101a] p-5 space-y-4">
                    <div className="flex items-center justify-between">
                      <h3 className="text-sm font-semibold uppercase tracking-wider text-zinc-300">
                        Visual Consistency &amp; Directorial Vision
                      </h3>
                      <Badge tone="zinc">
                        {analysisData.total_scenes ??
                          (analysisData.scene_by_scene_plan || []).length}{' '}
                        Scenes
                      </Badge>
                    </div>

                    <div className="grid grid-cols-1 gap-3 md:grid-cols-2">
                      {VISION_SECTIONS.map((sec) => (
                        <div
                          key={sec.key}
                          className="rounded-xl border border-zinc-800/80 bg-[#0d0b14] p-4 space-y-1.5"
                        >
                          <span className="block text-[11px] font-semibold uppercase tracking-wider text-purple-300">
                            {sec.label}
                          </span>
                          <p className="text-sm leading-relaxed text-zinc-200">
                            {formatValue(analysisData[sec.key])}
                          </p>
                        </div>
                      ))}
                    </div>
                  </div>

                  {/* Scene-by-Scene Plan */}
                  <div className="space-y-4">
                    <h3 className="text-sm font-semibold uppercase tracking-wider text-zinc-300">
                      Scene-by-Scene Director Plan (
                      {(analysisData.scene_by_scene_plan || []).length})
                    </h3>
                    {(analysisData.scene_by_scene_plan || []).map((sc, idx) => (
                      <SceneDirectionCard
                        key={`${sc.scene_id || idx}-${idx}`}
                        scene={sc}
                        index={idx}
                      />
                    ))}
                  </div>
                </>
              ) : (
                <SceneDirectionCard scene={analysisData} index={0} />
              )}
            </>
          )}
        </div>
      </div>
    </div>
  )
}
