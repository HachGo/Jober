// CI only: adjust src-tauri/tauri.conf.json for a release build (the file is not committed back).
//   RELEASE_VERSION  e.g. "0.2.0" (from tag v0.2.0) -> app + installer version
// The API address (VITE_API_URL) is not handled here: scripts/tauri.mjs adds it to the CSP
// on every build, local or CI.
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

writeFileSync(path, JSON.stringify(conf, null, 2) + '\n')
