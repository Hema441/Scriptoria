import { useCallback, useEffect, useMemo, useState } from 'react'
import Button from '../components/Button'
import { Badge, FormField, Select } from '../components/FormElements'
import {
  DownloadIcon,
  FilmScriptIcon,
  RelationshipGraphIcon,
  SparklesIcon,
} from '../components/Icons'
import {
  analyzeRelationships,
  deleteRelationshipAnalysis,
  downloadRelationshipReportPdf,
  fetchRelationshipAnalyses,
  fetchRelationshipAnalysisById,
  fetchScreenplays,
} from '../services/api'

const STATUS_STYLE = {
  positive: {
    stroke: '#34d399',
    dash: undefined,
    tone: 'emerald',
    label: 'Positive',
  },
  negative: {
    stroke: '#fb7185',
    dash: '6 4',
    tone: 'amber',
    label: 'Negative',
  },
  complicated: {
    stroke: '#fbbf24',
    dash: '3 3',
    tone: 'amber',
    label: 'Complicated',
  },
  changing: {
    stroke: '#a78bfa',
    dash: '8 3 2 3',
    tone: 'purple',
    label: 'Changing',
  },
  neutral: {
    stroke: '#71717a',
    dash: undefined,
    tone: 'zinc',
    label: 'Neutral',
  },
}

function normalizeNameKey(name) {
  return String(name || '')
    .replace(/\s*\([^)]*\)\s*$/, '')
    .replace(/\s+/g, ' ')
    .trim()
    .toLowerCase()
}

function computeDeterministicLayout(nodes) {
  const count = nodes.length
  const width = count > 8 ? 920 : 780
  const height = count > 8 ? 600 : 500
  const cx = width / 2
  const cy = height / 2
  const radius = Math.min(width, height) * (count > 8 ? 0.36 : 0.33)

  const positioned = nodes.map((node, idx) => {
    if (count === 1) {
      return { ...node, x: cx, y: cy }
    }
    const angle = (2 * Math.PI * idx) / count - Math.PI / 2
    return {
      ...node,
      x: Math.round(cx + radius * Math.cos(angle)),
      y: Math.round(cy + radius * Math.sin(angle)),
    }
  })

  return { width, height, nodes: positioned }
}

