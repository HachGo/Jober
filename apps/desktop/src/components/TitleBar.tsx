import { Minus, Search, Square, X } from 'lucide-react'
import { useT } from '../lib/i18n'

// Custom title bar (prototype §2.4): the window has decorations off in Tauri.
const inTauri = '__TAURI_INTERNALS__' in window

async function win() {
  const { getCurrentWindow } = await import('@tauri-apps/api/window')
  return getCurrentWindow()
}

function WinButton({ label, onClick, children, danger }: {
  label: string
  onClick: () => void
  children: React.ReactNode
  danger?: boolean
}) {
  return (
    <button
      aria-label={label}
      onClick={onClick}
      className={`grid h-full w-12 place-items-center text-muted transition-colors ${danger ? 'hover:bg-[#c42b1c] hover:text-white' : 'hover:bg-primary-soft hover:text-text'}`}
    >
      {children}
    </button>
  )
}

export function TitleBar({ showSearch = true }: { showSearch?: boolean }) {
  const t = useT()
  return (
    <header
      data-tauri-drag-region
      className="flex h-11 shrink-0 select-none items-center gap-4 border-b border-border bg-surface pl-4"
    >
      <div data-tauri-drag-region className="flex w-44 items-center gap-2 font-semibold">
        <span className="size-2.5 rounded-full bg-primary" />
        job_get
      </div>
      {showSearch && (
        <button className="flex h-7 w-full max-w-md items-center gap-2 rounded-[8px] border border-border bg-bg px-3 text-xs text-muted hover:border-primary">
          <Search size={14} strokeWidth={1.75} />
          <span className="flex-1 text-left">{t('search.placeholder')}</span>
          <kbd className="font-sans">Ctrl+K</kbd>
        </button>
      )}
      <div data-tauri-drag-region className="h-full flex-1" />
      {inTauri && (
        <div className="flex h-full">
          <WinButton label="Minimize" onClick={async () => (await win()).minimize()}>
            <Minus size={16} strokeWidth={1.5} />
          </WinButton>
          <WinButton label="Maximize" onClick={async () => (await win()).toggleMaximize()}>
            <Square size={12} strokeWidth={1.5} />
          </WinButton>
          <WinButton label="Close" danger onClick={async () => (await win()).close()}>
            <X size={16} strokeWidth={1.5} />
          </WinButton>
        </div>
      )}
    </header>
  )
}
