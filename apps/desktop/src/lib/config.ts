/**
 * App settings in one place.
 *
 * Values that differ between environments come from the build environment
 * (VITE_* variables, see .env.example); everything else is a named constant here.
 * Change a setting here, not where it is used.
 */

/** API base URL, checked at build time by vite.config.ts (scripts/env.mjs). */
export const API_URL: string = import.meta.env.VITE_API_URL.replace(/\/+$/, '')

/** The installed app's version (src-tauri/tauri.conf.json). */
export const APP_VERSION: string = __APP_VERSION__

/** Offline cache of API responses (src/lib/offline.ts, Rust: jobget-store Cache). */
export const OFFLINE_CACHE = {
  /** Cached responses older than this are not shown and are deleted on start. */
  maxAgeMs: 7 * 24 * 60 * 60 * 1000,
  /** Key prefix of cached queries. */
  prefix: 'q',
  /** A new app version starts with an empty cache, so old response shapes never load. */
  buster: APP_VERSION,
} as const

/** localStorage keys (non-secret only; the refresh token is in the OS vault). */
export const STORAGE_KEYS = {
  session: 'jobget.session',
  prefs: 'jobget.prefs',
  /** Browser dev loop only: stand-ins for the OS vault and the offline cache. */
  devVault: 'jobget.dev.refresh_token',
  devCachePrefix: 'jobget.dev.cache.',
} as const