export default function CharacterRelationshipPage({
  activeProject,
  projects = [],
  onSelectProject,
  onNavigate,
}) {
  const [screenplays, setScreenplays] = useState([])
  const [selectedScreenplayId, setSelectedScreenplayId] = useState('')

  const [analyses, setAnalyses] = useState([])
  const [activeAnalysis, setActiveAnalysis] = useState(null)

  const [selectedNodeKey, setSelectedNodeKey] = useState('')
  const [selectedEdgeId, setSelectedEdgeId] = useState('')
  const [zoom, setZoom] = useState(1)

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
    const resp = await fetchRelationshipAnalyses(projectId)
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
    setSelectedNodeKey('')
    setSelectedEdgeId('')
    setZoom(1)
    setError('')
    setSuccessMessage('')

    if (!activeProject?.id) return

    setIsLoadingProjectData(true)
    Promise.all([
      fetchScreenplays(activeProject.id),
      fetchRelationshipAnalyses(activeProject.id),
    ])
      .then(([loadedSp, loadedRelResp]) => {
        if (cancelled) return
        const spList = Array.isArray(loadedSp) ? loadedSp : []
        const relList = Array.isArray(loadedRelResp?.analyses)
          ? loadedRelResp.analyses
          : []

        setScreenplays(spList)
        setSelectedScreenplayId(spList[0]?.id ? String(spList[0].id) : '')
        setAnalyses(relList)
        setActiveAnalysis(relList[0] || null)
      })
      .catch((err) => {
        if (!cancelled) {
          setError(err.message || 'Failed to load Character Relationship Map.')
        }
      })
      .finally(() => {
        if (!cancelled) setIsLoadingProjectData(false)
      })

    return () => {
      cancelled = true
    }
  }, [activeProject?.id])

  const handleScreenplayChange = (nextScreenplayId) => {
    setSelectedScreenplayId(nextScreenplayId)
    setActiveAnalysis(null)
    setSelectedNodeKey('')
    setSelectedEdgeId('')
    setZoom(1)
    setError('')
    setSuccessMessage('')
  }

  const handleAnalyze = async () => {
    if (!activeProject?.id || !selectedScreenplayId || isAnalyzing) return
    setIsAnalyzing(true)
    setError('')
    setSuccessMessage('')
    try {
      const resp = await analyzeRelationships({
        projectId: activeProject.id,
        screenplayId: selectedScreenplayId,
      })
      await refreshHistory(activeProject.id)
      if (resp?.analysis) {
        setActiveAnalysis(resp.analysis)
        setSelectedNodeKey('')
        setSelectedEdgeId('')
        setZoom(1)
      }
      setSuccessMessage(resp?.message || 'Character relationship map generated.')
    } catch (err) {
      setError(err.message || 'Failed to analyze character relationships.')
    } finally {
      setIsAnalyzing(false)
    }
  }

  const handleOpenHistory = async (item) => {
    if (!item?.id) return
    setIsLoadingDetail(true)
    setError('')
    try {
      const resp = await fetchRelationshipAnalysisById(item.id)
      if (resp?.analysis) {
        setActiveAnalysis(resp.analysis)
        setSelectedNodeKey('')
        setSelectedEdgeId('')
        setZoom(1)
      }
    } catch (err) {
      setError(err.message || 'Failed to load saved relationship analysis.')
    } finally {
      setIsLoadingDetail(false)
    }
  }

  const handleDelete = async (analysisId) => {
    if (!analysisId || deletingId !== null) return
    if (!window.confirm('Delete this saved Character Relationship Map?')) {
      return
    }
    setDeletingId(analysisId)
    setError('')
    setSuccessMessage('')
    try {
      await deleteRelationshipAnalysis(analysisId)
      await refreshHistory(activeProject.id)
      if (activeAnalysis?.id === analysisId) {
        setActiveAnalysis(null)
        setSelectedNodeKey('')
        setSelectedEdgeId('')
      }
      setSuccessMessage('Relationship analysis deleted.')
    } catch (err) {
      setError(err.message || 'Failed to delete relationship analysis.')
    } finally {
      setDeletingId(null)
    }
  }

  const handleDownloadPdf = async (targetId = activeAnalysis?.id) => {
    if (!targetId) return
    setIsDownloadingPdf(true)
    setError('')
    try {
      const filename = await downloadRelationshipReportPdf(targetId)
      setSuccessMessage(`Downloaded ${filename}`)
    } catch (err) {
      setError(err.message || 'Failed to download Relationship PDF report.')
    } finally {
      setIsDownloadingPdf(false)
    }
  }

  const analysisData = activeAnalysis?.analysis || null
  const rawNodes = useMemo(
    () => (Array.isArray(analysisData?.characters) ? analysisData.characters : []),
    [analysisData]
  )
  const relationships = useMemo(
    () => (Array.isArray(analysisData?.relationships) ? analysisData.relationships : []),
    [analysisData]
  )

  const graphLayout = useMemo(() => computeDeterministicLayout(rawNodes), [rawNodes])

  const nodeByNameKey = useMemo(() => {
    const map = {}
    for (const node of graphLayout.nodes) {
      map[normalizeNameKey(node.name)] = node
    }
    return map
  }, [graphLayout.nodes])

  const selectedNode = useMemo(
    () => graphLayout.nodes.find((n) => normalizeNameKey(n.name) === selectedNodeKey) || null,
    [graphLayout.nodes, selectedNodeKey]
  )

  const selectedNodeRelationships = useMemo(() => {
    if (!selectedNode) return []
    const key = normalizeNameKey(selectedNode.name)
    return relationships.filter(
      (r) =>
        normalizeNameKey(r.character_a_name) === key ||
        normalizeNameKey(r.character_b_name) === key
    )
  }, [selectedNode, relationships])

  const selectedEdge = useMemo(
    () => relationships.find((r) => r.id === selectedEdgeId) || null,
    [relationships, selectedEdgeId]
  )

  if (projects.length === 0) {
    return (
      <div className="rounded-2xl border border-zinc-800/80 bg-[#12101a] p-10 text-center">
        <div className="mx-auto mb-4 flex h-12 w-12 items-center justify-center rounded-2xl bg-purple-500/15 text-purple-300">
          <RelationshipGraphIcon className="h-6 w-6" />
        </div>
        <h2 className="text-lg font-semibold text-zinc-100">No Projects Found</h2>
        <p className="mt-2 text-sm text-zinc-400">
          Create a project and screenplay first to visualize character relationships.
        </p>
        <div className="mt-6">
          <Button onClick={() => onNavigate?.('create')}>Create Project</Button>
        </div>
      </div>
    )
  }

  const summary = analysisData?.summary || {}
  const statusCounts = summary.status_counts || {}

  return (
    <div className="space-y-6">
      {/* Header */}
      <div className="flex flex-col gap-4 rounded-2xl border border-zinc-800/80 bg-[#12101a] p-6 lg:flex-row lg:items-center lg:justify-between">
        <div>
          <div className="flex items-center gap-2.5">
            <span className="flex h-9 w-9 items-center justify-center rounded-xl bg-purple-500/15 text-purple-300">
              <RelationshipGraphIcon className="h-5 w-5" />
            </span>
            <h1 className="text-xl font-semibold tracking-tight text-zinc-100">
              Character Relationship Map
            </h1>
            <Badge tone="purple">Network Visualizer</Badge>
          </div>
          <p className="mt-2 text-sm text-zinc-400">
            Discover friendships, rivalries, alliances, mentorships, and evolving dynamics
            supported directly by screenplay evidence.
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
              1. Screenplay Selection
            </h2>

            <FormField label="Screenplay">
              {screenplays.length === 0 && !isLoadingProjectData ? (
                <div className="flex items-center justify-between rounded-xl border border-zinc-800 bg-[#0d0b14] px-3.5 py-2.5 text-xs text-zinc-400">
                  <span>Generate a screenplay first to map relationships.</span>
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

            <Button
              className="w-full"
              size="lg"
              onClick={handleAnalyze}
              disabled={!selectedScreenplayId || isAnalyzing || isLoadingProjectData}
            >
              <SparklesIcon className="h-4 w-4" />
              {isAnalyzing ? 'Mapping Relationships...' : 'Analyze Relationships'}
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
              <p className="text-xs text-zinc-500">Loading saved relationship maps...</p>
            ) : analyses.length === 0 ? (
              <p className="text-xs text-zinc-500">
                No relationship analyses saved for this project yet.
              </p>
            ) : (
              <div className="space-y-2.5 max-h-80 overflow-y-auto pr-1">
                {analyses.map((item) => {
                  const isCurrent = activeAnalysis?.id === item.id
                  const spTitle =
                    screenplayTitleById[String(item.screenplayId)] ||
                    `Screenplay #${item.screenplayId}`
                  const relCount = item?.analysis?.summary?.total_relationships ?? 0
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
                          <Badge tone="purple">{relCount} links</Badge>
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

        {/* Right: Interactive Graph, Inspectors & Summary */}
        <div className="space-y-6 xl:col-span-8">
          {isLoadingDetail ? (
            <div className="rounded-2xl border border-zinc-800/80 bg-[#12101a] p-10 text-center text-sm text-zinc-400">
              Loading relationship map...
            </div>
          ) : isAnalyzing ? (
            <div className="rounded-2xl border border-purple-500/30 bg-[#12101a] p-10 text-center space-y-3">
              <div className="mx-auto flex h-11 w-11 items-center justify-center rounded-2xl bg-purple-500/15 text-purple-300 animate-pulse">
                <RelationshipGraphIcon className="h-5 w-5" />
              </div>
              <h2 className="text-base font-semibold text-zinc-100">
                Mapping Character Relationships
              </h2>
              <p className="text-sm text-zinc-400">
                Inspecting scenes and dialogue for evidence-backed character connections...
              </p>
            </div>
          ) : !activeAnalysis || !analysisData ? (
            <div className="rounded-2xl border border-zinc-800/80 bg-[#12101a] p-10 text-center">
              <div className="mx-auto mb-3 flex h-12 w-12 items-center justify-center rounded-2xl bg-purple-500/15 text-purple-300">
                <RelationshipGraphIcon className="h-6 w-6" />
              </div>
              <h2 className="text-base font-semibold text-zinc-100">
                No Relationship Map Selected
              </h2>
              <p className="mt-2 text-sm text-zinc-400">
                Select a screenplay on the left and click{' '}
                <span className="text-purple-300 font-medium">Analyze Relationships</span>.
              </p>
            </div>
          ) : (
            <>
              {/* Toolbar */}
              <div className="flex flex-col gap-4 rounded-2xl border border-zinc-800/80 bg-[#12101a] p-5 sm:flex-row sm:items-center sm:justify-between">
                <div className="space-y-1">
                  <div className="flex flex-wrap items-center gap-2">
                    <Badge tone="purple">
                      {summary.total_characters ?? rawNodes.length} Characters
                    </Badge>
                    <Badge tone="zinc">
                      {summary.total_relationships ?? relationships.length} Relationships
                    </Badge>
                    {activeAnalysis.model && (
                      <Badge tone="zinc">{activeAnalysis.model}</Badge>
                    )}
                  </div>
                  <h2 className="text-lg font-semibold text-zinc-100">
                    Interactive Relationship Network
                  </h2>
                </div>

                <div className="flex flex-wrap items-center gap-2">
                  <Button
                    size="sm"
                    variant="secondary"
                    onClick={() => setZoom((z) => Math.max(0.7, Number((z - 0.15).toFixed(2))))}
                  >
                    −
                  </Button>
                  <Button
                    size="sm"
                    variant="secondary"
                    onClick={() => setZoom((z) => Math.min(1.6, Number((z + 0.15).toFixed(2))))}
                  >
                    +
                  </Button>
                  <Button
                    size="sm"
                    variant="ghost"
                    onClick={() => {
                      setZoom(1)
                      setSelectedNodeKey('')
                      setSelectedEdgeId('')
                    }}
                  >
                    Reset View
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

              {/* Interactive SVG Graph */}
              <div className="rounded-2xl border border-zinc-800/80 bg-[#12101a] p-4 space-y-3">
                {/* Legend */}
                <div className="flex flex-wrap items-center gap-4 text-xs text-zinc-400 border-b border-zinc-800/80 pb-3">
                  <span className="font-semibold uppercase tracking-wider text-zinc-300">
                    Legend:
                  </span>
                  {Object.entries(STATUS_STYLE).map(([key, st]) => (
                    <span key={key} className="inline-flex items-center gap-1.5">
                      <span
                        className="inline-block w-5 h-0.5"
                        style={{
                          backgroundColor: st.stroke,
                          borderTop: st.dash ? `2px dashed ${st.stroke}` : undefined,
                        }}
                      />
                      {st.label}
                    </span>
                  ))}
                  <span className="ml-auto text-[11px] text-zinc-500">
                    Click a node or edge to inspect details
                  </span>
                </div>

                <div className="overflow-auto rounded-xl border border-zinc-800 bg-[#0d0b14] max-h-[540px]">
                  <svg
                    viewBox={`0 0 ${graphLayout.width} ${graphLayout.height}`}
                    style={{
                      width: `${Math.round(graphLayout.width * zoom)}px`,
                      height: `${Math.round(graphLayout.height * zoom)}px`,
                    }}
                    className="mx-auto block select-none"
                  >
                    <defs>
                      {Object.entries(STATUS_STYLE).map(([key, st]) => (
                        <marker
                          key={key}
                          id={`arrow-${key}`}
                          viewBox="0 0 10 10"
                          refX="24"
                          refY="5"
                          markerWidth="6"
                          markerHeight="6"
                          orient="auto-start-reverse"
                        >
                          <path d="M 0 1 L 10 5 L 0 9 z" fill={st.stroke} />
                        </marker>
                      ))}
                    </defs>

                    {/* Edges */}
                    {relationships.map((rel, idx) => {
                      const src = nodeByNameKey[normalizeNameKey(rel.character_a_name)]
                      const dst = nodeByNameKey[normalizeNameKey(rel.character_b_name)]
                      if (!src || !dst) return null

                      const style = STATUS_STYLE[rel.status] || STATUS_STYLE.neutral
                      const isSelected = selectedEdgeId === rel.id
                      const strokeWidth = Math.max(1.5, (rel.strength || 5) * 0.45)
                      const midX = (src.x + dst.x) / 2
                      const midY = (src.y + dst.y) / 2 + (idx % 2 === 0 ? -10 : 12)

                      return (
                        <g
                          key={rel.id}
                          onClick={() => {
                            setSelectedEdgeId(rel.id)
                            setSelectedNodeKey('')
                          }}
                          className="cursor-pointer"
                        >
                          <line
                            x1={src.x}
                            y1={src.y}
                            x2={dst.x}
                            y2={dst.y}
                            stroke={style.stroke}
                            strokeWidth={isSelected ? strokeWidth + 2.5 : strokeWidth}
                            strokeDasharray={style.dash}
                            strokeOpacity={isSelected ? 1 : 0.78}
                            markerEnd={rel.is_directional ? `url(#arrow-${rel.status})` : undefined}
                          />
                          <rect
                            x={midX - 52}
                            y={midY - 10}
                            width="104"
                            height="18"
                            rx="6"
                            fill="#12101a"
                            stroke={isSelected ? '#a855f7' : '#27272a'}
                            strokeWidth="1"
                          />
                          <text
                            x={midX}
                            y={midY + 3}
                            textAnchor="middle"
                            fill={isSelected ? '#e9d5ff' : '#d4d4d8'}
                            fontSize="9.5"
                            fontWeight="600"
                          >
                            {String(rel.relationship_type || '').slice(0, 16)}
                          </text>
                        </g>
                      )
                    })}

                    {/* Nodes */}
                    {graphLayout.nodes.map((node) => {
                      const key = normalizeNameKey(node.name)
                      const isSelected = selectedNodeKey === key
                      const isConnectedToSelectedEdge =
                        selectedEdge &&
                        (normalizeNameKey(selectedEdge.character_a_name) === key ||
                          normalizeNameKey(selectedEdge.character_b_name) === key)

                      return (
                        <g
                          key={node.node_id || key}
                          onClick={() => {
                            setSelectedNodeKey(key)
                            setSelectedEdgeId('')
                          }}
                          className="cursor-pointer"
                        >
                          <circle
                            cx={node.x}
                            cy={node.y}
                            r={isSelected ? 28 : 24}
                            fill={isSelected ? '#6d28d9' : '#181424'}
                            stroke={
                              isSelected || isConnectedToSelectedEdge
                                ? '#c084fc'
                                : node.is_known_character
                                  ? '#7c3aed'
                                  : '#52525b'
                            }
                            strokeWidth={isSelected ? 3 : 2}
                          />
                          <text
                            x={node.x}
                            y={node.y + 4}
                            textAnchor="middle"
                            fill="#f4f4f5"
                            fontSize="11"
                            fontWeight="700"
                          >
                            {String(node.name || '?').slice(0, 3).toUpperCase()}
                          </text>
                          <text
                            x={node.x}
                            y={node.y + 40}
                            textAnchor="middle"
                            fill="#e4e4e7"
                            fontSize="11"
                            fontWeight="600"
                          >
                            {node.name}
                          </text>
                        </g>
                      )
                    })}
                  </svg>
                </div>
              </div>

              {/* Inspector: Character Node or Relationship Edge */}
              {(selectedNode || selectedEdge) && (
                <div className="rounded-2xl border border-purple-500/40 bg-[#12101a] p-5 space-y-4">
                  {selectedNode && (
                    <>
                      <div className="flex flex-wrap items-center justify-between gap-2 border-b border-zinc-800 pb-3">
                        <div>
                          <span className="text-[11px] font-semibold uppercase tracking-wider text-purple-300">
                            Character Details
                          </span>
                          <h3 className="text-lg font-semibold text-zinc-100">
                            {selectedNode.name}
                          </h3>
                        </div>
                        <Badge tone={selectedNode.is_known_character ? 'purple' : 'zinc'}>
                          {selectedNode.role || 'Character'}
                        </Badge>
                      </div>

                      {selectedNode.description && (
                        <p className="text-sm text-zinc-300 leading-relaxed">
                          {selectedNode.description}
                        </p>
                      )}

                      <div className="space-y-2">
                        <span className="block text-xs font-semibold uppercase tracking-wider text-zinc-400">
                          Connected Relationships ({selectedNodeRelationships.length})
                        </span>
                        {selectedNodeRelationships.length === 0 ? (
                          <p className="text-xs text-zinc-500">
                            No evidence-backed relationships recorded for this character.
                          </p>
                        ) : (
                          <div className="grid grid-cols-1 gap-2.5 md:grid-cols-2">
                            {selectedNodeRelationships.map((rel) => {
                              const other =
                                normalizeNameKey(rel.character_a_name) ===
                                normalizeNameKey(selectedNode.name)
                                  ? rel.character_b_name
                                  : rel.character_a_name
                              return (
                                <button
                                  key={rel.id}
                                  type="button"
                                  onClick={() => {
                                    setSelectedEdgeId(rel.id)
                                    setSelectedNodeKey('')
                                  }}
                                  className="rounded-xl border border-zinc-800 bg-[#0d0b14] p-3 text-left hover:border-purple-500/50 cursor-pointer"
                                >
                                  <div className="flex items-center justify-between gap-2">
                                    <span className="text-sm font-medium text-zinc-100">
                                      {other}
                                    </span>
                                    <Badge tone={STATUS_STYLE[rel.status]?.tone || 'zinc'}>
                                      {rel.strength}/10
                                    </Badge>
                                  </div>
                                  <p className="mt-1 text-xs text-purple-300">
                                    {rel.relationship_type} ({rel.status})
                                  </p>
                                  <p className="mt-1 text-xs text-zinc-400 line-clamp-2">
                                    {rel.emotional_dynamics}
                                  </p>
                                </button>
                              )
                            })}
                          </div>
                        )}
                      </div>
                    </>
                  )}

                  {selectedEdge && (
                    <>
                      <div className="flex flex-wrap items-center justify-between gap-2 border-b border-zinc-800 pb-3">
                        <div>
                          <span className="text-[11px] font-semibold uppercase tracking-wider text-purple-300">
                            Relationship Details
                          </span>
                          <h3 className="text-lg font-semibold text-zinc-100">
                            {selectedEdge.character_a_name}{' '}
                            {selectedEdge.is_directional ? '→' : '↔'}{' '}
                            {selectedEdge.character_b_name}
                          </h3>
                        </div>
                        <div className="flex flex-wrap gap-1.5">
                          <Badge tone="purple">{selectedEdge.relationship_type}</Badge>
                          <Badge tone={STATUS_STYLE[selectedEdge.status]?.tone || 'zinc'}>
                            {selectedEdge.status}
                          </Badge>
                          <Badge tone="zinc">Strength {selectedEdge.strength}/10</Badge>
                          <Badge tone="zinc">Confidence: {selectedEdge.confidence}</Badge>
                        </div>
                      </div>

                      <p className="text-sm text-zinc-200 leading-relaxed">
                        {selectedEdge.description}
                      </p>

                      <div className="grid grid-cols-1 gap-3 md:grid-cols-2">
                        <div className="rounded-xl border border-zinc-800 bg-[#0d0b14] p-3.5 space-y-1">
                          <span className="text-[11px] font-semibold uppercase tracking-wider text-purple-300">
                            Supporting Screenplay Evidence
                          </span>
                          <p className="text-xs text-zinc-300 leading-relaxed">
                            {selectedEdge.evidence}
                          </p>
                        </div>
                        <div className="rounded-xl border border-zinc-800 bg-[#0d0b14] p-3.5 space-y-1">
                          <span className="text-[11px] font-semibold uppercase tracking-wider text-purple-300">
                            Relationship Development
                          </span>
                          <p className="text-xs text-zinc-300 leading-relaxed">
                            {selectedEdge.development}
                          </p>
                        </div>
                      </div>

                      {Array.isArray(selectedEdge.scene_references) &&
                        selectedEdge.scene_references.length > 0 && (
                          <div className="flex flex-wrap items-center gap-1.5">
                            <span className="text-xs uppercase tracking-wider text-zinc-500 mr-1">
                              Scenes:
                            </span>
                            {selectedEdge.scene_references.map((scRef, idx) => (
                              <Badge key={idx} tone="zinc">
                                {scRef}
                              </Badge>
                            ))}
                          </div>
                        )}
                    </>
                  )}
                </div>
              )}

              {/* Network Summary */}
              <div className="rounded-2xl border border-zinc-800/80 bg-[#12101a] p-5 space-y-4">
                <h3 className="text-sm font-semibold uppercase tracking-wider text-zinc-300">
                  Relationship Network Summary
                </h3>

                {analysisData.network_summary && (
                  <p className="text-sm text-zinc-300 leading-relaxed">
                    {analysisData.network_summary}
                  </p>
                )}

                <div className="grid grid-cols-2 gap-3 sm:grid-cols-4">
                  <div className="rounded-xl border border-zinc-800 bg-[#0d0b14] p-3">
                    <span className="text-[11px] uppercase text-zinc-500">Positive</span>
                    <p className="mt-1 text-xl font-semibold text-emerald-300">
                      {statusCounts.positive ?? 0}
                    </p>
                  </div>
                  <div className="rounded-xl border border-zinc-800 bg-[#0d0b14] p-3">
                    <span className="text-[11px] uppercase text-zinc-500">Negative</span>
                    <p className="mt-1 text-xl font-semibold text-rose-300">
                      {statusCounts.negative ?? 0}
                    </p>
                  </div>
                  <div className="rounded-xl border border-zinc-800 bg-[#0d0b14] p-3">
                    <span className="text-[11px] uppercase text-zinc-500">Complicated</span>
                    <p className="mt-1 text-xl font-semibold text-amber-300">
                      {statusCounts.complicated ?? 0}
                    </p>
                  </div>
                  <div className="rounded-xl border border-zinc-800 bg-[#0d0b14] p-3">
                    <span className="text-[11px] uppercase text-zinc-500">Changing</span>
                    <p className="mt-1 text-xl font-semibold text-purple-300">
                      {statusCounts.changing ?? 0}
                    </p>
                  </div>
                </div>

                {summary.type_distribution &&
                  Object.keys(summary.type_distribution).length > 0 && (
                    <div className="flex flex-wrap gap-2">
                      {Object.entries(summary.type_distribution).map(([type, cnt]) => (
                        <Badge key={type} tone="purple">
                          {type}: {cnt}
                        </Badge>
                      ))}
                    </div>
                  )}

                <div className="grid grid-cols-1 gap-3 md:grid-cols-2">
                  {[
                    ['Important Rivalries', summary.important_rivalries],
                    ['Important Alliances', summary.important_alliances],
                    ['Romantic & Family Connections', summary.romantic_and_family],
                    ['Changing Relationships', summary.changing_relationships],
                  ].map(([title, list]) => (
                    <div
                      key={title}
                      className="rounded-xl border border-zinc-800 bg-[#0d0b14] p-3.5 space-y-1.5"
                    >
                      <span className="text-[11px] font-semibold uppercase tracking-wider text-zinc-400">
                        {title}
                      </span>
                      {Array.isArray(list) && list.length > 0 ? (
                        <ul className="list-disc pl-4 space-y-1 text-xs text-zinc-300">
                          {list.map((item, i) => (
                            <li key={i}>{item}</li>
                          ))}
                        </ul>
                      ) : (
                        <p className="text-xs italic text-zinc-500">None identified</p>
                      )}
                    </div>
                  ))}
                </div>
              </div>
            </>
          )}
        </div>
      </div>
    </div>
  )
}
