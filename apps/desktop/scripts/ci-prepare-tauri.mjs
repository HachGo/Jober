// CI only: adjust src-tauri/tauri.conf.json for a release build (the file is not committed back).
//   RELEASE_VERSION  e.g. "0.2.0" (from tag v0.2.0) -> app + installer version
//   VITE_API_URL     e.g. "https://api.example.com/v1" -> its origin is allowed by the CSP
import { readFileSync, writeFileSync } from 'node:fs'

const path = new URL('../src-tauri/tauri.conf.json', import.meta.url)
const conf = JSON.parse(readFileSync(path, 'utf8'))

const version = process.env.RELEASE_VERSION?.trim()
if (version) {
  // MSI (WiX) needs a numeric version: major.minor.patch, each part ≤ 255 for major/minor.
  if (!/^\d+\.\d+\.\d+$/.test(version)) {
    console.error(`Tag version "${version}" must look like 1.2.3 for MSI packaging.`)
    process.exit(1)
  }
  conf.version = version
  console.log(`version -> ${version}`)
}

const api = process.env.VITE_API_URL?.trim()
if (api) {
  const origin = new URL(api).origin
  conf.app.security.csp = conf.app.security.csp.replace(
    "connect-src 'self'",
    `connect-src 'self' ${origin}`,
  )
  console.log(`CSP connect-src += ${origin}`)
}

writeFileSync(path, JSON.stringify(conf, null, 2) + '\n')
