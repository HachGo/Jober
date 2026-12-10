import {
  BookUser,
  Briefcase,
  CircleDot,
  FileText,
  KanbanSquare,
  PlusCircle,
  Settings,
  Star,
} from 'lucide-react'
import { NavLink, Outlet } from 'react-router'
import { useT, type MessageKey } from '../lib/i18n'
import { useSession } from '../lib/session'
import { TitleBar } from './TitleBar'

const main: { to: string; key: MessageKey; icon: typeof Briefcase }[] = [
  { to: '/today', key: 'nav.today', icon: CircleDot },
  { to: '/jobs', key: 'nav.jobs', icon: Briefcase },
  { to: '/tracker', key: 'nav.tracker', icon: KanbanSquare },
  { to: '/resume', key: 'nav.resume', icon: FileText },
  { to: '/memory', key: 'nav.memory', icon: BookUser },
  { to: '/sources', key: 'nav.sources', icon: PlusCircle },
]

function NavItem({ to, label, icon: Icon }: { to: string; label: string; icon: typeof Briefcase }) {
  return (
    <NavLink
      to={to}
      title={label}
      className={({ isActive }) =>
        `flex h-9 items-center gap-3 rounded-[8px] px-3 transition-colors duration-150 max-[1100px]:justify-center max-[1100px]:px-0 ${
          isActive
            ? 'bg-primary-soft font-medium text-primary'
            : 'text-muted hover:bg-primary-soft/60 hover:text-text'
        }`
      }
    >
      <Icon size={18} strokeWidth={1.75} className="shrink-0" />
      <span className="max-[1100px]:hidden">{label}</span>
    </NavLink>
  )
}

export function AppShell() {
  const t = useT()
  const user = useSession((s) => s.user)
  return (
    <div className="flex h-full flex-col">
      <TitleBar />
      <div className="flex min-h-0 flex-1">
        <nav className="flex w-[200px] shrink-0 flex-col gap-1 border-r border-border bg-surface p-3 max-[1100px]:w-16">
          {main.map((n) => (
            <NavItem key={n.to} to={n.to} label={t(n.key)} icon={n.icon} />
          ))}
          <div className="flex-1" />
          <div className="my-2 border-t border-border" />
          {user?.plan !== 'vip' && (
            <button
              title={t('nav.vip')}
              className="flex h-9 items-center gap-3 rounded-[8px] px-3 font-medium text-[#B8860B] hover:bg-[#F5C542]/15 max-[1100px]:justify-center max-[1100px]:px-0"
            >
              <Star size={18} strokeWidth={1.75} />
              <span className="max-[1100px]:hidden">{t('nav.vip')}</span>
            </button>
          )}
          <NavItem to="/settings" label={t('nav.settings')} icon={Settings} />
        </nav>
        <main className="min-w-0 flex-1 overflow-y-auto">
          <Outlet />
        </main>
      </div>
    </div>
  )
}
