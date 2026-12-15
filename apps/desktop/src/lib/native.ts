/**
 * Local storage on the user's computer, behind two small interfaces:
 *
 * - `vault`: the refresh token, in the OS credential store (Windows Credential Manager)
 * - `offlineStore`: cached API responses, in one local file (%LOCALAPPDATA%\<app id>\cache.redb)
 *
 * In the Tauri app both go to Rust commands (src-tauri/src/store.rs; keep the command
 * names in step). In the browser dev loop (`pnpm dev`) they fall back to localStorage.
 */
import { invoke, isTauri } from '@tauri-apps/api/core'
import { STORAGE_KEYS } from './config'

export interface Vault {
  get(): Promise<string | null>
  set(secret: string): Promise<void>
  clear(): Promise<void>
}

export interface OfflineStore {
  getItem(key: string): Promise<string | null>
  setItem(key: string, value: string): Promise<void>
  removeItem(key: string): Promise<void>
  /** Drop everything (on logout). */
  clear(): Promise<void>
  /** Drop entries saved longer ago than maxAgeMs. */
  prune(maxAgeMs: number): Promise<void>
}

const tauriVault: Vault = {
  get: () => invoke<string | null>('vault_get'),
  set: (secret) => invoke('vault_set', { secret }),
  clear: () => invoke('vault_clear'),
}

const tauriOffline: OfflineStore = {
  getItem: (key) => invoke<string | null>('cache_get', { key }),
  setItem: (key, value) => invoke('cache_set', { key, value }),
  removeItem: (key) => invoke('cache_remove', { key }),
  clear: () => invoke('cache_clear'),
  prune: (maxAgeMs) => invoke('cache_prune', { maxAgeMs }),
}

const browserVault: Vault = {
  get: async () => localStorage.getItem(STORAGE_KEYS.devVault),
  set: async (secret) => localStorage.setItem(STORAGE_KEYS.devVault, secret),
  clear: async () => localStorage.removeItem(STORAGE_KEYS.devVault),
}

type DevEntry = { at: number; value: string }

function devKeys(): string[] {
  return Object.keys(localStorage).filter((k) => k.startsWith(STORAGE_KEYS.devCachePrefix))
}

const browserOffline: OfflineStore = {
  getItem: async (key) => {
    const raw = localStorage.getItem(STORAGE_KEYS.devCachePrefix + key)
    return raw === null ? null : (JSON.parse(raw) as DevEntry).value
  },
  setItem: async (key, value) => {
    const entry: DevEntry = { at: Date.now(), value }
    localStorage.setItem(STORAGE_KEYS.devCachePrefix + key, JSON.stringify(entry))
  },
  removeItem: async (key) => localStorage.removeItem(STORAGE_KEYS.devCachePrefix + key),
  clear: async () => devKeys().forEach((k) => localStorage.removeItem(k)),
  prune: async (maxAgeMs) => {
    const oldest = Date.now() - maxAgeMs
    for (const k of devKeys()) {
      const entry = JSON.parse(localStorage.getItem(k) ?? 'null') as DevEntry | null
      if (!entry || entry.at < oldest) localStorage.removeItem(k)
    }
  },
}

const native = isTauri()
export const vault: Vault = native ? tauriVault : browserVault
export const offlineStore: OfflineStore = native ? tauriOffline : browserOffline
