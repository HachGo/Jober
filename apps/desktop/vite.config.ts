/// <reference types="vitest/config" />
import { readFileSync } from 'node:fs'
import tailwindcss from '@tailwindcss/vite'
import react from '@vitejs/plugin-react'
import { defineConfig, loadEnv } from 'vite'
import { apiUrl } from './scripts/env.mjs'

// The app version from tauri.conf.json (CI sets it from the release tag). The offline
// cache is keyed to it, so a new release never reads data shaped for an older one.
const tauriConf = JSON.parse(readFileSync(new URL('./src-tauri/tauri.conf.json', import.meta.url), 'utf8'))

export default defineConfig(({ mode }) => {
  // Fail the build now, not at app start, when the server address is missing or unsafe.
  if (!process.env.VITEST) apiUrl(loadEnv(mode, process.cwd(), 'VITE_').VITE_API_URL, mode)

  return {
    plugins: [react(), tailwindcss()],
    define: { __APP_VERSION__: JSON.stringify(tauriConf.version) },
    clearScreen: false,
    // Port 1420 is what Tauri's devUrl expects (src-tauri/tauri.conf.json).
    server: { port: 1420, strictPort: true },
    test: {
      env: { VITE_API_URL: 'http://localhost:8010/v1' },
      include: ['src/**/*.test.ts', 'scripts/**/*.test.mjs'],
    },
  }
})
