import { KanbanSquare, Plus } from 'lucide-react'
import { useNavigate } from 'react-router'
import { Button, EmptyState, PageHeader } from '../components/ui'
import { shortDate, TRACKER_COLUMNS, useTracked, type JobState } from '../lib/feed'
import { useT, type MessageKey } from '../lib/i18n'

const dot: Partial<Record<JobState, string>> = {
  saved: 'bg-subtle',
  applied: 'bg-primary',
  test: 'bg-warning',
  interview: 'bg-[#8b5cf6]',
  offer: 'bg-success',
  rejected: 'bg-danger',
}

export function Tracker() {
  const t = useT()
  const navigate = useNavigate()
  const tracked = useTracked()

  if (!tracked.length) {
    return (
      <div className="mx-auto max-w-5xl px-8 py-7">
        <h1 className="text-[26px] font-semibold">{t('nav.tracker')}</h1>
        <EmptyState
          icon={<KanbanSquare />}
          text={t('empty.tracker')}
          action={
            <Button variant="secondary" onClick={() => navigate('/jobs')}>
              {t('empty.tracker.action')}
            </Button>
          }
        />
      </div>
    )
  }

  const inFlight = tracked.filter((j) => j.state !== 'saved' && j.state !== 'rejected').length

  return (
    <div className="flex h-full min-h-0 flex-col px-8 py-7">
      <PageHeader
        title={t('nav.tracker')}
        subtitle={t('tracker.subtitle', { n: inFlight })}
        actions={
          <Button size="sm" variant="secondary">
            <Plus size={15} strokeWidth={1.75} />
            {t('tracker.add')}
          </Button>
        }
      />
      <div className="grid min-h-0 flex-1 grid-cols-6 gap-3">
        {TRACKER_COLUMNS.map((state) => {
          const items = tracked.filter((j) => j.state === state)
          return (
            <section key={state} className="flex min-w-0 flex-col rounded-[10px] bg-hover p-2.5">
              <h2 className="mb-2.5 flex items-center gap-2 px-1 text-[13px] font-semibold">
                <span className={`size-2 rounded-full ${dot[state]}`} />
                {t(`state.${state}` as MessageKey)}
                <span className="ml-auto font-normal text-subtle">{items.length}</span>
              </h2>
              <div className="min-h-0 flex-1 space-y-2 overflow-y-auto">
                {items.map((j) => (
                  <button
                    key={j.id}
                    onClick={() => navigate(`/jobs?id=${j.id}`)}
                    className="block w-full rounded-[8px] border border-border bg-surface p-3 text-left shadow-[var(--shadow-card)] transition hover:shadow-[var(--shadow-card-hover)]"
                  >
                    <div className="truncate font-semibold">{j.company}</div>
                    <div className="truncate text-xs text-muted">{j.title}</div>
                    <div className={`mt-2 truncate text-xs ${state === 'test' || state === 'interview' ? 'font-medium text-warning' : 'text-subtle'}`}>
                      {j.note ?? (j.deadline ? t('tracker.deadline', { date: shortDate(j.deadline) }) : '')}
                    </div>
                  </button>
                ))}
                {!items.length && (
                  <p className="px-1 py-6 text-center text-xs text-subtle">{t('tracker.emptyColumn')}</p>
                )}
              </div>
            </section>
          )
        })}
      </div>
    </div>
  )
}
