// Build settings shared by vite.config.ts and scripts/tauri.mjs, so each value is
// set once (in .env.[mode] files or the build environment) and used everywhere.

/** Hosts a build may reach over plain http (a server on this machine). */
export const LOCAL_HOSTS = ['localhost', '127.0.0.1', '[::1]']

/**
 * Check the API base URL (VITE_API_URL) and return it without a trailing slash.
 * Production builds need https, except for a server on this machine.
 * @param {string | undefined} raw
 * @param {string} mode Vite mode: development | production
 * @returns {string}
 */
export function apiUrl(raw, mode) {
  const value = raw?.trim()
  if (!value) {
    throw new Error(
      `VITE_API_URL is not set for ${mode}. Set it in apps/desktop/.env.${mode}.local ` +
        'or in the build environment (see apps/desktop/.env.example).',
    )
  }
  let url
  try {
    url = new URL(value)
  } catch {
    throw new Error(`VITE_API_URL is not a URL: "${value}"`)
  }
  if (url.protocol !== 'https:' && url.protocol !== 'http:') {
    throw new Error(`VITE_API_URL must be http(s): "${value}"`)
  }
  if (mode === 'production' && url.protocol === 'http:' && !LOCAL_HOSTS.includes(url.hostname)) {
    throw new Error(`VITE_API_URL must use https in a release build: "${value}"`)
  }
  return value.replace(/\/+$/, '')
}

/**
 * The CSP with the API's origin allowed in connect-src (added once).
 * @param {string} csp
 * @param {string} api
 * @returns {string}
 */
export function cspWithApi(csp, api) {
  const origin = new URL(api).origin
  const parts = csp.split(';').map((p) => p.trim())
  const i = parts.findIndex((p) => p.split(/\s+/)[0] === 'connect-src')
  if (i < 0) return `${csp.trim().replace(/;$/, '')}; connect-src 'self' ${origin}`
  if (!parts[i].split(/\s+/).includes(origin)) parts[i] += ` ${origin}`
  return parts.join('; ')
}
