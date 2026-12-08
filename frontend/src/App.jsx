import { useCallback, useEffect, useState } from 'react'
import { ClapperIcon } from './components/Icons'
import Navbar from './components/Navbar'
import Sidebar from './components/Sidebar'
import CharacterManagementPage from './pages/CharacterManagementPage'
import CreateProjectPage from './pages/CreateProjectPage'
import DashboardPage from './pages/DashboardPage'
import ForgotPasswordPage from './pages/ForgotPasswordPage'
import LandingPage from './pages/LandingPage'
import LoginPage from './pages/LoginPage'
import ProductionPlannerPage from './pages/ProductionPlannerPage'
import ProductionReportPage from './pages/ProductionReportPage'
import VfxAnalyzerPage from './pages/VfxAnalyzerPage'
import DirectorAssistantPage from './pages/DirectorAssistantPage'
import EmotionDetectorPage from './pages/EmotionDetectorPage'
import CharacterRelationshipPage from './pages/CharacterRelationshipPage'
import CostumePlannerPage from './pages/CostumePlannerPage'
import PropManagerPage from './pages/PropManagerPage'
import ProfilePage from './pages/ProfilePage'
import RegisterPage from './pages/RegisterPage'
import SceneAnalysisPage from './pages/SceneAnalysisPage'
import ScreenplayEditorPage from './pages/ScreenplayEditorPage'
import StoryGeneratorPage from './pages/StoryGeneratorPage'
import {
  checkBackendHealth,
  createProject,
  fetchCurrentUser,
  fetchProjects,
  logoutUser,
  setUnauthorizedHandler,
} from './services/api'

const PUBLIC_PAGES = new Set(['landing', 'login', 'register', 'forgot-password'])

