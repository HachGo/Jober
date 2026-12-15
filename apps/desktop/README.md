# job_get desktop app

Tauri 2 + React + TypeScript. Design: [docs/develop.md](../../docs/develop.md) §1, §12.

## Commands

| Command | What it does |
| --- | --- |
| `pnpm tauri dev` | Run the app against the API in `.env.development` (localhost:8010) |
| `pnpm tauri build` | Release build; needs `VITE_API_URL` (see below) |
| `pnpm dev` | The UI alone in a browser (vault and cache fall back to localStorage) |
| `pnpm test` | Vitest: session, offline cache, build settings |
| `cargo test -p jobget-store` (in `src-tauri/`) | Rust: credential vault and offline cache |

`pnpm tauri` is `scripts/tauri.mjs`: the Tauri CLI with the API server's origin added
to the CSP, from the same env files Vite reads.

## Settings

The server address is one variable, `VITE_API_URL` (see `.env.example`):

- development: `.env.development` (committed, localhost)
- release: `.env.production.local` (git-ignored), the shell, or the GitHub Actions
  repository variable `VITE_API_URL`. The build stops if it is missing, or not https
  for a server other than this machine.

Other app constants (offline cache age, storage keys) are in `src/lib/config.ts`.

## What the app stores on the user's PC

| What | Where |
| --- | --- |
| Refresh token | Windows Credential Manager (`src-tauri/store/src/vault.rs`) |
| Access token | memory only |
| Offline cache of API responses | `%LOCALAPPDATA%\com.jobget.desktop\cache.redb` (`src-tauri/store/src/cache.rs`, `src/lib/offline.ts`) |
| Theme, language, non-secret profile | webview localStorage |

Logging out empties the vault entry and the cache. A query that must never touch the
disk sets `meta: { offline: false }`.
