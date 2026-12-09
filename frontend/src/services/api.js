const _rawBase = (import.meta.env.VITE_API_BASE_URL || '/api').trim().replace(/\/+$/, '')
const API_BASE_URL = _rawBase.endsWith('/api') ? _rawBase : `${_rawBase}/api`

// In-memory CSRF token cache (never stored in localStorage or sessionStorage)
let cachedCsrfToken = null
let unauthorizedHandler = null

export function setUnauthorizedHandler(handler) {
  unauthorizedHandler = handler
}

async function parseJsonSafe(response) {
  try {
    return await response.json()
  } catch {
    return null
  }
}

export async function fetchCsrfToken(forceRefresh = false) {
  if (cachedCsrfToken && !forceRefresh) {
    return cachedCsrfToken
  }
  const response = await fetch(`${API_BASE_URL}/auth/csrf`, {
    method: 'GET',
    credentials: 'include',
  })
  const data = await parseJsonSafe(response)
  if (!response.ok || !data?.csrfToken) {
    throw new Error(data?.error || 'Failed to obtain CSRF security token.')
  }
  cachedCsrfToken = data.csrfToken
  return cachedCsrfToken
}

async function apiFetch(path, options = {}) {
  const method = (options.method || 'GET').toUpperCase()
  const headers = { ...(options.headers || {}) }

  if (['POST', 'PUT', 'PATCH', 'DELETE'].includes(method)) {
    const token = await fetchCsrfToken()
    headers['X-CSRF-Token'] = token
  }

  const response = await fetch(`${API_BASE_URL}${path}`, {
    ...options,
    method,
    headers,
    credentials: 'include',
  })

  if (response.status === 401) {
    cachedCsrfToken = null
    if (
      unauthorizedHandler &&
      !path.startsWith('/auth/login') &&
      !path.startsWith('/auth/register') &&
      !path.startsWith('/auth/me')
    ) {
      unauthorizedHandler()
    }
  }

  return response
}

export async function checkBackendHealth() {
  const response = await apiFetch('/health')
  if (!response.ok) {
    throw new Error(`Health check failed with status ${response.status}`)
  }
  return response.json()
}

// --- Authentication ---

export async function fetchCurrentUser() {
  const response = await apiFetch('/auth/me')
  if (response.status === 401) {
    return null
  }
  const data = await parseJsonSafe(response)
  if (!response.ok) {
    throw new Error(data?.error || `Failed to verify session (${response.status})`)
  }
  return data?.user || null
}

export async function registerUser({ fullName, email, password, confirmPassword }) {
  const response = await apiFetch('/auth/register', {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify({ fullName, email, password, confirmPassword }),
  })
  const data = await parseJsonSafe(response)
  if (!response.ok) {
    const err = new Error(data?.error || `Registration failed (${response.status})`)
    err.fieldErrors = data?.errors || {}
    throw err
  }
  if (data?.csrfToken) {
    cachedCsrfToken = data.csrfToken
  } else {
    await fetchCsrfToken(true)
  }
  return data
}

export async function loginUser({ email, password, rememberMe = false }) {
  const response = await apiFetch('/auth/login', {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify({ email, password, rememberMe }),
  })
  const data = await parseJsonSafe(response)
  if (!response.ok) {
    throw new Error(data?.error || `Login failed (${response.status})`)
  }
  if (data?.csrfToken) {
    cachedCsrfToken = data.csrfToken
  } else {
    await fetchCsrfToken(true)
  }
  return data
}

export async function logoutUser() {
  const response = await apiFetch('/auth/logout', {
    method: 'POST',
  })
  const data = await parseJsonSafe(response)
  cachedCsrfToken = null
  if (!response.ok) {
    throw new Error(data?.error || `Logout failed (${response.status})`)
  }
  return data
}

export async function requestPasswordReset(email) {
  const response = await apiFetch('/auth/forgot-password', {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify({ email }),
  })
  const data = await parseJsonSafe(response)
  if (!response.ok) {
    const err = new Error(data?.error || `Failed to send verification code (${response.status})`)
    err.retryAfter = data?.retryAfter
    throw err
  }
  return data
}

