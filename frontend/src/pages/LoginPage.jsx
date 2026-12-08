import { useState } from 'react'
import AuthStudioLayout from '../components/AuthStudioLayout'
import { ArrowRightIcon } from '../components/Icons'
import { loginUser } from '../services/api'

function MailOutlineIcon() {
  return (
    <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="1.75" className="w-4 h-4">
      <rect x="3" y="5" width="18" height="14" rx="2" />
      <path d="m3 7 9 6 9-6" strokeLinecap="round" strokeLinejoin="round" />
    </svg>
  )
}

function LockOutlineIcon() {
  return (
    <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="1.75" className="w-4 h-4">
      <rect x="5" y="11" width="14" height="10" rx="2" />
      <path d="M8 11V7a4 4 0 0 1 8 0v4" strokeLinecap="round" />
    </svg>
  )
}

function EyeIcon({ open }) {
  return open ? (
    <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="1.75" className="w-4 h-4">
      <path d="M2 12s3.5-7 10-7 10 7 10 7-3.5 7-10 7-10-7-10-7Z" />
      <circle cx="12" cy="12" r="3" />
    </svg>
  ) : (
    <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="1.75" className="w-4 h-4">
      <path d="M3 3l18 18" strokeLinecap="round" />
      <path d="M10.6 10.6a2 2 0 0 0 2.8 2.8" strokeLinecap="round" />
      <path d="M9.9 5.2A10.4 10.4 0 0 1 12 5c6.5 0 10 7 10 7a16.4 16.4 0 0 1-4.1 5.1M6.6 6.6A16.5 16.5 0 0 0 2 12s3.5 7 10 7a9.9 9.9 0 0 0 4.6-1.1" strokeLinecap="round" />
    </svg>
  )
}

export default function LoginPage({ onAuthSuccess, onNavigate, sessionNotice }) {
  const [email, setEmail] = useState('')
  const [password, setPassword] = useState('')
  const [rememberMe, setRememberMe] = useState(false)
  const [showPassword, setShowPassword] = useState(false)
  const [isSubmitting, setIsSubmitting] = useState(false)
  const [error, setError] = useState('')

  async function handleSubmit(e) {
    e.preventDefault()
    if (!email.trim() || !password) {
      setError('Please enter both your email address and password.')
      return
    }

    setIsSubmitting(true)
    setError('')
    try {
      const res = await loginUser({
        email: email.trim(),
        password,
        rememberMe,
      })
      onAuthSuccess(res.user)
    } catch (err) {
      setError(err.message || 'Invalid email or password.')
    } finally {
      setIsSubmitting(false)
    }
  }

  return (
    <AuthStudioLayout onNavigate={onNavigate}>
      <div className="space-y-1.5 mb-6">
        <h2 className="font-serif text-3xl font-semibold text-white tracking-tight">
          Welcome Back
        </h2>
        <p className="text-xs sm:text-[13px] text-[#C9C0C0] leading-relaxed">
          Sign in to access your film projects, screenplays, and production schedules.
        </p>
      </div>

      <form noValidate onSubmit={handleSubmit} className="space-y-4">
        {sessionNotice && !error && (
          <div className="rounded-xl border border-[#E9B76B]/45 bg-[#100B0C]/80 px-4 py-3 text-xs text-[#E9B76B]">
            {sessionNotice}
          </div>
        )}

        {error && (
          <div
            role="alert"
            className="rounded-xl border border-[#C65B9D]/60 bg-[#100B0C]/85 px-4 py-3 text-xs sm:text-sm text-rose-200"
          >
            {error}
          </div>
        )}

        <div>
          <label className="block text-[11px] font-semibold uppercase tracking-[0.12em] text-[#E9B76B] mb-2">
            Email Address
          </label>
          <div className="relative">
            <span className="pointer-events-none absolute left-3.5 top-1/2 -translate-y-1/2 text-[#C9C0C0]">
              <MailOutlineIcon />
            </span>
            <input
              type="email"
              required
              autoComplete="email"
              placeholder="director@studio.com"
              value={email}
              onChange={(e) => {
                setEmail(e.target.value)
                if (error) setError('')
              }}
              className="w-full rounded-xl border border-[#E9B76B]/30 bg-[#100B0C]/75 pl-10 pr-4 py-2.5 text-sm text-white placeholder-[#C9C0C0]/60 transition-colors focus:outline-none focus:border-[#E9B76B] focus:ring-1 focus:ring-[#E9B76B]/40"
            />
          </div>
        </div>

        <div>
          <label className="block text-[11px] font-semibold uppercase tracking-[0.12em] text-[#E9B76B] mb-2">
            Password
          </label>
          <div className="relative">
            <span className="pointer-events-none absolute left-3.5 top-1/2 -translate-y-1/2 text-[#C9C0C0]">
              <LockOutlineIcon />
            </span>
            <input
              type={showPassword ? 'text' : 'password'}
              required
              autoComplete="current-password"
              placeholder="Enter your password"
              value={password}
              onChange={(e) => {
                setPassword(e.target.value)
                if (error) setError('')
              }}
              className="w-full rounded-xl border border-[#E9B76B]/30 bg-[#100B0C]/75 pl-10 pr-11 py-2.5 text-sm text-white placeholder-[#C9C0C0]/60 transition-colors focus:outline-none focus:border-[#E9B76B] focus:ring-1 focus:ring-[#E9B76B]/40"
            />
            <button
              type="button"
              onClick={() => setShowPassword((v) => !v)}
              aria-label={showPassword ? 'Hide password' : 'Show password'}
              className="absolute right-3.5 top-1/2 -translate-y-1/2 text-[#C9C0C0] hover:text-[#E9B76B] cursor-pointer transition-colors"
            >
              <EyeIcon open={showPassword} />
            </button>
          </div>
        </div>

        <div className="flex items-center justify-between text-xs pt-0.5">
          <label className="inline-flex items-center gap-2 text-[#C9C0C0] cursor-pointer">
            <input
              type="checkbox"
              checked={rememberMe}
              onChange={(e) => setRememberMe(e.target.checked)}
              className="h-3.5 w-3.5 rounded border-[#E9B76B]/50 bg-[#100B0C] accent-[#9415E8]"
            />
            Remember me for 7 days
          </label>

          <button
            type="button"
            onClick={() => onNavigate('forgot-password')}
            className="text-[#9415E8] hover:text-[#E9B76B] font-medium cursor-pointer transition-colors"
          >
            Forgot Password?
          </button>
        </div>

        <button
          type="submit"
          disabled={isSubmitting}
          className="w-full mt-2 inline-flex items-center justify-center gap-2 rounded-xl px-5 py-3 text-sm font-semibold text-white cursor-pointer transition-all duration-200 hover:brightness-110 disabled:opacity-60 disabled:cursor-not-allowed shadow-[0_10px_28px_rgba(148,21,232,0.35)]"
          style={{
            background: 'linear-gradient(90deg, #9415E8 0%, #C65B9D 52%, #E9B76B 100%)',
          }}
        >
          {isSubmitting ? 'Signing In...' : 'Sign In'}
          {!isSubmitting && <ArrowRightIcon className="w-4 h-4" />}
        </button>

        <p className="text-center text-xs text-[#C9C0C0] pt-2">
          Don&apos;t have an account?{' '}
          <button
            type="button"
            onClick={() => onNavigate('register')}
            className="text-[#9415E8] hover:text-[#E9B76B] font-semibold cursor-pointer transition-colors"
          >
            Create Account
          </button>
        </p>
      </form>
    </AuthStudioLayout>
  )
}
