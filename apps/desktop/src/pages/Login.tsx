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
    <div className="flex h-full flex-col bg-[radial-gradient(600px_420px_at_25%_30%,rgb(91_108_240/0.5),transparent_70%),radial-gradient(520px_420px_at_78%_70%,rgb(176_112_240/0.4),transparent_70%),radial-gradient(400px_300px_at_70%_20%,rgb(120_200_255/0.45),transparent_70%)]">
      <TitleBar showSearch={false} />
      <div className="flex min-h-0 flex-1 items-center justify-center overflow-y-auto px-6 py-8">
        <section className="animate-enter w-full max-w-[400px] rounded-[14px] border border-selected bg-surface/85 px-9 pb-7 pt-9 shadow-[0_24px_60px_rgb(30_40_90/0.18)] backdrop-blur-[30px]">
          <span className="grid size-10 place-items-center rounded-[10px] bg-gradient-to-br from-[#5b6cf0] to-[#3f51d8] text-lg font-bold text-white shadow-[0_2px_6px_rgb(63_81_216/0.4)]">
            J
          </span>
          <h1 className="mt-4 text-[22px] font-semibold">{t('login.title')}</h1>
          <p className="mt-0.5 text-muted">{t('app.tagline')}</p>
          <ul className="mt-4 space-y-1.5 text-[13px] text-muted">
            {benefits.map((k) => (
              <li key={k} className="flex items-center gap-2">
                <Check size={14} strokeWidth={2.5} className="shrink-0 text-primary" />
                {t(k)}
              </li>
            ))}
          </ul>
          <form onSubmit={submit} noValidate className="mt-6 space-y-4">
            <div>
              <div className="flex">
                <span className="grid h-10 place-items-center rounded-l-[8px] border border-b-2 border-r-0 border-border border-b-border-strong bg-neutral-soft px-3 text-muted">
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
