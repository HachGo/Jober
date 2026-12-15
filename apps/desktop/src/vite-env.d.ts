/// <reference types="vite/client" />

interface ImportMetaEnv {
  /** API base URL with the /v1 prefix (see .env.example). */
  readonly VITE_API_URL: string
}

interface ImportMeta {
  readonly env: ImportMetaEnv
}

/** App version from src-tauri/tauri.conf.json (vite.config.ts). */
declare const __APP_VERSION__: string
