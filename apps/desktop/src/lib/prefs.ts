import { create } from 'zustand'
import { persist } from 'zustand/middleware'
import { STORAGE_KEYS } from './config'

export type Theme = 'light' | 'dark' | 'system'
export type Locale = 'zh-CN' | 'en'

interface Prefs {
  theme: Theme
  locale: Locale
  setTheme: (t: Theme) => void
  setLocale: (l: Locale) => void
}

export const usePrefs = create<Prefs>()(
  persist(
    (set) => ({
      theme: 'system',
      locale: 'zh-CN',
      setTheme: (theme) => set({ theme }),
      setLocale: (locale) => set({ locale }),
    }),
    { name: STORAGE_KEYS.prefs },
  ),
)

const dark = window.matchMedia('(prefers-color-scheme: dark)')

function applyTheme(theme: Theme) {
  const resolved = theme === 'system' ? (dark.matches ? 'dark' : 'light') : theme
  document.documentElement.dataset.theme = resolved
}

export function initTheme() {
  applyTheme(usePrefs.getState().theme)
  usePrefs.subscribe((s) => applyTheme(s.theme))
  dark.addEventListener('change', () => applyTheme(usePrefs.getState().theme))
}
