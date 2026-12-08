import { useEffect, useRef, useState } from 'react'
import Button from './Button'
import { Badge, Select } from './FormElements'
import { MicrophoneIcon, StopIcon } from './Icons'

export const VOICE_LANGUAGES = [
  { code: 'en-IN', label: 'English (India)' },
  { code: 'en-US', label: 'English (US)' },
  { code: 'te-IN', label: 'Telugu (తెలుగు)' },
  { code: 'hi-IN', label: 'Hindi (हिन्दी)' },
  { code: 'ta-IN', label: 'Tamil (தமிழ்)' },
  { code: 'kn-IN', label: 'Kannada (ಕನ್ನಡ)' },
  { code: 'ml-IN', label: 'Malayalam (മലയാളം)' },
  { code: 'bn-IN', label: 'Bengali (বাংলা)' },
  { code: 'mr-IN', label: 'Marathi (मराठी)' },
  { code: 'es-ES', label: 'Spanish (Español)' },
  { code: 'fr-FR', label: 'French (Français)' },
  { code: 'ar-SA', label: 'Arabic (العربية)' },
  { code: 'ja-JP', label: 'Japanese (日本語)' },
]

export function getSpeechRecognitionConstructor() {
  if (typeof window === 'undefined') return null
  return window.SpeechRecognition || window.webkitSpeechRecognition || null
}

export function appendTranscriptText(existingText, finalizedChunk) {
  const cleanChunk = String(finalizedChunk || '').trim()
  if (!cleanChunk) return existingText || ''
  const base = String(existingText || '')
  if (!base.trim()) return cleanChunk
  const separator = /\s$/.test(base) ? '' : ' '
  return `${base}${separator}${cleanChunk}`
}

export function mapSpeechErrorMessage(errorCode) {
  switch (errorCode) {
    case 'not-allowed':
    case 'service-not-allowed':
      return 'Microphone permission denied. Please allow microphone access in your browser settings.'
    case 'audio-capture':
      return 'No microphone was detected. Please connect a microphone and try again.'
    case 'no-speech':
      return 'No speech was detected. Please speak clearly into your microphone.'
    case 'network':
      return 'Network error during speech recognition. Browser speech services require internet access.'
    case 'language-not-supported':
      return 'The selected language is not supported by your browser speech engine.'
    default:
      return 'Speech recognition stopped due to a browser error. You can continue typing normally.'
  }
}

