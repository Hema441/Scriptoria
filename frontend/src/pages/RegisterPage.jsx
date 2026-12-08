import { useState } from 'react'
import AuthStudioLayout from '../components/AuthStudioLayout'
import { ArrowRightIcon } from '../components/Icons'
import { registerUser } from '../services/api'

const EMAIL_PATTERN = /^[^@\s]+@[^@\s]+\.[^@\s]+$/

function getPasswordStrength(pw) {
  if (!pw) return { label: '', color: 'text-[#C9C0C0]' }
  const hasLen = pw.length >= 8
  const hasLetter = /[A-Za-z]/.test(pw)
  const hasNumber = /[0-9]/.test(pw)
  const hasSpecial = /[^A-Za-z0-9]/.test(pw)

  if (hasLen && hasLetter && hasNumber && (pw.length >= 12 || hasSpecial)) {
    return { label: 'Strong', color: 'text-[#E9B76B]' }
  }
  if (hasLen && hasLetter && hasNumber) {
    return { label: 'Fair', color: 'text-[#C65B9D]' }
  }
  return { label: 'Weak', color: 'text-rose-300' }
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

export default function RegisterPage({ onAuthSuccess, onNavigate }) {
  const [form, setForm] = useState({
    fullName: '',
    email: '',
    password: '',
    confirmPassword: '',
  })
  const [showPassword, setShowPassword] = useState(false)
  const [fieldErrors, setFieldErrors] = useState({})
  const [submitError, setSubmitError] = useState('')
  const [isSubmitting, setIsSubmitting] = useState(false)

  const strength = getPasswordStrength(form.password)

  function handleChange(field, value) {
    setForm((prev) => ({ ...prev, [field]: value }))
    if (fieldErrors[field]) {
      setFieldErrors((prev) => ({ ...prev, [field]: '' }))
    }
    if (submitError) setSubmitError('')
  }

  function validate() {
    const errors = {}
    if (!form.fullName.trim()) {
      errors.fullName = 'Full name is required.'
    }
    const email = form.email.trim().toLowerCase()
    if (!email) {
      errors.email = 'Email address is required.'
    } else if (!EMAIL_PATTERN.test(email)) {
      errors.email = 'Please enter a valid email address.'
    }
    if (!form.password) {
      errors.password = 'Password is required.'
    } else if (form.password.length < 8) {
      errors.password = 'Password must be at least 8 characters long.'
    } else if (!/[A-Za-z]/.test(form.password)) {
      errors.password = 'Password must contain at least one letter.'
    } else if (!/[0-9]/.test(form.password)) {
      errors.password = 'Password must contain at least one number.'
    }
    if (!form.confirmPassword) {
      errors.confirmPassword = 'Please confirm your password.'
    } else if (form.password !== form.confirmPassword) {
      errors.confirmPassword = 'Passwords do not match.'
    }
    return errors
  }

  async function handleSubmit(e) {
    e.preventDefault()
    const errors = validate()
    if (Object.keys(errors).length > 0) {
      setFieldErrors(errors)
      setSubmitError('Please fix the highlighted fields.')
      return
    }

    setIsSubmitting(true)
    setSubmitError('')
    try {
      const res = await registerUser({
        fullName: form.fullName.trim(),
        email: form.email.trim(),
        password: form.password,
        confirmPassword: form.confirmPassword,
      })
      onAuthSuccess(res.user)
    } catch (err) {
      if (err.fieldErrors && Object.keys(err.fieldErrors).length > 0) {
        setFieldErrors(err.fieldErrors)
      }
      setSubmitError(err.message || 'Registration failed. Please try again.')
    } finally {
      setIsSubmitting(false)
    }
  }

  const inputBase =
    'w-full rounded-xl border bg-[#100B0C]/75 px-3.5 py-2 text-sm text-white placeholder-[#C9C0C0]/60 transition-colors focus:outline-none focus:border-[#E9B76B] focus:ring-1 focus:ring-[#E9B76B]/40'

  return (
    <AuthStudioLayout onNavigate={onNavigate}>
      <div className="space-y-1 mb-4">
        <h2 className="font-serif text-2xl sm:text-3xl font-semibold text-white tracking-tight">
          Create Your Account
        </h2>
        <p className="text-xs sm:text-[13px] text-[#C9C0C0] leading-relaxed">
          Set up your studio profile to start crafting stories, screenplays, and schedules.
        </p>
      </div>

      <form noValidate onSubmit={handleSubmit} className="space-y-3">
        {submitError && (
          <div
            role="alert"
            className="rounded-xl border border-[#C65B9D]/60 bg-[#100B0C]/85 px-3.5 py-2.5 text-xs text-rose-200"
          >
            {submitError}
          </div>
        )}

        <div>
          <label className="block text-[11px] font-semibold uppercase tracking-[0.12em] text-[#E9B76B] mb-1.5">
            Full Name *
          </label>
          <input
            required
            autoComplete="name"
            placeholder="e.g., Arjun Rao"
            value={form.fullName}
            onChange={(e) => handleChange('fullName', e.target.value)}
            className={`${inputBase} ${fieldErrors.fullName ? 'border-[#C65B9D]' : 'border-[#E9B76B]/30'}`}
          />
          {fieldErrors.fullName && (
            <span className="block text-[11px] text-rose-300 mt-1">
              {fieldErrors.fullName}
            </span>
          )}
        </div>

        <div>
          <label className="block text-[11px] font-semibold uppercase tracking-[0.12em] text-[#E9B76B] mb-1.5">
            Email Address *
          </label>
          <input
            type="email"
            required
            autoComplete="email"
            placeholder="director@studio.com"
            value={form.email}
            onChange={(e) => handleChange('email', e.target.value)}
            className={`${inputBase} ${fieldErrors.email ? 'border-[#C65B9D]' : 'border-[#E9B76B]/30'}`}
          />
          {fieldErrors.email && (
            <span className="block text-[11px] text-rose-300 mt-1">{fieldErrors.email}</span>
          )}
        </div>

        <div>
          <label className="block text-[11px] font-semibold uppercase tracking-[0.12em] text-[#E9B76B] mb-1.5">
            Password *
          </label>
          <div className="relative">
            <input
              type={showPassword ? 'text' : 'password'}
              required
              autoComplete="new-password"
              placeholder="Min 8 chars with letter & number"
              value={form.password}
              onChange={(e) => handleChange('password', e.target.value)}
              className={`${inputBase} pr-10 ${fieldErrors.password ? 'border-[#C65B9D]' : 'border-[#E9B76B]/30'}`}
            />
            <button
              type="button"
              onClick={() => setShowPassword((v) => !v)}
              aria-label={showPassword ? 'Hide password' : 'Show password'}
              className="absolute right-3 top-1/2 -translate-y-1/2 text-[#C9C0C0] hover:text-[#E9B76B] cursor-pointer transition-colors"
            >
              <EyeIcon open={showPassword} />
            </button>
          </div>
          {form.password && (
            <span className={`block text-[11px] mt-1 ${strength.color}`}>
              Password strength: {strength.label}
            </span>
          )}
          {fieldErrors.password && (
            <span className="block text-[11px] text-rose-300 mt-1">
              {fieldErrors.password}
            </span>
          )}
        </div>

        <div>
          <label className="block text-[11px] font-semibold uppercase tracking-[0.12em] text-[#E9B76B] mb-1.5">
            Confirm Password *
          </label>
          <div className="relative">
            <input
              type={showPassword ? 'text' : 'password'}
              required
              autoComplete="new-password"
              placeholder="Re-enter your password"
              value={form.confirmPassword}
              onChange={(e) => handleChange('confirmPassword', e.target.value)}
              className={`${inputBase} pr-10 ${fieldErrors.confirmPassword ? 'border-[#C65B9D]' : 'border-[#E9B76B]/30'}`}
            />
            <button
              type="button"
              onClick={() => setShowPassword((v) => !v)}
              aria-label={showPassword ? 'Hide password' : 'Show password'}
              className="absolute right-3 top-1/2 -translate-y-1/2 text-[#C9C0C0] hover:text-[#E9B76B] cursor-pointer transition-colors"
            >
              <EyeIcon open={showPassword} />
            </button>
          </div>
          {fieldErrors.confirmPassword && (
            <span className="block text-[11px] text-rose-300 mt-1">
              {fieldErrors.confirmPassword}
            </span>
          )}
        </div>

        <button
          type="submit"
          disabled={isSubmitting}
          className="w-full mt-2 inline-flex items-center justify-center gap-2 rounded-xl px-5 py-2.5 text-sm font-semibold text-white cursor-pointer transition-all duration-200 hover:brightness-110 disabled:opacity-60 disabled:cursor-not-allowed shadow-[0_10px_28px_rgba(148,21,232,0.35)]"
          style={{
            background: 'linear-gradient(90deg, #9415E8 0%, #C65B9D 52%, #E9B76B 100%)',
          }}
        >
          {isSubmitting ? 'Creating Account...' : 'Create Account'}
          {!isSubmitting && <ArrowRightIcon className="w-4 h-4" />}
        </button>

        <p className="text-center text-xs text-[#C9C0C0] pt-1">
          Already have an account?{' '}
          <button
            type="button"
            onClick={() => onNavigate('login')}
            className="text-[#9415E8] hover:text-[#E9B76B] font-semibold cursor-pointer transition-colors"
          >
            Sign In
          </button>
        </p>
      </form>
    </AuthStudioLayout>
  )
}
