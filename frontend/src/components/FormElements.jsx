export function FormField({ label, hint, children, className = '' }) {
  return (
    <label className={`block space-y-1.5 ${className}`}>
      {label && (
        <span className="block text-xs font-medium uppercase tracking-wider text-zinc-400">
          {label}
        </span>
      )}
      {children}
      {hint && <span className="block text-xs text-zinc-500">{hint}</span>}
    </label>
  )
}

const controlBase =
  'w-full rounded-xl border border-zinc-800 bg-[#0d0b14] px-3.5 py-2.5 text-sm text-zinc-100 placeholder:text-zinc-500 focus:border-purple-500 focus:outline-none focus:ring-2 focus:ring-purple-500/20 transition-colors'

export function Input({ className = '', ...props }) {
  return <input className={`${controlBase} ${className}`} {...props} />
}

export function Textarea({ className = '', rows = 4, ...props }) {
  return <textarea rows={rows} className={`${controlBase} resize-y ${className}`} {...props} />
}

export function Select({ className = '', children, ...props }) {
  return (
    <select className={`${controlBase} cursor-pointer ${className}`} {...props}>
      {children}
    </select>
  )
}

export function Badge({ children, tone = 'purple', className = '' }) {
  const tones = {
    purple: 'bg-purple-500/15 text-purple-300 border-purple-500/30',
    emerald: 'bg-emerald-500/15 text-emerald-300 border-emerald-500/30',
    amber: 'bg-amber-500/15 text-amber-300 border-amber-500/30',
    zinc: 'bg-zinc-800/80 text-zinc-300 border-zinc-700',
  }

  return (
    <span
      className={`inline-flex items-center gap-1.5 rounded-full border px-2.5 py-0.5 text-xs font-medium ${tones[tone]} ${className}`}
    >
      {children}
    </span>
  )
}
