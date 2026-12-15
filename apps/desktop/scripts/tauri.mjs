// `pnpm tauri <command>`: the Tauri CLI, with settings from the same env files Vite
// reads (.env.[mode], .env.[mode].local, then the shell environment; see .env.example).
// For `dev` and `build` it adds the API server's origin to the CSP connect-src, so the
// server address lives in one variable (VITE_API_URL) and tauri.conf.json never changes.
import { readFileSync } from 'node:fs'
import { fileURLToPath } from 'node:url'
import { run } from '@tauri-apps/cli'
import { loadEnv } from 'vite'
import { apiUrl, cspWithApi } from './env.mjs'

const root = fileURLToPath(new URL('..', import.meta.url))
const confPath = new URL('../src-tauri/tauri.conf.json', import.meta.url)

const args = process.argv.slice(2)
const command = args[0]

try {
  if (command === 'dev' || command === 'build') {
    // Same mode as the frontend command each one runs (beforeDevCommand / beforeBuildCommand).
    const mode = command === 'dev' ? 'development' : 'production'
    const api = apiUrl(loadEnv(mode, root, 'VITE_').VITE_API_URL, mode)
    const conf = JSON.parse(readFileSync(confPath, 'utf8'))
    const csp = cspWithApi(conf.app.security.csp, api)
    console.log(`[tauri.mjs] ${mode}: API ${api}`)
    args.push('--config', JSON.stringify({ app: { security: { csp } } }))
  }
  await run(args, 'pnpm tauri')
} catch (err) {
  console.error(`[tauri.mjs] ${err instanceof Error ? err.message : String(err)}`)
  process.exit(1)
}
