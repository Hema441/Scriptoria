import { useState } from 'react'
import Button from '../components/Button'
import { FormField, Input, Select, Textarea } from '../components/FormElements'
import { PlusIcon } from '../components/Icons'
import LanguageSelect from '../components/LanguageSelect'
import ToneMoodMultiSelect from '../components/ToneMoodMultiSelect'
import VoiceInputButton from '../components/VoiceInputButton'

export const PRIMARY_GENRES = [
  'Action',
  'Adventure',
  'Comedy',
  'Drama',
  'Horror',
  'Romance',
  'Thriller',
  'Mystery',
  'Fantasy',
  'Science Fiction',
]

export const PROJECT_FORMATS = [
  'Feature Film',
  'Short Film',
  'Drama Movie',
  'Web Series / Pilot',
  'Documentary',
  'Animation',
]

export default function CreateProjectPage({ onCreateProject, onCancel }) {
  const [form, setForm] = useState({
    title: '',
    genre: 'Drama',
    format: 'Feature Film',
    tone: '',
    language: 'English',
    logline: '',
    visualStyle: 'Anamorphic widescreen, low-key neon and shadow contrast',
  })
  const [selectedTones, setSelectedTones] = useState([])
  const [fieldErrors, setFieldErrors] = useState({})
  const [submitError, setSubmitError] = useState('')
  const [isSubmitting, setIsSubmitting] = useState(false)

  function handleChange(field, value) {
    setForm((prev) => ({ ...prev, [field]: value }))
    if (fieldErrors[field]) {
      setFieldErrors((prev) => ({ ...prev, [field]: '' }))
    }
    if (submitError) setSubmitError('')
  }

  function handleTonesChange(nextTones) {
    const unique = [...new Set(nextTones.map((t) => String(t).trim()).filter(Boolean))]
    setSelectedTones(unique)
    setForm((prev) => ({ ...prev, tone: unique.join(', ') }))
    if (submitError) setSubmitError('')
  }

  function validateForm() {
    const errors = {}
    if (!form.title.trim()) {
      errors.title = 'Project title is required.'
    } else if (form.title.trim().length > 150) {
      errors.title = 'Project title must be 150 characters or fewer.'
    }
    if (!form.genre.trim()) {
      errors.genre = 'Primary genre is required.'
    }
    if (!form.format.trim()) {
      errors.format = 'Project format is required.'
    }
    if (!form.logline.trim()) {
      errors.logline = 'Logline is required.'
    }
    return errors
  }

  async function handleSubmit(e) {
    e.preventDefault()
    const errors = validateForm()
    if (Object.keys(errors).length > 0) {
      setFieldErrors(errors)
      setSubmitError('Please fill in all required fields before saving.')
      return
    }

    setIsSubmitting(true)
    setSubmitError('')
    try {
      await onCreateProject({
        title: form.title.trim(),
        genre: form.genre.trim(),
        format: form.format.trim(),
        tone: form.tone.trim(),
        language: form.language || 'English',
        logline: form.logline.trim(),
        visualStyle: form.visualStyle.trim(),
      })
    } catch (err) {
      if (err.fieldErrors && Object.keys(err.fieldErrors).length > 0) {
        setFieldErrors(err.fieldErrors)
      }
      setSubmitError(err.message || 'Could not save project. Ensure the Flask backend is running.')
    } finally {
      setIsSubmitting(false)
    }
  }

  return (
    <div className="max-w-3xl mx-auto space-y-6">
      <div>
        <p className="text-xs font-semibold uppercase tracking-[0.2em] text-purple-400">
          New Slate
        </p>
        <h1 className="font-display text-2xl sm:text-3xl font-bold text-white mt-1">
          Create New Project
        </h1>
        <p className="text-sm text-zinc-400 mt-1">
          Define your film’s core premise, format, and visual direction to initialize the
          workspace.
        </p>
      </div>

      <form
        noValidate
        onSubmit={handleSubmit}
        className="rounded-2xl border border-zinc-800/90 bg-[#0d0b14] p-6 sm:p-8 space-y-5 shadow-xl"
      >
        {submitError && (
          <div
            role="alert"
            className="rounded-xl border border-rose-500/40 bg-rose-950/40 px-4 py-3 text-sm text-rose-200"
          >
            {submitError}
          </div>
        )}

        <FormField label="Project Title *" hint="Working title for your screenplay and production.">
          <Input
            required
            placeholder="e.g., Velvet Horizon"
            value={form.title}
            onChange={(e) => handleChange('title', e.target.value)}
            className={fieldErrors.title ? 'border-rose-500/70' : ''}
          />
          {fieldErrors.title && (
            <span className="block text-xs text-rose-400 mt-1">{fieldErrors.title}</span>
          )}
        </FormField>

        <div className="grid grid-cols-1 sm:grid-cols-2 gap-5">
          <FormField label="Primary Genre *">
            <Select
              value={form.genre}
              onChange={(e) => handleChange('genre', e.target.value)}
              className={fieldErrors.genre ? 'border-rose-500/70' : ''}
            >
              {PRIMARY_GENRES.map((genreOption) => (
                <option key={genreOption} value={genreOption}>
                  {genreOption}
                </option>
              ))}
            </Select>
            {fieldErrors.genre && (
              <span className="block text-xs text-rose-400 mt-1">{fieldErrors.genre}</span>
            )}
          </FormField>

          <FormField label="Project Format *">
            <Select
              value={form.format}
              onChange={(e) => handleChange('format', e.target.value)}
              className={fieldErrors.format ? 'border-rose-500/70' : ''}
            >
              {PROJECT_FORMATS.map((formatOption) => (
                <option key={formatOption} value={formatOption}>
                  {formatOption}
                </option>
              ))}
            </Select>
            {fieldErrors.format && (
              <span className="block text-xs text-rose-400 mt-1">{fieldErrors.format}</span>
            )}
          </FormField>
        </div>

        <FormField
          label="Language *"
          hint="Controls the language for AI story and screenplay generation."
        >
          <LanguageSelect
            value={form.language}
            onChange={(nextLang) => handleChange('language', nextLang)}
            disabled={isSubmitting}
          />
        </FormField>

        <FormField
          label="TONE & MOOD"
          hint="Select one or more moods to guide story generation."
        >
          <ToneMoodMultiSelect
            selected={selectedTones}
            onChange={handleTonesChange}
            placeholder="Choose tone and mood..."
            disabled={isSubmitting}
          />
        </FormField>

        <FormField
          label="Logline *"
          hint="One or two sentences capturing protagonist, inciting incident, and stakes."
        >
          <Textarea
            required
            rows={3}
            placeholder="When a..."
            value={form.logline}
            onChange={(e) => handleChange('logline', e.target.value)}
            className={fieldErrors.logline ? 'border-rose-500/70' : ''}
          />
          <VoiceInputButton
            value={form.logline}
            onChange={(nextValue) => handleChange('logline', nextValue)}
            disabled={isSubmitting}
            className="mt-2"
          />
          {fieldErrors.logline && (
            <span className="block text-xs text-rose-400 mt-1">{fieldErrors.logline}</span>
          )}
        </FormField>

        <FormField label="Visual & Cinematography Notes">
          <Textarea
            rows={2}
            value={form.visualStyle}
            onChange={(e) => handleChange('visualStyle', e.target.value)}
          />
        </FormField>

        <div className="pt-3 flex items-center justify-end gap-3 border-t border-zinc-800/80">
          <Button variant="ghost" onClick={onCancel} disabled={isSubmitting}>
            Cancel
          </Button>
          <Button type="submit" disabled={isSubmitting}>
            <PlusIcon className="w-4 h-4" />
            {isSubmitting ? 'Saving Project...' : 'Initialize Project'}
          </Button>
        </div>
      </form>
    </div>
  )
}
