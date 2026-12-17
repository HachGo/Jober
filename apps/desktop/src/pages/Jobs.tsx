import {
  Bookmark,
  BookOpen,
  Briefcase,
  Check,
  ExternalLink,
  EyeOff,
  GraduationCap,
  Link2,
  MapPin,
  PenLine,
  Sparkles,
  X,
} from 'lucide-react'
import { useState, type ReactNode } from 'react'
import { useNavigate, useSearchParams } from 'react-router'
import {
  Button,
  Card,
  CompanyMark,
  DeadlinePill,
  EmptyState,
  MatchRing,
  NewBadge,
  SampleBadge,
} from '../components/ui'
import { daysLeft, matchLevel, useFeed, useMemories, type FeedJob } from '../lib/feed'
import { useT } from '../lib/i18n'

type Filter = 'all' | 'new' | 'soon'
type Sort = 'match' | 'deadline'

function Chip({ on, onClick, children }: { on: boolean; onClick: () => void; children: ReactNode }) {
  return (
    <button
      onClick={onClick}
      className={`h-7 rounded-full border px-3 text-xs transition-colors ${
        on
          ? 'border-primary bg-primary-soft font-medium text-primary'
          : 'border-border-strong bg-surface text-text hover:bg-hover'
      }`}
    >
      {children}
    </button>
  )
}

function ListItem({ job, active, onSelect }: { job: FeedJob; active: boolean; onSelect: () => void }) {
  const score = matchLevel(job.score)
  return (
    <button
      onClick={onSelect}
      aria-current={active || undefined}
      className={`relative flex w-full items-center gap-3 rounded-[8px] px-3 py-2.5 text-left transition-colors ${
        active
          ? 'bg-primary-soft before:absolute before:left-0 before:top-1/2 before:h-6 before:w-[3px] before:-translate-y-1/2 before:rounded-full before:bg-primary'
          : 'hover:bg-hover'
      }`}
    >
      <CompanyMark name={job.company} size={34} />
      <div className="min-w-0 flex-1">
        <div className="flex items-center gap-1.5">
          <span className="truncate font-medium">{job.title}</span>
          {job.isNew && <NewBadge />}
        </div>
        <div className="truncate text-xs text-muted">{job.company}</div>
      </div>
      <div className="flex flex-col items-end gap-1">
        <span
          className={`text-[13px] font-semibold ${
            score === 'high' ? 'text-success' : score === 'mid' ? 'text-primary' : 'text-muted'
          }`}
        >
          {job.score}%
        </span>
        <DeadlinePill deadline={job.deadline} />
      </div>
    </button>
  )
}

function Section({ icon, title, aside, children }: {
  icon: ReactNode
  title: string
  aside?: ReactNode
  children: ReactNode
}) {
  return (
    <Card>
      <div className="mb-2.5 flex items-center gap-2 text-[13px] font-semibold">
        <span className="text-muted">{icon}</span>
        {title}
        {aside && <span className="ml-auto text-xs font-normal text-subtle">{aside}</span>}
      </div>
      {children}
    </Card>
  )
}

function Detail({ job }: { job: FeedJob }) {
  const t = useT()
  const [saved, setSaved] = useState(job.state === 'saved')
  return (
    <div className="animate-enter space-y-3.5 p-6">
      <div className="flex items-start gap-4">
        <CompanyMark name={job.company} size={48} />
        <div className="min-w-0 flex-1">
          <h2 className="text-[22px] font-semibold leading-tight">{job.title}</h2>
          <div className="mt-0.5 text-muted">
            {job.company}
            {job.team ? ` · ${job.team}` : ''}
          </div>
          <div className="mt-2 flex flex-wrap items-center gap-x-4 gap-y-1.5 text-[13px] text-muted">
            <span className="flex items-center gap-1">
              <MapPin size={14} strokeWidth={1.75} />
              {job.cities.join('、')}
            </span>
            <span className="flex items-center gap-1">
              <GraduationCap size={14} strokeWidth={1.75} />
              {t('job.gradYear', { n: job.gradYear })} · {job.degree}
            </span>
            <DeadlinePill deadline={job.deadline} />
          </div>
        </div>
        <MatchRing score={job.score} />
      </div>

      <div className="flex flex-wrap gap-2">
        <a
          href={job.applyUrl}
          target="_blank"
          rel="noreferrer"
          className="inline-flex h-8 items-center gap-1.5 rounded-[8px] border border-black/10 border-b-black/25 bg-primary px-3.5 text-[13px] font-medium text-on-primary hover:brightness-110"
        >
          {t('job.applyOfficial')}
          <ExternalLink size={13} strokeWidth={2} />
        </a>
        <Button size="sm" variant="secondary">
          <PenLine size={14} strokeWidth={1.75} />
          {t('job.tailor')}
        </Button>
        <Button size="sm" variant="secondary" aria-pressed={saved} onClick={() => setSaved(!saved)}>
          <Bookmark size={14} strokeWidth={1.75} className={saved ? 'fill-primary text-primary' : ''} />
          {saved ? t('job.saved') : t('job.save')}
        </Button>
        <Button size="sm" variant="ghost">
          <EyeOff size={14} strokeWidth={1.75} />
          {t('job.hide')}
        </Button>
      </div>

      <Section icon={<Sparkles size={15} />} title={t('detail.summary')} aside={t('detail.aiGenerated')}>
        <ul className="list-disc space-y-1 pl-5">
          {job.summary.map((s) => (
            <li key={s}>{s}</li>
          ))}
        </ul>
      </Section>

      <Section icon={<Check size={15} />} title={t('detail.why')}>
        <p className="mb-2.5 text-muted">{job.reason}</p>
        <div className="flex flex-wrap gap-1.5">
          {job.matched.map((m) => (
            <span key={m} className="inline-flex h-6 items-center gap-1 rounded-[6px] bg-success-soft px-2 text-xs text-success">
              <Check size={12} strokeWidth={2.5} />
              {m}
            </span>
          ))}
          {job.missing.map((m) => (
            <span key={m} className="inline-flex h-6 items-center gap-1 rounded-[6px] bg-neutral-soft px-2 text-xs text-muted">
              <X size={12} strokeWidth={2.5} />
              {m}
            </span>
          ))}
        </div>
      </Section>

      {job.requirements && (
        <Section icon={<BookOpen size={15} />} title={t('detail.requirements')}>
          <p className="whitespace-pre-line text-[13px] leading-relaxed">{job.requirements}</p>
        </Section>
      )}

      {job.sources.length > 0 && (
        <Section icon={<Link2 size={15} />} title={t('detail.sources')}>
          <ul className="divide-y divide-border">
            {job.sources.map((s) => (
              <li key={s.url} className="flex items-center justify-between py-2 text-[13px]">
                <a href={s.url} target="_blank" rel="noreferrer" className="hover:text-primary hover:underline">
                  {s.name}
                </a>
                <span className="text-xs text-subtle">{t('detail.checked', { n: s.checkedHoursAgo })}</span>
              </li>
            ))}
          </ul>
        </Section>
      )}
    </div>
  )
}