export async function verifyResetOtp({ email, otp }) {
  const response = await apiFetch('/auth/verify-reset-otp', {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify({ email, otp }),
  })
  const data = await parseJsonSafe(response)
  if (!response.ok) {
    throw new Error(data?.error || `Invalid verification code (${response.status})`)
  }
  return data
}

export async function resetPassword({ email, resetToken, newPassword, confirmPassword }) {
  const response = await apiFetch('/auth/reset-password', {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify({
      email,
      reset_token: resetToken,
      new_password: newPassword,
      confirm_password: confirmPassword,
    }),
  })
  const data = await parseJsonSafe(response)
  if (!response.ok) {
    throw new Error(data?.error || `Password reset failed (${response.status})`)
  }
  if (data?.csrfToken) {
    cachedCsrfToken = data.csrfToken
  } else {
    cachedCsrfToken = null
  }
  return data
}

// --- Projects ---

export async function fetchProjects() {
  const response = await apiFetch('/projects')
  const data = await parseJsonSafe(response)
  if (!response.ok) {
    throw new Error(data?.error || `Failed to load projects (${response.status})`)
  }
  return data?.projects || []
}

export async function createProject(projectData) {
  const response = await apiFetch('/projects', {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify(projectData),
  })
  const data = await parseJsonSafe(response)
  if (!response.ok) {
    const err = new Error(data?.error || `Failed to create project (${response.status})`)
    err.fieldErrors = data?.errors || {}
    throw err
  }
  return data
}

// --- Story Generator ---

export async function generateStory(storyInput) {
  const response = await apiFetch('/story/generate', {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify(storyInput),
  })
  const data = await parseJsonSafe(response)
  if (!response.ok) {
    const err = new Error(data?.error || `Story generation failed (${response.status})`)
    err.fieldErrors = data?.errors || {}
    throw err
  }
  return data
}

export async function fetchStories(projectId) {
  const query = projectId ? `?project_id=${encodeURIComponent(projectId)}` : ''
  const response = await apiFetch(`/stories${query}`)
  const data = await parseJsonSafe(response)
  if (!response.ok) {
    throw new Error(data?.error || `Failed to load stories (${response.status})`)
  }
  return data?.stories || []
}

// --- Screenplay Editor ---

export async function generateScreenplay(payload) {
  const response = await apiFetch('/screenplay/generate', {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify(payload),
  })
  const data = await parseJsonSafe(response)
  if (!response.ok) {
    throw new Error(data?.error || `Screenplay generation failed (${response.status})`)
  }
  return data
}

export async function fetchScreenplays(projectId) {
  const query = projectId ? `?project_id=${encodeURIComponent(projectId)}` : ''
  const response = await apiFetch(`/screenplays${query}`)
  const data = await parseJsonSafe(response)
  if (!response.ok) {
    throw new Error(data?.error || `Failed to load screenplays (${response.status})`)
  }
  return data?.screenplays || []
}

export async function fetchScreenplayById(screenplayId) {
  const response = await apiFetch(`/screenplays/${screenplayId}`)
  const data = await parseJsonSafe(response)
  if (!response.ok) {
    throw new Error(data?.error || `Failed to load screenplay (${response.status})`)
  }
  return data?.screenplay
}

export async function updateScreenplay(screenplayId, payload) {
  const response = await apiFetch(`/screenplays/${screenplayId}`, {
    method: 'PUT',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify(payload),
  })
  const data = await parseJsonSafe(response)
  if (!response.ok) {
    throw new Error(data?.error || `Failed to save screenplay (${response.status})`)
  }
  return data
}

// --- Characters & Memory ---

export async function fetchCharacters(projectId) {
  const response = await apiFetch(
    `/characters?project_id=${encodeURIComponent(projectId)}`,
  )
  const data = await parseJsonSafe(response)
  if (!response.ok) {
    throw new Error(data?.error || `Failed to load characters (${response.status})`)
  }
  return data?.characters || []
}

export async function createCharacter(payload) {
  const response = await apiFetch('/characters', {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify(payload),
  })
  const data = await parseJsonSafe(response)
  if (!response.ok) {
    const err = new Error(data?.error || `Failed to create character (${response.status})`)
    err.fieldErrors = data?.errors || {}
    throw err
  }
  return data
}

