import { useEffect, useState } from 'react'
import Button from '../components/Button'
import { Badge, Input, Select } from '../components/FormElements'
import { CalendarIcon, SparklesIcon } from '../components/Icons'
import {
  deleteProductionPlan,
  fetchProductionPlans,
  fetchScreenplays,
  generateProductionPlan,
  updateProductionPlan,
} from '../services/api'

const STATUS_TONE = {
  Locked: 'emerald',
  'In Review': 'amber',
  Scheduled: 'purple',
}

const RISK_TONE = {
  High: 'amber',
  Medium: 'purple',
  Low: 'emerald',
}

const BUDGET_LABELS = [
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

export default function ProductionPlannerPage({
  activeProject,
  projects = [],
  onSelectProject,
  onNavigate,
  onProjectsUpdated,
}) {
  const [screenplays, setScreenplays] = useState([])
  const [selectedScreenplayId, setSelectedScreenplayId] = useState('')
  const [plans, setPlans] = useState([])
  const [activePlanId, setActivePlanId] = useState('')
  const [activeTab, setActiveTab] = useState('schedule')

  const [currency, setCurrency] = useState('USD')
  const [targetBudget, setTargetBudget] = useState('')

  const [isLoading, setIsLoading] = useState(false)
  const [isGenerating, setIsGenerating] = useState(false)
  const [isSaving, setIsSaving] = useState(false)
  const [error, setError] = useState('')
  const [successMessage, setSuccessMessage] = useState('')

  const activePlanRecord =
    plans.find((p) => String(p.id) === String(activePlanId)) || plans[0] || null
  const plan = activePlanRecord?.plan || null
  const schedule = plan?.shootingSchedule || []
  const breakdown = plan?.breakdown || []
  const resources = plan?.resources || {}
  const budget = plan?.budget || {}
  const risks = plan?.risks || []

  useEffect(() => {
    let cancelled = false
    if (!activeProject?.id) {
      setScreenplays([])
      setSelectedScreenplayId('')
      setPlans([])
      setActivePlanId('')
      return
    }

    setIsLoading(true)
    setError('')
    setSuccessMessage('')

    Promise.all([
      fetchScreenplays(activeProject.id),
      fetchProductionPlans(activeProject.id),
    ])
      .then(([loadedScreenplays, loadedPlans]) => {
        if (cancelled) return
        setScreenplays(loadedScreenplays)
        setSelectedScreenplayId(
          loadedScreenplays[0]?.id ? String(loadedScreenplays[0].id) : '',
        )
        setPlans(loadedPlans)
        setActivePlanId(loadedPlans[0]?.id ? String(loadedPlans[0].id) : '')
      })
      .catch((err) => {
        if (!cancelled) setError(err.message || 'Failed to load production data.')
      })
      .finally(() => {
        if (!cancelled) setIsLoading(false)
      })

    return () => {
      cancelled = true
    }
  }, [activeProject?.id])

  useEffect(() => {
    if (!activePlanRecord) return
    const savedCurrency =
      activePlanRecord.currency || activePlanRecord.plan?.budget?.currency || 'USD'
    const savedTarget =
      activePlanRecord.targetBudget ?? activePlanRecord.plan?.budget?.targetBudget ?? ''
    setCurrency(savedCurrency)
    setTargetBudget(savedTarget)
  }, [activePlanRecord?.id])

  async function handleGeneratePlan(e) {
    e.preventDefault()
    if (!activeProject?.id) {
      setError('Please select or create a project first.')
      return
    }
    if (!selectedScreenplayId) {
      setError('Generate a screenplay first before creating a production plan.')
      return
    }

    setIsGenerating(true)
    setError('')
    setSuccessMessage('')

    try {
      const res = await generateProductionPlan({
        projectId: activeProject.id,
        screenplayId: Number(selectedScreenplayId),
        currency,
        targetBudget: targetBudget.trim(),
      })
      const created = res.plan
      setPlans((prev) => [created, ...prev])
      setActivePlanId(String(created.id))
      setActiveTab('schedule')
      setSuccessMessage(
        `Production plan "${created.title}" generated via Groq AI (${created.model}) and saved to SQLite.`,
      )
      if (onProjectsUpdated) onProjectsUpdated()
    } catch (err) {
      setError(err.message || 'Unable to generate production plan.')
    } finally {
      setIsGenerating(false)
    }
  }

  async function handleCycleStatus(dayId) {
    if (!activePlanRecord) return
    const order = ['Scheduled', 'In Review', 'Locked']
    const updatedSchedule = schedule.map((item) => {
      if (item.id !== dayId) return item
      const nextStatus = order[(order.indexOf(item.status) + 1) % order.length]
      return { ...item, status: nextStatus }
    })

    const updatedPlanObj = { ...plan, shootingSchedule: updatedSchedule }
    setPlans((prev) =>
      prev.map((p) =>
        p.id === activePlanRecord.id ? { ...p, plan: updatedPlanObj } : p,
      ),
    )

    setIsSaving(true)
    setError('')
    try {
      await updateProductionPlan(activePlanRecord.id, {
        title: activePlanRecord.title,
        plan: updatedPlanObj,
      })
    } catch (err) {
      setError(err.message || 'Failed to save schedule status update.')
    } finally {
      setIsSaving(false)
    }
  }

  async function handleDeletePlan() {
    if (!activePlanRecord) return
    setError('')
    setSuccessMessage('')
    try {
      await deleteProductionPlan(activePlanRecord.id)
      setPlans((prev) => {
        const next = prev.filter((p) => p.id !== activePlanRecord.id)
        setActivePlanId(next[0]?.id ? String(next[0].id) : '')
        return next
      })
      setSuccessMessage('Deleted production plan.')
    } catch (err) {
      setError(err.message || 'Failed to delete production plan.')
    }
  }

  return (
    <div className="space-y-6">
      {/* Header */}
      <div className="flex flex-col sm:flex-row sm:items-end justify-between gap-4">
        <div>
          <p className="text-xs font-semibold uppercase tracking-[0.2em] text-purple-400">
            Logistics, Schedule &amp; Budget
          </p>
          <h1 className="font-display text-2xl sm:text-3xl font-bold text-white mt-1">
            Production Planner
          </h1>
          <p className="text-sm text-zinc-400 mt-1">
            Breakdown, shoot schedule, resources, budget estimate, and risks for{' '}
            <span className="text-purple-300 font-medium">
              {activeProject?.title || 'No Project Selected'}
            </span>
            .
          </p>
        </div>

        <div className="flex items-center gap-2">
          {isSaving && <Badge tone="amber">Saving...</Badge>}
          <Badge tone="purple">
            <CalendarIcon className="w-3.5 h-3.5" />
            {schedule.length || activeProject?.shootDays || 0} Shoot Days
          </Badge>
        </div>
      </div>

      {/* Controls Form */}
      <form
        onSubmit={handleGeneratePlan}
        className="rounded-2xl border border-purple-500/25 bg-[#0d0b14] p-4 sm:p-5 space-y-4"
      >
        <div className="grid grid-cols-1 md:grid-cols-4 gap-4">
          <div>
            <label className="block text-[11px] font-semibold uppercase tracking-wider text-zinc-400 mb-1.5">
              Project
            </label>
            <Select
              value={activeProject?.id ? String(activeProject.id) : ''}
              onChange={(e) => onSelectProject && onSelectProject(Number(e.target.value))}
              disabled={projects.length === 0 || isGenerating}
            >
              {projects.length === 0 ? (
                <option value="">No projects</option>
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
              Source Screenplay
            </label>
            <Select
              value={selectedScreenplayId}
              onChange={(e) => setSelectedScreenplayId(e.target.value)}
              disabled={screenplays.length === 0 || isGenerating}
            >
              {screenplays.length === 0 ? (
                <option value="">No screenplays saved</option>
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
              Currency
            </label>
            <Select
              value={currency}
              onChange={(e) => setCurrency(e.target.value)}
              disabled={isGenerating}
            >
              <option value="USD">USD ($)</option>
              <option value="EUR">EUR (€)</option>
              <option value="GBP">GBP (£)</option>
              <option value="INR">INR (₹)</option>
              <option value="CAD">CAD ($)</option>
            </Select>
          </div>

          <div>
            <label className="block text-[11px] font-semibold uppercase tracking-wider text-zinc-400 mb-1.5">
              Target Budget (Optional)
            </label>
            <Input
              placeholder="e.g., 250,000"
              value={targetBudget}
              onChange={(e) => setTargetBudget(e.target.value)}
              disabled={isGenerating}
            />
          </div>
        </div>

        <div className="flex flex-wrap items-center justify-between gap-3 pt-1">
          <div className="flex items-center gap-3">
            {plans.length > 0 && (
              <Select
                value={activePlanId}
                onChange={(e) => setActivePlanId(e.target.value)}
                className="w-64"
              >
                {plans.map((p) => (
                  <option key={p.id} value={String(p.id)}>
                    {p.title} ({p.currency})
                  </option>
                ))}
              </Select>
            )}
            {activePlanRecord && (
              <Button type="button" size="sm" variant="danger" onClick={handleDeletePlan}>
                Delete Plan
              </Button>
            )}
          </div>

          <div className="flex items-center gap-2.5">
            {screenplays.length === 0 && onNavigate && (
              <Button
                type="button"
                variant="secondary"
                onClick={() => onNavigate('screenplay')}
              >
                Go to Screenplay Editor
              </Button>
            )}
            <Button
              type="submit"
              disabled={isGenerating || !activeProject?.id || screenplays.length === 0}
            >
              <SparklesIcon className="w-4 h-4" />
              {isGenerating ? 'Generating Plan...' : 'Generate Production Plan'}
            </Button>
          </div>
        </div>
      </form>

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

      {isLoading ? (
        <div className="rounded-2xl border border-zinc-800/90 bg-[#0d0b14] p-10 text-center text-sm text-zinc-400">
          Loading saved production plans from SQLite...
        </div>
      ) : isGenerating ? (
        <div className="rounded-2xl border border-purple-500/30 bg-[#0d0b14] p-12 text-center space-y-3">
          <div className="w-11 h-11 mx-auto rounded-xl bg-purple-500/15 border border-purple-500/30 flex items-center justify-center text-purple-300 animate-pulse">
            <SparklesIcon className="w-5 h-5" />
          </div>
          <h2 className="font-display text-lg font-semibold text-white">
            Building Production Plan with Groq AI
          </h2>
          <p className="text-sm text-zinc-400 max-w-md mx-auto">
            Grouping scenes by location, estimating shoot days, resources, budget, and
            production risks...
          </p>
        </div>
      ) : !plan ? (
        <div className="rounded-2xl border border-dashed border-zinc-800 bg-[#0d0b14]/70 p-12 text-center space-y-3">
          <div className="w-11 h-11 mx-auto rounded-xl bg-purple-500/10 border border-purple-500/25 flex items-center justify-center text-purple-300">
            <CalendarIcon className="w-5 h-5" />
          </div>
          <h2 className="font-display text-lg font-semibold text-white">
            No Production Plan Generated Yet
          </h2>
          <p className="text-sm text-zinc-400 max-w-md mx-auto">
            Select a saved screenplay above and click{' '}
            <span className="text-purple-300 font-medium">Generate Production Plan</span> to
            create a complete breakdown, shooting schedule, budget estimate, and risk report.
          </p>
        </div>
      ) : (
        <>
          {/* Summary Bar */}
          <div className="grid grid-cols-1 sm:grid-cols-3 gap-4">
            <div className="rounded-2xl border border-zinc-800/80 bg-[#0d0b14] p-4">
              <div className="text-xs text-zinc-400">Locked Shoot Days</div>
              <div className="font-display text-2xl font-bold text-emerald-300 mt-1">
                {schedule.filter((d) => d.status === 'Locked').length} / {schedule.length}
              </div>
            </div>
            <div className="rounded-2xl border border-zinc-800/80 bg-[#0d0b14] p-4">
              <div className="text-xs text-zinc-400">Locations Required</div>
              <div className="font-display text-2xl font-bold text-purple-300 mt-1">
                {(resources.locations || []).length} Locations
              </div>
            </div>
            <div className="rounded-2xl border border-zinc-800/80 bg-[#0d0b14] p-4">
              <div className="text-xs text-zinc-400">
                AI-Estimated Total ({budget.currency || activePlanRecord.currency})
              </div>
              <div className="font-display text-2xl font-bold text-amber-300 mt-1">
                {budget.totalEstimated || 'TBD'}
              </div>
            </div>
          </div>

          {/* Section Tabs */}
          <div className="flex flex-wrap gap-2 border-b border-zinc-800 pb-3">
            {[
              ['schedule', `Shooting Schedule (${schedule.length})`],
              ['breakdown', `Breakdown (${breakdown.length})`],
              ['resources', 'Resources'],
              ['budget', 'Budget Estimate'],
              ['risks', `Risks (${risks.length})`],
            ].map(([tabId, label]) => (
              <button
                key={tabId}
                type="button"
                onClick={() => setActiveTab(tabId)}
                className={`px-4 py-2 rounded-xl text-xs font-medium transition-colors cursor-pointer ${
                  activeTab === tabId
                    ? 'bg-purple-600/25 text-purple-200 border border-purple-500/40'
                    : 'text-zinc-400 hover:text-zinc-200 bg-[#0d0b14] border border-zinc-800/80'
                }`}
              >
                {label}
              </button>
            ))}
          </div>

          {/* B. Shooting Schedule */}
          {activeTab === 'schedule' && (
            <div className="space-y-4">
              {schedule.map((day) => (
                <div
                  key={day.id}
                  className="rounded-2xl border border-zinc-800/90 bg-[#0d0b14] p-5 sm:p-6 flex flex-col lg:flex-row lg:items-center justify-between gap-5 hover:border-purple-500/35 transition-colors"
                >
                  <div className="space-y-2 flex-1">
                    <div className="flex flex-wrap items-center gap-2.5">
                      <span className="font-display text-lg font-bold text-white">
                        {day.day}
                      </span>
                      <Badge tone={STATUS_TONE[day.status] || 'zinc'}>{day.status}</Badge>
                      <span className="text-xs text-zinc-400">
                        · {day.estimatedDuration}
                      </span>
                    </div>
                    <div className="text-sm font-medium text-purple-200">{day.location}</div>
                    {day.prepRequirements && (
                      <p className="text-xs text-zinc-400 leading-relaxed">
                        Prep: {day.prepRequirements}
                      </p>
                    )}
                  </div>

                  <div className="flex flex-wrap items-center gap-6 lg:justify-end">
                    <div>
                      <div className="text-[11px] uppercase tracking-wider text-zinc-500">
                        Scenes
                      </div>
                      <div className="flex flex-wrap gap-1.5 mt-1">
                        {(day.scenes || []).map((sc, i) => (
                          <Badge key={i} tone="zinc">
                            {sc}
                          </Badge>
                        ))}
                      </div>
                    </div>

                    <div>
                      <div className="text-[11px] uppercase tracking-wider text-zinc-500">
                        Cast
                      </div>
                      <div className="text-xs text-zinc-300 mt-1">
                        {(day.characters || []).join(', ') || 'TBD'}
                      </div>
                    </div>

                    <Button
                      variant="secondary"
                      size="sm"
                      onClick={() => handleCycleStatus(day.id)}
                    >
                      Cycle Status
                    </Button>
                  </div>
                </div>
              ))}
            </div>
          )}

          {/* A. Production Breakdown */}
          {activeTab === 'breakdown' && (
            <div className="space-y-4">
              {breakdown.map((item) => (
                <div
                  key={item.sceneId}
                  className="rounded-2xl border border-zinc-800/90 bg-[#0d0b14] p-5 space-y-3"
                >
                  <div className="flex flex-wrap items-center justify-between gap-2 border-b border-zinc-800/80 pb-3">
                    <div>
                      <span className="text-xs font-semibold text-purple-400">
                        SCENE {item.sceneNumber}
                      </span>
                      <h3 className="font-script text-sm font-bold text-white mt-0.5">
                        {item.sceneHeading}
                      </h3>
                    </div>
                    <div className="flex gap-2">
                      <Badge tone="purple">{item.interiorExterior}</Badge>
                      <Badge tone="zinc">{item.location}</Badge>
                      <Badge tone="amber">{item.timeOfDay}</Badge>
                    </div>
                  </div>

                  <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-4 gap-4 text-xs">
                    <div>
                      <div className="text-zinc-500 uppercase tracking-wider mb-1">
                        Characters
                      </div>
                      <div className="text-zinc-200">
                        {(item.characters || []).join(', ') || 'None'}
                      </div>
                    </div>
                    <div>
                      <div className="text-zinc-500 uppercase tracking-wider mb-1">Props</div>
                      <div className="text-zinc-200">
                        {(item.props || []).join(', ') || 'None'}
                      </div>
                    </div>
                    <div>
                      <div className="text-zinc-500 uppercase tracking-wider mb-1">
                        Costumes
                      </div>
                      <div className="text-zinc-200">
                        {(item.costumes || []).join(', ') || 'Standard'}
                      </div>
                    </div>
                    <div>
                      <div className="text-zinc-500 uppercase tracking-wider mb-1">
                        Set Requirements
                      </div>
                      <div className="text-zinc-200">
                        {(item.setRequirements || []).join(', ') || 'Standard'}
                      </div>
                    </div>
                  </div>
                </div>
              ))}
            </div>
          )}

          {/* C. Production Resources */}
          {activeTab === 'resources' && (
            <div className="grid grid-cols-1 md:grid-cols-2 gap-5">
              {[
                ['Required Locations', resources.locations, 'purple'],
                ['Props Checklist', resources.propsChecklist, 'zinc'],
                ['Costume Checklist', resources.costumesChecklist, 'zinc'],
                ['Equipment Requirements', resources.equipment, 'amber'],
                ['Crew Requirements', resources.crew, 'emerald'],
              ].map(([title, list, tone]) => (
                <div
                  key={title}
                  className="rounded-2xl border border-zinc-800/90 bg-[#0d0b14] p-5 space-y-3"
                >
                  <h3 className="text-xs font-semibold uppercase tracking-wider text-zinc-400">
                    {title}
                  </h3>
                  <div className="flex flex-wrap gap-2">
                    {(list || []).length > 0 ? (
                      list.map((entry, idx) => (
                        <Badge key={idx} tone={tone}>
                          {entry}
                        </Badge>
                      ))
                    ) : (
                      <span className="text-xs text-zinc-500">None specified</span>
                    )}
                  </div>
                </div>
              ))}
            </div>
          )}

          {/* D. Budget Estimation */}
          {activeTab === 'budget' && (
            <div className="space-y-4">
              <div className="rounded-xl border border-amber-500/35 bg-amber-950/30 px-4 py-3 text-xs text-amber-200">
                {budget.disclaimer ||
                  'All values below are AI-generated estimates for planning purposes only — not actual market quotations.'}
              </div>

              <div className="rounded-2xl border border-zinc-800/90 bg-[#0d0b14] p-6 space-y-4">
                <div className="flex items-center justify-between border-b border-zinc-800 pb-4">
                  <div>
                    <div className="text-xs uppercase tracking-wider text-zinc-400">
                      Total AI-Estimated Budget ({budget.currency || activePlanRecord.currency})
                    </div>
                    <div className="font-display text-2xl font-bold text-white mt-1">
                      {budget.totalEstimated || 'TBD'}
                    </div>
                  </div>
                  {budget.targetBudget && (
                    <Badge tone="purple">
                      Target: {budget.currency || activePlanRecord.currency} {budget.targetBudget}
                    </Badge>
                  )}
                </div>

                <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-3 gap-4">
                  {BUDGET_LABELS.map(([key, label]) => (
                    <div
                      key={key}
                      className="rounded-xl border border-zinc-800/80 bg-[#120f1c]/70 p-4"
                    >
                      <div className="text-xs text-zinc-400">{label}</div>
                      <div className="text-base font-semibold text-zinc-100 mt-1">
                        {budget.categories?.[key] || 'TBD'}
                      </div>
                    </div>
                  ))}
                </div>
              </div>
            </div>
          )}

          {/* E. Production Risk Analysis */}
          {activeTab === 'risks' && (
            <div className="space-y-4">
              {risks.map((risk, idx) => (
                <div
                  key={idx}
                  className="rounded-2xl border border-zinc-800/90 bg-[#0d0b14] p-5 space-y-2"
                >
                  <div className="flex items-center justify-between gap-2">
                    <span className="font-display text-base font-semibold text-white">
                      {risk.category}
                    </span>
                    <Badge tone={RISK_TONE[risk.riskLevel] || 'purple'}>
                      {risk.riskLevel} Risk
                    </Badge>
                  </div>
                  <p className="text-sm text-zinc-200">{risk.issue}</p>
                  <p className="text-xs text-zinc-400">
                    <span className="text-purple-300 font-medium">Mitigation:</span>{' '}
                    {risk.mitigation}
                  </p>
                </div>
              ))}
            </div>
          )}
        </>
      )}
    </div>
  )
}
