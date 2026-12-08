import { useEffect, useState } from 'react'
import Button from '../components/Button'
import { Badge, Select } from '../components/FormElements'
import { DocumentReportIcon, DownloadIcon } from '../components/Icons'
import {
  downloadProductionReport,
  fetchProductionPlans,
  fetchProductionReport,
  fetchScreenplays,
} from '../services/api'

const REPORT_SECTIONS = [
  ['overview', 'A. Overview'],
  ['story', 'B. Story'],
  ['screenplay', 'C. Screenplay'],
  ['characters', 'D. Characters'],
  ['analyses', 'E. Scene Analysis'],
  ['schedule', 'F. Schedule'],
  ['breakdown', 'G. Breakdown'],
  ['resources', 'H. Resources'],
  ['budget', 'I. Budget'],
  ['risks', 'J. Risks'],
]

const BUDGET_CATEGORIES = [
  ['locationExpenses', 'Location Expenses'],
  ['castExpenses', 'Cast Expenses'],
  ['crewExpenses', 'Crew Expenses'],
  ['equipment', 'Equipment'],
  ['propsAndCostumes', 'Props & Costumes'],
  ['transport', 'Transport'],
  ['foodAndAccommodation', 'Food & Accommodation'],
  ['postProduction', 'Post-Production'],
  ['contingency', 'Contingency'],
]

