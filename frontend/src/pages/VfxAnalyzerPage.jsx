import { useEffect, useMemo, useRef, useState } from 'react'
import Button from '../components/Button'
import { Badge, FormField, Select, Textarea } from '../components/FormElements'
import {
  DownloadIcon,
  FilmScriptIcon,
  SparklesIcon,
  UploadIcon,
  WandVfxIcon,
} from '../components/Icons'
import {
  analyzeVfx,
  deleteVfxAnalysis,
  downloadVfxReportPdf,
  fetchScreenplays,
  fetchVfxAnalyses,
  fetchVfxAnalysisById,
  fetchVfxVideos,
  uploadVfxVideo,
} from '../services/api'

const MAX_VIDEO_BYTES = 100 * 1024 * 1024
const ALLOWED_VIDEO_EXTENSIONS = ['.mp4', '.mov', '.webm']

const ANALYSIS_MODES = [
  {
    id: 'screenplay',
    label: 'Screenplay Only',
    description: 'Detect VFX needs from screenplay scenes, environments, and action.',
  },
  {
    id: 'video',
    label: 'Video Only',
    description: 'Inspect representative frames from an uploaded video clip.',
  },
  {
    id: 'combined',
    label: 'Screenplay + Video',
    description: 'Cross-check screenplay intent against uploaded visual footage.',
  },
]

const STATUS_BADGE_MAP = {
  required: { label: 'VFX Required', tone: 'purple' },
  optional: { label: 'Optional', tone: 'amber' },
  not_required: { label: 'Not Required', tone: 'emerald' },
  uncertain: { label: 'Uncertain', tone: 'zinc' },
}

const COMPLEXITY_BADGE_MAP = {
  low: { label: 'Low', tone: 'emerald' },
  medium: { label: 'Medium', tone: 'amber' },
  high: { label: 'High', tone: 'purple' },
  complex: { label: 'Complex', tone: 'purple' },
}

function formatInr(amount) {
  if (amount === null || amount === undefined || Number.isNaN(Number(amount))) {
    return '₹0'
  }
  return new Intl.NumberFormat('en-IN', {
    style: 'currency',
    currency: 'INR',
    maximumFractionDigits: 0,
  }).format(Number(amount))
}

function formatBytes(bytes) {
  if (!bytes || Number.isNaN(Number(bytes))) return '0 B'
  const units = ['B', 'KB', 'MB', 'GB']
  let value = Number(bytes)
  let unitIdx = 0
  while (value >= 1024 && unitIdx < units.length - 1) {
    value /= 1024
    unitIdx += 1
  }
  return `${value.toFixed(unitIdx === 0 ? 0 : 2)} ${units[unitIdx]}`
}

function formatDuration(seconds) {
  if (seconds === null || seconds === undefined || Number.isNaN(Number(seconds))) {
    return '—'
  }
  const total = Math.round(Number(seconds))
  const mins = Math.floor(total / 60)
  const secs = total % 60
  return mins > 0 ? `${mins}m ${secs}s` : `${secs}s`
}

function validateVideoFile(file) {
  if (!file) return 'Please choose a video file.'
  const lower = (file.name || '').toLowerCase()
  const hasValidExt = ALLOWED_VIDEO_EXTENSIONS.some((ext) => lower.endsWith(ext))
  if (!hasValidExt) {
    return 'Unsupported video format. Please upload a .mp4, .mov, or .webm file.'
  }
  if (file.size <= 0) {
    return 'Selected video file is empty.'
  }
  if (file.size > MAX_VIDEO_BYTES) {
    return `File exceeds the 100 MB upload limit (${formatBytes(file.size)}).`
  }
  return ''
}

function TagGroup({ items, tone = 'zinc', emptyText = 'None' }) {
  if (!items || items.length === 0) {
    return <span className="text-xs italic text-zinc-500">{emptyText}</span>
  }
  return (
    <div className="flex flex-wrap gap-1.5">
      {items.map((item, idx) => (
        <Badge key={`${item}-${idx}`} tone={tone}>
          {item}
        </Badge>
      ))}
    </div>
  )
}

