import { useCallback, useEffect, useMemo, useState } from 'react'
import Button from '../components/Button'
import { Badge, FormField, Select } from '../components/FormElements'
import {
  DownloadIcon,
  FilmScriptIcon,
  PropBoxIcon,
  SparklesIcon,
} from '../components/Icons'
import {
  analyzeProps,
  deletePropAnalysis,
  downloadPropReportPdf,
  fetchPropAnalyses,
  fetchPropAnalysisById,
  fetchScreenplays,
} from '../services/api'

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

const IMPORTANCE_TONE = {
  essential: 'purple',
  important: 'amber',
  optional: 'zinc',
}

const BASIS_LABEL = {
  explicit: { label: 'Explicit in Script', tone: 'emerald' },
  inferred: { label: 'Inferred from Context', tone: 'amber' },
  optional_suggestion: { label: 'Optional Suggestion', tone: 'zinc' },
}

export default function PropManagerPage({
  activeProject,
  projects = [],
  onSelectProject,
  onNavigate,
}) {
  const [screenplays, setScreenplays] = useState([])
  const [selectedScreenplayId, setSelectedScreenplayId] = useState('')
  const [analyses, setAnalyses] = useState([])
  const [activeAnalysis, setActiveAnalysis] = useState(null)

  const [isLoadingProjectData, setIsLoadingProjectData] = useState(false)
  const [isAnalyzing, setIsAnalyzing] = useState(false)
  const [isLoadingDetail, setIsLoadingDetail] = useState(false)
  const [isDownloadingPdf, setIsDownloadingPdf] = useState(false)
  const [deletingId, setDeletingId] = useState(null)

  const [error, setError] = useState('')
  const [successMessage, setSuccessMessage] = useState('')

  const screenplayTitleById = useMemo(() => {
    const map = {}
    for (const sp of screenplays) {
      map[String(sp.id)] = sp.title || `Screenplay #${sp.id}`
    }
    return map
  }, [screenplays])

  const refreshHistory = useCallback(async (projectId) => {
    if (!projectId) return []
    const resp = await fetchPropAnalyses(projectId)
    const list = Array.isArray(resp?.analyses) ? resp.analyses : []
    setAnalyses(list)
    return list
  }, [])

  useEffect(() => {
    let cancelled = false

    setScreenplays([])
    setSelectedScreenplayId('')
    setAnalyses([])
    setActiveAnalysis(null)
    setError('')
    setSuccessMessage('')

    if (!activeProject?.id) return

    setIsLoadingProjectData(true)
    Promise.all([
      fetchScreenplays(activeProject.id),
      fetchPropAnalyses(activeProject.id),
    ])
      .then(([loadedSp, loadedResp]) => {
        if (cancelled) return
        const spList = Array.isArray(loadedSp) ? loadedSp : []
        const anaList = Array.isArray(loadedResp?.analyses) ? loadedResp.analyses : []

        setScreenplays(spList)
        setSelectedScreenplayId(spList[0]?.id ? String(spList[0].id) : '')
        setAnalyses(anaList)
        setActiveAnalysis(anaList[0] || null)
      })
      .catch((err) => {
        if (!cancelled) setError(err.message || 'Failed to load Prop Manager.')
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
    setActiveAnalysis(null)
    setError('')
    setSuccessMessage('')
  }

  const handleAnalyze = async () => {
    if (!activeProject?.id || !selectedScreenplayId || isAnalyzing) return
    setIsAnalyzing(true)
    setError('')
    setSuccessMessage('')
    try {
      const resp = await analyzeProps({
        projectId: activeProject.id,
        screenplayId: selectedScreenplayId,
      })
      await refreshHistory(activeProject.id)
      if (resp?.analysis) {
        setActiveAnalysis(resp.analysis)
      }
      setSuccessMessage(resp?.message || 'Prop inventory generated.')
    } catch (err) {
      setError(err.message || 'Failed to analyze props.')
    } finally {
      setIsAnalyzing(false)
    }
  }

  const handleOpenHistory = async (item) => {
    if (!item?.id) return
    setIsLoadingDetail(true)
    setError('')
    try {
      const resp = await fetchPropAnalysisById(item.id)
      if (resp?.analysis) setActiveAnalysis(resp.analysis)
    } catch (err) {
      setError(err.message || 'Failed to load prop analysis.')
    } finally {
      setIsLoadingDetail(false)
    }
  }

  const handleDelete = async (analysisId) => {
    if (!analysisId || deletingId !== null) return
    if (!window.confirm('Delete this saved prop analysis?')) return
    setDeletingId(analysisId)
    setError('')
    setSuccessMessage('')
    try {
      await deletePropAnalysis(analysisId)
      await refreshHistory(activeProject.id)
      if (activeAnalysis?.id === analysisId) {
        setActiveAnalysis(null)
      }
      setSuccessMessage('Prop analysis deleted.')
    } catch (err) {
      setError(err.message || 'Failed to delete prop analysis.')
    } finally {
      setDeletingId(null)
    }
  }

  const handleDownloadPdf = async (targetId = activeAnalysis?.id) => {
    if (!targetId) return
    setIsDownloadingPdf(true)
    setError('')
    try {
      const filename = await downloadPropReportPdf(targetId)
      setSuccessMessage(`Downloaded ${filename}`)
    } catch (err) {
      setError(err.message || 'Failed to download Prop PDF report.')
    } finally {
      setIsDownloadingPdf(false)
    }
  }

  if (projects.length === 0) {
    return (
      <div className="rounded-2xl border border-zinc-800/80 bg-[#12101a] p-10 text-center">
        <div className="mx-auto mb-4 flex h-12 w-12 items-center justify-center rounded-2xl bg-purple-500/15 text-purple-300">
          <PropBoxIcon className="h-6 w-6" />
        </div>
        <h2 className="text-lg font-semibold text-zinc-100">No Projects Found</h2>
        <p className="mt-2 text-sm text-zinc-400">
          Create a project and screenplay first to manage scene props and reusable inventory.
        </p>
        <div className="mt-6">
          <Button onClick={() => onNavigate?.('create')}>Create Project</Button>
        </div>
      </div>
    )
  }

  const analysisData = activeAnalysis?.analysis || null
  const inventory = Array.isArray(analysisData?.reusable_inventory)
    ? analysisData.reusable_inventory
    : []
  const sceneWise = Array.isArray(analysisData?.scene_wise_props)
    ? analysisData.scene_wise_props
    : []
  const charUsage = Array.isArray(analysisData?.character_wise_usage)
    ? analysisData.character_wise_usage
    : []
  const essOpt = analysisData?.essential_vs_optional || {}

  return (
    <div className="space-y-6">
      {/* Header */}
      <div className="flex flex-col gap-4 rounded-2xl border border-zinc-800/80 bg-[#12101a] p-6 lg:flex-row lg:items-center lg:justify-between">
        <div>
          <div className="flex items-center gap-2.5">
            <span className="flex h-9 w-9 items-center justify-center rounded-xl bg-purple-500/15 text-purple-300">
              <PropBoxIcon className="h-5 w-5" />
            </span>
            <h1 className="text-xl font-semibold tracking-tight text-zinc-100">
              Prop Manager
            </h1>
            <Badge tone="purple">Scene Props &amp; Inventory</Badge>
          </div>
          <p className="mt-2 text-sm text-zinc-400">
            Identify explicit and contextual props across scenes, consolidate reusable items,
            track character usage, and estimate INR budgets.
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

      {error && (
        <div role="alert" className="rounded-xl border border-rose-500/40 bg-rose-950/40 px-4 py-3 text-sm text-rose-200">
          {error}
        </div>
      )}
      {successMessage && (
        <div className="rounded-xl border border-emerald-500/40 bg-emerald-950/40 px-4 py-3 text-sm text-emerald-200">
          {successMessage}
        </div>
      )}

      <div className="grid grid-cols-1 gap-6 xl:grid-cols-12">
        {/* Left Controls & History */}
        <div className="space-y-6 xl:col-span-4">
          <div className="rounded-2xl border border-zinc-800/80 bg-[#12101a] p-5 space-y-5">
            <h2 className="text-sm font-semibold uppercase tracking-wider text-zinc-300">
              1. Screenplay Selection
            </h2>

            <FormField label="Screenplay">
              {screenplays.length === 0 && !isLoadingProjectData ? (
                <div className="flex items-center justify-between rounded-xl border border-zinc-800 bg-[#0d0b14] px-3.5 py-2.5 text-xs text-zinc-400">
                  <span>Generate a screenplay first to identify props.</span>
                  <Button size="sm" variant="secondary" onClick={() => onNavigate?.('screenplay')}>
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

            <Button
              className="w-full"
              size="lg"
              onClick={handleAnalyze}
              disabled={!selectedScreenplayId || isAnalyzing || isLoadingProjectData}
            >
              <SparklesIcon className="h-4 w-4" />
              {isAnalyzing ? 'Analyzing Props...' : 'Analyze Props'}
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
              <p className="text-xs text-zinc-500">Loading saved prop analyses...</p>
            ) : analyses.length === 0 ? (
              <p className="text-xs text-zinc-500">No prop analyses saved for this project yet.</p>
            ) : (
              <div className="space-y-2.5 max-h-80 overflow-y-auto pr-1">
                {analyses.map((item) => {
                  const isCurrent = activeAnalysis?.id === item.id
                  const spTitle =
                    screenplayTitleById[String(item.screenplayId)] ||
                    `Screenplay #${item.screenplayId}`
                  const budget = item?.analysis?.total_estimated_budget_inr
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
                          <Badge tone="purple">{formatInr(budget)}</Badge>
                          <Badge tone="zinc">
                            {item?.analysis?.total_unique_inventory_items ?? 0} items
                          </Badge>
                        </div>
                        <p className="mt-1.5 text-xs font-medium text-zinc-200 truncate">{spTitle}</p>
                        <p className="mt-0.5 text-[11px] text-zinc-500">
                          {item.createdAt ? new Date(item.createdAt).toLocaleString() : ''}
                        </p>
                      </div>

                      <div className="flex flex-wrap items-center gap-2 pt-1 border-t border-zinc-800/80">
                        <Button type="button" size="sm" variant="secondary" onClick={() => handleOpenHistory(item)} disabled={isLoadingDetail}>
                          Open
                        </Button>
                        <Button type="button" size="sm" variant="ghost" onClick={() => handleDownloadPdf(item.id)} disabled={isDownloadingPdf}>
                          <DownloadIcon className="h-3.5 w-3.5" />
                          PDF
                        </Button>
                        <Button type="button" size="sm" variant="danger" onClick={() => handleDelete(item.id)} disabled={deletingId !== null} className="ml-auto">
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

        {/* Right Results */}
        <div className="space-y-6 xl:col-span-8">
          {isLoadingDetail ? (
            <div className="rounded-2xl border border-zinc-800/80 bg-[#12101a] p-10 text-center text-sm text-zinc-400">
              Loading prop analysis...
            </div>
          ) : isAnalyzing ? (
            <div className="rounded-2xl border border-purple-500/30 bg-[#12101a] p-10 text-center space-y-3">
              <div className="mx-auto flex h-11 w-11 items-center justify-center rounded-2xl bg-purple-500/15 text-purple-300 animate-pulse">
                <PropBoxIcon className="h-5 w-5" />
              </div>
              <h2 className="text-base font-semibold text-zinc-100">Building Prop Inventory</h2>
              <p className="text-sm text-zinc-400">Identifying scene props and consolidating reusable items...</p>
            </div>
          ) : !activeAnalysis || !analysisData ? (
            <div className="rounded-2xl border border-zinc-800/80 bg-[#12101a] p-10 text-center">
              <div className="mx-auto mb-3 flex h-12 w-12 items-center justify-center rounded-2xl bg-purple-500/15 text-purple-300">
                <PropBoxIcon className="h-6 w-6" />
              </div>
              <h2 className="text-base font-semibold text-zinc-100">No Prop Report Selected</h2>
              <p className="mt-2 text-sm text-zinc-400">
                Select a screenplay on the left and click <span className="text-purple-300 font-medium">Analyze Props</span>.
              </p>
            </div>
          ) : (
            <>
              {/* Summary */}
              <div className="rounded-2xl border border-zinc-800/80 bg-[#12101a] p-5 space-y-4">
                <div className="flex flex-col gap-3 sm:flex-row sm:items-center sm:justify-between">
                  <div>
                    <div className="flex flex-wrap items-center gap-2">
                      <Badge tone="purple">{analysisData.total_scenes_analyzed ?? sceneWise.length} Scenes</Badge>
                      <Badge tone="zinc">{inventory.length} Unique Inventory Items</Badge>
                      {activeAnalysis.model && <Badge tone="zinc">{activeAnalysis.model}</Badge>}
                    </div>
                    <h2 className="mt-1.5 text-lg font-semibold text-zinc-100">
                      Prop Inventory &amp; Budget Summary
                    </h2>
                  </div>

                  <Button size="sm" onClick={() => handleDownloadPdf(activeAnalysis.id)} disabled={isDownloadingPdf}>
                    <DownloadIcon className="h-3.5 w-3.5" />
                    {isDownloadingPdf ? 'Preparing PDF...' : 'Download PDF'}
                  </Button>
                </div>

                <div className="grid grid-cols-1 gap-3 sm:grid-cols-3">
                  <div className="rounded-xl border border-zinc-800 bg-[#0d0b14] p-3.5">
                    <span className="text-[11px] uppercase text-zinc-500">Total Budget (INR)</span>
                    <p className="mt-1 text-xl font-semibold text-emerald-300">
                      {formatInr(analysisData.total_estimated_budget_inr)}
                    </p>
                  </div>
                  <div className="rounded-xl border border-zinc-800 bg-[#0d0b14] p-3.5">
                    <span className="text-[11px] uppercase text-zinc-500">Essential Props</span>
                    <p className="mt-1 text-xl font-semibold text-purple-300">
                      {(essOpt.essential || []).length}
                    </p>
                  </div>
                  <div className="rounded-xl border border-zinc-800 bg-[#0d0b14] p-3.5">
                    <span className="text-[11px] uppercase text-zinc-500">Optional Props</span>
                    <p className="mt-1 text-xl font-semibold text-zinc-100">
                      {(essOpt.optional || []).length}
                    </p>
                  </div>
                </div>

                {analysisData.overall_summary && (
                  <p className="text-sm text-zinc-300 leading-relaxed">{analysisData.overall_summary}</p>
                )}

                {analysisData.budget_disclaimer && (
                  <p className="text-xs text-zinc-500 border-t border-zinc-800/80 pt-3">
                    {analysisData.budget_disclaimer}
                  </p>
                )}
              </div>

              {/* Consolidated Reusable Inventory */}
              <div className="rounded-2xl border border-zinc-800/80 bg-[#12101a] p-5 space-y-4">
                <h3 className="text-sm font-semibold uppercase tracking-wider text-zinc-300">
                  Consolidated Reusable Prop Inventory ({inventory.length})
                </h3>
                {inventory.length === 0 ? (
                  <p className="text-xs text-zinc-500">No consolidated props identified.</p>
                ) : (
                  <div className="grid grid-cols-1 gap-3 md:grid-cols-2">
                    {inventory.map((inv, idx) => {
                      const basisMeta = BASIS_LABEL[inv.source_basis] || BASIS_LABEL.inferred
                      return (
                        <div key={idx} className="rounded-xl border border-zinc-800 bg-[#0d0b14] p-4 space-y-2">
                          <div className="flex items-start justify-between gap-2">
                            <div>
                              <span className="text-sm font-semibold text-zinc-100">{inv.prop_name}</span>
                              <p className="text-xs text-zinc-400">{inv.prop_category} · Qty {inv.required_quantity}</p>
                            </div>
                            <span className="text-sm font-semibold text-emerald-300">
                              {formatInr(inv.estimated_cost_inr)}
                            </span>
                          </div>
                          <div className="flex flex-wrap gap-1.5">
                            <Badge tone={IMPORTANCE_TONE[inv.importance] || 'zinc'}>{inv.importance}</Badge>
                            <Badge tone={basisMeta.tone}>{basisMeta.label}</Badge>
                            <Badge tone="zinc">{inv.acquisition_recommendation}</Badge>
                          </div>
                          <p className="text-xs text-zinc-400">
                            Scenes: {(inv.scene_references || []).join(', ')}
                          </p>
                        </div>
                      )
                    })}
                  </div>
                )}
              </div>

              {/* Character-Wise Usage */}
              {charUsage.length > 0 && (
                <div className="rounded-2xl border border-zinc-800/80 bg-[#12101a] p-5 space-y-4">
                  <h3 className="text-sm font-semibold uppercase tracking-wider text-zinc-300">
                    Character-Wise Prop Usage
                  </h3>
                  <div className="grid grid-cols-1 gap-3 md:grid-cols-2">
                    {charUsage.map((cu, idx) => (
                      <div key={idx} className="rounded-xl border border-zinc-800 bg-[#0d0b14] p-3.5 space-y-2">
                        <span className="text-sm font-semibold text-zinc-100">{cu.character_name}</span>
                        <div className="flex flex-wrap gap-1.5">
                          {(cu.props || []).map((p, i) => (
                            <Badge key={i} tone="zinc">
                              SC{p.scene_number}: {p.prop_name} (×{p.quantity})
                            </Badge>
                          ))}
                        </div>
                      </div>
                    ))}
                  </div>
                </div>
              )}

              {/* Scene-Wise Prop Breakdown */}
              <div className="space-y-4">
                <h3 className="text-sm font-semibold uppercase tracking-wider text-zinc-300">
                  Scene-Wise Prop Breakdown ({sceneWise.length})
                </h3>
                {sceneWise.map((sc, sIdx) => (
                  <div key={sIdx} className="rounded-2xl border border-zinc-800/80 bg-[#12101a] p-5 space-y-3">
                    <h4 className="text-base font-semibold text-zinc-100 border-b border-zinc-800/80 pb-2">
                      Scene {sc.scene_number}: {sc.scene_heading}
                    </h4>
                    {(sc.props || []).length === 0 ? (
                      <p className="text-xs text-zinc-500">No props required in this scene.</p>
                    ) : (
                      <div className="space-y-2.5">
                        {sc.props.map((p, pIdx) => {
                          const basisMeta = BASIS_LABEL[p.source_basis] || BASIS_LABEL.inferred
                          return (
                            <div key={pIdx} className="rounded-xl border border-zinc-800 bg-[#0d0b14] p-3.5 space-y-2">
                              <div className="flex flex-wrap items-center justify-between gap-2">
                                <div className="flex flex-wrap items-center gap-1.5">
                                  <span className="text-sm font-semibold text-purple-200">{p.prop_name}</span>
                                  <Badge tone={IMPORTANCE_TONE[p.importance] || 'zinc'}>{p.importance}</Badge>
                                  <Badge tone={basisMeta.tone}>{basisMeta.label}</Badge>
                                  <Badge tone="zinc">{p.prop_classification}</Badge>
                                </div>
                                <span className="text-sm font-semibold text-emerald-300">
                                  {formatInr(p.estimated_cost_inr)}
                                </span>
                              </div>
                              <p className="text-xs text-zinc-300">{p.description}</p>
                              <div className="text-xs text-zinc-400 space-y-1">
                                <div>
                                  <strong className="text-zinc-300">Qty:</strong> {p.quantity} ·{' '}
                                  <strong className="text-zinc-300">Used by:</strong> {p.character_using} ·{' '}
                                  <strong className="text-zinc-300">Reusable:</strong> {p.is_reusable ? 'Yes' : 'No'}
                                  {Array.isArray(p.other_scenes) && p.other_scenes.length > 0
                                    ? ` (Also in scenes: ${p.other_scenes.join(', ')})`
                                    : ''}
                                </div>
                                <div><strong className="text-zinc-300">Safety:</strong> {p.safety_notes}</div>
                                <div><strong className="text-zinc-300">Evidence:</strong> {p.evidence}</div>
                              </div>
                            </div>
                          )
                        })}
                      </div>
                    )}
                  </div>
                ))}
              </div>
            </>
          )}
        </div>
      </div>
    </div>
  )
}
