/**
 * Offline cache: every query's last good response is saved to the local cache file
 * (lib/native.ts), so the app draws the last data at once on start and keeps showing
 * it without a network. Opt a query out with `meta: { offline: false }`.
 */
import { experimental_createQueryPersister } from '@tanstack/query-persist-client-core'
import { OFFLINE_CACHE } from './config'
import { offlineStore } from './native'

declare module '@tanstack/react-query' {
  interface Register {
    queryMeta: {
      /** false: never write this query's data to disk. */
      offline?: boolean
    }
  }
}

export const offlinePersister = experimental_createQueryPersister({
  storage: offlineStore,
  maxAge: OFFLINE_CACHE.maxAgeMs,
  buster: OFFLINE_CACHE.buster,
  prefix: OFFLINE_CACHE.prefix,
  filters: { predicate: (query) => query.meta?.offline !== false },
})

/** Delete cached responses too old to show (run once on start). */
export function pruneOfflineCache(): Promise<void> {
  return offlineStore.prune(OFFLINE_CACHE.maxAgeMs).catch((e) => {
    console.error('offline cache prune failed:', e)
  })
}