export default function VfxAnalyzerPage({
  activeProject,
  projects = [],
  onSelectProject,
  onNavigate,
}) {
  const fileInputRef = useRef(null)

  const [screenplays, setScreenplays] = useState([])
  const [selectedScreenplayId, setSelectedScreenplayId] = useState('')

  const [videos, setVideos] = useState([])
  const [selectedVideoId, setSelectedVideoId] = useState('')
  const [pendingFile, setPendingFile] = useState(null)

  const [analysisMode, setAnalysisMode] = useState('screenplay')
  const [mappingNote, setMappingNote] = useState('')

  const [analyses, setAnalyses] = useState([])
  const [activeAnalysis, setActiveAnalysis] = useState(null)

  const [isLoadingProjectData, setIsLoadingProjectData] = useState(false)
  const [isUploadingVideo, setIsUploadingVideo] = useState(false)
  const [isAnalyzing, setIsAnalyzing] = useState(false)
  const [isLoadingDetail, setIsLoadingDetail] = useState(false)
  const [isDownloadingPdf, setIsDownloadingPdf] = useState(false)
  const [deletingAnalysisId, setDeletingAnalysisId] = useState(null)

  const [error, setError] = useState('')
  const [successMessage, setSuccessMessage] = useState('')

  const selectedVideo = useMemo(
    () => videos.find((v) => String(v.id) === String(selectedVideoId)) || null,
    [videos, selectedVideoId]
  )

  useEffect(() => {
    let cancelled = false

    // Reset all project-dependent state whenever the active project changes
    setScreenplays([])
    setSelectedScreenplayId('')
    setVideos([])
    setSelectedVideoId('')
    setPendingFile(null)
    setAnalyses([])
    setActiveAnalysis(null)
    setError('')
    setSuccessMessage('')
    if (fileInputRef.current) {
      fileInputRef.current.value = ''
    }

    if (!activeProject?.id) {
      return
    }

    setIsLoadingProjectData(true)
    Promise.all([
      fetchScreenplays(activeProject.id),
      fetchVfxVideos(activeProject.id),
      fetchVfxAnalyses(activeProject.id),
    ])
      .then(([loadedScreenplays, loadedVideosResp, loadedAnalysesResp]) => {
        if (cancelled) return

        const spList = Array.isArray(loadedScreenplays) ? loadedScreenplays : []
        const vidList = Array.isArray(loadedVideosResp?.videos)
          ? loadedVideosResp.videos
          : []
        const anaList = Array.isArray(loadedAnalysesResp?.analyses)
          ? loadedAnalysesResp.analyses
          : []

        setScreenplays(spList)
        setSelectedScreenplayId(spList[0]?.id ? String(spList[0].id) : '')
        setVideos(vidList)
        setSelectedVideoId(vidList[0]?.id ? String(vidList[0].id) : '')
        setAnalyses(anaList)
        setActiveAnalysis(anaList[0] || null)
      })
      .catch((err) => {
        if (!cancelled) {
          setError(err.message || 'Failed to load VFX workspace data.')
        }
      })
      .finally(() => {
        if (!cancelled) setIsLoadingProjectData(false)
      })

    return () => {
      cancelled = true
    }
  }, [activeProject?.id])

  const canRunAnalysis = useMemo(() => {
    if (!activeProject?.id || isAnalyzing || isUploadingVideo) return false
    if (analysisMode === 'screenplay') return Boolean(selectedScreenplayId)
    if (analysisMode === 'video') return Boolean(selectedVideoId)
    if (analysisMode === 'combined') {
      return Boolean(selectedScreenplayId) && Boolean(selectedVideoId)
    }
    return false
  }, [
    activeProject?.id,
    analysisMode,
    selectedScreenplayId,
    selectedVideoId,
    isAnalyzing,
    isUploadingVideo,
  ])

  const analysisResult = activeAnalysis?.analysis || null
  const scenes = Array.isArray(analysisResult?.scenes) ? analysisResult.scenes : []
  const vfxRequiredCount = useMemo(
    () => scenes.filter((sc) => sc?.vfx_status === 'required').length,
    [scenes]
  )

  const handleFileChange = (event) => {
    const file = event.target.files?.[0] || null
    setError('')
    setSuccessMessage('')
    if (!file) {
      setPendingFile(null)
      return
    }
    const validationError = validateVideoFile(file)
    if (validationError) {
      setPendingFile(null)
      setError(validationError)
      event.target.value = ''
      return
    }
    setPendingFile(file)
  }

  const handleUploadVideo = async () => {
    if (!activeProject?.id) {
      setError('Select a project before uploading a video.')
      return
    }
    const validationError = validateVideoFile(pendingFile)
    if (validationError) {
      setError(validationError)
      return
    }

    setIsUploadingVideo(true)
    setError('')
    setSuccessMessage('')

    try {
      const resp = await uploadVfxVideo({
        projectId: activeProject.id,
        screenplayId: selectedScreenplayId || null,
        file: pendingFile,
      })
      const uploaded = resp?.video
      if (uploaded) {
        setVideos((prev) => [uploaded, ...prev])
        setSelectedVideoId(String(uploaded.id))
      }
      setPendingFile(null)
      if (fileInputRef.current) {
        fileInputRef.current.value = ''
      }
      setSuccessMessage(resp?.message || 'Video uploaded and validated.')
    } catch (err) {
      setError(err.message || 'Video upload failed.')
    } finally {
      setIsUploadingVideo(false)
    }
  }

  const handleRunAnalysis = async () => {
    if (!activeProject?.id) {
      setError('Please select a project first.')
      return
    }
    if ((analysisMode === 'screenplay' || analysisMode === 'combined') && !selectedScreenplayId) {
      setError('Please select a screenplay for this analysis mode.')
      return
    }
    if ((analysisMode === 'video' || analysisMode === 'combined') && !selectedVideoId) {
      setError('Please upload or select a video for this analysis mode.')
      return
    }

    setIsAnalyzing(true)
    setError('')
    setSuccessMessage('')

    try {
      const resp = await analyzeVfx({
        projectId: activeProject.id,
        analysisMode,
        screenplayId:
          analysisMode === 'screenplay' || analysisMode === 'combined'
            ? selectedScreenplayId
            : null,
        videoId:
          analysisMode === 'video' || analysisMode === 'combined'
            ? selectedVideoId
            : null,
        mappingNote: analysisMode === 'combined' ? mappingNote : '',
      })
      const created = resp?.analysis
      if (created) {
        setAnalyses((prev) => [created, ...prev])
        setActiveAnalysis(created)
      }
      setSuccessMessage(resp?.message || 'VFX analysis completed.')
    } catch (err) {
      setError(err.message || 'VFX analysis failed.')
    } finally {
      setIsAnalyzing(false)
    }
  }

  const handleSelectHistoryItem = async (item) => {
    if (!item?.id) return
    setIsLoadingDetail(true)
    setError('')
    try {
      const resp = await fetchVfxAnalysisById(item.id)
      if (resp?.analysis) {
        setActiveAnalysis(resp.analysis)
      }
    } catch (err) {
      setError(err.message || 'Failed to load VFX analysis details.')
    } finally {
      setIsLoadingDetail(false)
    }
  }

  const handleDeleteAnalysis = async (analysisId) => {
    if (!analysisId) return
    setDeletingAnalysisId(analysisId)
    setError('')
    setSuccessMessage('')
    try {
      await deleteVfxAnalysis(analysisId)
      const remaining = analyses.filter((item) => item.id !== analysisId)
      setAnalyses(remaining)
      if (activeAnalysis?.id === analysisId) {
        setActiveAnalysis(remaining[0] || null)
      }
      setSuccessMessage('VFX analysis deleted.')
    } catch (err) {
      setError(err.message || 'Failed to delete VFX analysis.')
    } finally {
      setDeletingAnalysisId(null)
    }
  }

  const handleDownloadPdf = async () => {
    if (!activeAnalysis?.id) return
    setIsDownloadingPdf(true)
    setError('')
    try {
      const filename = await downloadVfxReportPdf(activeAnalysis.id)
      setSuccessMessage(`Downloaded ${filename}`)
    } catch (err) {
      setError(err.message || 'Failed to download VFX PDF report.')
    } finally {
      setIsDownloadingPdf(false)
    }
  }

  if (projects.length === 0) {
    return (
      <div className="rounded-2xl border border-zinc-800/80 bg-[#12101a] p-10 text-center">
        <div className="mx-auto mb-4 flex h-12 w-12 items-center justify-center rounded-2xl bg-purple-500/15 text-purple-300">
          <WandVfxIcon className="h-6 w-6" />
        </div>
        <h2 className="text-lg font-semibold text-zinc-100">No Projects Found</h2>
        <p className="mt-2 text-sm text-zinc-400">
          Create a film project first to run screenplay and video VFX analysis.
        </p>
        <div className="mt-6">
          <Button onClick={() => onNavigate?.('create')}>Create Project</Button>
        </div>
      </div>
    )
  }

  return (
    <div className="space-y-6">
      {/* Header */}
      <div className="flex flex-col gap-4 rounded-2xl border border-zinc-800/80 bg-[#12101a] p-6 lg:flex-row lg:items-center lg:justify-between">
        <div>
          <div className="flex items-center gap-2.5">
            <span className="flex h-9 w-9 items-center justify-center rounded-xl bg-purple-500/15 text-purple-300">
              <WandVfxIcon className="h-5 w-5" />
            </span>
            <h1 className="text-xl font-semibold tracking-tight text-zinc-100">
              VFX Requirement Analyzer
            </h1>
            <Badge tone="purple">Screenplay + Video</Badge>
          </div>
          <p className="mt-2 text-sm text-zinc-400">
            Estimate scene-level VFX requirements, complexity, INR budgets, and practical
            alternatives from screenplays and uploaded footage.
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
        <div className="rounded-xl border border-rose-500/40 bg-rose-950/40 px-4 py-3 text-sm text-rose-200">
          {error}
        </div>
      )}
      {successMessage && (
        <div className="rounded-xl border border-emerald-500/40 bg-emerald-950/40 px-4 py-3 text-sm text-emerald-200">
          {successMessage}
        </div>
      )}

      {/* Configuration & Upload Grid */}
      <div className="grid grid-cols-1 gap-6 xl:grid-cols-12">
        {/* Left: Mode, Screenplay & Video Controls */}
        <div className="space-y-6 xl:col-span-5">
          <div className="rounded-2xl border border-zinc-800/80 bg-[#12101a] p-5 space-y-5">
            <h2 className="text-sm font-semibold uppercase tracking-wider text-zinc-300">
              1. Analysis Mode & Inputs
            </h2>

            {/* Mode selector */}
            <div className="grid grid-cols-1 gap-2.5">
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
                    className={`rounded-xl border p-3.5 text-left transition-all cursor-pointer ${
                      isSelected
                        ? 'border-purple-500/60 bg-purple-600/15 text-zinc-100 shadow-sm shadow-purple-950/30'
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

            {/* Screenplay Selector */}
            {(analysisMode === 'screenplay' || analysisMode === 'combined') && (
              <FormField
                label="Screenplay"
                hint={
                  screenplays.length === 0 && !isLoadingProjectData
                    ? 'No screenplays found for this project.'
                    : undefined
                }
              >
                {screenplays.length === 0 && !isLoadingProjectData ? (
                  <div className="flex items-center justify-between rounded-xl border border-zinc-800 bg-[#0d0b14] px-3.5 py-2.5 text-xs text-zinc-400">
                    <span>Generate a screenplay first to analyze script scenes.</span>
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
                    onChange={(e) => setSelectedScreenplayId(e.target.value)}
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
            )}

            {/* Video Upload & Selector */}
            {(analysisMode === 'video' || analysisMode === 'combined') && (
              <div className="space-y-4 rounded-xl border border-zinc-800/80 bg-[#0d0b14] p-4">
                <div className="flex items-center justify-between">
                  <span className="text-xs font-medium uppercase tracking-wider text-zinc-400">
                    Video Clip (.mp4, .mov, .webm · max 100 MB)
                  </span>
                </div>

                <div className="space-y-3">
                  <input
                    ref={fileInputRef}
                    type="file"
                    accept=".mp4,.mov,.webm,video/mp4,video/quicktime,video/webm"
                    onChange={handleFileChange}
                    className="block w-full text-xs text-zinc-400 file:mr-3 file:rounded-lg file:border file:border-zinc-700 file:bg-zinc-900 file:px-3 file:py-1.5 file:text-xs file:font-medium file:text-zinc-200 hover:file:border-purple-500/50 cursor-pointer"
                  />

                  {pendingFile && (
                    <div className="flex items-center justify-between rounded-lg border border-zinc-800 bg-[#12101a] px-3 py-2 text-xs">
                      <div className="truncate pr-2">
                        <span className="font-medium text-zinc-200">{pendingFile.name}</span>
                        <span className="ml-2 text-zinc-500">
                          ({formatBytes(pendingFile.size)})
                        </span>
                      </div>
                      <Button
                        size="sm"
                        onClick={handleUploadVideo}
                        disabled={isUploadingVideo}
                      >
                        <UploadIcon className="h-3.5 w-3.5" />
                        {isUploadingVideo ? 'Uploading...' : 'Upload Video'}
                      </Button>
                    </div>
                  )}
                </div>

                <FormField label="Select Uploaded Video">
                  <Select
                    value={selectedVideoId}
                    onChange={(e) => setSelectedVideoId(e.target.value)}
                    disabled={isLoadingProjectData || videos.length === 0}
                  >
                    {videos.length === 0 ? (
                      <option value="">No videos uploaded for this project yet</option>
                    ) : (
                      videos.map((vid) => (
                        <option key={vid.id} value={vid.id}>
                          {vid.originalFilename} ({formatDuration(vid.durationSeconds)})
                        </option>
                      ))
                    )}
                  </Select>
                </FormField>

                {selectedVideo && (
                  <div className="grid grid-cols-2 gap-2 rounded-lg border border-zinc-800/80 bg-[#12101a] p-3 text-xs">
                    <div>
                      <span className="text-zinc-500">Duration: </span>
                      <span className="text-zinc-200">
                        {formatDuration(selectedVideo.durationSeconds)}
                      </span>
                    </div>
                    <div>
                      <span className="text-zinc-500">Resolution: </span>
                      <span className="text-zinc-200">
                        {selectedVideo.width} × {selectedVideo.height}
                      </span>
                    </div>
                    <div>
                      <span className="text-zinc-500">FPS: </span>
                      <span className="text-zinc-200">
                        {selectedVideo.fps ? Number(selectedVideo.fps).toFixed(2) : '—'}
                      </span>
                    </div>
                    <div>
                      <span className="text-zinc-500">Size: </span>
                      <span className="text-zinc-200">
                        {formatBytes(selectedVideo.fileSizeBytes)}
                      </span>
                    </div>
                  </div>
                )}
              </div>
            )}

            {/* Optional mapping note for combined mode */}
            {analysisMode === 'combined' && (
              <FormField
                label="Scene-to-Video Mapping Note (Optional)"
                hint="Clarify which screenplay scene or beat corresponds to this clip."
              >
                <Textarea
                  rows={2}
                  value={mappingNote}
                  onChange={(e) => setMappingNote(e.target.value)}
                  placeholder="e.g., Clip covers Scene 2 rooftop chase pre-vis"
                />
              </FormField>
            )}

            <Button
              className="w-full"
              size="lg"
              onClick={handleRunAnalysis}
              disabled={!canRunAnalysis}
            >
              <SparklesIcon className="h-4 w-4" />
              {isAnalyzing ? 'Analyzing VFX Requirements...' : 'Run VFX Analysis'}
            </Button>
          </div>

          {/* Analysis History */}
          <div className="rounded-2xl border border-zinc-800/80 bg-[#12101a] p-5 space-y-4">
            <div className="flex items-center justify-between">
              <h2 className="text-sm font-semibold uppercase tracking-wider text-zinc-300">
                2. Saved Analyses
              </h2>
              <Badge tone="zinc">{analyses.length}</Badge>
            </div>

            {isLoadingProjectData ? (
              <p className="text-xs text-zinc-500">Loading saved analyses...</p>
            ) : analyses.length === 0 ? (
              <p className="text-xs text-zinc-500">
                No VFX analyses saved for this project yet.
              </p>
            ) : (
              <div className="space-y-2.5 max-h-80 overflow-y-auto pr-1">
                {analyses.map((item) => {
                  const isCurrent = activeAnalysis?.id === item.id
                  const budget = item?.analysis?.estimated_total_budget_inr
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
                          onClick={() => handleSelectHistoryItem(item)}
                          className="flex-1 text-left cursor-pointer"
                        >
                          <div className="flex flex-wrap items-center gap-2">
                            <Badge tone="purple">{item.analysisMode}</Badge>
                            <span className="text-xs font-medium text-zinc-200">
                              {formatInr(budget)}
                            </span>
                          </div>
                          <p className="mt-1.5 text-xs text-zinc-400 line-clamp-2">
                            {item?.analysis?.overall_summary || 'VFX Analysis'}
                          </p>
                          <p className="mt-1 text-[11px] text-zinc-500">
                            {item.createdAt
                              ? new Date(item.createdAt).toLocaleString()
                              : ''}
                          </p>
                        </button>
                        <button
                          type="button"
                          onClick={() => handleDeleteAnalysis(item.id)}
                          disabled={deletingAnalysisId === item.id}
                          className="rounded-lg px-2 py-1 text-xs text-zinc-500 hover:bg-rose-950/50 hover:text-rose-300 cursor-pointer disabled:opacity-40"
                          title="Delete analysis"
                        >
                          {deletingAnalysisId === item.id ? '...' : 'Delete'}
                        </button>
                      </div>
                    </div>
                  )
                })}
              </div>
            )}
          </div>
        </div>

        {/* Right: Results & Scene Breakdown */}
        <div className="space-y-6 xl:col-span-7">
          {isLoadingDetail ? (
            <div className="rounded-2xl border border-zinc-800/80 bg-[#12101a] p-10 text-center text-sm text-zinc-400">
              Loading VFX analysis details...
            </div>
          ) : !activeAnalysis || !analysisResult ? (
            <div className="rounded-2xl border border-zinc-800/80 bg-[#12101a] p-10 text-center">
              <div className="mx-auto mb-3 flex h-12 w-12 items-center justify-center rounded-2xl bg-purple-500/15 text-purple-300">
                <WandVfxIcon className="h-6 w-6" />
              </div>
              <h2 className="text-base font-semibold text-zinc-100">
                No VFX Analysis Selected
              </h2>
              <p className="mt-2 text-sm text-zinc-400">
                Choose an analysis mode on the left and run VFX detection, or select a saved
                analysis from history.
              </p>
            </div>
          ) : (
            <>
              {/* Summary & PDF Header */}
              <div className="rounded-2xl border border-zinc-800/80 bg-[#12101a] p-6 space-y-5">
                <div className="flex flex-col gap-4 sm:flex-row sm:items-start sm:justify-between">
                  <div className="space-y-1.5">
                    <div className="flex flex-wrap items-center gap-2">
                      <Badge tone="purple">Mode: {activeAnalysis.analysisMode}</Badge>
                      <Badge tone="zinc">{activeAnalysis.currency || 'INR'}</Badge>
                      {activeAnalysis.model && (
                        <Badge tone="zinc">{activeAnalysis.model}</Badge>
                      )}
                    </div>
                    <h2 className="text-lg font-semibold text-zinc-100">
                      VFX Assessment Summary
                    </h2>
                  </div>

                  <Button
                    variant="secondary"
                    onClick={handleDownloadPdf}
                    disabled={isDownloadingPdf}
                  >
                    <DownloadIcon className="h-4 w-4" />
                    {isDownloadingPdf ? 'Preparing PDF...' : 'Download PDF Report'}
                  </Button>
                </div>

                {/* Metrics */}
                <div className="grid grid-cols-1 gap-3 sm:grid-cols-3">
                  <div className="rounded-xl border border-zinc-800 bg-[#0d0b14] p-4">
                    <span className="text-xs uppercase tracking-wider text-zinc-500">
                      Total Scenes
                    </span>
                    <p className="mt-1 text-2xl font-semibold text-zinc-100">
                      {analysisResult.total_scenes ?? scenes.length}
                    </p>
                  </div>
                  <div className="rounded-xl border border-zinc-800 bg-[#0d0b14] p-4">
                    <span className="text-xs uppercase tracking-wider text-zinc-500">
                      VFX Required
                    </span>
                    <p className="mt-1 text-2xl font-semibold text-purple-300">
                      {vfxRequiredCount}
                    </p>
                  </div>
                  <div className="rounded-xl border border-zinc-800 bg-[#0d0b14] p-4">
                    <span className="text-xs uppercase tracking-wider text-zinc-500">
                      Estimated Total (INR)
                    </span>
                    <p className="mt-1 text-2xl font-semibold text-emerald-300">
                      {formatInr(analysisResult.estimated_total_budget_inr)}
                    </p>
                  </div>
                </div>

                {analysisResult.overall_summary && (
                  <p className="text-sm leading-relaxed text-zinc-300">
                    {analysisResult.overall_summary}
                  </p>
                )}

                {(activeAnalysis.analysisMode === 'video' ||
                  activeAnalysis.analysisMode === 'combined') && (
                  <div className="rounded-xl border border-amber-500/30 bg-amber-950/20 px-4 py-3 text-xs text-amber-200/90">
                    Video analysis inspects up to 3 representative still frames (around 15%, 50%,
                    and 85% duration) rather than full-motion temporal tracking.
                  </div>
                )}

                {analysisResult.budget_disclaimer && (
                  <p className="text-xs text-zinc-500 border-t border-zinc-800/80 pt-3">
                    {analysisResult.budget_disclaimer}
                  </p>
                )}
              </div>

              {/* Scene-wise Breakdown */}
              <div className="space-y-4">
                <h3 className="text-sm font-semibold uppercase tracking-wider text-zinc-300">
                  Scene-Wise Breakdown ({scenes.length})
                </h3>

                {scenes.map((scene, idx) => {
                  const statusMeta =
                    STATUS_BADGE_MAP[scene.vfx_status] || STATUS_BADGE_MAP.uncertain
                  const complexityKey = String(scene.complexity || '').trim().toLowerCase()
                  const complexityMeta =
                    COMPLEXITY_BADGE_MAP[complexityKey] || {
                      label: scene.complexity || 'Unknown',
                      tone: 'zinc',
                    }

                  return (
                    <div
                      key={`${scene.scene_number ?? idx}-${idx}`}
                      className="rounded-2xl border border-zinc-800/80 bg-[#12101a] p-5 space-y-4"
                    >
                      <div className="flex flex-col gap-3 sm:flex-row sm:items-start sm:justify-between">
                        <div>
                          <div className="flex flex-wrap items-center gap-2">
                            <span className="text-xs font-semibold uppercase tracking-wider text-purple-300">
                              Scene {scene.scene_number ?? idx + 1}
                            </span>
                            <Badge tone={statusMeta.tone}>{statusMeta.label}</Badge>
                            <Badge tone={complexityMeta.tone}>
                              Complexity: {complexityMeta.label}
                            </Badge>
                            {scene.confidence && (
                              <Badge tone="zinc">Confidence: {scene.confidence}</Badge>
                            )}
                          </div>
                          <h4 className="mt-1.5 text-base font-medium text-zinc-100">
                            {scene.scene_heading || 'Untitled Scene'}
                          </h4>
                        </div>

                        <div className="text-left sm:text-right shrink-0">
                          <span className="block text-[11px] uppercase tracking-wider text-zinc-500">
                            Est. Budget
                          </span>
                          <span className="text-lg font-semibold text-emerald-300">
                            {formatInr(scene.estimated_budget_inr)}
                          </span>
                        </div>
                      </div>

                      <div className="space-y-2">
                        <span className="block text-xs font-medium uppercase tracking-wider text-zinc-500">
                          VFX Categories
                        </span>
                        <TagGroup
                          items={scene.vfx_types}
                          tone="purple"
                          emptyText="No VFX categories required"
                        />
                      </div>

                      {scene.reason && (
                        <div>
                          <span className="block text-xs font-medium uppercase tracking-wider text-zinc-500">
                            Reasoning
                          </span>
                          <p className="mt-1 text-sm text-zinc-300">{scene.reason}</p>
                        </div>
                      )}

                      {scene.visual_evidence && (
                        <div>
                          <span className="block text-xs font-medium uppercase tracking-wider text-zinc-500">
                            Visual Evidence
                          </span>
                          <p className="mt-1 text-sm text-zinc-300">{scene.visual_evidence}</p>
                        </div>
                      )}

                      {Array.isArray(scene.evidence_timestamps) &&
                        scene.evidence_timestamps.length > 0 && (
                          <div>
                            <span className="block text-xs font-medium uppercase tracking-wider text-zinc-500">
                              Evidence Timestamps
                            </span>
                            <div className="mt-1">
                              <TagGroup items={scene.evidence_timestamps} tone="zinc" />
                            </div>
                          </div>
                        )}

                      {scene.screenplay_video_comparison && (
                        <div className="rounded-xl border border-purple-500/20 bg-purple-950/15 p-3">
                          <span className="block text-xs font-medium uppercase tracking-wider text-purple-300">
                            Screenplay vs. Video Comparison
                          </span>
                          <p className="mt-1 text-sm text-zinc-300">
                            {scene.screenplay_video_comparison}
                          </p>
                        </div>
                      )}

                      {scene.budget_basis && (
                        <div>
                          <span className="block text-xs font-medium uppercase tracking-wider text-zinc-500">
                            Budget Basis
                          </span>
                          <p className="mt-1 text-xs text-zinc-400">{scene.budget_basis}</p>
                        </div>
                      )}

                      <div className="grid grid-cols-1 gap-4 pt-1 md:grid-cols-2">
                        <div>
                          <span className="block text-xs font-medium uppercase tracking-wider text-zinc-500">
                            Practical Alternatives
                          </span>
                          {Array.isArray(scene.practical_alternatives) &&
                          scene.practical_alternatives.length > 0 ? (
                            <ul className="mt-1.5 list-disc space-y-1 pl-4 text-xs text-zinc-300">
                              {scene.practical_alternatives.map((alt, i) => (
                                <li key={i}>{alt}</li>
                              ))}
                            </ul>
                          ) : (
                            <p className="mt-1 text-xs italic text-zinc-500">None listed</p>
                          )}
                        </div>

                        <div>
                          <span className="block text-xs font-medium uppercase tracking-wider text-zinc-500">
                            Recommendations
                          </span>
                          {Array.isArray(scene.recommendations) &&
                          scene.recommendations.length > 0 ? (
                            <ul className="mt-1.5 list-disc space-y-1 pl-4 text-xs text-zinc-300">
                              {scene.recommendations.map((rec, i) => (
                                <li key={i}>{rec}</li>
                              ))}
                            </ul>
                          ) : (
                            <p className="mt-1 text-xs italic text-zinc-500">None listed</p>
                          )}
                        </div>
                      </div>
                    </div>
                  )
                })}
              </div>
            </>
          )}
        </div>
      </div>
    </div>
  )
}