export function Jobs() {
  const t = useT()
  const navigate = useNavigate()
  const feed = useFeed()
  const rules = useMemories().filter((m) => m.type === 'hard_rule')
  const [params, setParams] = useSearchParams()
  const [filter, setFilter] = useState<Filter>('all')
  const [sort, setSort] = useState<Sort>('match')

  if (!feed.jobs.length) {
    return (
      <div className="mx-auto max-w-5xl px-8 py-7">
        <h1 className="text-[26px] font-semibold">{t('nav.jobs')}</h1>
        <EmptyState
          icon={<Briefcase />}
          text={t('empty.feed')}
          action={
            <Button variant="secondary" onClick={() => navigate('/memory')}>
              {t('empty.feed.action')}
            </Button>
          }
        />
      </div>
    )
  }

  const soon = (j: FeedJob) => {
    const d = daysLeft(j.deadline)
    return d !== null && d >= 0 && d <= 7
  }
  const list = feed.jobs
    .filter((j) => (filter === 'new' ? j.isNew : filter === 'soon' ? soon(j) : true))
    .sort((a, b) =>
      sort === 'match'
        ? b.score - a.score
        : (daysLeft(a.deadline) ?? 999) - (daysLeft(b.deadline) ?? 999),
    )
  const selected = feed.jobs.find((j) => j.id === params.get('id')) ?? list[0]

  return (
    <div className="flex h-full min-h-0">
      <div className="flex w-[420px] shrink-0 flex-col border-r border-border max-[1100px]:w-[360px]">
        <div className="space-y-3 px-5 pb-3 pt-6">
          <div className="flex items-center justify-between">
            <h1 className="flex items-center gap-2 text-[22px] font-semibold">
              {t('nav.jobs')}
              <SampleBadge />
            </h1>
            <select
              value={sort}
              onChange={(e) => setSort(e.target.value as Sort)}
              aria-label={t('jobs.sort')}
              className="h-8 rounded-[8px] border border-border border-b-border-strong bg-surface px-2 text-[13px]"
            >
              <option value="match">{t('jobs.sort.match')}</option>
              <option value="deadline">{t('jobs.sort.deadline')}</option>
            </select>
          </div>
          <div className="flex flex-wrap gap-1.5">
            <Chip on={filter === 'all'} onClick={() => setFilter('all')}>
              {t('jobs.filter.all', { n: feed.total })}
            </Chip>
            <Chip on={filter === 'new'} onClick={() => setFilter('new')}>
              {t('jobs.filter.new', { n: feed.jobs.filter((j) => j.isNew).length })}
            </Chip>
            <Chip on={filter === 'soon'} onClick={() => setFilter('soon')}>
              {t('jobs.filter.soon', { n: feed.jobs.filter(soon).length })}
            </Chip>
          </div>
          {rules.length > 0 && (
            <p className="truncate text-xs text-muted">
              {t('jobs.rules', { rules: rules.map((r) => r.text).join(' · ') })}{' '}
              <button onClick={() => navigate('/memory')} className="text-primary hover:underline">
                {t('jobs.editRules')}
              </button>
            </p>
          )}
        </div>
        <div className="min-h-0 flex-1 space-y-0.5 overflow-y-auto px-2.5 pb-4">
          {list.map((j) => (
            <ListItem
              key={j.id}
              job={j}
              active={j.id === selected?.id}
              onSelect={() => setParams({ id: j.id }, { replace: true })}
            />
          ))}
        </div>
      </div>
      <div className="min-w-0 flex-1 overflow-y-auto">
        {selected ? <Detail key={selected.id} job={selected} /> : null}
      </div>
    </div>
  )
}