export default function VoiceInputButton({
  value = '',
  onChange,
  disabled = false,
  compact = false,
  className = '',
}) {
  const [language, setLanguage] = useState('en-IN')
  const [isRecording, setIsRecording] = useState(false)
  const [interimText, setInterimText] = useState('')
  const [error, setError] = useState('')

  const recognitionRef = useRef(null)
  const isRecordingRef = useRef(false)
  const valueRef = useRef(value)
  valueRef.current = value

  const SpeechRecognitionApi = getSpeechRecognitionConstructor()
  const isSupported = Boolean(SpeechRecognitionApi)

  useEffect(() => {
    return () => {
      if (recognitionRef.current) {
        try {
          recognitionRef.current.onresult = null
          recognitionRef.current.onerror = null
          recognitionRef.current.onend = null
          recognitionRef.current.abort()
        } catch {
          // Ignore cleanup errors on unmount
        }
        recognitionRef.current = null
      }
      isRecordingRef.current = false
    }
  }, [])

  function stopRecognition() {
    if (recognitionRef.current) {
      try {
        recognitionRef.current.stop()
      } catch {
        // Ignore stop errors if already ended
      }
    }
    isRecordingRef.current = false
    setIsRecording(false)
    setInterimText('')
  }

  function handleStart() {
    if (!SpeechRecognitionApi || disabled || isRecordingRef.current) {
      return
    }

    setError('')
    setInterimText('')

    let recognition
    try {
      recognition = new SpeechRecognitionApi()
    } catch {
      setError('Unable to initialize browser speech recognition.')
      return
    }

    recognition.lang = language
    recognition.continuous = true
    recognition.interimResults = true

    recognition.onresult = (event) => {
      let finalChunk = ''
      let interimChunk = ''

      for (let i = event.resultIndex; i < event.results.length; i += 1) {
        const result = event.results[i]
        const transcript = result?.[0]?.transcript || ''
        if (!transcript) continue
        if (result.isFinal) {
          finalChunk += `${transcript} `
        } else {
          interimChunk += transcript
        }
      }

      setInterimText(interimChunk.trim())

      if (finalChunk.trim()) {
        const updated = appendTranscriptText(valueRef.current, finalChunk)
        valueRef.current = updated
        onChange?.(updated)
      }
    }

    recognition.onerror = (event) => {
      const code = event?.error
      if (code !== 'aborted') {
        setError(mapSpeechErrorMessage(code))
      }
      isRecordingRef.current = false
      setIsRecording(false)
      setInterimText('')
    }

    recognition.onend = () => {
      isRecordingRef.current = false
      setIsRecording(false)
      setInterimText('')
      recognitionRef.current = null
    }

    recognitionRef.current = recognition
    isRecordingRef.current = true
    setIsRecording(true)

    try {
      recognition.start()
    } catch {
      recognitionRef.current = null
      isRecordingRef.current = false
      setIsRecording(false)
      setError('Could not start microphone recording. Please try again.')
    }
  }

  if (!isSupported) {
    return (
      <div
        className={`rounded-xl border border-zinc-800/90 bg-[#120f1c]/70 px-3 py-2 text-xs text-zinc-400 ${className}`}
      >
        Voice-to-text is not supported in this browser. Use Chrome or Edge for microphone
        dictation, or type directly above.
      </div>
    )
  }

  return (
    <div
      className={`rounded-xl border ${
        isRecording
          ? 'border-purple-500/60 bg-purple-950/20'
          : 'border-zinc-800/80 bg-[#120f1c]/60'
      } p-2.5 space-y-2 transition-colors ${className}`}
    >
      <div className="flex flex-wrap items-center gap-2">
        <div className={compact ? 'w-40' : 'w-44'}>
          <Select
            aria-label="Voice recognition language"
            value={language}
            onChange={(e) => setLanguage(e.target.value)}
            disabled={isRecording || disabled}
            className="!py-1.5 !px-2.5 !text-xs"
          >
            {VOICE_LANGUAGES.map((lang) => (
              <option key={lang.code} value={lang.code}>
                {lang.label}
              </option>
            ))}
          </Select>
        </div>

        {!isRecording ? (
          <Button
            type="button"
            variant="secondary"
            size="sm"
            onClick={handleStart}
            disabled={disabled}
          >
            <MicrophoneIcon className="w-3.5 h-3.5 text-purple-300" />
            Start Recording
          </Button>
        ) : (
          <Button
            type="button"
            variant="danger"
            size="sm"
            onClick={stopRecognition}
          >
            <StopIcon className="w-3.5 h-3.5" />
            Stop Recording
          </Button>
        )}

        {isRecording && (
          <Badge tone="purple">
            <span className="h-2 w-2 rounded-full bg-rose-400 animate-pulse" />
            Listening ({language})
          </Badge>
        )}
      </div>

      {isRecording && (
        <div className="rounded-lg border border-purple-500/30 bg-[#0d0b14] px-3 py-2 text-xs text-zinc-300">
          <span className="text-zinc-500 mr-1.5">Live transcript:</span>
          {interimText ? (
            <span className="italic text-purple-200">{interimText}</span>
          ) : (
            <span className="text-zinc-500">Speak now — finalized words will append to your text...</span>
          )}
        </div>
      )}

      {error && (
        <p role="alert" className="text-xs text-rose-300">
          {error}
        </p>
      )}

      <p className="text-[11px] text-zinc-500">
        Browser speech recognition may process audio via an external browser service and require
        internet access.
      </p>
    </div>
  )
}