export async function updateCharacter(characterId, payload) {
  const response = await apiFetch(`/characters/${characterId}`, {
    method: 'PUT',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify(payload),
  })
  const data = await parseJsonSafe(response)
  if (!response.ok) {
    const err = new Error(data?.error || `Failed to update character (${response.status})`)
    err.fieldErrors = data?.errors || {}
    throw err
  }
  return data
}

export async function deleteCharacter(characterId) {
  const response = await apiFetch(`/characters/${characterId}`, {
    method: 'DELETE',
  })
  const data = await parseJsonSafe(response)
  if (!response.ok) {
    throw new Error(data?.error || `Failed to delete character (${response.status})`)
  }
  return data
}

export async function generateCharacters(payload) {
  const response = await apiFetch('/characters/generate', {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify(payload),
  })
  const data = await parseJsonSafe(response)
  if (!response.ok) {
    throw new Error(data?.error || `Character generation failed (${response.status})`)
  }
  return data
}

export async function addCharacterMemory(characterId, payload) {
  const response = await apiFetch(`/characters/${characterId}/memories`, {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify(payload),
  })
  const data = await parseJsonSafe(response)
  if (!response.ok) {
    throw new Error(data?.error || `Failed to add memory fact (${response.status})`)
  }
  return data
}

export async function deleteCharacterMemory(memoryId) {
  const response = await apiFetch(`/characters/memories/${memoryId}`, {
    method: 'DELETE',
  })
  const data = await parseJsonSafe(response)
  if (!response.ok) {
    throw new Error(data?.error || `Failed to delete memory fact (${response.status})`)
  }
  return data
}

export async function checkCharacterConsistency(characterId, newDetails) {
  const response = await apiFetch(`/characters/${characterId}/consistency-check`, {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify({ newDetails }),
  })
  const data = await parseJsonSafe(response)
  if (!response.ok) {
    throw new Error(data?.error || `Consistency check failed (${response.status})`)
  }
  return data
}

// --- Scene Analysis ---

export async function fetchSceneAnalyses(screenplayId) {
  const response = await apiFetch(
    `/scene-analysis?screenplay_id=${encodeURIComponent(screenplayId)}`,
  )
  const data = await parseJsonSafe(response)
  if (!response.ok) {
    throw new Error(data?.error || `Failed to load scene analyses (${response.status})`)
  }
  return data?.analyses || []
}

export async function generateSceneAnalysis({ screenplayId, sceneId }) {
  const response = await apiFetch('/scene-analysis/generate', {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify({ screenplay_id: screenplayId, scene_id: sceneId }),
  })
  const data = await parseJsonSafe(response)
  if (!response.ok) {
    throw new Error(data?.error || `Scene analysis failed (${response.status})`)
  }
  return data
}

export async function fetchSceneAnalysisById(analysisId) {
  const response = await apiFetch(`/scene-analysis/${analysisId}`)
  const data = await parseJsonSafe(response)
  if (!response.ok) {
    throw new Error(data?.error || `Failed to load scene analysis (${response.status})`)
  }
  return data?.analysis
}

export async function deleteSceneAnalysis(analysisId) {
  const response = await apiFetch(`/scene-analysis/${analysisId}`, {
    method: 'DELETE',
  })
  const data = await parseJsonSafe(response)
  if (!response.ok) {
    throw new Error(data?.error || `Failed to delete scene analysis (${response.status})`)
  }
  return data
}

// --- Production Planner ---

export async function fetchProductionPlans(projectId) {
  const query = projectId ? `?project_id=${encodeURIComponent(projectId)}` : ''
  const response = await apiFetch(`/production${query}`)
  const data = await parseJsonSafe(response)
  if (!response.ok) {
    throw new Error(data?.error || `Failed to load production plans (${response.status})`)
  }
  return data?.plans || []
}

export async function generateProductionPlan(payload) {
  const response = await apiFetch('/production/generate', {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify(payload),
  })
  const data = await parseJsonSafe(response)
  if (!response.ok) {
    throw new Error(data?.error || `Production plan generation failed (${response.status})`)
  }
  return data
}

