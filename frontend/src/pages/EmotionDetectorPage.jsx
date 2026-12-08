import { useCallback, useEffect, useMemo, useState } from 'react'
import Button from '../components/Button'
import { Badge, FormField, Select } from '../components/FormElements'
import {
  DownloadIcon,
  EmotionIcon,
  FilmScriptIcon,
  SparklesIcon,
} from '../components/Icons'
import {
  analyzeEmotion,
  deleteEmotionAnalysis,
  downloadEmotionReportPdf,
  fetchEmotionAnalyses,
  fetchEmotionAnalysisById,
  fetchScreenplays,
} from '../services/api'

const EMOTION_MODES = [
  {
    id: 'dialogue',
    label: 'Dialogue-Level Emotion Analysis',
    description: 'Detect emotions, intensity, tone, and reasoning for each spoken line.',
  },
  {
    id: 'scene',
    label: 'Scene-Level Emotion Analysis',
    description: 'Evaluate overall scene mood, atmosphere, tension, and turning points.',
  },
  {
    id: 'screenplay',
    label: 'Complete Screenplay Emotion Journey',
    description: 'Track character arcs, emotional peaks/lows, and scene-by-scene timeline.',
  },
]

const INTENSITY_TONE = {
  Low: 'emerald',
  Medium: 'amber',
  High: 'purple',
}

function getIntensityWidth(level) {
  if (level === 'High') return 'w-full'
  if (level === 'Medium') return 'w-2/3'
  return 'w-1/3'
}

function DialogueCards({ dialogues = [], defaultSceneNumber = '', defaultSceneHeading = '' }) {
  if (!Array.isArray(dialogues) || dialogues.length === 0) {
    return (
      <div className="rounded-xl border border-zinc-800 bg-[#0d0b14] p-4 text-xs text-zinc-400">
        No dialogue blocks found in this scene.
      </div>
    )
  }

  return (
    <div className="space-y-3">
      {dialogues.map((d, idx) => (
        <div
          key={`${d.scene_id || 'sc'}-${d.dialogue_index ?? idx}-${idx}`}
          className="rounded-xl border border-zinc-800/80 bg-[#0d0b14] p-4 space-y-2.5"
        >
          <div className="flex flex-wrap items-center justify-between gap-2">
            <div className="flex flex-wrap items-center gap-2">
              <span className="text-xs font-semibold text-purple-300">
                #{d.dialogue_index ?? idx + 1}
              </span>
              <span className="text-sm font-semibold text-zinc-100">
                {d.speaker || 'Unknown Speaker'}
              </span>
              {d.character_id ? (
                <Badge tone="emerald">Linked Character #{d.character_id}</Badge>
              ) : d.speaker === 'Unknown Speaker' ? (
                <Badge tone="zinc">Unattributed</Badge>
              ) : null}
              {d.parenthetical && (
                <span className="text-xs italic text-zinc-400">{d.parenthetical}</span>
              )}
            </div>

            <div className="flex flex-wrap items-center gap-1.5">
              <Badge tone="purple">{d.primary_emotion || 'neutral'}</Badge>
              <Badge tone={INTENSITY_TONE[d.intensity] || 'zinc'}>
                {d.intensity || 'Medium'}
              </Badge>
              {d.emotional_tone && <Badge tone="zinc">{d.emotional_tone}</Badge>}
            </div>
          </div>

          <p className="text-xs text-zinc-500">
            Scene {d.scene_number || defaultSceneNumber || '—'}
            {defaultSceneHeading ? ` · ${defaultSceneHeading}` : ''}
          </p>

          <blockquote className="rounded-lg border-l-2 border-purple-500/60 bg-[#12101a] px-3 py-2 text-sm text-zinc-200">
            “{d.dialogue_text || ''}”
          </blockquote>

          {Array.isArray(d.secondary_emotions) && d.secondary_emotions.length > 0 && (
            <div className="flex flex-wrap items-center gap-1.5">
              <span className="text-[11px] uppercase tracking-wider text-zinc-500 mr-1">
                Secondary:
              </span>
              {d.secondary_emotions.map((sec, i) => (
                <Badge key={`${sec}-${i}`} tone="zinc">
                  {sec}
                </Badge>
              ))}
            </div>
          )}

          {d.reason && <p className="text-xs text-zinc-400 leading-relaxed">{d.reason}</p>}
        </div>
      ))}
    </div>
  )
}

