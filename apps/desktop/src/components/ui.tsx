import { Clock } from 'lucide-react'
import type { ButtonHTMLAttributes, InputHTMLAttributes, ReactNode } from 'react'
import { daysLeft, deadlineLevel, matchLevel, SAMPLE } from '../lib/feed'
import { useT } from '../lib/i18n'

type Variant = 'primary' | 'secondary' | 'ghost' | 'danger'
type Size = 'sm' | 'md'

// Fluent-style buttons: a slightly darker bottom edge gives the Windows 11 depth.
const variants: Record<Variant, string> = {
  primary:
    'border border-black/10 border-b-black/25 bg-primary text-on-primary hover:brightness-110 disabled:opacity-50',
  secondary:
    'border border-border border-b-border-strong bg-surface text-text hover:bg-hover disabled:text-subtle',
  ghost: 'text-muted hover:bg-hover hover:text-text',
  danger: 'text-danger hover:bg-danger-soft',
}

const sizes: Record<Size, string> = {
  sm: 'h-8 px-3.5 text-[13px]',
  md: 'h-9 px-4',
}

export function Button({
  variant = 'primary',
  size = 'md',
  className = '',
  ...props
}: ButtonHTMLAttributes<HTMLButtonElement> & { variant?: Variant; size?: Size }) {
  return (
    <button
      className={`inline-flex shrink-0 items-center justify-center gap-1.5 rounded-[8px] font-medium transition-colors duration-150 disabled:cursor-not-allowed ${sizes[size]} ${variants[variant]} ${className}`}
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
      className={`h-10 w-full rounded-[8px] border border-b-2 bg-surface px-3 text-text outline-none transition-colors duration-150 placeholder:text-subtle focus:border-b-primary ${invalid ? 'border-danger' : 'border-border border-b-border-strong'} ${className}`}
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
      <div className="grid size-14 place-items-center rounded-[14px] bg-primary-soft text-primary [&_svg]:size-7">
        {icon}
      </div>
      <p className="max-w-sm">{text}</p>
      {action}
    </div>
  )
}

/** Page title row with an optional subtitle and actions on the right. */
export function PageHeader({
  title,
  subtitle,
  actions,
}: {
  title: ReactNode
  subtitle?: ReactNode
  actions?: ReactNode
}) {
  return (
    <div className="mb-5 flex items-end justify-between gap-4">
      <div className="min-w-0">
        <h1 className="flex items-center gap-2 text-[26px] font-semibold leading-tight tracking-[-0.2px]">
          {title}
          <SampleBadge />
        </h1>
        {subtitle && <p className="mt-1 text-muted">{subtitle}</p>}
      </div>
      {actions && <div className="flex shrink-0 gap-2">{actions}</div>}
    </div>
  )
}

/** Marks screens that show dev sample data, so nobody mistakes it for real jobs. */
export function SampleBadge() {
  const t = useT()
  if (!SAMPLE) return null
  return (
    <span className="rounded-full border border-dashed border-border-strong px-2 py-0.5 text-[11px] font-normal tracking-normal text-subtle">
      {t('sample.badge')}
    </span>
  )
}

export type Tone = 'danger' | 'warning' | 'success' | 'primary' | 'muted'

const tones: Record<Tone, string> = {
  danger: 'bg-danger-soft text-danger',
  warning: 'bg-warning-soft text-warning',
  success: 'bg-success-soft text-success',
  primary: 'bg-primary-soft text-primary',
  muted: 'bg-neutral-soft text-muted',
}

export function Pill({
  tone = 'muted',
  icon,
  children,
  className = '',
}: {
  tone?: Tone
  icon?: ReactNode
  children: ReactNode
  className?: string
}) {
  return (
    <span
      className={`inline-flex h-[22px] shrink-0 items-center gap-1 whitespace-nowrap rounded-full px-2 text-xs font-medium ${tones[tone]} ${className}`}
    >
      {icon}
      {children}
    </span>
  )
}

export function NewBadge() {
  const t = useT()
  return (
    <span className="inline-flex h-[18px] items-center rounded-full bg-primary px-1.5 text-[11px] font-semibold text-on-primary">
      {t('job.new')}
    </span>
  )
}

/** "明天截止" style badge for a YYYY-MM-DD deadline. */
export function DeadlinePill({ deadline }: { deadline: string | null }) {
  const t = useT()
  const days = daysLeft(deadline)
  if (days === null) return null
  const text =
    days < 0
      ? t('deadline.passed')
      : days === 0
        ? t('deadline.today')
        : days === 1
          ? t('deadline.tomorrow')
          : t('deadline.inDays', { n: days })
  return (
    <Pill tone={deadlineLevel(days)} icon={<Clock size={12} strokeWidth={2} />}>
      {text}
    </Pill>
  )
}

export function MatchPill({ score }: { score: number }) {
  const t = useT()
  const level = matchLevel(score)
  const tone: Tone = level === 'high' ? 'success' : level === 'mid' ? 'primary' : 'muted'
  return <Pill tone={tone}>{t('job.match', { n: score })}</Pill>
}

/** Ring showing the match score, for the job detail header. */
export function MatchRing({ score, size = 64 }: { score: number; size?: number }) {
  const r = size / 2 - 5
  const c = 2 * Math.PI * r
  const color =
    matchLevel(score) === 'high'
      ? 'var(--success)'
      : matchLevel(score) === 'mid'
        ? 'var(--primary)'
        : 'var(--text-subtle)'
  return (
    <div className="relative grid shrink-0 place-items-center" style={{ width: size, height: size }}>
      <svg width={size} height={size} viewBox={`0 0 ${size} ${size}`} aria-hidden>
        <circle cx={size / 2} cy={size / 2} r={r} fill="none" stroke="var(--neutral-soft)" strokeWidth={6} />
        <circle
          cx={size / 2}
          cy={size / 2}
          r={r}
          fill="none"
          stroke={color}
          strokeWidth={6}
          strokeLinecap="round"
          strokeDasharray={c}
          strokeDashoffset={c * (1 - score / 100)}
          transform={`rotate(-90 ${size / 2} ${size / 2})`}
        />
      </svg>
      <b className="absolute text-[15px]">{score}%</b>
    </div>
  )
}

/** Square company mark: first character on a colour picked from the name. */
export function CompanyMark({ name, size = 36 }: { name: string; size?: number }) {
  let h = 0
  for (const ch of name) h = (h * 31 + ch.codePointAt(0)!) % 360
  return (
    <span
      aria-hidden
      className="grid shrink-0 place-items-center rounded-[9px] font-semibold text-white"
      style={{
        width: size,
        height: size,
        fontSize: Math.round(size * 0.39),
        background: `hsl(${h} 52% 50%)`,
      }}
    >
      {name.slice(0, 1)}
    </span>
  )
}
