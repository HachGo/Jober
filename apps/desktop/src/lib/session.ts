import { create } from 'zustand'
import { persist } from 'zustand/middleware'

export interface User {
  id: string
  phone: string | null
  plan: 'free' | 'vip'
  vip_until: string | null
  locale: string
  created_at: string
}

interface Session {
  accessToken: string | null
  refreshToken: string | null
  user: User | null
  setSession: (s: { access_token: string; refresh_token: string; user: User }) => void
  clear: () => void
}

// TODO(develop.md §12): in the Tauri build, keep the refresh token in Windows Credential
// Manager through a Rust command instead of webview storage. localStorage is for the
// browser dev loop only.
export const useSession = create<Session>()(
  persist(
    (set) => ({
      accessToken: null,
      refreshToken: null,
      user: null,
      setSession: ({ access_token, refresh_token, user }) =>
        set({ accessToken: access_token, refreshToken: refresh_token, user }),
      clear: () => set({ accessToken: null, refreshToken: null, user: null }),
    }),
    { name: 'jobget.session' },
  ),
)
