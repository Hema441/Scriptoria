import { useEffect, useMemo, useRef, useState } from 'react'
import Button from './Button'
import { Badge, Select } from './FormElements'
import { DownloadIcon, PauseIcon, PlayIcon, SpeakerIcon, StopIcon } from './Icons'
import { synthesizeStoryChunk } from '../services/api'

const SPEED_OPTIONS = [
  { value: '0.75', label: '0.75x' },
  { value: '1', label: '1.0x' },
  { value: '1.25', label: '1.25x' },
  { value: '1.5', label: '1.5x' },
]

const SARVAM_SUPPORTED_SET = new Set([
  'English',
  'Telugu',
  'Hindi',
  'Tamil',
  'Kannada',
  'Malayalam',
  'Bengali',
  'Marathi',
])

const VOICE_STYLE_OPTIONS = [
  { id: 'kavitha_te_narration', gender: 'female', label: 'Female — Narration (Recommended)' },
  { id: 'tarun_te_narration', gender: 'male', label: 'Male — Narration' },
  { id: 'kavitha_te_conversation', gender: 'female', label: 'Female — Character Dialogue' },
  { id: 'pooja_te_conversation', gender: 'female', label: 'Female — Expressive Dialogue' },
]

const STATUS_TONES = {
  Ready: 'zinc',
  Generating: 'purple',
  Playing: 'purple',
  Paused: 'amber',
  Completed: 'emerald',
  Error: 'zinc',
}

export function buildStorySpeechText(story) {
  if (!story || typeof story !== 'object') return ''

  const parts = []
  if (story.title?.trim()) parts.push(story.title.trim())
  if (story.premise?.trim()) parts.push(story.premise.trim())
  if (story.synopsis?.trim()) parts.push(story.synopsis.trim())

  const acts = story.acts || {}
  const actParts = [acts.beginning, acts.middle, acts.ending]
    .map((v) => String(v || '').trim())
    .filter(Boolean)
  if (actParts.length > 0) parts.push(actParts.join(' '))

  if (story.centralConflict?.trim()) parts.push(story.centralConflict.trim())

  if (Array.isArray(story.themes) && story.themes.length > 0) {
    const cleanThemes = story.themes.map((t) => String(t || '').trim()).filter(Boolean)
    if (cleanThemes.length > 0) parts.push(cleanThemes.join(', '))
  }

  if (Array.isArray(story.plotPoints) && story.plotPoints.length > 0) {
    const cleanPoints = story.plotPoints.map((pt) => String(pt || '').trim()).filter(Boolean)
    if (cleanPoints.length > 0) parts.push(cleanPoints.join(' '))
  }

  if (Array.isArray(story.characters) && story.characters.length > 0) {
    const charLines = story.characters
      .map((ch) => {
        if (!ch) return ''
        const name = String(ch.name || '').trim()
        const role = String(ch.role || '').trim()
        const desc = String(ch.description || '').trim()
        const header = [name, role].filter(Boolean).join(', ')
        return [header, desc].filter(Boolean).join('. ')
      })
      .filter(Boolean)
    if (charLines.length > 0) parts.push(charLines.join(' '))
  }

  return parts.join('\n\n')
}

export function splitSpeechChunks(text, maxLength = 950) {
  const paragraphs = String(text || '')
    .split(/\n+/)
    .map((p) => p.replace(/\s+/g, ' ').trim())
    .filter(Boolean)

  if (paragraphs.length === 0) return []

  const chunks = []
  let current = ''

  const pushChunk = (value) => {
    const trimmed = value.trim()
    if (trimmed) chunks.push(trimmed)
  }

  for (const paragraph of paragraphs) {
    const sentences = paragraph.split(/(?<=[.!?।。؟])\s+/)
    for (const sentence of sentences) {
      if (!sentence) continue
      if (sentence.length > maxLength) {
        if (current) {
          pushChunk(current)
          current = ''
        }
        const words = sentence.split(/\s+/)
        for (const word of words) {
          if ((current + ' ' + word).trim().length > maxLength) {
            pushChunk(current)
            current = word
          } else {
            current = current ? `${current} ${word}` : word
          }
        }
        continue
      }

      if ((current + ' ' + sentence).trim().length > maxLength) {
        pushChunk(current)
        current = sentence
      } else {
        current = current ? `${current} ${sentence}` : sentence
      }
    }

    if (current) {
      pushChunk(current)
      current = ''
    }
  }

  return chunks
}

function base64ToBlobUrl(base64, mimeType = 'audio/mpeg') {
  const binary = window.atob(base64)
  const bytes = new Uint8Array(binary.length)
  for (let i = 0; i < binary.length; i += 1) {
    bytes[i] = binary.charCodeAt(i)
  }
  const blob = new Blob([bytes], { type: mimeType })
  return URL.createObjectURL(blob)
}