export async function fetchProductionPlanById(planId) {
  const response = await apiFetch(`/production/${planId}`)
  const data = await parseJsonSafe(response)
  if (!response.ok) {
    throw new Error(data?.error || `Failed to load production plan (${response.status})`)
  }
  return data?.plan
}

export async function updateProductionPlan(planId, payload) {
  const response = await apiFetch(`/production/${planId}`, {
    method: 'PUT',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify(payload),
  })
  const data = await parseJsonSafe(response)
  if (!response.ok) {
    throw new Error(data?.error || `Failed to update production plan (${response.status})`)
  }
  return data
}

export async function deleteProductionPlan(planId) {
  const response = await apiFetch(`/production/${planId}`, {
    method: 'DELETE',
  })
  const data = await parseJsonSafe(response)
  if (!response.ok) {
    throw new Error(data?.error || `Failed to delete production plan (${response.status})`)
  }
  return data
}

// --- Production Reports & PDF ---

function _buildReportQuery({ projectId, screenplayId, planId }) {
  const params = new URLSearchParams()
  if (projectId) params.set('project_id', String(projectId))
  if (screenplayId) params.set('screenplay_id', String(screenplayId))
  if (planId) params.set('plan_id', String(planId))
  return params.toString()
}

export async function fetchProductionReport({ projectId, screenplayId, planId }) {
  const qs = _buildReportQuery({ projectId, screenplayId, planId })
  const response = await apiFetch(`/reports/production?${qs}`)
  const data = await parseJsonSafe(response)
  if (!response.ok) {
    throw new Error(data?.error || `Failed to load production report (${response.status})`)
  }
  return data?.report
}

export async function downloadProductionReport({ projectId, screenplayId, planId }) {
  const qs = _buildReportQuery({ projectId, screenplayId, planId })
  const response = await apiFetch(`/reports/production/pdf?${qs}`)
  if (!response.ok) {
    const data = await parseJsonSafe(response)
    throw new Error(data?.error || `Failed to download PDF report (${response.status})`)
  }

  const blob = await response.blob()
  const disposition = response.headers.get('Content-Disposition') || ''
  const match = disposition.match(/filename="?([^"]+)"?/i)
  const filename = match?.[1] || 'Scriptoria_Production_Report.pdf'

  const url = window.URL.createObjectURL(blob)
  const link = document.createElement('a')
  link.href = url
  link.download = filename
  document.body.appendChild(link)
  link.click()
  link.remove()
  window.URL.revokeObjectURL(url)
  return filename
}

async function handleJsonResponse(response, fallbackMessage) {
  const data = await parseJsonSafe(response)
  if (!response.ok) {
    throw new Error(data?.error || `${fallbackMessage} (${response.status})`)
  }
  return data || {}
}

export async function uploadVfxVideo({ projectId, screenplayId = null, file }) {
  const formData = new FormData()
  formData.append('project_id', String(projectId))
  if (screenplayId !== null && screenplayId !== undefined && screenplayId !== '') {
    formData.append('screenplay_id', String(screenplayId))
  }
  formData.append('file', file)

  const response = await apiFetch('/vfx/upload-video', {
    method: 'POST',
    body: formData,
  })
  return handleJsonResponse(response, 'Failed to upload video')
}

export async function fetchVfxVideos(projectId) {
  const response = await apiFetch(`/vfx/videos?project_id=${encodeURIComponent(projectId)}`)
  return handleJsonResponse(response, 'Failed to load uploaded videos')
}

export async function analyzeVfx({
  projectId,
  analysisMode,
  screenplayId = null,
  videoId = null,
  mappingNote = '',
}) {
  const payload = {
    project_id: Number(projectId),
    analysis_mode: analysisMode,
  }
  if (screenplayId !== null && screenplayId !== undefined && screenplayId !== '') {
    payload.screenplay_id = Number(screenplayId)
  }
  if (videoId !== null && videoId !== undefined && videoId !== '') {
    payload.video_id = Number(videoId)
  }
  if (mappingNote && mappingNote.trim()) {
    payload.mapping_note = mappingNote.trim()
  }

  const response = await apiFetch('/vfx/analyze', {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify(payload),
  })
  return handleJsonResponse(response, 'Failed to run VFX analysis')
}

