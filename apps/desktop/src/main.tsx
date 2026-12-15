import { QueryClient, QueryClientProvider } from '@tanstack/react-query'
import { StrictMode } from 'react'
import { createRoot } from 'react-dom/client'
import { BrowserRouter } from 'react-router'
import App from './App'
import { ApiError } from './lib/api'
import { offlinePersister, pruneOfflineCache } from './lib/offline'
import { initTheme } from './lib/prefs'
import { initSession, useSession } from './lib/session'
import './styles.css'

initTheme()

const queryClient = new QueryClient({
  defaultOptions: {
    queries: {
      staleTime: 30_000,
      // Run each query once even offline, so its cached response is restored from disk.
      networkMode: 'offlineFirst',
      persister: offlinePersister.persisterFn,
      // Don't retry client errors (401, 402 VIP_REQUIRED, 422); do retry network blips.
      retry: (n, e) => n < 2 && (!(e instanceof ApiError) || e.status === 0 || e.status >= 500),
    },
  },
})

// Logging out also drops the account's data held in memory
// (session.clear() empties the vault and the cache file).
useSession.subscribe((s, prev) => {
  if (prev.refreshToken && !s.refreshToken) queryClient.clear()
})

void pruneOfflineCache()
void initSession().then(() => {
  createRoot(document.getElementById('root')!).render(
    <StrictMode>
      <QueryClientProvider client={queryClient}>
        <BrowserRouter>
          <App />
        </BrowserRouter>
      </QueryClientProvider>
    </StrictMode>,
  )
})
