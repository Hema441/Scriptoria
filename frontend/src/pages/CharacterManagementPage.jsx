import { useEffect, useState } from 'react'
import Button from '../components/Button'
import { Badge, FormField, Input, Select, Textarea } from '../components/FormElements'
import { PlusIcon, SparklesIcon, UsersIcon } from '../components/Icons'
import {
  addCharacterMemory,
  checkCharacterConsistency,
  createCharacter,
  deleteCharacter,
  deleteCharacterMemory,
  fetchCharacters,
  fetchStories,
  generateCharacters,
  updateCharacter,
} from '../services/api'

const EMPTY_FORM = {
  name: '',
  age: '',
  gender: '',
  role: 'Supporting',
  appearance: '',
  traitsText: '',
  backstory: '',
  motivation: '',
  goals: '',
  strengths: '',
  weaknesses: '',
  fears: '',
  relationships: '',
  arc: '',
}

const MEMORY_CATEGORIES = [
  'Personality',
  'Appearance',
  'Relationships',
  'Goals',
  'Story Events',
  'Character Development',
]

export default function CharacterManagementPage({
  activeProject,
  onNavigate,
  onProjectsUpdated,
}) {
  const [characters, setCharacters] = useState([])
  const [stories, setStories] = useState([])
  const [selectedStoryId, setSelectedStoryId] = useState('')
  const [roleFilter, setRoleFilter] = useState('All')
  const [selectedId, setSelectedId] = useState(null)
  const [inspectorTab, setInspectorTab] = useState('profile')

  const [showForm, setShowForm] = useState(false)
  const [editingId, setEditingId] = useState(null)
  const [form, setForm] = useState(EMPTY_FORM)
  const [nameError, setNameError] = useState('')

  const [memoryCategory, setMemoryCategory] = useState('Story Events')
  const [memoryFact, setMemoryFact] = useState('')

  const [newDetails, setNewDetails] = useState('')
  const [consistencyResult, setConsistencyResult] = useState(null)
  const [consistencyModel, setConsistencyModel] = useState('')

  const [isLoading, setIsLoading] = useState(false)
  const [isSaving, setIsSaving] = useState(false)
  const [isGenerating, setIsGenerating] = useState(false)
  const [isChecking, setIsChecking] = useState(false)
  const [error, setError] = useState('')
  const [successMessage, setSuccessMessage] = useState('')

  const filtered =
    roleFilter === 'All' ? characters : characters.filter((c) => c.role === roleFilter)
  const selected =
    characters.find((c) => c.id === selectedId) || filtered[0] || characters[0] || null

  useEffect(() => {
    let cancelled = false
    if (!activeProject?.id) {
      setCharacters([])
      setStories([])
      setSelectedStoryId('')
      setSelectedId(null)
      return
    }

    setIsLoading(true)
    setError('')
    setSuccessMessage('')
    setConsistencyResult(null)

    Promise.all([
      fetchCharacters(activeProject.id),
      fetchStories(activeProject.id),
    ])
      .then(([loadedChars, loadedStories]) => {
        if (cancelled) return
        setCharacters(loadedChars)
        setSelectedId((prev) =>
          prev && loadedChars.some((c) => c.id === prev)
            ? prev
            : loadedChars[0]?.id ?? null,
        )
        setStories(loadedStories)
        setSelectedStoryId(loadedStories[0]?.id ? String(loadedStories[0].id) : '')
      })
      .catch((err) => {
        if (!cancelled) setError(err.message || 'Failed to load characters.')
      })
      .finally(() => {
        if (!cancelled) setIsLoading(false)
      })

    return () => {
      cancelled = true
    }
  }, [activeProject?.id])

  function openCreateForm() {
    setEditingId(null)
    setForm(EMPTY_FORM)
    setNameError('')
    setShowForm(true)
  }

  function openEditForm(char) {
    setEditingId(char.id)
    setForm({
      name: char.name || '',
      age: char.age || '',
      gender: char.gender || '',
      role: char.role || 'Supporting',
      appearance: char.appearance || '',
      traitsText: (char.traits || []).join(', '),
      backstory: char.backstory || '',
      motivation: char.motivation || '',
      goals: char.goals || '',
      strengths: char.strengths || '',
      weaknesses: char.weaknesses || '',
      fears: char.fears || '',
      relationships: char.relationships || '',
      arc: char.arc || '',
    })
    setNameError('')
    setShowForm(true)
  }

  async function handleSubmitForm(e) {
    e.preventDefault()
    if (!activeProject?.id) {
      setError('Please select or create a project first.')
      return
    }
    if (!form.name.trim()) {
      setNameError('Character name is required.')
      return
    }

    setIsSaving(true)
    setError('')
    setSuccessMessage('')

    const payload = {
      projectId: activeProject.id,
      name: form.name.trim(),
      age: form.age.trim(),
      gender: form.gender.trim(),
      role: form.role,
      appearance: form.appearance.trim(),
      traits: form.traitsText,
      backstory: form.backstory.trim(),
      motivation: form.motivation.trim(),
      goals: form.goals.trim(),
      strengths: form.strengths.trim(),
      weaknesses: form.weaknesses.trim(),
      fears: form.fears.trim(),
      relationships: form.relationships.trim(),
      arc: form.arc.trim(),
    }

    try {
      if (editingId) {
        const res = await updateCharacter(editingId, payload)
        const updated = res.character
        setCharacters((prev) => prev.map((c) => (c.id === updated.id ? updated : c)))
        setSelectedId(updated.id)
        setSuccessMessage(`Updated character "${updated.name}" in SQLite.`)
      } else {
        const res = await createCharacter(payload)
        const created = res.character
        setCharacters((prev) => [created, ...prev])
        setSelectedId(created.id)
        setSuccessMessage(`Created character "${created.name}" and saved to SQLite.`)
        if (onProjectsUpdated) onProjectsUpdated()
      }
      setShowForm(false)
      setEditingId(null)
      setForm(EMPTY_FORM)
    } catch (err) {
      if (err.fieldErrors?.name) setNameError(err.fieldErrors.name)
      setError(err.message || 'Failed to save character.')
    } finally {
      setIsSaving(false)
    }
  }

  async function handleDeleteCharacter(char) {
    setError('')
    setSuccessMessage('')
    try {
      await deleteCharacter(char.id)
      setCharacters((prev) => {
        const next = prev.filter((c) => c.id !== char.id)
        if (selectedId === char.id) {
          setSelectedId(next[0]?.id ?? null)
        }
        return next
      })
      setSuccessMessage(`Deleted character "${char.name}".`)
      if (onProjectsUpdated) onProjectsUpdated()
    } catch (err) {
      setError(err.message || 'Failed to delete character.')
    }
  }

  async function handleGenerateCharacters() {
    if (!activeProject?.id || !selectedStoryId) {
      setError('Generate a story first in Story Generator before generating characters.')
      return
    }

    setIsGenerating(true)
    setError('')
    setSuccessMessage('')
    try {
      const res = await generateCharacters({
        projectId: activeProject.id,
        storyId: Number(selectedStoryId),
      })
      const created = res.characters || []
      setCharacters((prev) => [...created, ...prev])
      if (created[0]) setSelectedId(created[0].id)
      setSuccessMessage(
        `Generated and saved ${created.length} character profiles via Groq AI (${res.model}).`,
      )
      if (onProjectsUpdated) onProjectsUpdated()
    } catch (err) {
      setError(err.message || 'Failed to generate characters with Groq AI.')
    } finally {
      setIsGenerating(false)
    }
  }

  async function handleAddMemory(e) {
    e.preventDefault()
    if (!selected || !memoryFact.trim()) return
    setError('')
    try {
      const res = await addCharacterMemory(selected.id, {
        category: memoryCategory,
        fact: memoryFact.trim(),
      })
      const added = res.memory
      setCharacters((prev) =>
        prev.map((c) =>
          c.id === selected.id
            ? { ...c, memories: [added, ...(c.memories || [])] }
            : c,
        ),
      )
      setMemoryFact('')
    } catch (err) {
      setError(err.message || 'Failed to save memory fact.')
    }
  }

  async function handleDeleteMemory(memoryId) {
    if (!selected) return
    setError('')
    try {
      await deleteCharacterMemory(memoryId)
      setCharacters((prev) =>
        prev.map((c) =>
          c.id === selected.id
            ? {
                ...c,
                memories: (c.memories || []).filter((m) => m.id !== memoryId),
              }
            : c,
        ),
      )
    } catch (err) {
      setError(err.message || 'Failed to delete memory fact.')
    }
  }

  async function handleCheckConsistency(e) {
    e.preventDefault()
    if (!selected || !newDetails.trim()) {
      setError('Enter new character details or a scene excerpt to check consistency.')
      return
    }
    setIsChecking(true)
    setError('')
    setConsistencyResult(null)
    try {
      const res = await checkCharacterConsistency(selected.id, newDetails.trim())
      setConsistencyResult(res.result)
      setConsistencyModel(res.model || '')
    } catch (err) {
      setError(err.message || 'Consistency check failed.')
    } finally {
      setIsChecking(false)
    }
  }

  return (
    <div className="space-y-6">
      {/* Header */}
      <div className="flex flex-col sm:flex-row sm:items-end justify-between gap-4">
        <div>
          <p className="text-xs font-semibold uppercase tracking-[0.2em] text-purple-400">
            Cast, Memory &amp; Continuity
          </p>
          <h1 className="font-display text-2xl sm:text-3xl font-bold text-white mt-1">
            Character Management
          </h1>
          <p className="text-sm text-zinc-400 mt-1">
            Profiles, character memory, and consistency tracking for{' '}
            <span className="text-purple-300 font-medium">
              {activeProject?.title || 'No Project Selected'}
            </span>
            .
          </p>
        </div>

        <Button onClick={showForm ? () => setShowForm(false) : openCreateForm}>
          <PlusIcon className="w-4 h-4" />
          {showForm ? 'Close Form' : 'Add Character'}
        </Button>
      </div>

      {/* Groq AI Character Generation Bar */}
      <div className="rounded-2xl border border-purple-500/25 bg-[#0d0b14] p-4 sm:p-5 flex flex-col lg:flex-row lg:items-end justify-between gap-4">
        <div className="flex-1">
          <label className="block text-[11px] font-semibold uppercase tracking-wider text-zinc-400 mb-1.5">
            Generate Characters from Saved Story (Groq AI)
          </label>
          <Select
            value={selectedStoryId}
            onChange={(e) => setSelectedStoryId(e.target.value)}
            disabled={stories.length === 0 || isGenerating}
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

        <div className="flex flex-wrap items-center gap-2.5 shrink-0">
          {stories.length === 0 && onNavigate && (
            <Button variant="secondary" onClick={() => onNavigate('story')}>
              Go to Story Generator
            </Button>
          )}
          <Button
            onClick={handleGenerateCharacters}
            disabled={isGenerating || !activeProject?.id || stories.length === 0}
          >
            <SparklesIcon className="w-4 h-4" />
            {isGenerating ? 'Generating Characters...' : 'Generate Characters'}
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

      {/* Create / Edit Character Form */}
      {showForm && (
        <form
          noValidate
          onSubmit={handleSubmitForm}
          className="rounded-2xl border border-purple-500/30 bg-[#0f0c19] p-6 space-y-4"
        >
          <h2 className="font-display text-lg font-semibold text-white">
            {editingId ? 'Edit Character Profile' : 'New Character Profile'}
          </h2>

          <div className="grid grid-cols-1 sm:grid-cols-4 gap-4">
            <FormField label="Full Name *" className="sm:col-span-2">
              <Input
                required
                placeholder="e.g., Dr. Elena Vance"
                value={form.name}
                onChange={(e) => {
                  setForm((p) => ({ ...p, name: e.target.value }))
                  if (nameError) setNameError('')
                }}
                className={nameError ? 'border-rose-500/70' : ''}
              />
              {nameError && (
                <span className="block text-xs text-rose-400 mt-1">{nameError}</span>
              )}
            </FormField>

            <FormField label="Role">
              <Select
                value={form.role}
                onChange={(e) => setForm((p) => ({ ...p, role: e.target.value }))}
              >
                <option>Protagonist</option>
                <option>Deuteragonist</option>
                <option>Antagonist</option>
                <option>Supporting</option>
              </Select>
            </FormField>

            <FormField label="Age">
              <Input
                placeholder="e.g., 38"
                value={form.age}
                onChange={(e) => setForm((p) => ({ ...p, age: e.target.value }))}
              />
            </FormField>
          </div>

          <div className="grid grid-cols-1 sm:grid-cols-3 gap-4">
            <FormField label="Gender (Optional)">
              <Input
                placeholder="e.g., Female"
                value={form.gender}
                onChange={(e) => setForm((p) => ({ ...p, gender: e.target.value }))}
              />
            </FormField>

            <FormField label="Personality Traits (comma-separated)" className="sm:col-span-2">
              <Input
                placeholder="e.g., Analytical, Relentless, Guarded"
                value={form.traitsText}
                onChange={(e) => setForm((p) => ({ ...p, traitsText: e.target.value }))}
              />
            </FormField>
          </div>

          <FormField label="Physical Appearance">
            <Input
              placeholder="e.g., Sharp grey eyes, weathered diving parka, silver scar on left wrist"
              value={form.appearance}
              onChange={(e) => setForm((p) => ({ ...p, appearance: e.target.value }))}
            />
          </FormField>

          <FormField label="Background & Backstory">
            <Textarea
              rows={2}
              value={form.backstory}
              onChange={(e) => setForm((p) => ({ ...p, backstory: e.target.value }))}
            />
          </FormField>

          <div className="grid grid-cols-1 sm:grid-cols-2 gap-4">
            <FormField label="Motivations">
              <Input
                value={form.motivation}
                onChange={(e) => setForm((p) => ({ ...p, motivation: e.target.value }))}
              />
            </FormField>
            <FormField label="Goals">
              <Input
                value={form.goals}
                onChange={(e) => setForm((p) => ({ ...p, goals: e.target.value }))}
              />
            </FormField>
          </div>

          <div className="grid grid-cols-1 sm:grid-cols-3 gap-4">
            <FormField label="Strengths">
              <Input
                value={form.strengths}
                onChange={(e) => setForm((p) => ({ ...p, strengths: e.target.value }))}
              />
            </FormField>
            <FormField label="Weaknesses">
              <Input
                value={form.weaknesses}
                onChange={(e) => setForm((p) => ({ ...p, weaknesses: e.target.value }))}
              />
            </FormField>
            <FormField label="Fears">
              <Input
                value={form.fears}
                onChange={(e) => setForm((p) => ({ ...p, fears: e.target.value }))}
              />
            </FormField>
          </div>

          <FormField label="Relationships with Other Characters">
            <Textarea
              rows={2}
              value={form.relationships}
              onChange={(e) => setForm((p) => ({ ...p, relationships: e.target.value }))}
            />
          </FormField>

          <FormField label="Character Arc & Development">
            <Textarea
              rows={2}
              value={form.arc}
              onChange={(e) => setForm((p) => ({ ...p, arc: e.target.value }))}
            />
          </FormField>

          <div className="flex justify-end gap-3 pt-2">
            <Button variant="ghost" onClick={() => setShowForm(false)} disabled={isSaving}>
              Cancel
            </Button>
            <Button type="submit" disabled={isSaving}>
              {isSaving ? 'Saving...' : editingId ? 'Update Character' : 'Save Character'}
            </Button>
          </div>
        </form>
      )}

      {/* Role Filter */}
      <div className="flex flex-wrap gap-2">
        {['All', 'Protagonist', 'Deuteragonist', 'Antagonist', 'Supporting'].map((role) => (
          <button
            key={role}
            type="button"
            onClick={() => setRoleFilter(role)}
            className={`px-3.5 py-1.5 rounded-full text-xs font-medium border transition-colors cursor-pointer ${
              roleFilter === role
                ? 'bg-purple-600/25 border-purple-500/50 text-purple-200'
                : 'bg-[#0d0b14] border-zinc-800 text-zinc-400 hover:text-zinc-200'
            }`}
          >
            {role}
          </button>
        ))}
      </div>

      {/* Main Content */}
      {isLoading ? (
        <div className="rounded-2xl border border-zinc-800/90 bg-[#0d0b14] p-10 text-center text-sm text-zinc-400">
          Loading characters from SQLite database...
        </div>
      ) : characters.length === 0 ? (
        <div className="rounded-2xl border border-dashed border-zinc-800 bg-[#0d0b14]/70 p-12 text-center space-y-3">
          <div className="w-11 h-11 mx-auto rounded-xl bg-purple-500/10 border border-purple-500/25 flex items-center justify-center text-purple-300">
            <UsersIcon className="w-5 h-5" />
          </div>
          <h2 className="font-display text-lg font-semibold text-white">
            No Characters Created Yet
          </h2>
          <p className="text-sm text-zinc-400 max-w-md mx-auto">
            Click <span className="text-purple-300 font-medium">Generate Characters</span> to
            extract cast profiles from your saved story with Groq AI, or click{' '}
            <span className="text-purple-300 font-medium">Add Character</span> to create one
            manually.
          </p>
        </div>
      ) : (
        <div className="grid grid-cols-1 lg:grid-cols-12 gap-6">
          {/* Character Roster */}
          <div className="lg:col-span-5 space-y-3">
            {filtered.map((char) => {
              const isSelected = selected?.id === char.id
              return (
                <div
                  key={char.id}
                  onClick={() => {
                    setSelectedId(char.id)
                    setConsistencyResult(null)
                  }}
                  className={`rounded-2xl border p-4 transition-all cursor-pointer ${
                    isSelected
                      ? 'border-purple-500/60 bg-purple-950/25'
                      : 'border-zinc-800/80 bg-[#0d0b14] hover:border-zinc-700'
                  }`}
                >
                  <div className="flex items-start justify-between gap-2">
                    <div>
                      <h3 className="font-display text-base font-semibold text-white">
                        {char.name}
                      </h3>
                      <p className="text-xs text-zinc-400 mt-0.5">
                        {char.age ? `Age ${char.age}` : 'Age N/A'}
                        {char.gender ? ` · ${char.gender}` : ''}
                      </p>
                    </div>
                    <Badge tone="purple">{char.role}</Badge>
                  </div>
                  <div className="mt-3 flex items-center justify-between text-xs text-zinc-500">
                    <span className="truncate pr-2">
                      {(char.traits || []).join(' · ') || 'No traits listed'}
                    </span>
                    <span className="shrink-0">
                      {(char.memories || []).length} memories
                    </span>
                  </div>
                </div>
              )
            })}
          </div>

          {/* Character Inspector */}
          {selected && (
            <div className="lg:col-span-7 rounded-2xl border border-zinc-800/90 bg-[#0d0b14] p-6 sm:p-8 space-y-6 h-fit">
              <div className="flex flex-wrap items-start justify-between gap-4 border-b border-zinc-800 pb-5">
                <div>
                  <div className="flex items-center gap-2 mb-2">
                    <Badge tone="purple">{selected.role}</Badge>
                    {selected.source === 'groq-ai' && (
                      <Badge tone="emerald">Groq AI</Badge>
                    )}
                  </div>
                  <h2 className="font-display text-2xl font-bold text-white">
                    {selected.name}
                  </h2>
                  <p className="text-sm text-zinc-400 mt-1">
                    {selected.age ? `Age ${selected.age}` : 'Age N/A'}
                    {selected.gender ? ` · ${selected.gender}` : ''}
                  </p>
                </div>

                <div className="flex items-center gap-2">
                  <Button
                    size="sm"
                    variant="secondary"
                    onClick={() => openEditForm(selected)}
                  >
                    Edit
                  </Button>
                  <Button
                    size="sm"
                    variant="danger"
                    onClick={() => handleDeleteCharacter(selected)}
                  >
                    Delete
                  </Button>
                </div>
              </div>

              {/* Inspector Tabs */}
              <div className="flex flex-wrap gap-2 border-b border-zinc-800/80 pb-3">
                {[
                  ['profile', 'Full Profile'],
                  ['memory', `Memory (${(selected.memories || []).length})`],
                  ['consistency', 'Consistency Check'],
                ].map(([tabId, label]) => (
                  <button
                    key={tabId}
                    type="button"
                    onClick={() => setInspectorTab(tabId)}
                    className={`px-3.5 py-1.5 rounded-lg text-xs font-medium transition-colors cursor-pointer ${
                      inspectorTab === tabId
                        ? 'bg-purple-600/25 text-purple-200 border border-purple-500/40'
                        : 'text-zinc-400 hover:text-zinc-200 hover:bg-zinc-900'
                    }`}
                  >
                    {label}
                  </button>
                ))}
              </div>

              {inspectorTab === 'profile' && (
                <div className="space-y-4 text-sm">
                  <div>
                    <h3 className="text-xs font-semibold uppercase tracking-wider text-zinc-400 mb-2">
                      Personality Traits
                    </h3>
                    <div className="flex flex-wrap gap-2">
                      {(selected.traits || []).length > 0 ? (
                        selected.traits.map((trait) => (
                          <Badge key={trait} tone="zinc">
                            {trait}
                          </Badge>
                        ))
                      ) : (
                        <span className="text-xs text-zinc-500">None specified</span>
                      )}
                    </div>
                  </div>

                  {[
                    ['Physical Appearance', selected.appearance],
                    ['Background & Backstory', selected.backstory],
                    ['Motivations', selected.motivation],
                    ['Goals', selected.goals],
                    ['Strengths', selected.strengths],
                    ['Weaknesses', selected.weaknesses],
                    ['Fears', selected.fears],
                    ['Relationships', selected.relationships],
                    ['Character Arc & Development', selected.arc],
                  ].map(([label, val]) => (
                    <div key={label}>
                      <h3 className="text-xs font-semibold uppercase tracking-wider text-zinc-400">
                        {label}
                      </h3>
                      <p className="text-zinc-200 leading-relaxed mt-1">
                        {val || <span className="text-zinc-500 italic">Not specified</span>}
                      </p>
                    </div>
                  ))}
                </div>
              )}

              {inspectorTab === 'memory' && (
                <div className="space-y-5">
                  <form onSubmit={handleAddMemory} className="space-y-3">
                    <div className="grid grid-cols-1 sm:grid-cols-3 gap-3">
                      <Select
                        value={memoryCategory}
                        onChange={(e) => setMemoryCategory(e.target.value)}
                      >
                        {MEMORY_CATEGORIES.map((cat) => (
                          <option key={cat}>{cat}</option>
                        ))}
                      </Select>
                      <div className="sm:col-span-2 flex gap-2">
                        <Input
                          placeholder="Add an established fact (e.g., Has emerald green eyes)..."
                          value={memoryFact}
                          onChange={(e) => setMemoryFact(e.target.value)}
                        />
                        <Button type="submit" size="sm" className="shrink-0">
                          Add
                        </Button>
                      </div>
                    </div>
                  </form>

                  <div className="space-y-2.5">
                    {(selected.memories || []).length === 0 ? (
                      <p className="text-xs text-zinc-500">
                        No memory facts recorded for this character yet.
                      </p>
                    ) : (
                      selected.memories.map((mem) => (
                        <div
                          key={mem.id}
                          className="rounded-xl border border-zinc-800/80 bg-[#120f1c]/70 px-4 py-3 flex items-start justify-between gap-3"
                        >
                          <div>
                            <Badge tone="purple" className="mb-1">
                              {mem.category}
                            </Badge>
                            <p className="text-sm text-zinc-200">{mem.fact}</p>
                          </div>
                          <button
                            type="button"
                            onClick={() => handleDeleteMemory(mem.id)}
                            className="text-xs text-zinc-500 hover:text-rose-400 cursor-pointer shrink-0"
                          >
                            Remove
                          </button>
                        </div>
                      ))
                    )}
                  </div>
                </div>
              )}

              {inspectorTab === 'consistency' && (
                <div className="space-y-5">
                  <form onSubmit={handleCheckConsistency} className="space-y-3">
                    <FormField
                      label="New Character Details or Scene Excerpt"
                      hint="Groq AI will compare this against the saved character profile and memory facts."
                    >
                      <Textarea
                        rows={4}
                        placeholder="e.g., Elena looks in the mirror with her bright blue eyes and laughs carelessly with Director Thorne, her lifelong mentor..."
                        value={newDetails}
                        onChange={(e) => setNewDetails(e.target.value)}
                      />
                    </FormField>
                    <Button type="submit" disabled={isChecking}>
                      <SparklesIcon className="w-4 h-4" />
                      {isChecking ? 'Checking Consistency...' : 'Check Consistency'}
                    </Button>
                  </form>

                  {consistencyResult && (
                    <div className="space-y-4 pt-2 border-t border-zinc-800">
                      <div className="flex flex-wrap items-center justify-between gap-2">
                        <Badge
                          tone={
                            consistencyResult.status === 'contradiction'
                              ? 'amber'
                              : consistencyResult.status === 'development'
                                ? 'purple'
                                : 'emerald'
                          }
                        >
                          {consistencyResult.status === 'contradiction'
                            ? 'Contradictions Flagged'
                            : consistencyResult.status === 'development'
                              ? 'Character Development'
                              : 'Consistent'}
                        </Badge>
                        {consistencyModel && (
                          <span className="text-xs text-zinc-500">
                            Checked via {consistencyModel}
                          </span>
                        )}
                      </div>

                      <p className="text-sm text-zinc-200 leading-relaxed">
                        {consistencyResult.summary}
                      </p>

                      {(consistencyResult.contradictions || []).length > 0 && (
                        <div className="space-y-2">
                          <h4 className="text-xs font-semibold uppercase tracking-wider text-rose-400">
                            Actual Contradictions
                          </h4>
                          {consistencyResult.contradictions.map((item, idx) => (
                            <div
                              key={idx}
                              className="rounded-xl border border-rose-500/35 bg-rose-950/25 p-3.5 text-xs space-y-1"
                            >
                              <div className="font-semibold text-rose-200">
                                {item.aspect}
                              </div>
                              <div className="text-zinc-300">
                                <span className="text-zinc-400">Established:</span>{' '}
                                {item.establishedFact}
                              </div>
                              <div className="text-zinc-300">
                                <span className="text-zinc-400">New Detail:</span>{' '}
                                {item.newDetail}
                              </div>
                              <div className="text-rose-200/90 pt-1">
                                {item.explanation}
                              </div>
                            </div>
                          ))}
                        </div>
                      )}

                      {(consistencyResult.possibleDevelopments || []).length > 0 && (
                        <div className="space-y-2">
                          <h4 className="text-xs font-semibold uppercase tracking-wider text-purple-400">
                            Possible Character Development
                          </h4>
                          {consistencyResult.possibleDevelopments.map((item, idx) => (
                            <div
                              key={idx}
                              className="rounded-xl border border-purple-500/30 bg-purple-950/20 p-3.5 text-xs space-y-1"
                            >
                              <div className="font-semibold text-purple-200">
                                {item.aspect}
                              </div>
                              <div className="text-zinc-300">{item.observation}</div>
                              <div className="text-zinc-400">{item.rationale}</div>
                            </div>
                          ))}
                        </div>
                      )}
                    </div>
                  )}
                </div>
              )}
            </div>
          )}
        </div>
      )}
    </div>
  )
}