export default function App() {
  const [activePage, setActivePage] = useState('landing')
  const [currentUser, setCurrentUser] = useState(null)
  const [loadingAuth, setLoadingAuth] = useState(true)
  const [sessionNotice, setSessionNotice] = useState('')

  const [projects, setProjects] = useState([])
  const [activeProjectId, setActiveProjectId] = useState(null)
  const [sidebarOpen, setSidebarOpen] = useState(false)
  const [backendStatus, setBackendStatus] = useState('sample')
  const [projectsLoading, setProjectsLoading] = useState(false)
  const [projectsError, setProjectsError] = useState('')
  const [successMessage, setSuccessMessage] = useState('')

  const activeProject =
    projects.find((p) => p.id === activeProjectId) || projects[0] || null

  const loadProjects = useCallback(async () => {
    setProjectsLoading(true)
    setProjectsError('')
    try {
      const savedProjects = await fetchProjects()
      setProjects(savedProjects)
      setActiveProjectId((prev) => {
        if (prev && savedProjects.some((p) => p.id === prev)) return prev
        return savedProjects[0]?.id ?? null
      })
    } catch (err) {
      setProjectsError(err.message || 'Failed to load projects from backend.')
    } finally {
      setProjectsLoading(false)
    }
  }, [])

  useEffect(() => {
    setUnauthorizedHandler(() => {
      setCurrentUser(null)
      setProjects([])
      setActiveProjectId(null)
      setSessionNotice('Your session has expired. Please sign in again.')
      setActivePage((prev) => (PUBLIC_PAGES.has(prev) ? prev : 'login'))
    })
    return () => setUnauthorizedHandler(null)
  }, [])

  useEffect(() => {
    let cancelled = false

    checkBackendHealth()
      .then((data) => {
        if (!cancelled && data?.status === 'ok') setBackendStatus('ok')
      })
      .catch(() => {
        if (!cancelled) setBackendStatus('sample')
      })

    fetchCurrentUser()
      .then((user) => {
        if (cancelled) return
        setCurrentUser(user)
        if (user) {
          loadProjects()
        }
      })
      .catch(() => {
        if (!cancelled) setCurrentUser(null)
      })
      .finally(() => {
        if (!cancelled) setLoadingAuth(false)
      })

    return () => {
      cancelled = true
    }
  }, [loadProjects])

  function handleNavigate(nextPage) {
    if (!currentUser && !PUBLIC_PAGES.has(nextPage)) {
      setSessionNotice('Please sign in to access your studio workspace.')
      setActivePage('login')
      return
    }
    setSessionNotice('')
    setActivePage(nextPage)
  }

  function handleAuthSuccess(user) {
    setCurrentUser(user)
    setSessionNotice('')
    loadProjects()
    setActivePage('dashboard')
  }

  async function handleLogout() {
    try {
      await logoutUser()
    } catch {
      // Clear local state even if session already expired
    }
    setCurrentUser(null)
    setProjects([])
    setActiveProjectId(null)
    setSuccessMessage('')
    setSessionNotice('')
    setActivePage('landing')
  }

  async function handleCreateProject(projectPayload) {
    const result = await createProject(projectPayload)
    const created = result.project
    setProjects((prev) => [created, ...prev])
    setActiveProjectId(created.id)
    setSuccessMessage(`Project "${created.title}" was created and saved to SQLite.`)
    setActivePage('dashboard')
  }

  if (loadingAuth) {
    return (
      <div className="min-h-screen bg-[#07060b] text-zinc-100 flex flex-col items-center justify-center gap-4">
        <div className="w-12 h-12 rounded-2xl bg-gradient-to-br from-purple-600 to-violet-800 flex items-center justify-center border border-purple-400/30 animate-pulse">
          <ClapperIcon className="w-6 h-6 text-white" />
        </div>
        <p className="text-sm text-zinc-400">Checking studio session...</p>
      </div>
    )
  }

  if (activePage === 'landing') {
    return <LandingPage onNavigate={handleNavigate} currentUser={currentUser} />
  }

  if (activePage === 'login' || (!currentUser && !PUBLIC_PAGES.has(activePage))) {
    return (
      <LoginPage
        onAuthSuccess={handleAuthSuccess}
        onNavigate={handleNavigate}
        sessionNotice={sessionNotice}
      />
    )
  }

  if (activePage === 'register') {
    return (
      <RegisterPage
        onAuthSuccess={handleAuthSuccess}
        onNavigate={handleNavigate}
      />
    )
  }

  if (activePage === 'forgot-password') {
    return <ForgotPasswordPage onNavigate={handleNavigate} />
  }

  return (
    <div className="h-screen overflow-hidden bg-[#07060b] text-zinc-100 flex flex-col">
      <Navbar
        activeProject={activeProject}
        projects={projects}
        onSelectProject={(id) => setActiveProjectId(Number(id))}
        onNavigate={handleNavigate}
        onToggleSidebar={() => setSidebarOpen((v) => !v)}
        backendStatus={backendStatus}
        currentUser={currentUser}
        onLogout={handleLogout}
      />

      <div className="flex flex-1 min-h-0">
        <Sidebar
          activePage={activePage}
          onNavigate={handleNavigate}
          isOpen={sidebarOpen}
          onClose={() => setSidebarOpen(false)}
          activeProject={activeProject}
          currentUser={currentUser}
          onLogout={handleLogout}
        />

        <main
          className="flex-1 min-w-0 p-5 sm:p-8 lg:p-10 overflow-y-auto"
          style={{
            backgroundImage:
              "linear-gradient(rgba(7, 6, 11, 0.68), rgba(7, 6, 11, 0.76)), url('/images/studio-workspace-bg.jpg')",
            backgroundSize: 'cover',
            backgroundPosition: 'center',
            backgroundRepeat: 'no-repeat',
            backgroundAttachment: 'fixed',
          }}
        >
          <div className="max-w-6xl mx-auto">
            {activePage === 'dashboard' && (
              <DashboardPage
                projects={projects}
                activeProject={activeProject}
                onSelectProject={setActiveProjectId}
                onNavigate={handleNavigate}
                isLoading={projectsLoading}
                error={projectsError}
                successMessage={successMessage}
                onDismissSuccess={() => setSuccessMessage('')}
                onRetry={loadProjects}
              />
            )}
            {activePage === 'create' && (
              <CreateProjectPage
                onCreateProject={handleCreateProject}
                onCancel={() => handleNavigate('dashboard')}
              />
            )}
            {activePage === 'story' && (
              <StoryGeneratorPage activeProject={activeProject} />
            )}
            {activePage === 'screenplay' && (
              <ScreenplayEditorPage
                activeProject={activeProject}
                onNavigate={handleNavigate}
                onProjectsUpdated={loadProjects}
              />
            )}
            {activePage === 'characters' && (
              <CharacterManagementPage
                activeProject={activeProject}
                onNavigate={handleNavigate}
                onProjectsUpdated={loadProjects}
              />
            )}
            {activePage === 'analysis' && (
              <SceneAnalysisPage
                activeProject={activeProject}
                projects={projects}
                onSelectProject={setActiveProjectId}
                onNavigate={handleNavigate}
              />
            )}
            {activePage === 'planner' && (
              <ProductionPlannerPage
                activeProject={activeProject}
                projects={projects}
                onSelectProject={setActiveProjectId}
                onNavigate={handleNavigate}
                onProjectsUpdated={loadProjects}
              />
            )}
            {activePage === 'report' && (
              <ProductionReportPage
                activeProject={activeProject}
                projects={projects}
                onSelectProject={setActiveProjectId}
              />
            )}
            {activePage === 'vfx' && (
              <VfxAnalyzerPage
                activeProject={activeProject}
                projects={projects}
                onSelectProject={setActiveProjectId}
                onNavigate={handleNavigate}
              />
            )}
            {activePage === 'director' && (
              <DirectorAssistantPage
                activeProject={activeProject}
                projects={projects}
                onSelectProject={setActiveProjectId}
                onNavigate={handleNavigate}
              />
            )}
            {activePage === 'emotion' && (
              <EmotionDetectorPage
                activeProject={activeProject}
                projects={projects}
                onSelectProject={setActiveProjectId}
                onNavigate={handleNavigate}
              />
            )}
            {activePage === 'relationships' && (
              <CharacterRelationshipPage
                activeProject={activeProject}
                projects={projects}
                onSelectProject={setActiveProjectId}
                onNavigate={handleNavigate}
              />
            )}
            {activePage === 'costumes' && (
              <CostumePlannerPage
                activeProject={activeProject}
                projects={projects}
                onSelectProject={setActiveProjectId}
                onNavigate={handleNavigate}
              />
            )}
            {activePage === 'props' && (
              <PropManagerPage
                activeProject={activeProject}
                projects={projects}
                onSelectProject={setActiveProjectId}
                onNavigate={handleNavigate}
              />
            )}
            {activePage === 'profile' && (
              <ProfilePage
                user={currentUser}
                projectsCount={projects.length}
                onNavigate={handleNavigate}
                onLogout={handleLogout}
              />
            )}
          </div>
        </main>
      </div>
    </div>
  )
}
