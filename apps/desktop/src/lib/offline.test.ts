import { QueryClient } from '@tanstack/react-query'
import { beforeEach, describe, expect, it, vi } from 'vitest'

const cache = vi.hoisted(() => new Map<string, string>())
vi.mock('./native', () => ({
  vault: {},
  offlineStore: {
    getItem: async (k: string) => cache.get(k) ?? null,
    setItem: async (k: string, v: string) => void cache.set(k, v),
    removeItem: async (k: string) => void cache.delete(k),
    clear: async () => cache.clear(),
    prune: async () => {},
  },
}))

const { offlinePersister } = await import('./offline')
const { OFFLINE_CACHE } = await import('./config')

function client() {
  return new QueryClient({
    defaultOptions: {
      queries: { retry: false, networkMode: 'offlineFirst', persister: offlinePersister.persisterFn },
    },
  })
}

const offline = () => Promise.reject(new Error('offline'))
const tick = () => new Promise((r) => setTimeout(r, 0))

beforeEach(() => cache.clear())

describe('offline cache', () => {
  it('shows the last response after a restart without a network', async () => {
    await client().fetchQuery({ queryKey: ['feed'], queryFn: async () => ({ jobs: [1, 2] }) })
    await tick() // the persister writes after the query settles

    const data = await client().fetchQuery({ queryKey: ['feed'], queryFn: offline })
    expect(data).toEqual({ jobs: [1, 2] })
  })

  it('does not save queries marked offline: false', async () => {
    await client().fetchQuery({
      queryKey: ['secret'],
      queryFn: async () => 'x',
      meta: { offline: false },
    })
    await tick()
    expect(cache.size).toBe(0)
  })

  it('does not show a response saved by another app version', async () => {
    await client().fetchQuery({ queryKey: ['feed'], queryFn: async () => 'old shape' })
    await tick()
    const [key, raw] = [...cache.entries()][0]
    cache.set(key, JSON.stringify({ ...JSON.parse(raw), buster: 'other-version' }))

    await expect(client().fetchQuery({ queryKey: ['feed'], queryFn: offline })).rejects.toThrow()
    expect(cache.size).toBe(0)
  })

  it('does not show a response older than the max age', async () => {
    await client().fetchQuery({ queryKey: ['feed'], queryFn: async () => 'stale' })
    await tick()
    const [key, raw] = [...cache.entries()][0]
    const saved = JSON.parse(raw)
    saved.state.dataUpdatedAt = Date.now() - OFFLINE_CACHE.maxAgeMs - 1000
    cache.set(key, JSON.stringify(saved))

    await expect(client().fetchQuery({ queryKey: ['feed'], queryFn: offline })).rejects.toThrow()
  })
})