export default function StorySpeechPlayer({ story, disabled = false }) {
  const audioLanguage = 'English'
  const [selectedSpeaker, setSelectedSpeaker] = useState(VOICE_STYLE_OPTIONS[0].id)
  const [rate, setRate] = useState('1')
  const [status, setStatus] = useState('Ready')
  const [error, setError] = useState('')
  const [chunkProgress, setChunkProgress] = useState({ current: 0, total: 0 })
  const [currentChunkText, setCurrentChunkText] = useState('')
  const [downloadUrl, setDownloadUrl] = useState('')
  const [activeProvider, setActiveProvider] = useState('')

  const sessionIdRef = useRef(0)
  const rateRef = useRef(1)
  const audioRef = useRef(null)
  const objectUrlRef = useRef(null)
  rateRef.current = Number(rate) || 1

  const providerLabel = SARVAM_SUPPORTED_SET.has(audioLanguage)
    ? 'Sarvam AI (Bulbul v4 Flash)'
    : 'Microsoft Edge Neural TTS'

  const fullText = useMemo(() => buildStorySpeechText(story), [story])
  const chunks = useMemo(() => splitSpeechChunks(fullText, 950), [fullText])

  function cleanupAudio() {
    if (audioRef.current) {
      try {
        audioRef.current.onended = null
        audioRef.current.onerror = null
        audioRef.current.pause()
        audioRef.current.src = ''
      } catch {
        // Ignore cleanup errors
      }
      audioRef.current = null
    }
    if (objectUrlRef.current) {
      try {
        URL.revokeObjectURL(objectUrlRef.current)
      } catch {
        // Ignore revoke errors
      }
      objectUrlRef.current = null
      setDownloadUrl('')
    }
  }

  function cancelSpeech(nextStatus = 'Ready') {
    sessionIdRef.current += 1
    cleanupAudio()
    setStatus(nextStatus)
    setChunkProgress({ current: 0, total: 0 })
  }

  useEffect(() => {
    cancelSpeech('Ready')
    setError('')
    setCurrentChunkText('')
    return () => {
      sessionIdRef.current += 1
      cleanupAudio()
    }
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [story, disabled])

  useEffect(() => {
    if (audioRef.current) {
      audioRef.current.playbackRate = rateRef.current
    }
  }, [rate])

  async function playChunkAt(index, activeSessionId) {
    if (activeSessionId !== sessionIdRef.current) return
    if (index >= chunks.length) {
      cleanupAudio()
      setStatus('Completed')
      setChunkProgress({ current: chunks.length, total: chunks.length })
      return
    }

    const chunk = chunks[index]
    const voiceCfg =
      VOICE_STYLE_OPTIONS.find((v) => v.id === selectedSpeaker) || VOICE_STYLE_OPTIONS[0]

    setStatus('Generating')
    setCurrentChunkText(chunk)
    setChunkProgress({ current: index + 1, total: chunks.length })

    try {
      const data = await synthesizeStoryChunk({
        text: chunk,
        language: audioLanguage,
        speaker: voiceCfg.id,
        voiceGender: voiceCfg.gender,
        pace: rateRef.current,
      })

      if (activeSessionId !== sessionIdRef.current) return

      if (!data?.audioBase64) {
        throw new Error(`No MP3 audio data returned for ${audioLanguage}.`)
      }

      setActiveProvider(data.provider || '')
      cleanupAudio()
      const objectUrl = base64ToBlobUrl(data.audioBase64, 'audio/mpeg')
      objectUrlRef.current = objectUrl
      setDownloadUrl(objectUrl)

      const audio = new Audio(objectUrl)
      audio.playbackRate = rateRef.current
      audioRef.current = audio

      audio.onended = () => {
        if (activeSessionId !== sessionIdRef.current) return
        cleanupAudio()
        playChunkAt(index + 1, activeSessionId)
      }

      audio.onerror = () => {
        if (activeSessionId !== sessionIdRef.current) return
        cleanupAudio()
        setStatus('Error')
        setError(`Unable to play the generated ${audioLanguage} MP3 audio.`)
      }

      setStatus('Playing')
      await audio.play()
    } catch (err) {
      if (activeSessionId !== sessionIdRef.current) return
      cleanupAudio()
      setStatus('Error')
      setError(err.message || `Failed to generate ${audioLanguage} MP3 audio.`)
    }
  }

  function handleLanguageSelect(nextLang) {
    cancelSpeech('Ready')
    setError('')
    setCurrentChunkText('')
    setActiveProvider('')
    setAudioLanguage(nextLang)
  }

  function handlePlay() {
    if (disabled || chunks.length === 0) return
    setError('')

    if (status === 'Paused' && audioRef.current) {
      setStatus('Playing')
      audioRef.current.play().catch(() => {
        setStatus('Error')
        setError('Could not resume MP3 audio playback.')
      })
      return
    }

    sessionIdRef.current += 1
    const activeSessionId = sessionIdRef.current
    cleanupAudio()
    setCurrentChunkText('')
    playChunkAt(0, activeSessionId)
  }

  function handlePause() {
    if (status !== 'Playing' || !audioRef.current) return
    audioRef.current.pause()
    setStatus('Paused')
  }

  function handleStop() {
    setError('')
    cancelSpeech('Ready')
  }

  const isBusy = status === 'Playing' || status === 'Paused' || status === 'Generating'

  return (
    <div dir="ltr" className="rounded-xl border border-zinc-800/90 bg-[#120f1c]/80 p-3.5 space-y-3">
      <div className="flex flex-wrap items-center justify-between gap-2">
        <div className="flex items-center gap-2">
          <span className="flex h-7 w-7 items-center justify-center rounded-lg bg-purple-500/15 text-purple-300">
            <SpeakerIcon className="w-4 h-4" />
          </span>
          <span className="text-xs font-semibold uppercase tracking-wider text-zinc-200">
            Read Aloud · {audioLanguage}
          </span>
          <Badge tone={STATUS_TONES[status] || 'zinc'}>
            {status === 'Generating' && chunkProgress.total > 0
              ? `Generating MP3 (${chunkProgress.current}/${chunkProgress.total})`
              : status === 'Playing' && chunkProgress.total > 0
                ? `Playing (${chunkProgress.current}/${chunkProgress.total})`
                : status}
          </Badge>
        </div>

        <div className="flex flex-wrap items-center gap-2">
          {downloadUrl && (
            <a
              href={downloadUrl}
              download={`Scriptoria_${audioLanguage}_Narration.mp3`}
              className="inline-flex items-center gap-1.5 rounded-lg border border-zinc-700 bg-zinc-900 px-2.5 py-1.5 text-xs font-medium text-zinc-200 hover:border-purple-500/60"
            >
              <DownloadIcon className="w-3.5 h-3.5" />
              Download MP3
            </a>
          )}

          {status !== 'Playing' ? (
            <Button
              type="button"
              size="sm"
              variant="primary"
              onClick={handlePlay}
              disabled={disabled || status === 'Generating' || chunks.length === 0}
            >
              <PlayIcon className="w-3.5 h-3.5" />
              {status === 'Paused'
                ? 'Resume'
                : status === 'Generating'
                  ? 'Preparing...'
                  : 'Play'}
            </Button>
          ) : (
            <Button type="button" size="sm" variant="secondary" onClick={handlePause}>
              <PauseIcon className="w-3.5 h-3.5" />
              Pause
            </Button>
          )}

          <Button
            type="button"
            size="sm"
            variant="ghost"
            onClick={handleStop}
            disabled={!isBusy}
          >
            <StopIcon className="w-3.5 h-3.5" />
            Stop
          </Button>
        </div>
      </div>

      {/* Voice Gender/Style + Speed (English only) */}
      <div className="grid grid-cols-1 sm:grid-cols-12 gap-2 items-center">
        <div className="sm:col-span-8">
          <Select
            aria-label="English voice style"
            value={selectedSpeaker}
            onChange={(e) => setSelectedSpeaker(e.target.value)}
            disabled={isBusy}
            className="!py-2 !px-2.5 !text-xs"
          >
            {VOICE_STYLE_OPTIONS.map((spk) => (
              <option key={spk.id} value={spk.id}>
                {spk.label}
              </option>
            ))}
          </Select>
        </div>
        <div className="sm:col-span-4">
          <Select
            aria-label="Speech speed"
            value={rate}
            onChange={(e) => setRate(e.target.value)}
            className="!py-2 !px-2.5 !text-xs"
          >
            {SPEED_OPTIONS.map((opt) => (
              <option key={opt.value} value={opt.value}>
                Speed {opt.label}
              </option>
            ))}
          </Select>
        </div>
      </div>

      <p className="text-[11px] text-zinc-400">
        Audio provider for <span className="text-zinc-200 font-medium">{audioLanguage}</span>:{' '}
        <span className="text-purple-300 font-medium">{activeProvider || providerLabel}</span> (MP3)
      </p>

      {currentChunkText && (
        <div
          dir={audioLanguage === 'Arabic' ? 'rtl' : 'ltr'}
          className="rounded-lg border border-purple-500/25 bg-[#0d0b14] px-3 py-2 text-xs text-zinc-300"
        >
          <span className="block text-[10px] font-semibold uppercase tracking-wider text-purple-400 mb-1">
            Current Chunk ({audioLanguage})
          </span>
          <p className="leading-relaxed line-clamp-3">{currentChunkText}</p>
        </div>
      )}

      {error && (
        <p role="alert" className="text-xs text-rose-300">
          {error}
        </p>
      )}
    </div>
  )
}