export async function fetchVfxAnalyses(projectId) {
  const response = await apiFetch(`/vfx?project_id=${encodeURIComponent(projectId)}`)
  return handleJsonResponse(response, 'Failed to load VFX analyses')
}

export async function fetchVfxAnalysisById(analysisId) {
  const response = await apiFetch(`/vfx/${encodeURIComponent(analysisId)}`)
  return handleJsonResponse(response, 'Failed to load VFX analysis')
}

export async function deleteVfxAnalysis(analysisId) {
  const response = await apiFetch(`/vfx/${encodeURIComponent(analysisId)}`, {
    method: 'DELETE',
  })
  return handleJsonResponse(response, 'Failed to delete VFX analysis')
}

export async function downloadVfxReportPdf(analysisId) {
  const response = await apiFetch(`/vfx/${encodeURIComponent(analysisId)}/pdf`, {
    method: 'GET',
  })
  if (!response.ok) {
    const data = await parseJsonSafe(response)
    throw new Error(data?.error || `Failed to download VFX PDF (${response.status})`)
  }

  const blob = await response.blob()
  const disposition = response.headers.get('Content-Disposition') || ''
  const match = disposition.match(/filename="?([^"]+)"?/i)
  const filename = match?.[1] || `Scriptoria_VFX_Analysis_${analysisId}.pdf`

  const url = window.URL.createObjectURL(blob)
  const link = document.createElement('a')
  link.href = url
  link.download = filename
  document.body.appendChild(link)
  link.click()
  link.remove()
  window.URL.revokeObjectURL(url)
  return filename
}

export async function narrateStoryChunkInTelugu({
  text,
  speaker = 'kavitha_te_narration',
  pace = 1.0,
}) {
  const response = await apiFetch('/tts/telugu', {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify({
      text,
      speaker,
      pace: Number(pace) || 1.0,
    }),
  })
  return handleJsonResponse(response, 'Failed to generate Telugu AI narration')
}

export async function synthesizeStoryChunk({
  text,
  language = 'English',
  speaker = 'kavitha_te_narration',
  voiceGender = 'female',
  pace = 1.0,
}) {
  const response = await apiFetch('/tts/speak', {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify({
      text,
      language,
      speaker,
      voiceGender,
      pace: Number(pace) || 1.0,
    }),
  })
  return handleJsonResponse(response, `Failed to generate ${language} audio narration`)
}

export async function analyzeDirector({
  projectId,
  screenplayId,
  analysisMode,
  sceneId = null,
}) {
  const payload = {
    project_id: Number(projectId),
    screenplay_id: Number(screenplayId),
    analysis_mode: analysisMode,
  }
  if (analysisMode === 'scene' && sceneId) {
    payload.scene_id = String(sceneId)
  }

  const response = await apiFetch('/director/analyze', {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify(payload),
  })
  return handleJsonResponse(response, 'Failed to generate AI director plan')
}

export async function fetchDirectorAnalyses(projectId) {
  const response = await apiFetch(`/director?project_id=${encodeURIComponent(projectId)}`)
  return handleJsonResponse(response, 'Failed to load director analyses')
}

export async function fetchDirectorAnalysisById(analysisId) {
  const response = await apiFetch(`/director/${encodeURIComponent(analysisId)}`)
  return handleJsonResponse(response, 'Failed to load director analysis')
}

export async function deleteDirectorAnalysis(analysisId) {
  const response = await apiFetch(`/director/${encodeURIComponent(analysisId)}`, {
    method: 'DELETE',
  })
  return handleJsonResponse(response, 'Failed to delete director analysis')
}

