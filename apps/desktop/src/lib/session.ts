import { create } from 'zustand'
import { persist } from 'zustand/middleware'
import { STORAGE_KEYS } from './config'
import { offlineStore, vault } from './native'

export interface User {
  id: string
  phone: string | null
  plan: 'free' | 'vip'
  vip_until: string | null
  locale: string
  created_at: string
}

interface Session {
  /** Short-lived; memory only, a new one is fetched with the refresh token on start. */
  accessToken: string | null
  /** Kept in the OS vault (lib/native.ts); here only as the in-memory copy. */
  refreshToken: string | null
  /** Non-secret profile, kept in localStorage to draw the shell before the network answers. */
  user: User | null
  setSession: (s: { access_token: string; refresh_token: string; user: User }) => void
  /** Log out on this computer: forget the token and this account's cached data. */
  clear: () => void
}

// Version 0 kept the tokens in localStorage; they are moved to the vault on start.
const PERSIST_VERSION = 1
let legacyRefreshToken: string | null = null

// Vault and cache writes run one after another, so a logout can never be overtaken
// by the token write of a refresh that finished just before it.
let writes: Promise<void> = Promise.resolve()
function queue(task: () => Promise<void>): Promise<void> {
  writes = writes.then(task).catch((e) => console.error('local storage write failed:', e))
  return writes
}

/** Resolves when every vault and cache write queued so far is done. */
export const sessionWritesDone = () => writes

export const useSession = create<Session>()(
  persist(
    (set) => ({
      accessToken: null,
      refreshToken: null,
      user: null,
      setSession: ({ access_token, refresh_token, user }) => {
        set({ accessToken: access_token, refreshToken: refresh_token, user })
        void queue(() => vault.set(refresh_token))
      },
      clear: () => {
        set({ accessToken: null, refreshToken: null, user: null })
        void queue(async () => {
          await vault.clear()
          await offlineStore.clear()
        })
      },
    }),
    {
      name: STORAGE_KEYS.session,
      version: PERSIST_VERSION,
      partialize: (s) => ({ user: s.user }),
      migrate: (persisted, version) => {
        const old = (persisted ?? {}) as { refreshToken?: string | null; user?: User | null }
        if (version < 1) legacyRefreshToken = old.refreshToken ?? null
        return { user: old.user ?? null } as Session
      },
    },
  ),
)

/**
 * Load the refresh token from the vault before the first render, so routing knows
 * at once whether the user is logged in. A token left in localStorage by an older
 * build is moved into the vault.
 */
export async function initSession(): Promise<void> {
  let token = await vault.get().catch((e) => {
    console.error('credential store unreadable:', e)
    return null
  })
  const legacy = legacyRefreshToken
  legacyRefreshToken = null
  if (legacy && !token) {
    token = legacy
    await queue(() => vault.set(legacy))
  }
  if (token) useSession.setState({ refreshToken: token })
  else useSession.setState({ accessToken: null, refreshToken: null, user: null })
}
