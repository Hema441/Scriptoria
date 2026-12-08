import { useEffect, useState } from 'react'
import Button from '../components/Button'
import { Badge, FormField, Input } from '../components/FormElements'
import { ClapperIcon } from '../components/Icons'
import {
  requestPasswordReset,
  resetPassword,
  verifyResetOtp,
} from '../services/api'

function getPasswordStrength(pw) {
  if (!pw) return { label: '', color: 'text-zinc-500' }
  const hasLen = pw.length >= 8
  const hasLetter = /[A-Za-z]/.test(pw)
  const hasNumber = /[0-9]/.test(pw)
  const hasSpecial = /[^A-Za-z0-9]/.test(pw)

  if (hasLen && hasLetter && hasNumber && (pw.length >= 12 || hasSpecial)) {
    return { label: 'Strong', color: 'text-emerald-400' }
  }
  if (hasLen && hasLetter && hasNumber) {
    return { label: 'Fair', color: 'text-purple-300' }
  }
  return { label: 'Weak', color: 'text-amber-400' }
}

export default function ForgotPasswordPage({ onNavigate }) {
  const [stage, setStage] = useState(1) // 1: Email, 2: Verify OTP, 3: Reset Password, 4: Done
  const [email, setEmail] = useState('')
  const [otp, setOtp] = useState('')
  const [resetToken, setResetToken] = useState('') // In-memory React state only
  const [newPassword, setNewPassword] = useState('')
  const [confirmPassword, setConfirmPassword] = useState('')
  const [showPassword, setShowPassword] = useState(false)

  const [cooldown, setCooldown] = useState(0)
  const [isSubmitting, setIsSubmitting] = useState(false)
  const [statusMessage, setStatusMessage] = useState('')
  const [error, setError] = useState('')

  const strength = getPasswordStrength(newPassword)

  useEffect(() => {
    if (cooldown <= 0) return undefined
    const timer = setInterval(() => {
      setCooldown((prev) => (prev > 1 ? prev - 1 : 0))
    }, 1000)
    return () => clearInterval(timer)
  }, [cooldown])

  async function handleSendOtp(e) {
    if (e) e.preventDefault()
    if (!email.trim()) {
      setError('Please enter your registered email address.')
      return
    }
    setIsSubmitting(true)
    setError('')
    setStatusMessage('')
    try {
      const res = await requestPasswordReset(email.trim())
      setStatusMessage(res.message)
      setCooldown(res.cooldownSeconds || 60)
      setStage(2)
    } catch (err) {
      if (err.retryAfter) setCooldown(err.retryAfter)
      setError(err.message || 'Unable to send verification code.')
    } finally {
      setIsSubmitting(false)
    }
  }

  async function handleVerifyOtp(e) {
    e.preventDefault()
    const cleanOtp = otp.replace(/\D/g, '').slice(0, 6)
    if (cleanOtp.length !== 6) {
      setError('Please enter the 6-digit verification code.')
      return
    }
    setIsSubmitting(true)
    setError('')
    setStatusMessage('')
    try {
      const res = await verifyResetOtp({ email: email.trim(), otp: cleanOtp })
      setResetToken(res.resetToken || '')
      setOtp('')
      setStatusMessage(res.message || 'Verification code confirmed.')
      setStage(3)
    } catch (err) {
      setError(err.message || 'Invalid verification code.')
    } finally {
      setIsSubmitting(false)
    }
  }

  async function handleResetPassword(e) {
    e.preventDefault()
    if (newPassword.length < 8 || !/[A-Za-z]/.test(newPassword) || !/[0-9]/.test(newPassword)) {
      setError('Password must be at least 8 characters with at least one letter and one number.')
      return
    }
    if (newPassword !== confirmPassword) {
      setError('Passwords do not match.')
      return
    }
    setIsSubmitting(true)
    setError('')
    setStatusMessage('')
    try {
      const res = await resetPassword({
        email: email.trim(),
        resetToken,
        newPassword,
        confirmPassword,
      })
      setResetToken('')
      setNewPassword('')
      setConfirmPassword('')
      setStatusMessage(res.message || 'Password reset successfully.')
      setStage(4)
    } catch (err) {
      setError(err.message || 'Unable to reset password.')
    } finally {
      setIsSubmitting(false)
    }
  }

  return (
    <div className="min-h-screen bg-[#07060b] text-zinc-100 flex flex-col items-center justify-center px-6 py-12 relative overflow-hidden">
      <div className="pointer-events-none absolute -top-40 left-1/2 -translate-x-1/2 h-[420px] w-[720px] rounded-full bg-purple-700/20 blur-[140px]" />

      <div className="relative z-10 w-full max-w-md space-y-6">
        <div className="text-center space-y-2">
          <button
            type="button"
            onClick={() => onNavigate('landing')}
            className="inline-flex items-center gap-2.5 cursor-pointer"
          >
            <div className="w-10 h-10 rounded-xl bg-gradient-to-br from-purple-600 to-violet-800 flex items-center justify-center border border-purple-400/30 shadow-lg shadow-purple-950/60">
              <ClapperIcon className="w-5 h-5 text-white" />
            </div>
            <span className="font-display text-xl font-bold tracking-wider text-white">
              SCRIPTORIA
            </span>
          </button>
          <h1 className="font-display text-2xl font-bold text-white pt-2">
            Reset Password
          </h1>
          <p className="text-sm text-zinc-400">
            Verify your identity with a 6-digit email verification code.
          </p>
        </div>

        <div className="rounded-2xl border border-zinc-800/90 bg-[#0d0b14]/95 p-6 sm:p-8 space-y-5 shadow-2xl">
          {/* Stage Indicator */}
          <div className="flex items-center justify-between text-xs">
            <Badge tone={stage === 1 ? 'purple' : 'emerald'}>1. Email</Badge>
            <Badge tone={stage === 2 ? 'purple' : stage > 2 ? 'emerald' : 'zinc'}>
              2. Verify OTP
            </Badge>
            <Badge tone={stage === 3 ? 'purple' : stage > 3 ? 'emerald' : 'zinc'}>
              3. New Password
            </Badge>
          </div>

          {statusMessage && (
            <div
              role="status"
              className="rounded-xl border border-emerald-500/40 bg-emerald-950/35 px-4 py-3 text-sm text-emerald-200"
            >
              {statusMessage}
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

          {/* Stage 1: Enter Email */}
          {stage === 1 && (
            <form noValidate onSubmit={handleSendOtp} className="space-y-5">
              <FormField label="Email Address">
                <Input
                  type="email"
                  required
                  autoComplete="email"
                  placeholder="director@studio.com"
                  value={email}
                  onChange={(e) => {
                    setEmail(e.target.value)
                    if (error) setError('')
                  }}
                />
              </FormField>

              <Button type="submit" className="w-full" size="lg" disabled={isSubmitting}>
                {isSubmitting ? 'Sending OTP...' : 'Send OTP'}
              </Button>
            </form>
          )}

          {/* Stage 2: Verify OTP */}
          {stage === 2 && (
            <form noValidate onSubmit={handleVerifyOtp} className="space-y-5">
              <p className="text-xs text-zinc-400 leading-relaxed">
                Enter the 6-digit code sent to{' '}
                <span className="text-zinc-200 font-medium">{email}</span>. The code expires
                in 5 minutes.
              </p>

              <FormField label="6-Digit Verification Code">
                <Input
                  type="text"
                  inputMode="numeric"
                  maxLength={6}
                  placeholder="000000"
                  value={otp}
                  onChange={(e) => {
                    setOtp(e.target.value.replace(/\D/g, '').slice(0, 6))
                    if (error) setError('')
                  }}
                  className="font-script text-center text-lg tracking-[0.4em]"
                />
              </FormField>

              <Button type="submit" className="w-full" size="lg" disabled={isSubmitting}>
                {isSubmitting ? 'Verifying...' : 'Verify OTP'}
              </Button>

              <div className="flex items-center justify-between text-xs pt-1">
                <button
                  type="button"
                  onClick={() => {
                    setStage(1)
                    setError('')
                    setStatusMessage('')
                  }}
                  className="text-zinc-400 hover:text-zinc-200 cursor-pointer"
                >
                  Change email
                </button>
                <button
                  type="button"
                  disabled={cooldown > 0 || isSubmitting}
                  onClick={() => handleSendOtp()}
                  className="text-purple-300 hover:text-purple-200 disabled:text-zinc-500 disabled:cursor-not-allowed cursor-pointer"
                >
                  {cooldown > 0 ? `Resend OTP in ${cooldown}s` : 'Resend OTP'}
                </button>
              </div>
            </form>
          )}

          {/* Stage 3: Reset Password */}
          {stage === 3 && (
            <form noValidate onSubmit={handleResetPassword} className="space-y-4">
              <FormField label="New Password">
                <div className="relative">
                  <Input
                    type={showPassword ? 'text' : 'password'}
                    required
                    autoComplete="new-password"
                    placeholder="Min 8 chars with letter & number"
                    value={newPassword}
                    onChange={(e) => {
                      setNewPassword(e.target.value)
                      if (error) setError('')
                    }}
                    className="pr-16"
                  />
                  <button
                    type="button"
                    onClick={() => setShowPassword((v) => !v)}
                    className="absolute right-3 top-1/2 -translate-y-1/2 text-xs text-purple-300 hover:text-purple-200 cursor-pointer"
                  >
                    {showPassword ? 'Hide' : 'Show'}
                  </button>
                </div>
                {newPassword && (
                  <span className={`block text-xs mt-1 ${strength.color}`}>
                    Password strength: {strength.label}
                  </span>
                )}
              </FormField>

              <FormField label="Confirm New Password">
                <Input
                  type={showPassword ? 'text' : 'password'}
                  required
                  autoComplete="new-password"
                  placeholder="Re-enter your new password"
                  value={confirmPassword}
                  onChange={(e) => {
                    setConfirmPassword(e.target.value)
                    if (error) setError('')
                  }}
                />
              </FormField>

              <Button type="submit" className="w-full" size="lg" disabled={isSubmitting}>
                {isSubmitting ? 'Resetting Password...' : 'Reset Password'}
              </Button>
            </form>
          )}

          {/* Stage 4: Success */}
          {stage === 4 && (
            <div className="space-y-4 text-center">
              <p className="text-sm text-zinc-300">
                Your Scriptoria password has been updated and all previous sessions have been
                signed out.
              </p>
              <Button className="w-full" size="lg" onClick={() => onNavigate('login')}>
                Continue to Sign In
              </Button>
            </div>
          )}

          <div className="flex items-center justify-between text-xs text-zinc-400 pt-2 border-t border-zinc-800/80">
            <button
              type="button"
              onClick={() => onNavigate('login')}
              className="text-purple-300 hover:text-purple-200 cursor-pointer"
            >
              ← Back to Sign In
            </button>
            <button
              type="button"
              onClick={() => onNavigate('register')}
              className="text-zinc-400 hover:text-zinc-200 cursor-pointer"
            >
              Create Account
            </button>
          </div>
        </div>
      </div>
    </div>
  )
}
