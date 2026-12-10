import type { ButtonHTMLAttributes, InputHTMLAttributes, ReactNode } from 'react'

type Variant = 'primary' | 'secondary' | 'ghost' | 'danger'

const variants: Record<Variant, string> = {
  primary: 'bg-primary text-white hover:brightness-110 disabled:opacity-50',
  secondary:
    'border border-border bg-surface text-text hover:bg-primary-soft disabled:text-muted',
  ghost: 'text-muted hover:bg-primary-soft hover:text-text',
  danger: 'text-danger hover:bg-danger/10',
}

export function Button({
  variant = 'primary',
  className = '',
  ...props
}: ButtonHTMLAttributes<HTMLButtonElement> & { variant?: Variant }) {
  return (
    <button
      className={`inline-flex h-9 items-center justify-center gap-2 rounded-[8px] px-4 font-medium transition-colors duration-150 disabled:cursor-not-allowed ${variants[variant]} ${className}`}
      {...props}
    />
  )
}

export function Input({
  className = '',
  invalid,
  ...props
}: InputHTMLAttributes<HTMLInputElement> & { invalid?: boolean }) {
  return (
    <input
      aria-invalid={invalid || undefined}
      className={`h-10 w-full rounded-[8px] border bg-surface px-3 text-text outline-none transition-colors duration-150 placeholder:text-muted focus:border-primary ${invalid ? 'border-danger' : 'border-border'} ${className}`}
      {...props}
    />
  )
}

export function FieldError({ children }: { children?: ReactNode }) {
  if (!children) return null
  return (
    <p role="alert" className="mt-1 text-xs text-danger">
      {children}
    </p>
  )
}

export function Card({ className = '', children }: { className?: string; children: ReactNode }) {
  return (
    <div
      className={`rounded-[12px] border border-border bg-surface p-4 shadow-[var(--shadow-card)] ${className}`}
    >
      {children}
    </div>
  )
}

export function EmptyState({
  icon,
  text,
  action,
}: {
  icon: ReactNode
  text: string
  action?: ReactNode
}) {
  return (
    <div className="animate-enter flex flex-col items-center justify-center gap-3 py-24 text-center text-muted">
      <div className="text-primary [&_svg]:size-8">{icon}</div>
      <p className="max-w-sm">{text}</p>
      {action}
    </div>
  )
}