export async function downloadDirectorReportPdf(analysisId) {
  const response = await apiFetch(`/director/${encodeURIComponent(analysisId)}/pdf`, {
    method: 'GET',
  })
  if (!response.ok) {
    const data = await parseJsonSafe(response)
    throw new Error(data?.error || `Failed to download Director PDF (${response.status})`)
  }

  const blob = await response.blob()
  const disposition = response.headers.get('Content-Disposition') || ''
  const match = disposition.match(/filename="?([^"]+)"?/i)
  const filename = match?.[1] || `Scriptoria_Director_Report_${analysisId}.pdf`

  const url = window.URL.createObjectURL(blob)
  const link = document.createElement('a')
  link.href = url
  link.download = filename
  document.body.appendChild(link)
  link.click()
  link.remove()
  window.URL.revokeObjectURL(url)
  return filename
}

export async function analyzeEmotion({
  projectId,
  screenplayId,
  analysisMode,
  sceneId = null,
}) {
  const payload = {
    project_id: Number(projectId),
    screenplay_id: Number(screenplayId),
    analysis_mode: analysisMode,
  }
  if ((analysisMode === 'dialogue' || analysisMode === 'scene') && sceneId) {
    payload.scene_id = String(sceneId)
  }

  const response = await apiFetch('/emotion/analyze', {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify(payload),
  })
  return handleJsonResponse(response, 'Failed to run emotion analysis')
}

export async function fetchEmotionAnalyses(projectId) {
  const response = await apiFetch(`/emotion?project_id=${encodeURIComponent(projectId)}`)
  return handleJsonResponse(response, 'Failed to load emotion analyses')
}

export async function fetchEmotionAnalysisById(analysisId) {
  const response = await apiFetch(`/emotion/${encodeURIComponent(analysisId)}`)
  return handleJsonResponse(response, 'Failed to load emotion analysis')
}

export async function deleteEmotionAnalysis(analysisId) {
  const response = await apiFetch(`/emotion/${encodeURIComponent(analysisId)}`, {
    method: 'DELETE',
  })
  return handleJsonResponse(response, 'Failed to delete emotion analysis')
}

export async function downloadEmotionReportPdf(analysisId) {
  const response = await apiFetch(`/emotion/${encodeURIComponent(analysisId)}/pdf`, {
    method: 'GET',
  })
  if (!response.ok) {
    const data = await parseJsonSafe(response)
    throw new Error(data?.error || `Failed to download Emotion PDF (${response.status})`)
  }

  const blob = await response.blob()
  const disposition = response.headers.get('Content-Disposition') || ''
  const match = disposition.match(/filename="?([^"]+)"?/i)
  const filename = match?.[1] || `Scriptoria_Emotion_Report_${analysisId}.pdf`

  const url = window.URL.createObjectURL(blob)
  const link = document.createElement('a')
  link.href = url
  link.download = filename
  document.body.appendChild(link)
  link.click()
  link.remove()
  window.URL.revokeObjectURL(url)
  return filename
}

export async function analyzeRelationships({ projectId, screenplayId }) {
  const response = await apiFetch('/relationships/analyze', {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify({
      project_id: Number(projectId),
      screenplay_id: Number(screenplayId),
    }),
  })
  return handleJsonResponse(response, 'Failed to analyze character relationships')
}

export async function fetchRelationshipAnalyses(projectId) {
  const response = await apiFetch(
    `/relationships?project_id=${encodeURIComponent(projectId)}`
  )
  return handleJsonResponse(response, 'Failed to load relationship analyses')
}

export async function fetchRelationshipAnalysisById(analysisId) {
  const response = await apiFetch(`/relationships/${encodeURIComponent(analysisId)}`)
  return handleJsonResponse(response, 'Failed to load relationship analysis')
}

export async function deleteRelationshipAnalysis(analysisId) {
  const response = await apiFetch(`/relationships/${encodeURIComponent(analysisId)}`, {
    method: 'DELETE',
  })
  return handleJsonResponse(response, 'Failed to delete relationship analysis')
}

