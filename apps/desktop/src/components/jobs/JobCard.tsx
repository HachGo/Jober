import type { FeedJob } from '../../lib/feed'
import { CompanyMark, DeadlinePill, MatchPill, NewBadge } from '../ui'

/**
 * A job at a glance: company, title, deadline and match, nothing else.
 * Everything more (cities, reason, sources) lives in the detail pane.
 */
export function JobCard({ job, onOpen }: { job: FeedJob; onOpen: () => void }) {
  return (
    <button
      onClick={onOpen}
      className="flex w-full items-center gap-3 rounded-[12px] border border-border bg-surface p-4 text-left shadow-[var(--shadow-card)] transition duration-150 hover:-translate-y-px hover:shadow-[var(--shadow-card-hover)]"
    >
      <CompanyMark name={job.company} />
      <div className="min-w-0 flex-1">
        <div className="flex items-center gap-2">
          <span className="truncate font-semibold">{job.title}</span>
          {job.isNew && <NewBadge />}
        </div>
        <div className="truncate text-[13px] text-muted">{job.company}</div>
      </div>
      <div className="flex flex-col items-end gap-1.5">
        <MatchPill score={job.score} />
        <DeadlinePill deadline={job.deadline} />
      </div>
    </button>
  )
}
