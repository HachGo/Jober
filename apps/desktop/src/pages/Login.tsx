import { Check } from 'lucide-react'
import { useEffect, useState, type FormEvent } from 'react'
import { useNavigate } from 'react-router'
import { TitleBar } from '../components/TitleBar'
import { Button, FieldError, Input } from '../components/ui'
import { ApiError, post, type Tokens } from '../lib/api'
import { useT, type MessageKey } from '../lib/i18n'
import { useSession } from '../lib/session'

const PHONE_RE = /^1[3-9]\d{9}$/

type Errors = Partial<Record<'phone' | 'code' | 'agree' | 'form', string>>

export function Login() {
  const t = useT()
  const navigate = useNavigate()
  const setSession = useSession((s) => s.setSession)

  const [phone, setPhone] = useState('')
  const [code, setCode] = useState('')
  const [agree, setAgree] = useState(false)
  const [countdown, setCountdown] = useState(0)
  const [devCode, setDevCode] = useState<string | null>(null)
  const [sending, setSending] = useState(false)
  const [submitting, setSubmitting] = useState(false)
  const [errors, setErrors] = useState<Errors>({})

  useEffect(() => {
    if (countdown <= 0) return
    const id = setTimeout(() => setCountdown((n) => n - 1), 1000)
    return () => clearTimeout(id)
  }, [countdown])

  const digits = phone.replace(/\D/g, '')

  // Map server codes to the field they belong under (errors never pop up, prototype S1).
  function showError(e: unknown) {
    if (!(e instanceof ApiError)) return setErrors({ form: t('err.generic') })
    const msg = e.message || t('err.generic')
    if (e.code === 'OFFLINE') return setErrors({ form: t('err.offline') })
    if (e.code === 'TERMS_REQUIRED') return setErrors({ agree: t('login.mustAgree') })
    if (e.code === 'VALIDATION') return setErrors({ phone: t('err.phone') })
    if (e.code === 'SMS_TOO_SOON') {
      const wait = Number(e.extra.retry_after)
      if (wait > 0) setCountdown(wait)
      return setErrors({})
    }
    if (e.code.startsWith('SMS_CODE') || e.code === 'SMS_TOO_MANY_ATTEMPTS') {
      return setErrors({ code: msg })
    }
    if (e.code.startsWith('SMS_')) return setErrors({ phone: msg })
    setErrors({ form: t('err.generic') })
  }

  async function sendCode() {
    if (!PHONE_RE.test(digits)) return setErrors({ phone: t('err.phone') })
    setSending(true)
    setErrors({})
    try {
      const r = await post<{ resend_after: number; dev_code: string | null }>(
        '/auth/sms/send',
        { phone: digits },
      )
      setCountdown(r.resend_after)
      setDevCode(r.dev_code)
    } catch (e) {
      showError(e)
    } finally {
      setSending(false)
    }
  }

  async function submit(e: FormEvent) {
    e.preventDefault()
    const next: Errors = {}
    if (!PHONE_RE.test(digits)) next.phone = t('err.phone')
    if (!/^\d{6}$/.test(code)) next.code = t('err.code')
    if (!agree) next.agree = t('login.mustAgree')
    setErrors(next)
    if (Object.keys(next).length) return
    setSubmitting(true)
    try {
      setSession(
        await post<Tokens>('/auth/sms/verify', { phone: digits, code, agree_terms: agree }),
      )
      navigate('/today', { replace: true })
    } catch (err) {
      showError(err)
    } finally {
      setSubmitting(false)
    }
  }

  const benefits: MessageKey[] = ['login.benefit1', 'login.benefit2', 'login.benefit3']

  return (
    <div className="flex h-full flex-col">
      <TitleBar showSearch={false} />
      <div className="flex min-h-0 flex-1">
        <aside className="relative hidden flex-1 flex-col justify-center overflow-hidden bg-gradient-to-br from-[#4F46E5] via-[#6366F1] to-[#818CF8] px-14 text-white md:flex">
          <div className="absolute -right-24 -top-24 size-80 rounded-full bg-white/10" />
          <div className="absolute -bottom-32 -left-16 size-96 rounded-full bg-white/5" />
          <h1 className="relative text-3xl font-semibold">job_get</h1>
          <p className="relative mt-2 text-white/80">{t('app.tagline')}</p>
          <ul className="relative mt-10 space-y-4">
            {benefits.map((k) => (
              <li key={k} className="flex items-center gap-3">
                <span className="grid size-6 place-items-center rounded-full bg-white/20">
                  <Check size={14} strokeWidth={2.5} />
                </span>
                {t(k)}
              </li>
            ))}
          </ul>
        </aside>

        <section className="flex flex-1 items-center justify-center bg-surface px-8">
          <form onSubmit={submit} noValidate className="animate-enter w-full max-w-sm space-y-4">
            <div className="mb-8 md:hidden">
              <h1 className="text-2xl font-semibold">job_get</h1>
              <p className="text-muted">{t('app.tagline')}</p>
            </div>

            <div>
              <div className="flex">
                <span className="grid h-10 place-items-center rounded-l-[8px] border border-r-0 border-border bg-bg px-3 text-muted">
                  +86
                </span>
                <Input
                  className="rounded-l-none"
                  inputMode="tel"
                  autoComplete="tel-national"
                  placeholder={t('login.phone')}
                  aria-label={t('login.phone')}
                  value={phone}
                  maxLength={13}
                  invalid={!!errors.phone}
                  onChange={(e) => setPhone(e.target.value)}
                />
              </div>
              <FieldError>{errors.phone}</FieldError>
            </div>

            <div>
              <div className="flex gap-2">
                <Input
                  inputMode="numeric"
                  autoComplete="one-time-code"
                  placeholder={t('login.code')}
                  aria-label={t('login.code')}
                  maxLength={6}
                  value={code}
                  invalid={!!errors.code}
                  onChange={(e) => setCode(e.target.value.replace(/\D/g, ''))}
                />
                <Button
                  type="button"
                  variant="secondary"
                  className="h-10 w-32 shrink-0"
                  disabled={countdown > 0 || sending}
                  onClick={sendCode}
                >
                  {countdown > 0 ? t('login.resendIn', { n: countdown }) : t('login.getCode')}
                </Button>
              </div>
              <FieldError>{errors.code}</FieldError>
              {devCode && (
                <p className="mt-1 text-xs text-muted">{t('login.devCode', { code: devCode })}</p>
              )}
            </div>

            <Button type="submit" className="h-10 w-full" disabled={submitting}>
              {t('login.submit')}
            </Button>
            <FieldError>{errors.form}</FieldError>

            <div>
              <label className="flex cursor-pointer items-start gap-2 text-xs text-muted">
                <input
                  type="checkbox"
                  className="mt-0.5 accent-[var(--primary)]"
                  checked={agree}
                  onChange={(e) => setAgree(e.target.checked)}
                />
                {t('login.agree')}
              </label>
              <FieldError>{errors.agree}</FieldError>
            </div>

            <div className="flex items-center gap-3 pt-2 text-xs text-muted">
              <div className="h-px flex-1 bg-border" />
              {t('login.or')}
              <div className="h-px flex-1 bg-border" />
            </div>
            <Button type="button" variant="secondary" className="w-full" disabled>
              {t('login.wechat')}
            </Button>
          </form>
        </section>
      </div>
    </div>
  )
}