function SceneEmotionSummaryCard({ scene }) {
  if (!scene || typeof scene !== 'object') return null

  return (
    <div className="rounded-2xl border border-zinc-800/80 bg-[#12101a] p-5 space-y-4">
      <div className="flex flex-wrap items-center justify-between gap-2 border-b border-zinc-800/80 pb-3">
        <div>
          <span className="text-xs font-semibold uppercase tracking-wider text-purple-300">
            Scene {scene.scene_number || '—'}
          </span>
          <h3 className="mt-0.5 text-base font-semibold text-zinc-100">
            {scene.scene_heading || 'Untitled Scene'}
          </h3>
        </div>
        <div className="flex flex-wrap items-center gap-2">
          <Badge tone={INTENSITY_TONE[scene.emotion_intensity] || 'zinc'}>
            Intensity: {scene.emotion_intensity || 'Medium'}
          </Badge>
          <Badge tone={INTENSITY_TONE[scene.tension_level] || 'zinc'}>
            Tension: {scene.tension_level || 'Medium'}
          </Badge>
        </div>
      </div>

      <div className="grid grid-cols-1 gap-3 md:grid-cols-2">
        <div className="rounded-xl border border-zinc-800 bg-[#0d0b14] p-3.5 space-y-1">
          <span className="text-[11px] font-semibold uppercase tracking-wider text-purple-300">
            Overall Mood
          </span>
          <p className="text-sm text-zinc-200">{scene.overall_mood || '—'}</p>
        </div>
        <div className="rounded-xl border border-zinc-800 bg-[#0d0b14] p-3.5 space-y-1">
          <span className="text-[11px] font-semibold uppercase tracking-wider text-purple-300">
            Emotional Atmosphere
          </span>
          <p className="text-sm text-zinc-200">{scene.emotional_atmosphere || '—'}</p>
        </div>
      </div>

      {scene.scene_summary && (
        <div className="rounded-xl border border-zinc-800 bg-[#0d0b14] p-3.5 space-y-1">
          <span className="text-[11px] font-semibold uppercase tracking-wider text-zinc-400">
            Scene Summary
          </span>
          <p className="text-sm text-zinc-300 leading-relaxed">{scene.scene_summary}</p>
        </div>
      )}

      <div className="space-y-1.5">
        <span className="block text-xs font-medium uppercase tracking-wider text-zinc-400">
          Dominant Emotions
        </span>
        <div className="flex flex-wrap gap-1.5">
          {(scene.dominant_emotions || []).map((emo, i) => (
            <Badge key={`${emo}-${i}`} tone="purple">
              {emo}
            </Badge>
          ))}
        </div>
      </div>

      {Array.isArray(scene.emotional_turning_points) &&
        scene.emotional_turning_points.length > 0 && (
          <div className="space-y-1.5">
            <span className="block text-xs font-medium uppercase tracking-wider text-zinc-400">
              Emotional Turning Points
            </span>
            <ul className="list-disc pl-5 space-y-1 text-xs text-zinc-300">
              {scene.emotional_turning_points.map((pt, i) => (
                <li key={i}>{pt}</li>
              ))}
            </ul>
          </div>
        )}

      {scene.supporting_evidence && (
        <div className="rounded-xl border border-zinc-800 bg-[#0d0b14] p-3.5 space-y-1">
          <span className="text-[11px] font-semibold uppercase tracking-wider text-zinc-400">
            Supporting Evidence
          </span>
          <p className="text-xs text-zinc-300 leading-relaxed">{scene.supporting_evidence}</p>
        </div>
      )}
    </div>
  )
}