export default function ProductionReportPage({
  activeProject,
  projects = [],
  onSelectProject,
}) {
  const [screenplays, setScreenplays] = useState([])
  const [plans, setPlans] = useState([])
  const [selectedScreenplayId, setSelectedScreenplayId] = useState('')
  const [selectedPlanId, setSelectedPlanId] = useState('')

  const [report, setReport] = useState(null)
  const [activeSection, setActiveSection] = useState('overview')

  const [isLoadingOptions, setIsLoadingOptions] = useState(false)
  const [isLoadingReport, setIsLoadingReport] = useState(false)
  const [isDownloading, setIsDownloading] = useState(false)
  const [error, setError] = useState('')
  const [successMessage, setSuccessMessage] = useState('')

  useEffect(() => {
    let cancelled = false
    if (!activeProject?.id) {
      setScreenplays([])
      setPlans([])
      setSelectedScreenplayId('')
      setSelectedPlanId('')
      setReport(null)
      return
    }

    setIsLoadingOptions(true)
    setError('')
    setSuccessMessage('')
    setReport(null)

    Promise.all([
      fetchScreenplays(activeProject.id),
      fetchProductionPlans(activeProject.id),
    ])
      .then(([loadedScreenplays, loadedPlans]) => {
        if (cancelled) return
        setScreenplays(loadedScreenplays)
        setPlans(loadedPlans)
        const spId = loadedScreenplays[0]?.id ? String(loadedScreenplays[0].id) : ''
        const plId = loadedPlans[0]?.id ? String(loadedPlans[0].id) : ''
        setSelectedScreenplayId(spId)
        setSelectedPlanId(plId)

        return fetchProductionReport({
          projectId: activeProject.id,
          screenplayId: spId || undefined,
          planId: plId || undefined,
        }).then((rep) => {
          if (!cancelled) setReport(rep)
        })
      })
      .catch((err) => {
        if (!cancelled) setError(err.message || 'Failed to load project report data.')
      })
      .finally(() => {
        if (!cancelled) setIsLoadingOptions(false)
      })

    return () => {
      cancelled = true
    }
  }, [activeProject?.id])

  async function handlePreviewReport() {
    if (!activeProject?.id) {
      setError('Please select a project first.')
      return
    }
    setIsLoadingReport(true)
    setError('')
    setSuccessMessage('')

    try {
      const rep = await fetchProductionReport({
        projectId: activeProject.id,
        screenplayId: selectedScreenplayId || undefined,
        planId: selectedPlanId || undefined,
      })
      setReport(rep)
      setActiveSection('overview')
    } catch (err) {
      setError(err.message || 'Failed to load production report.')
    } finally {
      setIsLoadingReport(false)
    }
  }

  async function handleDownloadPdf() {
    if (!activeProject?.id) {
      setError('Please select a project first.')
      return
    }
    setIsDownloading(true)
    setError('')
    setSuccessMessage('')

    try {
      const filename = await downloadProductionReport({
        projectId: activeProject.id,
        screenplayId: selectedScreenplayId || undefined,
        planId: selectedPlanId || undefined,
      })
      setSuccessMessage(`Downloaded "${filename}" successfully.`)
    } catch (err) {
      setError(err.message || 'Failed to export PDF report.')
    } finally {
      setIsDownloading(false)
    }
  }

  const proj = report?.project || {}
  const story = report?.story
  const screenplay = report?.screenplay
  const characters = report?.characters || []
  const analyses = report?.sceneAnalyses || []
  const planRecord = report?.productionPlan
  const plan = planRecord?.plan || {}
  const budget = plan?.budget || {}
  const currency = budget.currency || planRecord?.currency || 'USD'

  return (
    <div className="space-y-6">
      {/* Header */}
      <div className="flex flex-col sm:flex-row sm:items-end justify-between gap-4">
        <div>
          <p className="text-xs font-semibold uppercase tracking-[0.2em] text-purple-400">
            Production Dossier &amp; Export
          </p>
          <h1 className="font-display text-2xl sm:text-3xl font-bold text-white mt-1">
            Production Report
          </h1>
          <p className="text-sm text-zinc-400 mt-1">
            Review the complete pre-production dossier and export a printable PDF for{' '}
            <span className="text-purple-300 font-medium">
              {activeProject?.title || 'No Project Selected'}
            </span>
            .
          </p>
        </div>

        <Button
          onClick={handleDownloadPdf}
          disabled={isDownloading || !activeProject?.id || isLoadingOptions}
        >
          <DownloadIcon className="w-4 h-4" />
          {isDownloading ? 'Generating PDF...' : 'Download PDF'}
        </Button>
      </div>

      {/* Selectors */}
      <div className="rounded-2xl border border-purple-500/25 bg-[#0d0b14] p-4 sm:p-5 space-y-4">
        <div className="grid grid-cols-1 md:grid-cols-3 gap-4">
          <div>
            <label className="block text-[11px] font-semibold uppercase tracking-wider text-zinc-400 mb-1.5">
              Project
            </label>
            <Select
              value={activeProject?.id ? String(activeProject.id) : ''}
              onChange={(e) => onSelectProject && onSelectProject(Number(e.target.value))}
              disabled={projects.length === 0 || isLoadingOptions || isDownloading}
            >
              {projects.length === 0 ? (
                <option value="">No projects available</option>
              ) : (
                projects.map((p) => (
                  <option key={p.id} value={String(p.id)}>
                    {p.title}
                  </option>
                ))
              )}
            </Select>
          </div>

          <div>
            <label className="block text-[11px] font-semibold uppercase tracking-wider text-zinc-400 mb-1.5">
              Saved Screenplay ({screenplays.length})
            </label>
            <Select
              value={selectedScreenplayId}
              onChange={(e) => setSelectedScreenplayId(e.target.value)}
              disabled={screenplays.length === 0 || isLoadingOptions || isDownloading}
            >
              {screenplays.length === 0 ? (
                <option value="">No saved screenplays</option>
              ) : (
                screenplays.map((sp) => (
                  <option key={sp.id} value={String(sp.id)}>
                    {sp.title} ({sp.scenes?.length || 0} scenes)
                  </option>
                ))
              )}
            </Select>
          </div>

          <div>
            <label className="block text-[11px] font-semibold uppercase tracking-wider text-zinc-400 mb-1.5">
              Saved Production Plan ({plans.length})
            </label>
            <Select
              value={selectedPlanId}
              onChange={(e) => setSelectedPlanId(e.target.value)}
              disabled={plans.length === 0 || isLoadingOptions || isDownloading}
            >
              {plans.length === 0 ? (
                <option value="">No saved production plans</option>
              ) : (
                plans.map((pl) => (
                  <option key={pl.id} value={String(pl.id)}>
                    {pl.title} ({pl.currency})
                  </option>
                ))
              )}
            </Select>
          </div>
        </div>

        <div className="flex justify-end">
          <Button
            variant="secondary"
            onClick={handlePreviewReport}
            disabled={!activeProject?.id || isLoadingReport || isLoadingOptions}
          >
            <DocumentReportIcon className="w-4 h-4 text-purple-400" />
            {isLoadingReport ? 'Loading Preview...' : 'Preview Production Report'}
          </Button>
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

      {isLoadingOptions || isLoadingReport ? (
        <div className="rounded-2xl border border-zinc-800/90 bg-[#0d0b14] p-10 text-center text-sm text-zinc-400">
          Assembling production report from SQLite...
        </div>
      ) : !report ? (
        <div className="rounded-2xl border border-dashed border-zinc-800 bg-[#0d0b14]/70 p-12 text-center space-y-3">
          <h2 className="font-display text-lg font-semibold text-white">
            No Project Selected
          </h2>
          <p className="text-sm text-zinc-400 max-w-md mx-auto">
            Create or select a project to preview its production report and export a PDF
            dossier.
          </p>
        </div>
      ) : (
        <div className="grid grid-cols-1 lg:grid-cols-12 gap-6">
          {/* Section Navigation */}
          <div className="lg:col-span-3 rounded-2xl border border-zinc-800/90 bg-[#0d0b14] p-3 space-y-1 h-fit">
            {REPORT_SECTIONS.map(([id, label]) => (
              <button
                key={id}
                type="button"
                onClick={() => setActiveSection(id)}
                className={`w-full text-left px-3 py-2 rounded-xl text-xs font-medium transition-colors cursor-pointer ${
                  activeSection === id
                    ? 'bg-purple-600/25 text-purple-200 border border-purple-500/40'
                    : 'text-zinc-400 hover:text-zinc-100 hover:bg-zinc-900/60 border border-transparent'
                }`}
              >
                {label}
              </button>
            ))}
          </div>

          {/* Section Content */}
          <div className="lg:col-span-9 rounded-2xl border border-zinc-800/90 bg-[#0d0b14] p-6 sm:p-8 space-y-5">
            {activeSection === 'overview' && (
              <div className="space-y-4">
                <h2 className="font-display text-xl font-bold text-white">
                  A. Project Overview
                </h2>
                <div className="grid grid-cols-1 sm:grid-cols-2 gap-4 text-sm">
                  {[
                    ['Title', proj.title],
                    ['Format', proj.format],
                    ['Genre', proj.genre],
                    ['Tone', proj.tone],
                    ['Visual Style', proj.visualStyle],
                    ['Stage', proj.stage],
                  ].map(([lbl, val]) => (
                    <div
                      key={lbl}
                      className="rounded-xl border border-zinc-800/80 bg-[#120f1c]/70 p-4"
                    >
                      <div className="text-xs text-zinc-400">{lbl}</div>
                      <div className="text-zinc-100 font-medium mt-1">{val || 'Not specified'}</div>
                    </div>
                  ))}
                </div>
                <div className="rounded-xl border border-zinc-800/80 bg-[#120f1c]/70 p-4">
                  <div className="text-xs text-zinc-400 mb-1">Description / Logline</div>
                  <p className="text-sm text-zinc-200 leading-relaxed">
                    {proj.logline || 'Not specified'}
                  </p>
                </div>
              </div>
            )}

            {activeSection === 'story' && (
              <div className="space-y-4">
                <h2 className="font-display text-xl font-bold text-white">B. Story Summary</h2>
                {!story ? (
                  <p className="text-sm text-zinc-400">No saved story found for this project.</p>
                ) : (
                  <div className="space-y-4 text-sm">
                    <div className="text-lg font-display font-semibold text-purple-200">
                      {story.title}
                    </div>
                    <p className="text-zinc-300 leading-relaxed">
                      {story.story?.synopsis || story.synopsis}
                    </p>
                    {story.story?.centralConflict && (
                      <div className="rounded-xl border border-zinc-800 bg-[#120f1c]/70 p-4">
                        <div className="text-xs text-zinc-400 mb-1">Central Conflict</div>
                        <p className="text-zinc-200">{story.story.centralConflict}</p>
                      </div>
                    )}
                  </div>
                )}
              </div>
            )}

            {activeSection === 'screenplay' && (
              <div className="space-y-4">
                <h2 className="font-display text-xl font-bold text-white">C. Screenplay</h2>
                {!screenplay ? (
                  <p className="text-sm text-zinc-400">No saved screenplay selected.</p>
                ) : (
                  <div className="space-y-5">
                    <div className="text-base font-semibold text-purple-200">
                      {screenplay.title}
                    </div>
                    {(screenplay.scenes || []).map((sc) => (
                      <div
                        key={sc.id}
                        className="rounded-xl border border-zinc-800 bg-[#120f1c]/70 p-4 space-y-2"
                      >
                        <div className="font-script text-xs font-bold text-purple-300">
                          SCENE {sc.number}: {sc.heading}
                        </div>
                        {(sc.description || sc.summary) && (
                          <p className="text-xs text-zinc-400">
                            {sc.description || sc.summary}
                          </p>
                        )}
                        <div className="font-script text-xs text-zinc-200 space-y-1 pt-1">
                          {(sc.blocks || []).map((b, i) => (
                            <div key={i}>
                              <span className="text-zinc-500">[{b.type?.toUpperCase()}]</span>{' '}
                              {b.text}
                            </div>
                          ))}
                        </div>
                      </div>
                    ))}
                  </div>
                )}
              </div>
            )}

            {activeSection === 'characters' && (
              <div className="space-y-4">
                <h2 className="font-display text-xl font-bold text-white">
                  D. Character Profiles
                </h2>
                {characters.length === 0 ? (
                  <p className="text-sm text-zinc-400">No saved characters for this project.</p>
                ) : (
                  <div className="space-y-3">
                    {characters.map((ch) => (
                      <div
                        key={ch.id}
                        className="rounded-xl border border-zinc-800 bg-[#120f1c]/70 p-4 space-y-2 text-xs"
                      >
                        <div className="flex items-center justify-between">
                          <span className="font-display text-base font-semibold text-white">
                            {ch.name}
                          </span>
                          <Badge tone="purple">{ch.role}</Badge>
                        </div>
                        <div className="text-zinc-400">
                          Age: {ch.age || 'N/A'} · Traits: {(ch.traits || []).join(', ') || 'None'}
                        </div>
                        {ch.appearance && <p className="text-zinc-300">Appearance: {ch.appearance}</p>}
                        {ch.motivation && <p className="text-zinc-300">Motivation: {ch.motivation}</p>}
                        {ch.arc && <p className="text-zinc-300">Arc: {ch.arc}</p>}
                      </div>
                    ))}
                  </div>
                )}
              </div>
            )}

            {activeSection === 'analyses' && (
              <div className="space-y-4">
                <h2 className="font-display text-xl font-bold text-white">E. Scene Analysis</h2>
                {analyses.length === 0 ? (
                  <p className="text-sm text-zinc-400">No saved scene analyses for this screenplay.</p>
                ) : (
                  <div className="space-y-3">
                    {analyses.map((item) => {
                      const a = item.analysis || {}
                      return (
                        <div
                          key={item.id}
                          className="rounded-xl border border-zinc-800 bg-[#120f1c]/70 p-4 space-y-1.5 text-xs"
                        >
                          <div className="font-script font-bold text-purple-300">
                            SCENE {item.sceneNumber}: {item.sceneHeading}
                          </div>
                          <div className="text-zinc-300">
                            {a.interiorExterior} · {a.location} · {a.timeOfDay} · Tone: {a.emotionalTone}
                          </div>
                          {a.characters?.length > 0 && (
                            <div className="text-zinc-400">Cast: {a.characters.join(', ')}</div>
                          )}
                          {a.continuityNotes?.length > 0 && (
                            <div className="text-zinc-400">
                              Continuity: {a.continuityNotes.join('; ')}
                            </div>
                          )}
                        </div>
                      )
                    })}
                  </div>
                )}
              </div>
            )}

            {activeSection === 'schedule' && (
              <div className="space-y-4">
                <h2 className="font-display text-xl font-bold text-white">
                  F. Shooting Schedule
                </h2>
                {!(plan.shootingSchedule || []).length ? (
                  <p className="text-sm text-zinc-400">No shooting schedule in selected plan.</p>
                ) : (
                  <div className="space-y-3">
                    {plan.shootingSchedule.map((day, idx) => (
                      <div
                        key={idx}
                        className="rounded-xl border border-zinc-800 bg-[#120f1c]/70 p-4 flex flex-wrap items-center justify-between gap-3 text-xs"
                      >
                        <div>
                          <div className="font-display text-sm font-bold text-white">
                            {day.day} · {day.location}
                          </div>
                          <div className="text-zinc-400 mt-0.5">
                            Scenes: {(day.scenes || []).join(', ')}
                          </div>
                        </div>
                        <Badge tone="purple">{day.status || 'Scheduled'}</Badge>
                      </div>
                    ))}
                  </div>
                )}
              </div>
            )}

            {activeSection === 'breakdown' && (
              <div className="space-y-4">
                <h2 className="font-display text-xl font-bold text-white">
                  G. Production Breakdown
                </h2>
                {!(plan.breakdown || []).length ? (
                  <p className="text-sm text-zinc-400">No breakdown in selected plan.</p>
                ) : (
                  <div className="space-y-3">
                    {plan.breakdown.map((b, idx) => (
                      <div
                        key={idx}
                        className="rounded-xl border border-zinc-800 bg-[#120f1c]/70 p-4 text-xs space-y-1"
                      >
                        <div className="font-script font-bold text-purple-300">
                          SC {b.sceneNumber}: {b.sceneHeading}
                        </div>
                        <div className="text-zinc-300">
                          {b.interiorExterior} {b.location} ({b.timeOfDay})
                        </div>
                        <div className="text-zinc-400">
                          Cast: {(b.characters || []).join(', ') || 'None'} · Props:{' '}
                          {(b.props || []).join(', ') || 'None'}
                        </div>
                      </div>
                    ))}
                  </div>
                )}
              </div>
            )}

            {activeSection === 'resources' && (
              <div className="space-y-4">
                <h2 className="font-display text-xl font-bold text-white">H. Resources</h2>
                {!plan.resources ? (
                  <p className="text-sm text-zinc-400">No resource list in selected plan.</p>
                ) : (
                  <div className="grid grid-cols-1 sm:grid-cols-2 gap-4 text-xs">
                    {[
                      ['Locations', plan.resources.locations],
                      ['Props Checklist', plan.resources.propsChecklist],
                      ['Costumes Checklist', plan.resources.costumesChecklist],
                      ['Equipment', plan.resources.equipment],
                      ['Crew', plan.resources.crew],
                    ].map(([lbl, items]) => (
                      <div
                        key={lbl}
                        className="rounded-xl border border-zinc-800 bg-[#120f1c]/70 p-4 space-y-2"
                      >
                        <div className="text-zinc-400 uppercase tracking-wider">{lbl}</div>
                        <div className="flex flex-wrap gap-1.5">
                          {(items || []).map((x, i) => (
                            <Badge key={i} tone="zinc">
                              {x}
                            </Badge>
                          ))}
                        </div>
                      </div>
                    ))}
                  </div>
                )}
              </div>
            )}

            {activeSection === 'budget' && (
              <div className="space-y-4">
                <h2 className="font-display text-xl font-bold text-white">
                  I. Budget Estimate ({currency})
                </h2>
                {!plan.budget ? (
                  <p className="text-sm text-zinc-400">No budget estimate in selected plan.</p>
                ) : (
                  <div className="space-y-4">
                    <div className="rounded-xl border border-zinc-800 bg-[#120f1c]/70 p-4 flex flex-wrap items-center justify-between gap-3">
                      <div>
                        <div className="text-xs text-zinc-400">Estimated Total ({currency})</div>
                        <div className="font-display text-2xl font-bold text-white">
                          {budget.totalEstimated || 'TBD'}
                        </div>
                      </div>
                      {budget.targetBudget && (
                        <Badge tone="purple">
                          Target: {currency} {budget.targetBudget}
                        </Badge>
                      )}
                    </div>
                    <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-3 gap-3 text-xs">
                      {BUDGET_CATEGORIES.map(([key, lbl]) => (
                        <div
                          key={key}
                          className="rounded-xl border border-zinc-800 bg-[#120f1c]/70 p-3"
                        >
                          <div className="text-zinc-400">{lbl}</div>
                          <div className="text-sm font-semibold text-zinc-100 mt-1">
                            {budget.categories?.[key] || 'TBD'}
                          </div>
                        </div>
                      ))}
                    </div>
                  </div>
                )}
              </div>
            )}

            {activeSection === 'risks' && (
              <div className="space-y-4">
                <h2 className="font-display text-xl font-bold text-white">
                  J. Production Risks
                </h2>
                {!(plan.risks || []).length ? (
                  <p className="text-sm text-zinc-400">No production risks recorded.</p>
                ) : (
                  <div className="space-y-3">
                    {plan.risks.map((r, idx) => (
                      <div
                        key={idx}
                        className="rounded-xl border border-zinc-800 bg-[#120f1c]/70 p-4 space-y-1 text-xs"
                      >
                        <div className="flex items-center justify-between">
                          <span className="font-semibold text-white">{r.category}</span>
                          <Badge tone="amber">{r.riskLevel} Risk</Badge>
                        </div>
                        <p className="text-zinc-300">{r.issue}</p>
                        <p className="text-zinc-400">Mitigation: {r.mitigation}</p>
                      </div>
                    ))}
                  </div>
                )}
              </div>
            )}
          </div>
        </div>
      )}
    </div>
  )
}
