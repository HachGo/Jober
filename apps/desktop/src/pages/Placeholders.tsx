import { BookUser, Briefcase, CircleDot, FileText, KanbanSquare, PlusCircle } from 'lucide-react'
import { useState, type ReactNode } from 'react'
import { useNavigate } from 'react-router'
import { Button, EmptyState } from '../components/ui'
import { useT, type MessageKey } from '../lib/i18n'
import { useSession } from '../lib/session'

// Screens whose APIs land in later weeks (develop.md §16). Each shows its empty state
// from prototype.md §5 so navigation and layout can be reviewed now.

function Page({ title, children }: { title: MessageKey; children: ReactNode }) {
  const t = useT()
  return (
    <div className="mx-auto max-w-5xl px-8 py-6">
      <div className="flex items-center gap-3">
        <h1 className="text-2xl font-semibold">{t(title)}</h1>
        <span className="rounded-full bg-primary-soft px-2 py-0.5 text-xs text-primary">
          {t('comingSoon')}
        </span>
      </div>
      {children}
    </div>
  )
}

function greetingKey(d: Date): MessageKey {
  const h = d.getHours()
  return h < 12 ? 'greeting.morning' : h < 18 ? 'greeting.afternoon' : 'greeting.evening'
}

export function Today() {
  const t = useT()
  const user = useSession((s) => s.user)
  const tail = user?.phone?.slice(-4)
  const [now] = useState(() => new Date())
  return (
    <div className="mx-auto max-w-5xl px-8 py-6">
      <h1 className="text-2xl font-semibold">
        {t(greetingKey(now))}
        {tail ? ` · ${tail}` : ''}
      </h1>
      <p className="text-muted">
        {now.toLocaleDateString(undefined, {
          weekday: 'short',
          month: 'short',
          day: 'numeric',
        })}
      </p>
      <EmptyState icon={<CircleDot />} text={t('empty.today')} />
    </div>
  )
}

export function Jobs() {
  const t = useT()
  const navigate = useNavigate()
  return (
    <Page title="nav.jobs">
      <EmptyState
        icon={<Briefcase />}
        text={t('empty.feed')}
        action={
          <Button variant="secondary" onClick={() => navigate('/memory')}>
            {t('empty.feed.action')}
          </Button>
        }
      />
    </Page>
  )
}

export function Tracker() {
  const t = useT()
  const navigate = useNavigate()
  return (
    <Page title="nav.tracker">
      <EmptyState
        icon={<KanbanSquare />}
        text={t('empty.tracker')}
        action={
          <Button variant="secondary" onClick={() => navigate('/jobs')}>
            {t('empty.tracker.action')}
          </Button>
        }
      />
    </Page>
  )
}

export function Resume() {
  const t = useT()
  return (
    <Page title="nav.resume">
      <EmptyState icon={<FileText />} text={t('empty.resume')} />
    </Page>
  )
}

export function Memory() {
  const t = useT()
  return (
    <Page title="nav.memory">
      <EmptyState icon={<BookUser />} text={t('empty.memory')} />
    </Page>
  )
}

export function Sources() {
  const t = useT()
  return (
    <Page title="nav.sources">
      <EmptyState icon={<PlusCircle />} text={t('empty.sources')} />
    </Page>
  )
}
