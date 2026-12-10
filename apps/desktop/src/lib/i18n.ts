import en from '../i18n/en.json'
import zh from '../i18n/zh-CN.json'
import { usePrefs, type Locale } from './prefs'

export type MessageKey = keyof typeof zh

const catalogs: Record<Locale, Record<MessageKey, string>> = { 'zh-CN': zh, en }

export function translate(
  locale: Locale,
  key: MessageKey,
  vars?: Record<string, string | number>,
): string {
  const msg = catalogs[locale][key] ?? catalogs['zh-CN'][key] ?? key
  return vars ? msg.replace(/\{(\w+)\}/g, (_, k: string) => String(vars[k] ?? `{${k}}`)) : msg
}

export function useT() {
  const locale = usePrefs((s) => s.locale)
  return (key: MessageKey, vars?: Record<string, string | number>) =>
    translate(locale, key, vars)
}
