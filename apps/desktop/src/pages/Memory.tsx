import { BookUser, Pencil, Sparkles, Trash2 } from 'lucide-react'
import { useState, type FormEvent } from 'react'
import { Button, EmptyState, Input, PageHeader } from '../components/ui'
import { useMemories, type MemoryItem, type MemoryType } from '../lib/feed'
import { useT, type MessageKey } from '../lib/i18n'

const groups: { type: MemoryType; accent: string }[] = [
  { type: 'hard_rule', accent: 'bg-danger' },
  { type: 'soft_pref', accent: 'bg-primary' },
  { type: 'instruction', accent: 'bg-warning' },
  { type: 'fact', accent: 'bg-success' },
]

export function Memory() {
  const t = useT()
  const initial = useMemories()
  const [items, setItems] = useState<MemoryItem[]>(initial)
  const [draft, setDraft] = useState('')

  const pending = items.filter((m) => !m.confirmed)

  function add(e: FormEvent) {
    e.preventDefault()
    const text = draft.trim()
    if (!text) return
    // POST /memories/parse decides the type once it lands; a plain preference until then.
    setItems((xs) => [...xs, { id: crypto.randomUUID(), type: 'soft_pref', text, source: 'user', confirmed: true }])
    setDraft('')
  }

  const remove = (id: string) => setItems((xs) => xs.filter((m) => m.id !== id))
  const confirm = (id: string) =>
    setItems((xs) => xs.map((m) => (m.id === id ? { ...m, type: 'hard_rule' as const, confirmed: true } : m)))

  return (
    <div className="mx-auto max-w-[820px] px-8 py-7">
      <PageHeader title={t('nav.memory')} subtitle={t('memory.subtitle')} />

      <form onSubmit={add} className="mb-6 flex gap-2">
        <Input
          value={draft}
          onChange={(e) => setDraft(e.target.value)}
          placeholder={t('memory.placeholder')}
          aria-label={t('memory.placeholder')}
        />
        <Button type="submit" className="h-10" disabled={!draft.trim()}>
          {t('memory.add')}
        </Button>
      </form>

      {!items.length ? (
        <EmptyState icon={<BookUser />} text={t('empty.memory')} />
      ) : (
        <div className="animate-enter space-y-6">
          {pending.map((m) => (
            <div key={m.id} className="flex items-center gap-3 rounded-[8px] border border-primary/20 bg-primary-soft px-3.5 py-3">
              <Sparkles size={18} strokeWidth={1.75} className="shrink-0 text-primary" />
              <div className="flex-1">
                <div className="text-xs font-medium text-primary">{t('memory.pending')}</div>
                {m.text}
              </div>
              <Button size="sm" variant="secondary" onClick={() => remove(m.id)}>
                {t('learned.no')}
              </Button>
              <Button size="sm" onClick={() => confirm(m.id)}>
                {t('learned.yes')}
              </Button>
            </div>
          ))}

          {groups.map(({ type, accent }) => {
            const rows = items.filter((m) => m.type === type && m.confirmed)
            if (!rows.length) return null
            return (
              <section key={type}>
                <h2 className="mb-1 flex items-center gap-2 text-[15px] font-semibold">
                  <span className={`h-3.5 w-[3px] rounded-full ${accent}`} />
                  {t(`memory.${type}` as MessageKey)}
                </h2>
                <p className="mb-2 text-xs text-muted">{t(`memory.${type}.hint` as MessageKey)}</p>
                <div className="divide-y divide-border overflow-hidden rounded-[10px] border border-border bg-surface">
                  {rows.map((m) => (
                    <div key={m.id} className="group flex min-h-12 items-center gap-3 px-4 py-2.5">
                      <span className="flex-1">{m.text}</span>
                      <span className="text-xs text-subtle">{t(`memory.source.${m.source}` as MessageKey)}</span>
                      <div className="flex opacity-0 transition-opacity group-focus-within:opacity-100 group-hover:opacity-100">
                        <button aria-label={t('memory.edit')} className="grid size-7 place-items-center rounded-[6px] text-muted hover:bg-hover hover:text-text">
                          <Pencil size={14} strokeWidth={1.75} />
                        </button>
                        <button
                          aria-label={t('memory.delete')}
                          onClick={() => remove(m.id)}
                          className="grid size-7 place-items-center rounded-[6px] text-muted hover:bg-danger-soft hover:text-danger"
                        >
                          <Trash2 size={14} strokeWidth={1.75} />
                        </button>
                      </div>
                    </div>
                  ))}
                </div>
              </section>
            )
          })}
        </div>
      )}
    </div>
  )
}