export default function EmotionDetectorPage({
  activeProject,
  projects = [],
  onSelectProject,
  onNavigate,
}) {
  const [screenplays, setScreenplays] = useState([])
  const [selectedScreenplayId, setSelectedScreenplayId] = useState('')
  const [selectedSceneId, setSelectedSceneId] = useState('')
  const [analysisMode, setAnalysisMode] = useState('dialogue')

  const [analyses, setAnalyses] = useState([])
  const [activeAnalysis, setActiveAnalysis] = useState(null)

  const [isLoadingProjectData, setIsLoadingProjectData] = useState(false)
  const [isAnalyzing, setIsAnalyzing] = useState(false)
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

  const screenplayTitleById = useMemo(() => {
    const map = {}
    for (const sp of screenplays) {
      map[String(sp.id)] = sp.title || `Screenplay #${sp.id}`
    }
    return map
  }, [screenplays])

  const refreshHistory = useCallback(async (projectId) => {
    if (!projectId) return
    const resp = await fetchEmotionAnalyses(projectId)
    const list = Array.isArray(resp?.analyses) ? resp.analyses : []
    setAnalyses(list)
    return list
  }, [])

  useEffect(() => {
    let cancelled = false

    // Reset dependent state whenever project changes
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
      fetchEmotionAnalyses(activeProject.id),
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
        setSelectedSceneId(firstSp?.scenes?.[0]?.id ? String(firstSp.scenes[0].id) : '')
        setAnalyses(anaList)
        setActiveAnalysis(anaList[0] || null)
      })
      .catch((err) => {
        if (!cancelled) {
          setError(err.message || 'Failed to load Emotion Detector workspace.')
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
    setActiveAnalysis(null)
    setError('')
    setSuccessMessage('')
  }

  const canAnalyze = useMemo(() => {
    if (!activeProject?.id || !selectedScreenplayId || isAnalyzing || isLoadingProjectData) {
      return false
    }
    if (analysisMode === 'dialogue' || analysisMode === 'scene') {
      return Boolean(selectedSceneId)
    }
    return scenes.length > 0
  }, [
    activeProject?.id,
    selectedScreenplayId,
    analysisMode,
    selectedSceneId,
    scenes.length,
    isAnalyzing,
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
    if ((mode === 'dialogue' || mode === 'scene') && !sceneId) {
      setError('Please select a scene for this analysis mode.')
      return
    }
    if (isAnalyzing) return

    setIsAnalyzing(true)
    setError('')
    setSuccessMessage('')

    try {
      const resp = await analyzeEmotion({
        projectId: activeProject.id,
        screenplayId,
        analysisMode: mode,
        sceneId: mode === 'dialogue' || mode === 'scene' ? sceneId : null,
      })
      const created = resp?.analysis
      await refreshHistory(activeProject.id)
      if (created) {
        setActiveAnalysis(created)
      }
      setSuccessMessage(resp?.message || 'Emotion analysis completed.')
    } catch (err) {
      setError(err.message || 'Unable to run emotion analysis.')
    } finally {
      setIsAnalyzing(false)
    }
  }

  const handleRegenerate = () => {
    if (!activeAnalysis) {
      runAnalysis()
      return
    }
    runAnalysis({
      mode: activeAnalysis.analysisMode || analysisMode,
      screenplayId: activeAnalysis.screenplayId
        ? String(activeAnalysis.screenplayId)
        : selectedScreenplayId,
      sceneId: activeAnalysis.sceneId ? String(activeAnalysis.sceneId) : selectedSceneId,
    })
  }

  const handleOpenHistory = async (item) => {
    if (!item?.id) return
    setIsLoadingDetail(true)
    setError('')
    try {
      const resp = await fetchEmotionAnalysisById(item.id)
      if (resp?.analysis) {
        setActiveAnalysis(resp.analysis)
      }
    } catch (err) {
      setError(err.message || 'Failed to load saved emotion analysis.')
    } finally {
      setIsLoadingDetail(false)
    }
  }

  const handleDelete = async (analysisId) => {
    if (!analysisId || deletingId !== null) return
    if (!window.confirm('Delete this saved emotion analysis?')) {
      return
    }
    setDeletingId(analysisId)
    setError('')
    setSuccessMessage('')
    try {
      await deleteEmotionAnalysis(analysisId)
      await refreshHistory(activeProject.id)
      if (activeAnalysis?.id === analysisId) {
        setActiveAnalysis(null)
      }
      setSuccessMessage('Emotion analysis deleted.')
    } catch (err) {
      setError(err.message || 'Failed to delete emotion analysis.')
    } finally {
      setDeletingId(null)
    }
  }

  const handleDownloadPdf = async (targetId = activeAnalysis?.id) => {
    if (!targetId) return
    setIsDownloadingPdf(true)
    setError('')
    try {
      const filename = await downloadEmotionReportPdf(targetId)
      setSuccessMessage(`Downloaded ${filename}`)
    } catch (err) {
      setError(err.message || 'Failed to download Emotion PDF report.')
    } finally {
      setIsDownloadingPdf(false)
    }
  }

  if (projects.length === 0) {
    return (
      <div className="rounded-2xl border border-zinc-800/80 bg-[#12101a] p-10 text-center">
        <div className="mx-auto mb-4 flex h-12 w-12 items-center justify-center rounded-2xl bg-purple-500/15 text-purple-300">
          <EmotionIcon className="h-6 w-6" />
        </div>
        <h2 className="text-lg font-semibold text-zinc-100">No Projects Found</h2>
        <p className="mt-2 text-sm text-zinc-400">
          Create a project and screenplay first to analyze dialogue and scene emotions.
        </p>
        <div className="mt-6">
          <Button onClick={() => onNavigate?.('create')}>Create Project</Button>
        </div>
      </div>
    )
  }

  const analysisData = activeAnalysis?.analysis || null
  const activeMode =
    activeAnalysis?.analysisMode || analysisData?.analysis_mode || 'dialogue'

  return (
    <div className="space-y-6">
      {/* Header */}
      <div className="flex flex-col gap-4 rounded-2xl border border-zinc-800/80 bg-[#12101a] p-6 lg:flex-row lg:items-center lg:justify-between">
        <div>
          <div className="flex items-center gap-2.5">
            <span className="flex h-9 w-9 items-center justify-center rounded-xl bg-purple-500/15 text-purple-300">
              <EmotionIcon className="h-5 w-5" />
            </span>
            <h1 className="text-xl font-semibold tracking-tight text-zinc-100">
              Emotion Detector
            </h1>
            <Badge tone="purple">Dialogue · Scene · Journey</Badge>
          </div>
          <p className="mt-2 text-sm text-zinc-400">
            Analyze character dialogue emotions, scene atmosphere, turning points, and the
            complete screenplay emotional arc.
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
        {/* Left: Controls & History */}
        <div className="space-y-6 xl:col-span-4">
          <div className="rounded-2xl border border-zinc-800/80 bg-[#12101a] p-5 space-y-5">
            <h2 className="text-sm font-semibold uppercase tracking-wider text-zinc-300">
              1. Screenplay &amp; Analysis Mode
            </h2>

            <FormField label="Screenplay">
              {screenplays.length === 0 && !isLoadingProjectData ? (
                <div className="flex items-center justify-between rounded-xl border border-zinc-800 bg-[#0d0b14] px-3.5 py-2.5 text-xs text-zinc-400">
                  <span>Generate a screenplay first to detect emotions.</span>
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
              {EMOTION_MODES.map((mode) => {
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
                    <div className="flex items-center justify-between gap-2">
                      <span className="text-sm font-medium">{mode.label}</span>
                      {isSelected && <Badge tone="purple">Selected</Badge>}
                    </div>
                    <p className="mt-1 text-xs text-zinc-400">{mode.description}</p>
                  </button>
                )
              })}
            </div>

            {(analysisMode === 'dialogue' || analysisMode === 'scene') && (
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
              disabled={!canAnalyze}
            >
              <SparklesIcon className="h-4 w-4" />
              {isAnalyzing ? 'Analyzing Emotions...' : 'Analyze Emotions'}
            </Button>
          </div>

          {/* Saved History */}
          <div className="rounded-2xl border border-zinc-800/80 bg-[#12101a] p-5 space-y-4">
            <div className="flex items-center justify-between">
              <h2 className="text-sm font-semibold uppercase tracking-wider text-zinc-300">
                2. Analysis History
              </h2>
              <Badge tone="zinc">{analyses.length}</Badge>
            </div>

            {isLoadingProjectData ? (
              <p className="text-xs text-zinc-500">Loading saved emotion analyses...</p>
            ) : analyses.length === 0 ? (
              <p className="text-xs text-zinc-500">
                No emotion analyses saved for this project yet.
              </p>
            ) : (
              <div className="space-y-2.5 max-h-80 overflow-y-auto pr-1">
                {analyses.map((item) => {
                  const isCurrent = activeAnalysis?.id === item.id
                  const spTitle =
                    screenplayTitleById[String(item.screenplayId)] ||
                    `Screenplay #${item.screenplayId}`
                  return (
                    <div
                      key={item.id}
                      className={`rounded-xl border p-3 space-y-2.5 transition-colors ${
                        isCurrent
                          ? 'border-purple-500/60 bg-purple-600/10'
                          : 'border-zinc-800 bg-[#0d0b14] hover:border-zinc-700'
                      }`}
                    >
                      <div className="min-w-0">
                        <div className="flex flex-wrap items-center gap-1.5">
                          <Badge tone="purple">{item.analysisMode}</Badge>
                          {item.sceneId && <Badge tone="zinc">{item.sceneId}</Badge>}
                        </div>
                        <p className="mt-1.5 text-xs font-medium text-zinc-200 truncate">
                          {spTitle}
                        </p>
                        <p className="mt-0.5 text-[11px] text-zinc-500">
                          {item.createdAt
                            ? new Date(item.createdAt).toLocaleString()
                            : ''}
                        </p>
                      </div>

                      <div className="flex flex-wrap items-center gap-2 pt-1 border-t border-zinc-800/80">
                        <Button
                          type="button"
                          size="sm"
                          variant="secondary"
                          onClick={() => handleOpenHistory(item)}
                          disabled={isLoadingDetail}
                        >
                          Open
                        </Button>
                        <Button
                          type="button"
                          size="sm"
                          variant="ghost"
                          onClick={() => handleDownloadPdf(item.id)}
                          disabled={isDownloadingPdf}
                        >
                          <DownloadIcon className="h-3.5 w-3.5" />
                          PDF
                        </Button>
                        <Button
                          type="button"
                          size="sm"
                          variant="danger"
                          onClick={() => handleDelete(item.id)}
                          disabled={deletingId !== null}
                          className="ml-auto"
                        >
                          {deletingId === item.id ? 'Deleting...' : 'Delete'}
                        </Button>
                      </div>
                    </div>
                  )
                })}
              </div>
            )}
          </div>
        </div>

        {/* Right: Results */}
        <div className="space-y-6 xl:col-span-8">
          {isLoadingDetail ? (
            <div className="rounded-2xl border border-zinc-800/80 bg-[#12101a] p-10 text-center text-sm text-zinc-400">
              Loading emotion analysis...
            </div>
          ) : isAnalyzing ? (
            <div className="rounded-2xl border border-purple-500/30 bg-[#12101a] p-10 text-center space-y-3">
              <div className="mx-auto flex h-11 w-11 items-center justify-center rounded-2xl bg-purple-500/15 text-purple-300 animate-pulse">
                <EmotionIcon className="h-5 w-5" />
              </div>
              <h2 className="text-base font-semibold text-zinc-100">
                Detecting Emotional Beats
              </h2>
              <p className="text-sm text-zinc-400">
                Analyzing character dialogue, scene atmosphere, and tension with Groq AI...
              </p>
            </div>
          ) : !activeAnalysis || !analysisData ? (
            <div className="rounded-2xl border border-zinc-800/80 bg-[#12101a] p-10 text-center">
              <div className="mx-auto mb-3 flex h-12 w-12 items-center justify-center rounded-2xl bg-purple-500/15 text-purple-300">
                <EmotionIcon className="h-6 w-6" />
              </div>
              <h2 className="text-base font-semibold text-zinc-100">
                No Emotion Analysis Selected
              </h2>
              <p className="mt-2 text-sm text-zinc-400">
                Choose a screenplay and mode on the left, then click{' '}
                <span className="text-purple-300 font-medium">Analyze Emotions</span>.
              </p>
            </div>
          ) : (
            <>
              {/* Toolbar */}
              <div className="flex flex-col gap-4 rounded-2xl border border-zinc-800/80 bg-[#12101a] p-5 sm:flex-row sm:items-center sm:justify-between">
                <div className="space-y-1">
                  <div className="flex flex-wrap items-center gap-2">
                    <Badge tone="purple">Mode: {activeMode}</Badge>
                    {activeAnalysis.model && (
                      <Badge tone="zinc">{activeAnalysis.model}</Badge>
                    )}
                  </div>
                  <h2 className="text-lg font-semibold text-zinc-100">
                    {activeMode === 'screenplay'
                      ? 'Complete Screenplay Emotion Journey'
                      : `Scene ${analysisData.scene_number || ''}: ${
                          analysisData.scene_heading || 'Emotion Report'
                        }`}
                  </h2>
                </div>

                <div className="flex flex-wrap items-center gap-2">
                  <Button
                    size="sm"
                    variant="secondary"
                    onClick={handleRegenerate}
                    disabled={isAnalyzing}
                  >
                    <SparklesIcon className="h-3.5 w-3.5" />
                    Regenerate
                  </Button>
                  <Button
                    size="sm"
                    variant="primary"
                    onClick={() => handleDownloadPdf(activeAnalysis.id)}
                    disabled={isDownloadingPdf}
                  >
                    <DownloadIcon className="h-3.5 w-3.5" />
                    {isDownloadingPdf ? 'Preparing PDF...' : 'Download PDF'}
                  </Button>
                </div>
              </div>

              {/* Dialogue Mode View */}
              {activeMode === 'dialogue' && (
                <div className="rounded-2xl border border-zinc-800/80 bg-[#12101a] p-5 space-y-4">
                  <div className="flex items-center justify-between">
                    <h3 className="text-sm font-semibold uppercase tracking-wider text-zinc-300">
                      Dialogue-Level Emotions ({analysisData.total_dialogues ?? (analysisData.dialogues || []).length})
                    </h3>
                  </div>
                  <DialogueCards
                    dialogues={analysisData.dialogues}
                    defaultSceneNumber={analysisData.scene_number}
                    defaultSceneHeading={analysisData.scene_heading}
                  />
                </div>
              )}

              {/* Scene Mode View */}
              {activeMode === 'scene' && <SceneEmotionSummaryCard scene={analysisData} />}

              {/* Complete Screenplay Mode View */}
              {activeMode === 'screenplay' && (
                <>
                  {/* Overall Summary, Peaks & Low Points */}
                  <div className="rounded-2xl border border-zinc-800/80 bg-[#12101a] p-5 space-y-4">
                    <div className="flex flex-wrap items-center justify-between gap-2">
                      <h3 className="text-sm font-semibold uppercase tracking-wider text-zinc-300">
                        Screenplay Emotional Summary
                      </h3>
                      <div className="flex gap-2">
                        <Badge tone="zinc">{analysisData.total_scenes ?? 0} Scenes</Badge>
                        <Badge tone="zinc">{analysisData.total_dialogues ?? 0} Lines</Badge>
                      </div>
                    </div>

                    {analysisData.screenplay_emotional_summary && (
                      <p className="text-sm text-zinc-200 leading-relaxed">
                        {analysisData.screenplay_emotional_summary}
                      </p>
                    )}

                    {Array.isArray(analysisData.dominant_emotions) &&
                      analysisData.dominant_emotions.length > 0 && (
                        <div className="flex flex-wrap items-center gap-2">
                          <span className="text-xs uppercase tracking-wider text-zinc-500">
                            Dominant:
                          </span>
                          {analysisData.dominant_emotions.map((emo, i) => (
                            <Badge key={`${emo}-${i}`} tone="purple">
                              {emo}
                            </Badge>
                          ))}
                        </div>
                      )}

                    <div className="grid grid-cols-1 gap-3 md:grid-cols-2">
                      <div className="rounded-xl border border-purple-500/30 bg-purple-950/15 p-3.5 space-y-1.5">
                        <span className="block text-[11px] font-semibold uppercase tracking-wider text-purple-300">
                          Emotional Peaks
                        </span>
                        {(analysisData.emotional_peaks || []).map((pk, i) => (
                          <p key={i} className="text-xs text-zinc-200">
                            Scene {pk.scene_number}: {pk.scene_heading} — {pk.overall_mood} (
                            {(pk.dominant_emotions || []).join(', ')})
                          </p>
                        ))}
                      </div>
                      <div className="rounded-xl border border-zinc-800 bg-[#0d0b14] p-3.5 space-y-1.5">
                        <span className="block text-[11px] font-semibold uppercase tracking-wider text-zinc-400">
                          Emotional Low Points
                        </span>
                        {(analysisData.emotional_low_points || []).map((lw, i) => (
                          <p key={i} className="text-xs text-zinc-300">
                            Scene {lw.scene_number}: {lw.scene_heading} — {lw.overall_mood} (
                            {(lw.dominant_emotions || []).join(', ')})
                          </p>
                        ))}
                      </div>
                    </div>
                  </div>

                  {/* Scene-by-Scene Emotion Timeline (Preserving Backend Order) */}
                  <div className="rounded-2xl border border-zinc-800/80 bg-[#12101a] p-5 space-y-4">
                    <h3 className="text-sm font-semibold uppercase tracking-wider text-zinc-300">
                      Scene-by-Scene Emotion Timeline
                    </h3>
                    <div className="space-y-3">
                      {(analysisData.emotion_timeline || []).map((tl, idx) => (
                        <div
                          key={`${tl.scene_id || idx}-${idx}`}
                          className="rounded-xl border border-zinc-800 bg-[#0d0b14] p-3.5 space-y-2"
                        >
                          <div className="flex flex-wrap items-center justify-between gap-2">
                            <span className="text-xs font-semibold text-zinc-100">
                              Scene {tl.scene_number}: {tl.scene_heading}
                            </span>
                            <div className="flex flex-wrap items-center gap-1.5">
                              <Badge tone="purple">{tl.overall_mood}</Badge>
                              <Badge tone={INTENSITY_TONE[tl.emotion_intensity] || 'zinc'}>
                                {tl.emotion_intensity}
                              </Badge>
                            </div>
                          </div>
                          <div className="h-2 w-full rounded-full bg-zinc-800 overflow-hidden">
                            <div
                              className={`h-full rounded-full bg-gradient-to-r from-purple-600 to-violet-400 ${getIntensityWidth(
                                tl.emotion_intensity
                              )}`}
                            />
                          </div>
                          <div className="flex flex-wrap gap-1.5">
                            {(tl.dominant_emotions || []).map((e, i) => (
                              <Badge key={`${e}-${i}`} tone="zinc">
                                {e}
                              </Badge>
                            ))}
                          </div>
                        </div>
                      ))}
                    </div>
                  </div>

                  {/* Character Emotion Progression */}
                  {Array.isArray(analysisData.character_emotion_progression) &&
                    analysisData.character_emotion_progression.length > 0 && (
                      <div className="rounded-2xl border border-zinc-800/80 bg-[#12101a] p-5 space-y-4">
                        <h3 className="text-sm font-semibold uppercase tracking-wider text-zinc-300">
                          Character Emotion Progression
                        </h3>
                        <div className="grid grid-cols-1 gap-3 md:grid-cols-2">
                          {analysisData.character_emotion_progression.map((ch, idx) => (
                            <div
                              key={`${ch.character_name || idx}-${idx}`}
                              className="rounded-xl border border-zinc-800 bg-[#0d0b14] p-4 space-y-2"
                            >
                              <div className="flex items-center justify-between gap-2">
                                <span className="text-sm font-semibold text-zinc-100">
                                  {ch.character_name || 'Unknown Speaker'}
                                </span>
                                <Badge tone={INTENSITY_TONE[ch.peak_intensity] || 'zinc'}>
                                  Peak: {ch.peak_intensity || 'Medium'}
                                </Badge>
                              </div>
                              <p className="text-xs text-zinc-400">
                                {ch.total_lines || 0} lines · Dominant:{' '}
                                {(ch.dominant_emotions || []).join(', ') || 'neutral'}
                              </p>
                              <div className="flex flex-wrap gap-1.5 pt-1">
                                {(ch.timeline || []).map((step, sIdx) => (
                                  <Badge key={sIdx} tone="zinc">
                                    SC{step.scene_number}: {step.primary_emotion}
                                  </Badge>
                                ))}
                              </div>
                            </div>
                          ))}
                        </div>
                      </div>
                    )}

                  {/* Per-Scene Results + Dialogues */}
                  <div className="space-y-4">
                    <h3 className="text-sm font-semibold uppercase tracking-wider text-zinc-300">
                      Scene-by-Scene Breakdown ({(analysisData.scene_results || []).length})
                    </h3>
                    {(analysisData.scene_results || []).map((sc, idx) => (
                      <div key={`${sc.scene_id || idx}-${idx}`} className="space-y-3">
                        <SceneEmotionSummaryCard scene={sc} />
                        <div className="rounded-2xl border border-zinc-800/80 bg-[#12101a] p-5 space-y-3">
                          <h4 className="text-xs font-semibold uppercase tracking-wider text-zinc-400">
                            Scene {sc.scene_number} Dialogue Emotions
                          </h4>
                          <DialogueCards
                            dialogues={sc.dialogues}
                            defaultSceneNumber={sc.scene_number}
                            defaultSceneHeading={sc.scene_heading}
                          />
                        </div>
                      </div>
                    ))}
                  </div>
                </>
              )}
            </>
          )}
        </div>
      </div>
    </div>
  )
}
