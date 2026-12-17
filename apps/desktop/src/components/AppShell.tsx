import {
  BookUser,
  Briefcase,
  FileText,
  KanbanSquare,
  PlusCircle,
  Settings,
  Star,
  Sun,
} from 'lucide-react'
import { NavLink, Outlet } from 'react-router'
import { useFeed } from '../lib/feed'
import { useT, type MessageKey } from '../lib/i18n'
import { useSession } from '../lib/session'
import { TitleBar } from './TitleBar'

const main: { to: string; key: MessageKey; icon: typeof Briefcase }[] = [
  { to: '/today', key: 'nav.today', icon: Sun },
  { to: '/jobs', key: 'nav.jobs', icon: Briefcase },
  { to: '/tracker', key: 'nav.tracker', icon: KanbanSquare },
  { to: '/resume', key: 'nav.resume', icon: FileText },
  { to: '/memory', key: 'nav.memory', icon: BookUser },
  { to: '/sources', key: 'nav.sources', icon: PlusCircle },
]

function NavItem({
  to,
  label,
  icon: Icon,
  badge,
}: {
  to: string
  label: string
  icon: typeof Briefcase
  badge?: number
}) {
  return (
    <NavLink
      to={to}
      title={label}
      className={({ isActive }) =>
        `relative flex h-9 items-center gap-3 rounded-[8px] px-3 transition-colors duration-150 max-[1100px]:justify-center max-[1100px]:px-0 ${
          isActive
            ? 'bg-selected font-medium text-text shadow-[0_0_0_1px_var(--border)] before:absolute before:left-0 before:top-2.5 before:h-4 before:w-[3px] before:rounded-full before:bg-primary'
            : 'text-muted hover:bg-hover hover:text-text'
        }`
      }
    >
      {({ isActive }) => (
        <>
          <Icon
            size={18}
            strokeWidth={1.75}
            className={`shrink-0 ${isActive ? 'text-primary' : ''}`}
          />
          <span className="max-[1100px]:hidden">{label}</span>
          {badge ? (
            <span className="ml-auto grid h-[18px] min-w-5 place-items-center rounded-full bg-primary px-1.5 text-[11px] text-on-primary max-[1100px]:absolute max-[1100px]:right-1 max-[1100px]:top-0.5 max-[1100px]:min-w-4 max-[1100px]:px-1">
              {badge}
            </span>
          ) : null}
        </>
      )}
    </NavLink>
  )
}

export function AppShell() {
  const t = useT()
  const user = useSession((s) => s.user)
  const { newCount } = useFeed()
  const badges: Record<string, number | undefined> = { '/jobs': newCount || undefined }
  return (
    <div className="flex h-full flex-col">
      <TitleBar />
      <div className="flex min-h-0 flex-1">
        <nav className="flex w-[208px] shrink-0 flex-col gap-0.5 px-2.5 pb-3 pt-1 max-[1100px]:w-16">
          {main.map((n) => (
            <NavItem key={n.to} to={n.to} label={t(n.key)} icon={n.icon} badge={badges[n.to]} />
          ))}
          <div className="flex-1" />
          <div className="mx-2 my-2 border-t border-border" />
          {user?.plan !== 'vip' && (
            <button
              title={t('nav.vip')}
              className="flex h-9 items-center gap-3 rounded-[8px] px-3 font-medium text-warning hover:bg-hover max-[1100px]:justify-center max-[1100px]:px-0"
            >
              <Star size={18} strokeWidth={1.75} />
              <span className="max-[1100px]:hidden">{t('nav.vip')}</span>
            </button>
          )}
          <NavItem to="/settings" label={t('nav.settings')} icon={Settings} />
        </nav>
        {/* The content layer: a rounded sheet over the mica backdrop. */}
        <main className="min-w-0 flex-1 overflow-y-auto rounded-tl-[12px] border-l border-t border-border bg-layer">
          <Outlet />
        </main>
      </div>
    </div>
  )
}
