import { FileText, PlusCircle } from 'lucide-react'
import type { ReactNode } from 'react'
import { EmptyState } from '../components/ui'
import { useT, type MessageKey } from '../lib/i18n'

// Screens whose APIs and designs land in later weeks (develop.md §16). Each shows its
// empty state from prototype.md §5 so navigation and layout can be reviewed now.

function Page({ title, children }: { title: MessageKey; children: ReactNode }) {
  const t = useT()
  return (
    <div className="mx-auto max-w-5xl px-8 py-7">
      <div className="flex items-center gap-3">
        <h1 className="text-[26px] font-semibold">{t(title)}</h1>
        <span className="rounded-full bg-primary-soft px-2 py-0.5 text-xs text-primary">
          {t('comingSoon')}
        </span>
      </div>
      {children}
    </div>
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

export function Sources() {
  const t = useT()
  return (
    <Page title="nav.sources">
      <EmptyState icon={<PlusCircle />} text={t('empty.sources')} />
    </Page>
  )
}