export async function downloadRelationshipReportPdf(analysisId) {
  const response = await apiFetch(
    `/relationships/${encodeURIComponent(analysisId)}/pdf`,
    { method: 'GET' }
  )
  if (!response.ok) {
    const data = await parseJsonSafe(response)
    throw new Error(
      data?.error || `Failed to download Relationship PDF (${response.status})`
    )
  }

  const blob = await response.blob()
  const disposition = response.headers.get('Content-Disposition') || ''
  const match = disposition.match(/filename="?([^"]+)"?/i)
  const filename = match?.[1] || `Scriptoria_Relationship_Map_${analysisId}.pdf`

  const url = window.URL.createObjectURL(blob)
  const link = document.createElement('a')
  link.href = url
  link.download = filename
  document.body.appendChild(link)
  link.click()
  link.remove()
  window.URL.revokeObjectURL(url)
  return filename
}

export async function analyzeCostumes({ projectId, screenplayId }) {
  const response = await apiFetch('/costume/analyze', {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify({
      project_id: Number(projectId),
      screenplay_id: Number(screenplayId),
    }),
  })
  return handleJsonResponse(response, 'Failed to analyze costumes')
}

export async function fetchCostumeAnalyses(projectId) {
  const response = await apiFetch(
    `/costume?project_id=${encodeURIComponent(projectId)}`
  )
  return handleJsonResponse(response, 'Failed to load costume analyses')
}

export async function fetchCostumeAnalysisById(analysisId) {
  const response = await apiFetch(`/costume/${encodeURIComponent(analysisId)}`)
  return handleJsonResponse(response, 'Failed to load costume analysis')
}

export async function deleteCostumeAnalysis(analysisId) {
  const response = await apiFetch(`/costume/${encodeURIComponent(analysisId)}`, {
    method: 'DELETE',
  })
  return handleJsonResponse(response, 'Failed to delete costume analysis')
}

export async function downloadCostumeReportPdf(analysisId) {
  const response = await apiFetch(`/costume/${encodeURIComponent(analysisId)}/pdf`, {
    method: 'GET',
  })
  if (!response.ok) {
    const data = await parseJsonSafe(response)
    throw new Error(data?.error || `Failed to download Costume PDF (${response.status})`)
  }
  const blob = await response.blob()
  const disposition = response.headers.get('Content-Disposition') || ''
  const match = disposition.match(/filename="?([^"]+)"?/i)
  const filename = match?.[1] || `Scriptoria_Costume_Report_${analysisId}.pdf`
  const url = window.URL.createObjectURL(blob)
  const link = document.createElement('a')
  link.href = url
  link.download = filename
  document.body.appendChild(link)
  link.click()
  link.remove()
  window.URL.revokeObjectURL(url)
  return filename
}

export async function analyzeProps({ projectId, screenplayId }) {
  const response = await apiFetch('/props/analyze', {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify({
      project_id: Number(projectId),
      screenplay_id: Number(screenplayId),
    }),
  })
  return handleJsonResponse(response, 'Failed to analyze props')
}

export async function fetchPropAnalyses(projectId) {
  const response = await apiFetch(`/props?project_id=${encodeURIComponent(projectId)}`)
  return handleJsonResponse(response, 'Failed to load prop analyses')
}

export async function fetchPropAnalysisById(analysisId) {
  const response = await apiFetch(`/props/${encodeURIComponent(analysisId)}`)
  return handleJsonResponse(response, 'Failed to load prop analysis')
}

export async function deletePropAnalysis(analysisId) {
  const response = await apiFetch(`/props/${encodeURIComponent(analysisId)}`, {
    method: 'DELETE',
  })
  return handleJsonResponse(response, 'Failed to delete prop analysis')
}

export async function downloadPropReportPdf(analysisId) {
  const response = await apiFetch(`/props/${encodeURIComponent(analysisId)}/pdf`, {
    method: 'GET',
  })
  if (!response.ok) {
    const data = await parseJsonSafe(response)
    throw new Error(data?.error || `Failed to download Prop PDF (${response.status})`)
  }
  const blob = await response.blob()
  const disposition = response.headers.get('Content-Disposition') || ''
  const match = disposition.match(/filename="?([^"]+)"?/i)
  const filename = match?.[1] || `Scriptoria_Prop_Report_${analysisId}.pdf`
  const url = window.URL.createObjectURL(blob)
  const link = document.createElement('a')
  link.href = url
  link.download = filename
  document.body.appendChild(link)
  link.click()
  link.remove()
  window.URL.revokeObjectURL(url)
  return filename
}

