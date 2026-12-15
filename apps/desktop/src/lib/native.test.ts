import { beforeEach, describe, expect, it, vi } from 'vitest'
import { stubLocalStorage } from '../test/memoryStorage'

// Outside Tauri (the browser dev loop, and these tests) native.ts uses localStorage.
async function load() {
  vi.resetModules()
  return import('./native')
}

beforeEach(() => void stubLocalStorage(vi))

describe('browser stand-ins for the vault and the cache', () => {
  it('vault round-trips and clears', async () => {
    const { vault } = await load()
    expect(await vault.get()).toBeNull()
    await vault.set('r1')
    expect(await vault.get()).toBe('r1')
    await vault.clear()
    expect(await vault.get()).toBeNull()
  })

  it('cache clear and prune leave other localStorage keys alone', async () => {
    const { offlineStore } = await load()
    localStorage.setItem('jobget.prefs', '{"theme":"dark"}')
    await offlineStore.setItem('a', '1')
    await offlineStore.setItem('b', '2')

    vi.spyOn(Date, 'now').mockReturnValue(Date.now() + 10_000)
    await offlineStore.setItem('b', '3') // b is saved again later
    await offlineStore.prune(5_000)
    vi.restoreAllMocks()

    expect(await offlineStore.getItem('a')).toBeNull()
    expect(await offlineStore.getItem('b')).toBe('3')
    await offlineStore.clear()
    expect(await offlineStore.getItem('b')).toBeNull()
    expect(localStorage.getItem('jobget.prefs')).not.toBeNull()
  })
})
