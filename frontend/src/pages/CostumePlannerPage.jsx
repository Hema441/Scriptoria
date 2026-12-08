import { useCallback, useEffect, useMemo, useState } from 'react'
import Button from '../components/Button'
import { Badge, FormField, Select } from '../components/FormElements'
import {
  CostumeIcon,
  DownloadIcon,
  FilmScriptIcon,
  SparklesIcon,
} from '../components/Icons'
import {
  analyzeCostumes,
  deleteCostumeAnalysis,
  downloadCostumeReportPdf,
  fetchCostumeAnalyses,
  fetchCostumeAnalysisById,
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

export default function CostumePlannerPage({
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
    const resp = await fetchCostumeAnalyses(projectId)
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
      fetchCostumeAnalyses(activeProject.id),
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
        if (!cancelled) setError(err.message || 'Failed to load Costume Planner.')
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
      const resp = await analyzeCostumes({
        projectId: activeProject.id,
        screenplayId: selectedScreenplayId,
      })
      await refreshHistory(activeProject.id)
      if (resp?.analysis) {
        setActiveAnalysis(resp.analysis)
      }
      setSuccessMessage(resp?.message || 'Costume plan generated.')
    } catch (err) {
      setError(err.message || 'Failed to analyze costumes.')
    } finally {
      setIsAnalyzing(false)
    }
  }

  const handleOpenHistory = async (item) => {
    if (!item?.id) return
    setIsLoadingDetail(true)
    setError('')
    try {
      const resp = await fetchCostumeAnalysisById(item.id)
      if (resp?.analysis) setActiveAnalysis(resp.analysis)
    } catch (err) {
      setError(err.message || 'Failed to load costume analysis.')
    } finally {
      setIsLoadingDetail(false)
    }
  }

  const handleDelete = async (analysisId) => {
    if (!analysisId || deletingId !== null) return
    if (!window.confirm('Delete this saved costume plan?')) return
    setDeletingId(analysisId)
    setError('')
    setSuccessMessage('')
    try {
      await deleteCostumeAnalysis(analysisId)
      await refreshHistory(activeProject.id)
      if (activeAnalysis?.id === analysisId) {
        setActiveAnalysis(null)
      }
      setSuccessMessage('Costume analysis deleted.')
    } catch (err) {
      setError(err.message || 'Failed to delete costume analysis.')
    } finally {
      setDeletingId(null)
    }
  }

  const handleDownloadPdf = async (targetId = activeAnalysis?.id) => {
    if (!targetId) return
    setIsDownloadingPdf(true)
    setError('')
    try {
      const filename = await downloadCostumeReportPdf(targetId)
      setSuccessMessage(`Downloaded ${filename}`)
    } catch (err) {
      setError(err.message || 'Failed to download Costume PDF report.')
    } finally {
      setIsDownloadingPdf(false)
    }
  }

  if (projects.length === 0) {
    return (
      <div className="rounded-2xl border border-zinc-800/80 bg-[#12101a] p-10 text-center">
        <div className="mx-auto mb-4 flex h-12 w-12 items-center justify-center rounded-2xl bg-purple-500/15 text-purple-300">
          <CostumeIcon className="h-6 w-6" />
        </div>
        <h2 className="text-lg font-semibold text-zinc-100">No Projects Found</h2>
        <p className="mt-2 text-sm text-zinc-400">
          Create a project and screenplay first to generate costume &amp; continuity plans.
        </p>
        <div className="mt-6">
          <Button onClick={() => onNavigate?.('create')}>Create Project</Button>
        </div>
      </div>
    )
  }

  const analysisData = activeAnalysis?.analysis || null
  const sceneWise = Array.isArray(analysisData?.scene_wise_breakdown)
    ? analysisData.scene_wise_breakdown
    : []
  const charWise = Array.isArray(analysisData?.character_wise_breakdown)
    ? analysisData.character_wise_breakdown
    : []
  const continuity = Array.isArray(analysisData?.continuity_report)
    ? analysisData.continuity_report
    : []

  return (
    <div className="space-y-6">
      {/* Header */}
      <div className="flex flex-col gap-4 rounded-2xl border border-zinc-800/80 bg-[#12101a] p-6 lg:flex-row lg:items-center lg:justify-between">
        <div>
          <div className="flex items-center gap-2.5">
            <span className="flex h-9 w-9 items-center justify-center rounded-xl bg-purple-500/15 text-purple-300">
              <CostumeIcon className="h-5 w-5" />
            </span>
            <h1 className="text-xl font-semibold tracking-tight text-zinc-100">
              Costume Planner
            </h1>
            <Badge tone="purple">Wardrobe &amp; Continuity</Badge>
          </div>
          <p className="mt-2 text-sm text-zinc-400">
            Generate character-by-scene costume designs, fabric/color recommendations, continuity
            tracking, and INR budget estimates.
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
                  <span>Generate a screenplay first to plan costumes.</span>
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
              {isAnalyzing ? 'Planning Costumes...' : 'Analyze Costumes'}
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
              <p className="text-xs text-zinc-500">Loading saved costume plans...</p>
            ) : analyses.length === 0 ? (
              <p className="text-xs text-zinc-500">No costume plans saved for this project yet.</p>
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
              Loading costume plan...
            </div>
          ) : isAnalyzing ? (
            <div className="rounded-2xl border border-purple-500/30 bg-[#12101a] p-10 text-center space-y-3">
              <div className="mx-auto flex h-11 w-11 items-center justify-center rounded-2xl bg-purple-500/15 text-purple-300 animate-pulse">
                <CostumeIcon className="h-5 w-5" />
              </div>
              <h2 className="text-base font-semibold text-zinc-100">Designing Wardrobe &amp; Continuity</h2>
              <p className="text-sm text-zinc-400">Analyzing scenes, characters, and costume transitions with Groq AI...</p>
            </div>
          ) : !activeAnalysis || !analysisData ? (
            <div className="rounded-2xl border border-zinc-800/80 bg-[#12101a] p-10 text-center">
              <div className="mx-auto mb-3 flex h-12 w-12 items-center justify-center rounded-2xl bg-purple-500/15 text-purple-300">
                <CostumeIcon className="h-6 w-6" />
              </div>
              <h2 className="text-base font-semibold text-zinc-100">No Costume Plan Selected</h2>
              <p className="mt-2 text-sm text-zinc-400">
                Select a screenplay on the left and click <span className="text-purple-300 font-medium">Analyze Costumes</span>.
              </p>
            </div>
          ) : (
            <>
              {/* Summary & Budget Header */}
              <div className="rounded-2xl border border-zinc-800/80 bg-[#12101a] p-5 space-y-4">
                <div className="flex flex-col gap-3 sm:flex-row sm:items-center sm:justify-between">
                  <div>
                    <div className="flex flex-wrap items-center gap-2">
                      <Badge tone="purple">{analysisData.total_scenes_analyzed ?? sceneWise.length} Scenes</Badge>
                      <Badge tone="zinc">{charWise.length} Characters</Badge>
                      {activeAnalysis.model && <Badge tone="zinc">{activeAnalysis.model}</Badge>}
                    </div>
                    <h2 className="mt-1.5 text-lg font-semibold text-zinc-100">
                      Costume Design &amp; Budget Summary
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
                    <span className="text-[11px] uppercase text-zinc-500">Characters Tracked</span>
                    <p className="mt-1 text-xl font-semibold text-purple-300">{charWise.length}</p>
                  </div>
                  <div className="rounded-xl border border-zinc-800 bg-[#0d0b14] p-3.5">
                    <span className="text-[11px] uppercase text-zinc-500">Total Looks</span>
                    <p className="mt-1 text-xl font-semibold text-zinc-100">
                      {(analysisData.costume_change_summary || []).length}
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

              {/* Character-Wise Cards */}
              {charWise.length > 0 && (
                <div className="rounded-2xl border border-zinc-800/80 bg-[#12101a] p-5 space-y-4">
                  <h3 className="text-sm font-semibold uppercase tracking-wider text-zinc-300">
                    Character-Wise Wardrobe &amp; Continuity
                  </h3>
                  <div className="grid grid-cols-1 gap-3 md:grid-cols-2">
                    {charWise.map((cw, idx) => (
                      <div key={idx} className="rounded-xl border border-zinc-800 bg-[#0d0b14] p-4 space-y-2">
                        <div className="flex items-center justify-between gap-2">
                          <span className="text-sm font-semibold text-zinc-100">{cw.character_name}</span>
                          <Badge tone="emerald">{formatInr(cw.total_estimated_cost_inr)}</Badge>
                        </div>
                        <p className="text-xs text-zinc-400">
                          {(cw.appearances || []).length} scene appearances · {cw.change_count ?? 0} outfit changes
                        </p>
                        <div className="flex flex-wrap gap-1.5">
                          {(cw.appearances || []).map((app, i) => (
                            <Badge key={i} tone="zinc">
                              SC{app.scene_number}: {app.clothing_type} ({app.costume_condition})
                            </Badge>
                          ))}
                        </div>
                      </div>
                    ))}
                  </div>
                </div>
              )}

              {/* Scene-Wise Costume Breakdown */}
              <div className="space-y-4">
                <h3 className="text-sm font-semibold uppercase tracking-wider text-zinc-300">
                  Scene-Wise Costume Breakdown ({sceneWise.length})
                </h3>
                {sceneWise.map((sc, sIdx) => (
                  <div key={sIdx} className="rounded-2xl border border-zinc-800/80 bg-[#12101a] p-5 space-y-4">
                    <div className="flex flex-wrap items-center justify-between gap-2 border-b border-zinc-800/80 pb-3">
                      <h4 className="text-base font-semibold text-zinc-100">
                        Scene {sc.scene_number}: {sc.scene_heading}
                      </h4>
                      <Badge tone="emerald">{formatInr(sc.scene_budget_inr)}</Badge>
                    </div>

                    {(sc.costumes || []).length === 0 ? (
                      <p className="text-xs text-zinc-500">No character costumes listed for this scene.</p>
                    ) : (
                      <div className="space-y-3">
                        {sc.costumes.map((c, cIdx) => (
                          <div key={cIdx} className="rounded-xl border border-zinc-800 bg-[#0d0b14] p-4 space-y-2.5">
                            <div className="flex flex-wrap items-center justify-between gap-2">
                              <div className="flex flex-wrap items-center gap-2">
                                <span className="text-sm font-semibold text-purple-200">{c.character_name}</span>
                                <Badge tone="purple">{c.clothing_type}</Badge>
                                <Badge tone="amber">{c.costume_condition}</Badge>
                                <Badge tone="zinc">{c.confidence}</Badge>
                              </div>
                              <span className="text-sm font-semibold text-emerald-300">
                                {formatInr(c.estimated_cost_inr)}
                              </span>
                            </div>

                            <p className="text-sm text-zinc-200">{c.costume_description}</p>

                            <div className="grid grid-cols-1 gap-2 text-xs text-zinc-400 sm:grid-cols-2">
                              <div><strong className="text-zinc-300">Colors:</strong> {(c.main_colors || []).join(', ')}</div>
                              <div><strong className="text-zinc-300">Fabrics:</strong> {(c.fabrics_materials || []).join(', ')}</div>
                              <div><strong className="text-zinc-300">Footwear:</strong> {c.footwear}</div>
                              <div><strong className="text-zinc-300">Accessories:</strong> {(c.accessories || []).join(', ') || 'None'}</div>
                              <div className="sm:col-span-2"><strong className="text-zinc-300">Hair &amp; Makeup:</strong> {c.hair_and_makeup}</div>
                              <div className="sm:col-span-2"><strong className="text-zinc-300">Reason:</strong> {c.reason}</div>
                              <div className="sm:col-span-2"><strong className="text-zinc-300">Continuity:</strong> {c.continuity_notes} ({c.costume_changes})</div>
                            </div>
                          </div>
                        ))}
                      </div>
                    )}
                  </div>
                ))}
              </div>

              {/* Continuity Report & Alternatives */}
              {(continuity.length > 0 || (analysisData.low_budget_alternatives || []).length > 0) && (
                <div className="rounded-2xl border border-zinc-800/80 bg-[#12101a] p-5 space-y-4">
                  <h3 className="text-sm font-semibold uppercase tracking-wider text-zinc-300">
                    Continuity &amp; Production Recommendations
                  </h3>
                  {continuity.map((cr, idx) => (
                    <div key={idx} className="rounded-xl border border-zinc-800 bg-[#0d0b14] p-3 text-xs text-zinc-300">
                      <span className="font-semibold text-purple-300">{cr.character_name}</span>: {cr.notes}
                    </div>
                  ))}
                  {(analysisData.low_budget_alternatives || []).length > 0 && (
                    <div>
                      <span className="text-xs font-semibold uppercase text-zinc-400">Low-Budget Alternatives</span>
                      <ul className="mt-1 list-disc pl-5 text-xs text-zinc-300 space-y-1">
                        {analysisData.low_budget_alternatives.map((alt, i) => <li key={i}>{alt}</li>)}
                      </ul>
                    </div>
                  )}
                </div>
              )}
            </>
          )}
        </div>
      </div>
    </div>
  )
}
