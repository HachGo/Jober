import { beforeEach, describe, expect, it, vi } from 'vitest'
import { stubLocalStorage } from '../test/memoryStorage'

const fake = vi.hoisted(() => {
  const vaultData = { token: null as string | null }
  const cache = new Map<string, string>()
  return {
    vaultData,
    cache,
    vault: {
      get: async () => vaultData.token,
      set: async (s: string) => void (vaultData.token = s),
      clear: async () => void (vaultData.token = null),
    },
    offlineStore: {
      getItem: async (k: string) => cache.get(k) ?? null,
      setItem: async (k: string, v: string) => void cache.set(k, v),
      removeItem: async (k: string) => void cache.delete(k),
      clear: async () => cache.clear(),
      prune: async () => {},
    },
  }
})
vi.mock('./native', () => ({ vault: fake.vault, offlineStore: fake.offlineStore }))

const user = {
  id: 'u1',
  phone: '13800000000',
  plan: 'free' as const,
  vip_until: null,
  locale: 'zh-CN',
  created_at: '2026-12-01T00:00:00Z',
}

/** A fresh session module over the given localStorage contents (as after an app restart). */
async function start(stored: Record<string, string> = {}) {
  stubLocalStorage(vi, stored)
  vi.resetModules()
  const mod = await import('./session')
  await mod.initSession()
  return mod
}

beforeEach(() => {
  fake.vaultData.token = null
  fake.cache.clear()
})

describe('session storage', () => {
  it('keeps the refresh token in the vault and never in localStorage', async () => {
    const { useSession, sessionWritesDone } = await start()
    useSession.getState().setSession({ access_token: 'a1', refresh_token: 'r1', user })
    await sessionWritesDone()

    expect(fake.vaultData.token).toBe('r1')
    const saved = localStorage.getItem('jobget.session') ?? ''
    expect(saved).toContain('u1')
    expect(saved).not.toContain('r1')
    expect(saved).not.toContain('a1')
  })

  it('is still logged in after a restart, with no access token yet', async () => {
    fake.vaultData.token = 'r1'
    const { useSession } = await start()
    expect(useSession.getState().refreshToken).toBe('r1')
    expect(useSession.getState().accessToken).toBeNull()
  })

  it('forgets a stored profile when the vault has no token', async () => {
    const stored = { 'jobget.session': JSON.stringify({ state: { user }, version: 1 }) }
    const { useSession } = await start(stored)
    expect(useSession.getState().user).toBeNull()
  })

  it('moves a token left in localStorage by an older build into the vault', async () => {
    const old = { state: { accessToken: 'a0', refreshToken: 'r0', user }, version: 0 }
    const { useSession, sessionWritesDone } = await start({ 'jobget.session': JSON.stringify(old) })
    await sessionWritesDone()

    expect(fake.vaultData.token).toBe('r0')
    expect(useSession.getState().refreshToken).toBe('r0')
    expect(useSession.getState().user?.id).toBe('u1')
    expect(localStorage.getItem('jobget.session')).not.toContain('r0')
  })

  it('logging out empties the vault and the offline cache', async () => {
    const { useSession, sessionWritesDone } = await start()
    useSession.getState().setSession({ access_token: 'a1', refresh_token: 'r1', user })
    fake.cache.set('q-["me"]', '{}')
    useSession.getState().clear()
    await sessionWritesDone()

    expect(fake.vaultData.token).toBeNull()
    expect(fake.cache.size).toBe(0)
  })

  it('a logout right after a token refresh is not undone by the refresh', async () => {
    const { useSession, sessionWritesDone } = await start()
    useSession.getState().setSession({ access_token: 'a2', refresh_token: 'r2', user })
    useSession.getState().clear()
    await sessionWritesDone()
    expect(fake.vaultData.token).toBeNull()
  })
})
