import { Briefcase, Clock, ExternalLink, KanbanSquare, Sparkles, Sun } from 'lucide-react'
import { useState, type ReactNode } from 'react'
import { useNavigate } from 'react-router'
import { JobCard } from '../components/jobs/JobCard'
import {
  Button,
  Card,
  CompanyMark,
  DeadlinePill,
  EmptyState,
  PageHeader,
} from '../components/ui'
import { daysLeft, useFeed, useMemories, useTracked } from '../lib/feed'
import { useT, type MessageKey } from '../lib/i18n'
import { useSession } from '../lib/session'

function greetingKey(d: Date): MessageKey {
  const h = d.getHours()
  return h < 12 ? 'greeting.morning' : h < 18 ? 'greeting.afternoon' : 'greeting.evening'
}

function Stat({ icon, tone, value, label }: {
  icon: ReactNode
  tone: string
  value: number
  label: string
}) {
  return (
    <Card className="flex items-center gap-3.5">
      <span className={`grid size-10 place-items-center rounded-[10px] ${tone}`}>{icon}</span>
      <div>
        <div className="text-[22px] font-semibold leading-tight">{value}</div>
        <div className="text-[13px] text-muted">{label}</div>
      </div>
    </Card>
  )
}

export function Today() {
  const t = useT()
  const navigate = useNavigate()
  const user = useSession((s) => s.user)
  const feed = useFeed()
  const tracked = useTracked()
  const learned = useMemories().find((m) => m.type === 'learned' && !m.confirmed)
  const [learnedOpen, setLearnedOpen] = useState(true)
  const [now] = useState(() => new Date())

  const tail = user?.phone?.slice(-4)
  const closing = feed.jobs
    .filter((j) => {
      const d = daysLeft(j.deadline)
      return d !== null && d >= 0 && d <= 7
    })
    .sort((a, b) => (daysLeft(a.deadline) ?? 99) - (daysLeft(b.deadline) ?? 99))
  const soonCount = closing.filter((j) => (daysLeft(j.deadline) ?? 99) <= 3).length
  const active = tracked.filter((j) => ['applied', 'test', 'interview'].includes(j.state)).length
  const forYou = [...feed.jobs].sort((a, b) => b.score - a.score).slice(0, 6)
  const open = (id: string) => navigate(`/jobs?id=${id}`)

  const date = now.toLocaleDateString(undefined, { month: 'long', day: 'numeric', weekday: 'short' })

  return (
    <div className="mx-auto max-w-[1080px] px-8 py-7">
      <PageHeader
        title={`${t(greetingKey(now))}${tail ? ` · ${tail}` : ''}`}
        subtitle={
          feed.jobs.length
            ? `${date} · ${t('today.summary', { n: feed.newCount, m: closing.length })}`
            : date
        }
      />

      {!feed.jobs.length ? (
        <EmptyState icon={<Sun />} text={t('empty.today')} />
      ) : (
        <div className="animate-enter space-y-6">
          <div className="grid grid-cols-3 gap-3">
            <Stat
              icon={<Briefcase size={20} strokeWidth={1.75} />}
              tone="bg-primary-soft text-primary"
              value={feed.newCount}
              label={t('today.statNew')}
            />
            <Stat
              icon={<Clock size={20} strokeWidth={1.75} />}
              tone="bg-danger-soft text-danger"
              value={soonCount}
              label={t('today.statSoon')}
            />
            <Stat
              icon={<KanbanSquare size={20} strokeWidth={1.75} />}
              tone="bg-success-soft text-success"
              value={active}
              label={t('today.statActive')}
            />
          </div>

          {learned && learnedOpen && (
            <div className="flex items-center gap-3 rounded-[8px] border border-primary/20 bg-primary-soft px-3.5 py-3">
              <Sparkles size={18} strokeWidth={1.75} className="shrink-0 text-primary" />
              <span className="flex-1">{learned.text}</span>
              <Button size="sm" variant="secondary" onClick={() => setLearnedOpen(false)}>
                {t('learned.no')}
              </Button>
              <Button size="sm" onClick={() => setLearnedOpen(false)}>
                {t('learned.yes')}
              </Button>
            </div>
          )}

          {closing.length > 0 && (
            <section>
              <h2 className="mb-2.5 text-base font-semibold">{t('today.closing')}</h2>
              <Card className="divide-y divide-border p-0">
                {closing.slice(0, 5).map((j, i) => (
                  <div key={j.id} className="flex items-center gap-3 px-4 py-3">
                    <CompanyMark name={j.company} size={32} />
                    <button onClick={() => open(j.id)} className="min-w-0 flex-1 text-left">
                      <div className="truncate font-medium">
                        {j.company} · {j.title}
                      </div>
                      <div className="truncate text-xs text-muted">{j.cities.join('、')}</div>
                    </button>
                    <DeadlinePill deadline={j.deadline} />
                    {j.state === 'applied' ? (
                      <span className="w-[176px] text-right text-[13px] text-success">
                        {t('job.applied')}
                      </span>
                    ) : (
                      <div className="flex w-[176px] justify-end gap-2">
                        <Button size="sm" variant="secondary">
                          {t('job.markApplied')}
                        </Button>
                        <a
                          href={j.applyUrl}
                          target="_blank"
                          rel="noreferrer"
                          className={`inline-flex h-8 items-center gap-1.5 rounded-[8px] px-3.5 text-[13px] font-medium ${
                            i < 2
                              ? 'border border-black/10 border-b-black/25 bg-primary text-on-primary hover:brightness-110'
                              : 'border border-border border-b-border-strong bg-surface hover:bg-hover'
                          }`}
                        >
                          {t('job.apply')}
                          <ExternalLink size={13} strokeWidth={2} />
                        </a>
                      </div>
                    )}
                  </div>
                ))}
              </Card>
            </section>
          )}

          <section>
            <div className="mb-2.5 flex items-center justify-between">
              <h2 className="text-base font-semibold">{t('today.forYou')}</h2>
              <button onClick={() => navigate('/jobs')} className="text-[13px] text-primary hover:underline">
                {t('today.seeAll', { n: feed.total })}
              </button>
            </div>
            <div className="grid grid-cols-2 gap-3">
              {forYou.map((j) => (
                <JobCard key={j.id} job={j} onOpen={() => open(j.id)} />
              ))}
            </div>
          </section>
        </div>
      )}
    </div>
  )
}
