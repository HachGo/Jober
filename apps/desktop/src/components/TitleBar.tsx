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
      className={`grid h-full w-12 place-items-center text-muted transition-colors ${danger ? 'hover:bg-[#c42b1c] hover:text-white' : 'hover:bg-hover hover:text-text'}`}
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
      className="flex h-12 shrink-0 select-none items-center gap-4 pl-4"
    >
      <div data-tauri-drag-region className="flex w-[180px] items-center gap-2.5 font-semibold max-[1100px]:w-auto">
        <span className="grid size-[22px] place-items-center rounded-[6px] bg-gradient-to-br from-[#5b6cf0] to-[#3f51d8] text-xs font-bold text-white shadow-[0_1px_2px_rgb(63_81_216/0.4)]">
          J
        </span>
        job_get
      </div>
      {showSearch && (
        <button className="flex h-8 w-full max-w-[420px] items-center gap-2 rounded-[8px] border border-border border-b-border-strong bg-surface/70 px-2.5 text-[13px] text-subtle hover:bg-surface">
          <Search size={15} strokeWidth={1.75} />
          <span className="flex-1 text-left">{t('search.placeholder')}</span>
          <kbd className="rounded-[4px] border border-border px-1.5 font-sans text-[11px]">Ctrl K</kbd>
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
