import { useQuery } from '@tanstack/react-query'
import type { ReactNode } from 'react'
import { useNavigate } from 'react-router'
import { Button, Card } from '../components/ui'
import { api, post } from '../lib/api'
import { useT, type MessageKey } from '../lib/i18n'
import { usePrefs, type Locale, type Theme } from '../lib/prefs'
import { useSession, type User } from '../lib/session'

interface Usage {
  feature: string
  period: string
  limit: number | null
  used: number
}

function Row({ label, children }: { label: string; children: ReactNode }) {
  return (
    <div className="flex min-h-14 items-center justify-between gap-4 border-b border-border py-2 last:border-0">
      <span>{label}</span>
      <div className="flex items-center gap-2">{children}</div>
    </div>
  )
}

function Segmented<T extends string>({
  value,
  options,
  onChange,
}: {
  value: T
  options: { value: T; label: string }[]
  onChange: (v: T) => void
}) {
  return (
    <div role="radiogroup" className="flex rounded-[8px] border border-border border-b-border-strong bg-surface p-0.5">
      {options.map((o) => (
        <button
          key={o.value}
          role="radio"
          aria-checked={value === o.value}
          onClick={() => onChange(o.value)}
          className={`h-7 rounded-[6px] px-3 text-xs transition-colors ${value === o.value ? 'bg-primary text-on-primary' : 'text-muted hover:text-text'}`}
        >
          {o.label}
        </button>
      ))}
    </div>
  )
}

export function Settings() {
  const t = useT()
  const navigate = useNavigate()
  const { refreshToken, clear } = useSession()
  const { theme, setTheme, locale, setLocale } = usePrefs()

  const me = useQuery({ queryKey: ['me'], queryFn: () => api<User>('/me') })
  const usage = useQuery({ queryKey: ['me', 'usage'], queryFn: () => api<Usage[]>('/me/usage') })

  async function logout() {
    if (refreshToken) await post('/auth/logout', { refresh_token: refreshToken }).catch(() => {})
    clear()
    navigate('/login', { replace: true })
  }

  async function deleteAccount() {
    if (!window.confirm(t('settings.deleteConfirm'))) return
    await api('/me', { method: 'DELETE' })
    clear()
    navigate('/login', { replace: true })
  }

  return (
    <div className="mx-auto max-w-3xl space-y-6 px-8 py-7">
      <h1 className="text-[26px] font-semibold">{t('nav.settings')}</h1>

      <section>
        <h2 className="mb-2 text-[15px] font-semibold">{t('settings.account')}</h2>
        <Card>
          <Row label={t('settings.phone')}>{me.data?.phone ?? '—'}</Row>
          <Row label={t('settings.plan')}>
            {me.data?.plan === 'vip' ? t('settings.plan.vip') : t('settings.plan.free')}
          </Row>
          <Row label={t('settings.usage')}>
            <div className="text-right text-xs">
              {usage.data?.map((u) => (
                <div key={u.feature}>
                  {t(`usage.${u.feature}` as MessageKey)}: {u.used} /{' '}
                  {u.limit ?? t('usage.unlimited')}
                </div>
              ))}
            </div>
          </Row>
          <div className="flex justify-between pt-3">
            <Button variant="danger" onClick={deleteAccount}>
              {t('settings.delete')}
            </Button>
            <Button variant="secondary" onClick={logout}>
              {t('settings.logout')}
            </Button>
          </div>
        </Card>
      </section>

      <section>
        <h2 className="mb-2 text-[15px] font-semibold">{t('settings.appearance')}</h2>
        <Card>
          <Row label={t('settings.theme')}>
            <Segmented<Theme>
              value={theme}
              onChange={setTheme}
              options={[
                { value: 'light', label: t('settings.theme.light') },
                { value: 'dark', label: t('settings.theme.dark') },
                { value: 'system', label: t('settings.theme.system') },
              ]}
            />
          </Row>
          <Row label={t('settings.language')}>
            <Segmented<Locale>
              value={locale}
              onChange={setLocale}
              options={[
                { value: 'zh-CN', label: '简体中文' },
                { value: 'en', label: 'English' },
              ]}
            />
          </Row>
        </Card>
      </section>
    </div>
  )
}
